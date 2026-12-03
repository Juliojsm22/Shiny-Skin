"""
Generador nativo de archivos Microsoft Excel (.xlsx / OpenXML SpreadsheetML)
sin dependencias externas (100% biblioteca estándar de Python).

Soporta múltiples hojas, estilos profesionales (colores, bordes, formatos USD/C$/%),
anchos de columna, filas inmovilizadas, autofiltros, celdas combinadas y fórmulas
reales de Excel con valores pre-calculados en caché (<f> + <v>).
"""

import io
import re
import zipfile
from xml.sax.saxutils import escape as _xml_escape

# Caracteres prohibidos en XML 1.0 (excepto tab \x09, LF \x0A, CR \x0D)
_INVALID_XML_RE = re.compile(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]')
_INVALID_SHEET_RE = re.compile(r'[:\\/?*\[\]]')


def _clean_xml_text(val) -> str:
    if val is None:
        return ''
    return _INVALID_XML_RE.sub('', str(val))


def _esc(val) -> str:
    return _xml_escape(_clean_xml_text(val), {'"': '&quot;', "'": '&apos;'})


def col_letter(idx: int) -> str:
    """Convierte índice 1-based (1=A, 2=B, ..., 27=AA) a letra de columna Excel."""
    if idx < 1:
        raise ValueError('Column index must be >= 1')
    out = []
    n = idx
    while n > 0:
        n, rem = divmod(n - 1, 26)
        out.append(chr(65 + rem))
    return ''.join(reversed(out))


def cell_ref(row: int, col: int) -> str:
    return f'{col_letter(col)}{row}'


# Índices de estilos predefinidos en xl/styles.xml
STYLE_NORMAL = 0
STYLE_BANNER = 1          # Título principal blanco sobre azul marino #103252
STYLE_SUBTITLE = 2        # Subtítulo / metadata sobre azul cielo suave #E8F1FA
STYLE_SECTION = 3         # Encabezado de sección blanco sobre azul #256399
STYLE_TH = 4              # Cabecera de tabla blanco sobre #1B3B5F
STYLE_TH_ROSE = 5         # Cabecera acento rosa Shiny Skin #B84A7A
STYLE_TEXT = 6            # Celda texto borde fino
STYLE_TEXT_ZEBRA = 7      # Celda texto zebra #F5F8FC
STYLE_INT = 8             # Entero #,##0
STYLE_INT_ZEBRA = 9
STYLE_USD = 10            # Moneda USD $#,##0.00
STYLE_USD_ZEBRA = 11
STYLE_NIO = 12            # Moneda Córdobas C$#,##0.00
STYLE_NIO_ZEBRA = 13
STYLE_PCT = 14            # Porcentaje 0.0%
STYLE_PCT_ZEBRA = 15
STYLE_CENTER = 16         # Texto centrado
STYLE_CENTER_ZEBRA = 17
STYLE_TOT_LABEL = 18      # Total negrita fondo #D9E8F7
STYLE_TOT_INT = 19        # Total entero
STYLE_TOT_USD = 20        # Total USD
STYLE_TOT_NIO = 21        # Total Córdobas
STYLE_TOT_PCT = 22        # Total %
STYLE_OK_USD = 23         # Utilidad positiva USD (verde #D1FAE5)
STYLE_OK_NIO = 24         # Utilidad positiva C$
STYLE_BAD_USD = 25        # Gasto / pérdida USD (rojo suave #FEE2E2)
STYLE_BAD_NIO = 26        # Gasto / pérdida C$
STYLE_OK_LABEL = 27       # Etiqueta verde negrita
STYLE_BAD_LABEL = 28      # Etiqueta roja negrita
STYLE_META_LABEL = 29     # Etiqueta metadata negrita derecha
STYLE_TH_TEAL = 30        # Cabecera acento teal #0F766E (ej. CASA / Capital)
STYLE_CAPITAL_USD = 31    # Total Capital destacado USD (azul marino texto dorado/blanco)
STYLE_CAPITAL_NIO = 32    # Total Capital destacado C$
STYLE_CAPITAL_LABEL = 33  # Etiqueta Total Capital destacado
STYLE_SUBTOTAL_LABEL = 34 # Subtotal suave gris-azul
STYLE_SUBTOTAL_USD = 35
STYLE_SUBTOTAL_NIO = 36


class XlsxSheet:
    def __init__(self, name: str):
        clean = _INVALID_SHEET_RE.sub(' ', str(name or 'Hoja')).strip()
        self.name = (clean or 'Hoja')[:31]
        self.cells = {}          # (row, col) -> dict(kind, value, formula, style)
        self.col_widths = {}     # col_idx -> float width
        self.row_heights = {}    # row_idx -> float height
        self.merges = []         # list of 'A1:G1'
        self.freeze_row = 0      # rows frozen from top
        self.freeze_col = 0
        self.auto_filter = None  # e.g. 'A4:P50'

    def set(self, row: int, col: int, value, style: int = STYLE_NORMAL):
        if value is None:
            self.cells[(row, col)] = {'kind': 'blank', 'value': None, 'formula': None, 'style': style}
        elif isinstance(value, bool):
            self.cells[(row, col)] = {'kind': 'str', 'value': 'Sí' if value else 'No', 'formula': None, 'style': style}
        elif isinstance(value, (int, float)):
            self.cells[(row, col)] = {'kind': 'num', 'value': value, 'formula': None, 'style': style}
        else:
            self.cells[(row, col)] = {'kind': 'str', 'value': _clean_xml_text(value), 'formula': None, 'style': style}

    def set_formula(self, row: int, col: int, formula: str, cached_value=0, style: int = STYLE_NORMAL):
        f_clean = str(formula or '').lstrip('=')
        self.cells[(row, col)] = {
            'kind': 'formula',
            'value': cached_value,
            'formula': f_clean,
            'style': style,
        }

    def merge(self, r1: int, c1: int, r2: int, c2: int, style: int = None):
        self.merges.append(f'{cell_ref(r1, c1)}:{cell_ref(r2, c2)}')
        if style is not None:
            for r in range(r1, r2 + 1):
                for c in range(c1, c2 + 1):
                    if (r, c) not in self.cells:
                        self.cells[(r, c)] = {'kind': 'blank', 'value': None, 'formula': None, 'style': style}

    def set_col_widths(self, widths: dict):
        for col_idx, w in widths.items():
            self.col_widths[int(col_idx)] = float(w)

    def set_row_height(self, row: int, height: float):
        self.row_heights[int(row)] = float(height)

    def freeze(self, row: int = 0, col: int = 0):
        self.freeze_row = int(row)
        self.freeze_col = int(col)


class XlsxWorkbook:
    def __init__(self):
        self.sheets = []
        self._shared_strings = []
        self._ss_index = {}

    def add_sheet(self, name: str) -> XlsxSheet:
        # Garantizar nombres únicos de hoja (máx 31 chars)
        base = _INVALID_SHEET_RE.sub(' ', str(name or 'Hoja')).strip()[:31] or 'Hoja'
        used = {s.name.lower() for s in self.sheets}
        final_name = base
        idx = 2
        while final_name.lower() in used:
            suffix = f' {idx}'
            final_name = base[: 31 - len(suffix)] + suffix
            idx += 1
        sh = XlsxSheet(final_name)
        self.sheets.append(sh)
        return sh

    def _intern_string(self, text: str) -> int:
        s = _clean_xml_text(text)
        idx = self._ss_index.get(s)
        if idx is None:
            idx = len(self._shared_strings)
            self._ss_index[s] = idx
            self._shared_strings.append(s)
        return idx

    def _build_styles_xml(self) -> str:
        # Custom numFmts (>= 164)
        num_fmts = (
            '<numFmts count="4">'
            '<numFmt numFmtId="164" formatCode="&quot;$&quot;#,##0.00;-&quot;$&quot;#,##0.00;&quot;$&quot;0.00"/>'
            '<numFmt numFmtId="165" formatCode="&quot;C$&quot;#,##0.00;-&quot;C$&quot;#,##0.00;&quot;C$&quot;0.00"/>'
            '<numFmt numFmtId="166" formatCode="#,##0"/>'
            '<numFmt numFmtId="167" formatCode="0.0%"/>'
            '</numFmts>'
        )

        # Fonts:
        # 0: Regular 10pt #1E293B
        # 1: Banner Bold 14pt White
        # 2: Subtitle Italic 10pt #1E3A5F
        # 3: Section Bold 11pt White
        # 4: Table Header Bold 10pt White
        # 5: Bold 10pt #103252
        # 6: Bold 11pt #065F46 (green)
        # 7: Bold 11pt #991B1B (red)
        # 8: Bold 10pt #334155
        # 9: Bold 11pt White (Capital Total)
        fonts = (
            '<fonts count="10">'
            '<font><sz val="10"/><color rgb="FF1E293B"/><name val="Calibri"/></font>'
            '<font><b/><sz val="14"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'
            '<font><i/><sz val="10"/><color rgb="FF1E3A5F"/><name val="Calibri"/></font>'
            '<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'
            '<font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'
            '<font><b/><sz val="10"/><color rgb="FF103252"/><name val="Calibri"/></font>'
            '<font><b/><sz val="11"/><color rgb="FF065F46"/><name val="Calibri"/></font>'
            '<font><b/><sz val="11"/><color rgb="FF991B1B"/><name val="Calibri"/></font>'
            '<font><b/><sz val="10"/><color rgb="FF334155"/><name val="Calibri"/></font>'
            '<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'
            '</fonts>'
        )

        # Fills (0=none, 1=gray125 mandatory by OOXML spec):
        # 2: #103252 Deep Navy
        # 3: #E8F1FA Soft Sky
        # 4: #256399 Primary Blue
        # 5: #1B3B5F Table Header Navy
        # 6: #B84A7A Shiny Rose
        # 7: #F5F8FC Zebra
        # 8: #D9E8F7 Total Row Blue
        # 9: #D1FAE5 Green OK
        # 10: #FEE2E2 Red Alert
        # 11: #0F766E Teal Casa/Capital
        # 12: #EEF2F7 Subtotal Gray-Blue
        fills = (
            '<fills count="13">'
            '<fill><patternFill patternType="none"/></fill>'
            '<fill><patternFill patternType="gray125"/></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FF103252"/><bgColor indexed="64"/></patternFill></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FFE8F1FA"/><bgColor indexed="64"/></patternFill></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FF256399"/><bgColor indexed="64"/></patternFill></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FF1B3B5F"/><bgColor indexed="64"/></patternFill></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FFB84A7A"/><bgColor indexed="64"/></patternFill></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FFF5F8FC"/><bgColor indexed="64"/></patternFill></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FFD9E8F7"/><bgColor indexed="64"/></patternFill></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FFD1FAE5"/><bgColor indexed="64"/></patternFill></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FFFEE2E2"/><bgColor indexed="64"/></patternFill></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FF0F766E"/><bgColor indexed="64"/></patternFill></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FFEEF2F7"/><bgColor indexed="64"/></patternFill></fill>'
            '</fills>'
        )

        # Borders:
        # 0: none
        # 1: thin #CBD5E1 all sides
        # 2: total row (top medium #103252, bottom double #103252, sides thin #CBD5E1)
        # 3: header border thin #103252
        borders = (
            '<borders count="4">'
            '<border><left/><right/><top/><bottom/><diagonal/></border>'
            '<border>'
            '<left style="thin"><color rgb="FFCBD5E1"/></left>'
            '<right style="thin"><color rgb="FFCBD5E1"/></right>'
            '<top style="thin"><color rgb="FFCBD5E1"/></top>'
            '<bottom style="thin"><color rgb="FFCBD5E1"/></bottom>'
            '<diagonal/>'
            '</border>'
            '<border>'
            '<left style="thin"><color rgb="FFCBD5E1"/></left>'
            '<right style="thin"><color rgb="FFCBD5E1"/></right>'
            '<top style="medium"><color rgb="FF103252"/></top>'
            '<bottom style="double"><color rgb="FF103252"/></bottom>'
            '<diagonal/>'
            '</border>'
            '<border>'
            '<left style="thin"><color rgb="FF103252"/></left>'
            '<right style="thin"><color rgb="FF103252"/></right>'
            '<top style="thin"><color rgb="FF103252"/></top>'
            '<bottom style="thin"><color rgb="FF103252"/></bottom>'
            '<diagonal/>'
            '</border>'
            '</borders>'
        )

        def xf(nf=0, font=0, fill=0, border=0, h=None, v='center', wrap=False):
            align_attrs = []
            if h:
                align_attrs.append(f'horizontal="{h}"')
            if v:
                align_attrs.append(f'vertical="{v}"')
            if wrap:
                align_attrs.append('wrapText="1"')
            align_xml = f'<alignment {" ".join(align_attrs)}/>' if align_attrs else ''
            apply_a = ' applyAlignment="1"' if align_xml else ''
            apply_n = ' applyNumberFormat="1"' if nf else ''
            apply_f = ' applyFont="1"' if font else ''
            apply_fi = ' applyFill="1"' if fill else ''
            apply_b = ' applyBorder="1"' if border else ''
            return (
                f'<xf numFmtId="{nf}" fontId="{font}" fillId="{fill}" borderId="{border}" xfId="0"'
                f'{apply_n}{apply_f}{apply_fi}{apply_b}{apply_a}>{align_xml}</xf>'
            )

        xfs = [
            xf(0, 0, 0, 0, 'left', 'center'),                    # 0 NORMAL
            xf(0, 1, 2, 0, 'left', 'center'),                    # 1 BANNER
            xf(0, 2, 3, 0, 'left', 'center'),                    # 2 SUBTITLE
            xf(0, 3, 4, 3, 'left', 'center'),                    # 3 SECTION
            xf(0, 4, 5, 3, 'center', 'center', True),            # 4 TH
            xf(0, 4, 6, 3, 'center', 'center', True),            # 5 TH_ROSE
            xf(0, 0, 0, 1, 'left', 'center'),                    # 6 TEXT
            xf(0, 0, 7, 1, 'left', 'center'),                    # 7 TEXT_ZEBRA
            xf(166, 0, 0, 1, 'right', 'center'),                 # 8 INT
            xf(166, 0, 7, 1, 'right', 'center'),                 # 9 INT_ZEBRA
            xf(164, 0, 0, 1, 'right', 'center'),                 # 10 USD
            xf(164, 0, 7, 1, 'right', 'center'),                 # 11 USD_ZEBRA
            xf(165, 0, 0, 1, 'right', 'center'),                 # 12 NIO
            xf(165, 0, 7, 1, 'right', 'center'),                 # 13 NIO_ZEBRA
            xf(167, 0, 0, 1, 'right', 'center'),                 # 14 PCT
            xf(167, 0, 7, 1, 'right', 'center'),                 # 15 PCT_ZEBRA
            xf(0, 0, 0, 1, 'center', 'center'),                  # 16 CENTER
            xf(0, 0, 7, 1, 'center', 'center'),                  # 17 CENTER_ZEBRA
            xf(0, 5, 8, 2, 'left', 'center'),                    # 18 TOT_LABEL
            xf(166, 5, 8, 2, 'right', 'center'),                 # 19 TOT_INT
            xf(164, 5, 8, 2, 'right', 'center'),                 # 20 TOT_USD
            xf(165, 5, 8, 2, 'right', 'center'),                 # 21 TOT_NIO
            xf(167, 5, 8, 2, 'right', 'center'),                 # 22 TOT_PCT
            xf(164, 6, 9, 2, 'right', 'center'),                 # 23 OK_USD
            xf(165, 6, 9, 2, 'right', 'center'),                 # 24 OK_NIO
            xf(164, 7, 10, 2, 'right', 'center'),                # 25 BAD_USD
            xf(165, 7, 10, 2, 'right', 'center'),                # 26 BAD_NIO
            xf(0, 6, 9, 2, 'left', 'center'),                    # 27 OK_LABEL
            xf(0, 7, 10, 2, 'left', 'center'),                   # 28 BAD_LABEL
            xf(0, 8, 3, 1, 'right', 'center'),                   # 29 META_LABEL
            xf(0, 4, 11, 3, 'center', 'center', True),           # 30 TH_TEAL
            xf(164, 9, 2, 2, 'right', 'center'),                 # 31 CAPITAL_USD
            xf(165, 9, 2, 2, 'right', 'center'),                 # 32 CAPITAL_NIO
            xf(0, 9, 2, 2, 'left', 'center'),                    # 33 CAPITAL_LABEL
            xf(0, 5, 12, 1, 'left', 'center'),                   # 34 SUBTOTAL_LABEL
            xf(164, 5, 12, 1, 'right', 'center'),                # 35 SUBTOTAL_USD
            xf(165, 5, 12, 1, 'right', 'center'),                # 36 SUBTOTAL_NIO
        ]

        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'{num_fmts}{fonts}{fills}{borders}'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            f'<cellXfs count="{len(xfs)}">{"".join(xfs)}</cellXfs>'
            '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
            '</styleSheet>'
        )

    def _build_sheet_xml(self, sheet: XlsxSheet) -> str:
        # Sheet views (freeze panes)
        if sheet.freeze_row > 0 or sheet.freeze_col > 0:
            tl = cell_ref(sheet.freeze_row + 1, sheet.freeze_col + 1)
            parts = []
            if sheet.freeze_col > 0:
                parts.append(f'xSplit="{sheet.freeze_col}"')
            if sheet.freeze_row > 0:
                parts.append(f'ySplit="{sheet.freeze_row}"')
            pane_name = 'bottomRight' if (sheet.freeze_row > 0 and sheet.freeze_col > 0) else ('bottomLeft' if sheet.freeze_row > 0 else 'topRight')
            views_xml = (
                '<sheetViews><sheetView workbookViewId="0">'
                f'<pane {" ".join(parts)} topLeftCell="{tl}" activePane="{pane_name}" state="frozen"/>'
                '</sheetView></sheetViews>'
            )
        else:
            views_xml = '<sheetViews><sheetView workbookViewId="0"/></sheetViews>'

        # Column widths
        cols_xml = ''
        if sheet.col_widths:
            col_tags = []
            for cidx in sorted(sheet.col_widths.keys()):
                w = max(4.0, min(80.0, sheet.col_widths[cidx]))
                col_tags.append(f'<col min="{cidx}" max="{cidx}" width="{w:.2f}" customWidth="1"/>')
            cols_xml = f'<cols>{"".join(col_tags)}</cols>'

        # Group cells by row
        by_row = {}
        for (r, c), cell in sheet.cells.items():
            by_row.setdefault(r, []).append((c, cell))

        row_tags = []
        for r in sorted(by_row.keys()):
            ht = sheet.row_heights.get(r)
            ht_attr = f' ht="{ht:.1f}" customHeight="1"' if ht else ''
            c_tags = []
            for c, cell in sorted(by_row[r], key=lambda x: x[0]):
                ref = cell_ref(r, c)
                s_attr = f' s="{cell["style"]}"' if cell['style'] else ''
                kind = cell['kind']
                if kind == 'blank':
                    c_tags.append(f'<c r="{ref}"{s_attr}/>')
                elif kind == 'str':
                    ss_id = self._intern_string(cell['value'])
                    c_tags.append(f'<c r="{ref}"{s_attr} t="s"><v>{ss_id}</v></c>')
                elif kind == 'num':
                    v = cell['value']
                    v_str = str(int(v)) if isinstance(v, int) else f'{float(v):.6f}'.rstrip('0').rstrip('.')
                    if v_str == '-0':
                        v_str = '0'
                    c_tags.append(f'<c r="{ref}"{s_attr}><v>{v_str}</v></c>')
                elif kind == 'formula':
                    f_esc = _esc(cell['formula'])
                    cv = cell['value']
                    if cv is None:
                        v_xml = ''
                    elif isinstance(cv, (int, float)):
                        cv_str = str(int(cv)) if isinstance(cv, int) else f'{float(cv):.6f}'.rstrip('0').rstrip('.')
                        if cv_str == '-0':
                            cv_str = '0'
                        v_xml = f'<v>{cv_str}</v>'
                    else:
                        v_xml = ''
                    c_tags.append(f'<c r="{ref}"{s_attr}><f>{f_esc}</f>{v_xml}</c>')
            row_tags.append(f'<row r="{r}"{ht_attr}>{"".join(c_tags)}</row>')

        auto_filter_xml = f'<autoFilter ref="{sheet.auto_filter}"/>' if sheet.auto_filter else ''
        merges_xml = ''
        if sheet.merges:
            m_tags = ''.join(f'<mergeCell ref="{m}"/>' for m in sheet.merges)
            merges_xml = f'<mergeCells count="{len(sheet.merges)}">{m_tags}</mergeCells>'

        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'{views_xml}'
            '<sheetFormatPr defaultRowHeight="19"/>'
            f'{cols_xml}'
            f'<sheetData>{"".join(row_tags)}</sheetData>'
            f'{auto_filter_xml}'
            f'{merges_xml}'
            '<pageSetup orientation="landscape" paperSize="1"/>'
            '</worksheet>'
        )

    def _build_shared_strings_xml(self) -> str:
        items = []
        for s in self._shared_strings:
            preserve = ' xml:space="preserve"' if (s.startswith(' ') or s.endswith(' ') or '\n' in s) else ''
            items.append(f'<si><t{preserve}>{_esc(s)}</t></si>')
        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            f'count="{len(self._shared_strings)}" uniqueCount="{len(self._shared_strings)}">'
            f'{"".join(items)}</sst>'
        )

    def to_bytes(self) -> bytes:
        # Construir hojas primero para poblar la tabla de sharedStrings
        sheet_xmls = [self._build_sheet_xml(sh) for sh in self.sheets]

        wb_sheets = []
        wb_rels = []
        ct_overrides = [
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>',
            '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>',
        ]
        for idx, sh in enumerate(self.sheets, start=1):
            wb_sheets.append(f'<sheet name="{_esc(sh.name)}" sheetId="{idx}" r:id="rId{idx}"/>')
            wb_rels.append(
                f'<Relationship Id="rId{idx}" '
                f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
                f'Target="worksheets/sheet{idx}.xml"/>'
            )
            ct_overrides.append(
                f'<Override PartName="/xl/worksheets/sheet{idx}.xml" '
                f'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            )

        styles_rid = len(self.sheets) + 1
        ss_rid = len(self.sheets) + 2
        wb_rels.append(
            f'<Relationship Id="rId{styles_rid}" '
            f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
            f'Target="styles.xml"/>'
        )
        wb_rels.append(
            f'<Relationship Id="rId{ss_rid}" '
            f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" '
            f'Target="sharedStrings.xml"/>'
        )

        content_types = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            f'{"".join(ct_overrides)}'
            '</Types>'
        )

        root_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            'Target="xl/workbook.xml"/>'
            '</Relationships>'
        )

        workbook_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f'<sheets>{"".join(wb_sheets)}</sheets>'
            '<calcPr fullCalcOnLoad="1"/>'
            '</workbook>'
        )

        workbook_rels_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f'{"".join(wb_rels)}'
            '</Relationships>'
        )

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr('[Content_Types].xml', content_types.encode('utf-8'))
            zf.writestr('_rels/.rels', root_rels.encode('utf-8'))
            zf.writestr('xl/workbook.xml', workbook_xml.encode('utf-8'))
            zf.writestr('xl/_rels/workbook.xml.rels', workbook_rels_xml.encode('utf-8'))
            zf.writestr('xl/styles.xml', self._build_styles_xml().encode('utf-8'))
            zf.writestr('xl/sharedStrings.xml', self._build_shared_strings_xml().encode('utf-8'))
            for idx, sxml in enumerate(sheet_xmls, start=1):
                zf.writestr(f'xl/worksheets/sheet{idx}.xml', sxml.encode('utf-8'))

        return buf.getvalue()
