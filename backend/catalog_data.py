"""
Catálogo oficial 2026 de Shiny Skin (extraído del catálogo de Canva).
Fuente única de verdad para seed.py, migración automática de Render/PostgreSQL y generación del respaldo local.

- Tasa de conversión: C$ 37.00 por $1 USD
- Stock inicial por SKU: 5 Tienda Física + 5 Online (Total: 10 uds, stock mínimo: 5)
- Costo estimado inicial: precio_venta / 1.75 (margen del 75%)
"""

from november_inventory_data import CATALOG_STOCK_SYNC_VERSION, NOVEMBER_2026_INVENTORY
from product_codes_data import CATALOG_CODES_SYNC_VERSION, PRODUCT_EXCEL_CODES

CATALOG_VERSION = '2026-canva-v1'
CATALOG_MEDIA_VERSION = '2026-hq-nov-v8'
MERGED_LEGACY_SKUS = {
    'SLF-TRH-002': 'SLF-TRH-001',
    'SLF-TRH-003': 'SLF-TRH-001',
    'SLF-TRH-004': 'SLF-TRH-001',
    'SLF-TRH-005': 'SLF-TRH-001',
    'SLF-EOS-002': 'SLF-EOS-001',
    'SLF-EOS-003': 'SLF-EOS-001',
}
USD_TO_NIO = 37.0
DEFAULT_MARGIN_PCT = 75.0
DEFAULT_STOCK_FISICO = 5
DEFAULT_STOCK_ONLINE = 5
DEFAULT_STOCK_MINIMO = 5

CATEGORIES_DATA = [
    # Líneas principales (parent_id = None)
    {'nombre': 'Skincare', 'linea': 'Skincare', 'parent': None, 'icono': '', 'descripcion': 'Rutina facial y dermocosmética'},
    {'nombre': 'Makeup', 'linea': 'Makeup', 'parent': None, 'icono': '', 'descripcion': 'Maquillaje de rostro, labios, ojos y herramientas'},
    {'nombre': 'Selfcare', 'linea': 'Selfcare', 'parent': None, 'icono': '', 'descripcion': 'Cuidado capilar, body mists, exfoliantes y lociones corporales'},

    # Subcategorías Skincare
    {'nombre': 'Limpiadores', 'linea': 'Skincare', 'parent': 'Skincare', 'icono': '', 'descripcion': 'Geles, espumas, aceites limpiadores y agua micelar'},
    {'nombre': 'Sueros & Esencias', 'linea': 'Skincare', 'parent': 'Skincare', 'icono': '', 'descripcion': 'Sérums, ampoules, retinol y tratamientos concentrados'},
    {'nombre': 'Hidratantes & Cremas', 'linea': 'Skincare', 'parent': 'Skincare', 'icono': '', 'descripcion': 'Cremas faciales, lociones, contornos de ojos y bálsamos'},
    {'nombre': 'Protectores Solares', 'linea': 'Skincare', 'parent': 'Skincare', 'icono': '', 'descripcion': 'Protectores solares fluidos, en barra y con color'},
    {'nombre': 'Mascarillas & Parches', 'linea': 'Skincare', 'parent': 'Skincare', 'icono': '', 'descripcion': 'Sheet masks, mascarillas de arcilla y parches hidrocoloides'},
    {'nombre': 'Tónicos', 'linea': 'Skincare', 'parent': 'Skincare', 'icono': '', 'descripcion': 'Tónicos exfoliantes, iluminadores y calmantes'},
    {'nombre': 'Sets & Kits', 'linea': 'Skincare', 'parent': 'Skincare', 'icono': '', 'descripcion': 'Sets, dúos y travel kits de rutina facial'},

    # Subcategorías Makeup
    {'nombre': 'Labios', 'linea': 'Makeup', 'parent': 'Makeup', 'icono': '', 'descripcion': 'Lip oils, tintas, glosses, labiales, delineadores y bálsamos'},
    {'nombre': 'Rostro', 'linea': 'Makeup', 'parent': 'Makeup', 'icono': '', 'descripcion': 'Bases, BB creams, cushions, correctores, rubores, polvos y fijadores'},
    {'nombre': 'Cejas & Ojos', 'linea': 'Makeup', 'parent': 'Makeup', 'icono': '', 'descripcion': 'Delineadores, máscaras de pestañas y geles/lápices de cejas'},
    {'nombre': 'Brochas & Accesorios', 'linea': 'Makeup', 'parent': 'Makeup', 'icono': '', 'descripcion': 'Sets de brochas y herramientas profesionales'},

    # Subcategorías Selfcare
    {'nombre': 'Cuidado Capilar', 'linea': 'Selfcare', 'parent': 'Selfcare', 'icono': '', 'descripcion': 'Aceites fortalecedores y tratamientos proteicos capilares'},
    {'nombre': 'Fragancias & Mists', 'linea': 'Selfcare', 'parent': 'Selfcare', 'icono': '', 'descripcion': 'Perfume mists y brumas corporales'},
    {'nombre': 'Exfoliantes Corporales', 'linea': 'Selfcare', 'parent': 'Selfcare', 'icono': '', 'descripcion': 'Exfoliantes corporales de azúcar y manteca de karité'},
    {'nombre': 'Cremas Corporales', 'linea': 'Selfcare', 'parent': 'Selfcare', 'icono': '', 'descripcion': 'Lociones hidratantes corporales de larga duración'},
]

BRANDS_DATA = [
    {'nombre': 'The Ordinary', 'pais_origen': 'Canadá', 'descripcion': 'Fórmulas clínicas dermatológicas con activos puros'},
    {'nombre': 'CeraVe', 'pais_origen': 'Estados Unidos', 'descripcion': 'Cuidado dermatológico desarrollado con ceramidas esenciales'},
    {'nombre': 'Neutrogena', 'pais_origen': 'Estados Unidos', 'descripcion': 'Hidratación y protección solar dermatológica'},
    {'nombre': 'Cetaphil', 'pais_origen': 'Estados Unidos', 'descripcion': 'Limpieza e hidratación suave para piel sensible'},
    {'nombre': 'Eucerin', 'pais_origen': 'Alemania', 'descripcion': 'Dermocosmética alemana especializada en protección solar'},
    {'nombre': 'La Roche-Posay', 'pais_origen': 'Francia', 'descripcion': 'Dermocosmética francesa para piel sensible y grasa'},
    {'nombre': 'Bioderma', 'pais_origen': 'Francia', 'descripcion': 'Biología dermatológica para limpieza y equilibrio cutáneo'},
    {'nombre': 'Good Molecules', 'pais_origen': 'Estados Unidos', 'descripcion': 'Skincare accesible formulado con activos efectivos'},
    {'nombre': 'TOCOBO', 'pais_origen': 'Corea del Sur', 'descripcion': 'Skincare vegano moderno y protección solar ligera'},
    {'nombre': 'Beauty of Joseon', 'pais_origen': 'Corea del Sur', 'descripcion': 'Skincare inspirado en ingredientes tradicionales hanbang'},
    {'nombre': 'COSRX', 'pais_origen': 'Corea del Sur', 'descripcion': 'Soluciones dermatológicas coreanas para piel real'},
    {'nombre': 'SKIN1004', 'pais_origen': 'Corea del Sur', 'descripcion': 'Centella asiática pura de Madagascar'},
    {'nombre': 'K-SECRET', 'pais_origen': 'Corea del Sur', 'descripcion': 'Fórmulas coreanas SEOUL 1988 con retinal liposomal'},
    {'nombre': 'Elizavecca', 'pais_origen': 'Corea del Sur', 'descripcion': 'Cuidado facial y capilar coreano icónico'},
    {'nombre': 'celimax', 'pais_origen': 'Corea del Sur', 'descripcion': 'Skincare honesto basado en extracto de noni'},
    {'nombre': 'Anua', 'pais_origen': 'Corea del Sur', 'descripcion': 'Skincare coreano calmante e iluminador'},
    {'nombre': 'Purito Seoul', 'pais_origen': 'Corea del Sur', 'descripcion': 'Clean beauty vegano enfocado en barrera cutánea'},
    {'nombre': '#OOTD', 'pais_origen': 'Corea del Sur', 'descripcion': 'Parches y tratamientos faciales coreanos'},
    {'nombre': 'Dr. Althea', 'pais_origen': 'Corea del Sur', 'descripcion': 'Dermocosmética coreana calmante y reparadora'},
    {'nombre': 'medicube', 'pais_origen': 'Corea del Sur', 'descripcion': 'Skincare clínico avanzado con PDRN y colágeno'},
    {'nombre': 'Biodance', 'pais_origen': 'Corea del Sur', 'descripcion': 'Mascarillas de bio-colágeno e hidratación profunda'},
    {'nombre': 'JUMISO', 'pais_origen': 'Corea del Sur', 'descripcion': 'Sueros coreanos de alta concentración'},
    {'nombre': 'NYX Professional Makeup', 'pais_origen': 'Estados Unidos', 'descripcion': 'Maquillaje profesional de alto pigmento'},
    {'nombre': 'Rare Beauty', 'pais_origen': 'Estados Unidos', 'descripcion': 'Maquillaje luminoso y ligero para un look natural'},
    {'nombre': 'e.l.f.', 'pais_origen': 'Estados Unidos', 'descripcion': 'Maquillaje vegano y cruelty-free en tendencia'},
    {'nombre': 'SHEGLAM', 'pais_origen': 'Internacional', 'descripcion': 'Maquillaje viral de alta pigmentación'},
    {'nombre': 'MISSHA', 'pais_origen': 'Corea del Sur', 'descripcion': 'Pioneros en BB creams y maquillaje facial'},
    {'nombre': 'ETUDE', 'pais_origen': 'Corea del Sur', 'descripcion': 'Tintas y maquillaje coreano de acabado jugoso'},
    {'nombre': 'TIRTIR', 'pais_origen': 'Corea del Sur', 'descripcion': 'Bases cushion coreanas de larga duración'},
    {'nombre': 'got2b', 'pais_origen': 'Alemania', 'descripcion': 'Geles fijadores de alto desempeño para cejas y cabello'},
    {'nombre': "L'ORÉAL PARIS", 'pais_origen': 'Francia', 'descripcion': 'Maquillaje y fijadores de larga duración'},
    {'nombre': 'Aquaphor', 'pais_origen': 'Estados Unidos', 'descripcion': 'Reparación intensiva para labios y piel seca'},
    {'nombre': 'Vaseline', 'pais_origen': 'Estados Unidos', 'descripcion': 'Hidratación protectora clásica para labios'},
    {'nombre': 'BS-MALL', 'pais_origen': 'Internacional', 'descripcion': 'Brochas de maquillaje sintéticas profesionales'},
    {'nombre': 'ONE/SIZE', 'pais_origen': 'Estados Unidos', 'descripcion': 'Fijadores de maquillaje matificantes waterproof'},
    {'nombre': 'Maybelline New York', 'pais_origen': 'Estados Unidos', 'descripcion': 'Maquillaje de larga duración líder mundial'},
    {'nombre': 'Pixi', 'pais_origen': 'Reino Unido', 'descripcion': 'Rubores y maquillaje hidratante efecto glow'},
    {'nombre': 'rhode', 'pais_origen': 'Estados Unidos', 'descripcion': 'Tratamientos labiales con péptidos'},
    {'nombre': 'MIELLE', 'pais_origen': 'Estados Unidos', 'descripcion': 'Cuidado capilar nutritivo con romero y menta'},
    {'nombre': 'Sol de Janeiro', 'pais_origen': 'Estados Unidos', 'descripcion': 'Fragancias y mists inspirados en el verano brasileño'},
    {'nombre': 'Tree Hut', 'pais_origen': 'Estados Unidos', 'descripcion': 'Exfoliantes corporales con azúcar y manteca de karité'},
    {'nombre': 'eos', 'pais_origen': 'Estados Unidos', 'descripcion': 'Lociones corporales hidratantes con manteca de karité'},
    {'nombre': 'PATRICK TA', 'pais_origen': 'Estados Unidos', 'descripcion': 'Maquillaje de lujo y rubores dúo crema + polvo de acabado luminoso'},
    {'nombre': 'HUDA BEAUTY', 'pais_origen': 'Emiratos Árabes Unidos', 'descripcion': 'Maquillaje profesional icónico de alta fijación y acabado airbrush'},
    {'nombre': 'Vichy', 'pais_origen': 'Francia', 'descripcion': 'Dermocosmética francesa con agua volcánica rica en minerales'},
    {'nombre': 'mixsoon', 'pais_origen': 'Corea del Sur', 'descripcion': 'Skincare coreano minimalista y vegano a base de extractos fermentados'},
]


# Mapa oficial de fotos HD individuales por tono
SHADE_IMAGES_BY_SLUG = {
    'p13_02_eucerin_oil_control_color': {
        'Claro': '/img/productos/tonos/p13_02_eucerin_oil_control_color__claro.jpg',
        'Medio': '/img/productos/tonos/p13_02_eucerin_oil_control_color__medio.jpg',
    },
    'p15_03_bioderma_micellar': {
        'Sébium (Piel Mixta/Grasa)': '/img/productos/tonos/p15_03_bioderma_micellar__sebium_piel_mixta_grasa.jpg?v=bdm2',
        'Sensibio (Piel Sensible)': '/img/productos/tonos/p15_03_bioderma_micellar__sensibio_piel_sensible.jpg?v=bdm2',
    },
    'p36_01_nyx_fat_oil': {
        '02 Missed Call': '/img/productos/tonos/p36_01_nyx_fat_oil__02_missed_call.jpg',
        '03 Supermodel': '/img/productos/tonos/p36_01_nyx_fat_oil__03_supermodel.jpg',
        '04 That’s Chic': '/img/productos/tonos/p36_01_nyx_fat_oil__04_that_s_chic.jpg',
        '05 Newsfeed': '/img/productos/tonos/p36_01_nyx_fat_oil__05_newsfeed.jpg',
        '07 Scrollin': '/img/productos/tonos/p36_01_nyx_fat_oil__07_scrollin.jpg',
        '08 Status Update': '/img/productos/tonos/p36_01_nyx_fat_oil__08_status_update.jpg',
    },
    'p37_01_nyx_buttermelt_blush': {
        'U Know Butta': '/img/productos/tonos/p37_01_nyx_buttermelt_blush__u_know_butta.jpg',
        'Had Butta': '/img/productos/tonos/p37_01_nyx_buttermelt_blush__had_butta.jpg',
        'Getting Butta': '/img/productos/tonos/p37_01_nyx_buttermelt_blush__getting_butta.jpg',
        'Feeling Butta': '/img/productos/tonos/p37_01_nyx_buttermelt_blush__feeling_butta.jpg',
    },
    'p39_01_rare_soft_pinch_mini': {
        'Joy': '/img/productos/tonos/p39_01_rare_soft_pinch_mini__joy.jpg',
        'Hope': '/img/productos/tonos/p39_01_rare_soft_pinch_mini__hope.jpg',
        'Grateful': '/img/productos/tonos/p39_01_rare_soft_pinch_mini__grateful.jpg',
        'Happy': '/img/productos/tonos/p39_01_rare_soft_pinch_mini__happy.jpg',
    },
    'p40_01_elf_camo_concealer': {
        'Fair Rose': '/img/productos/tonos/p40_01_elf_camo_concealer__fair_rose.jpg',
        'Fair Warm': '/img/productos/tonos/p40_01_elf_camo_concealer__fair_warm.jpg',
        'Fair Beige': '/img/productos/tonos/p40_01_elf_camo_concealer__fair_beige.jpg',
        'Light Ivory': '/img/productos/tonos/p40_01_elf_camo_concealer__light_ivory.jpg',
        'Light Sand': '/img/productos/tonos/p40_01_elf_camo_concealer__light_sand.jpg',
        'Light Peach': '/img/productos/tonos/p40_01_elf_camo_concealer__light_peach.jpg',
        'Light Beige': '/img/productos/tonos/p40_01_elf_camo_concealer__light_beige.jpg',
        'Medium Sand': '/img/productos/tonos/p40_01_elf_camo_concealer__medium_sand.jpg',
        'Medium Beige': '/img/productos/tonos/p40_01_elf_camo_concealer__medium_beige.jpg',
        'Medium Warm': '/img/productos/tonos/p40_01_elf_camo_concealer__medium_warm.jpg',
        'Medium Golden': '/img/productos/tonos/p40_01_elf_camo_concealer__medium_golden.jpg',
        'Medium Neutral': '/img/productos/tonos/p40_01_elf_camo_concealer__medium_neutral.jpg',
        'Tan Neutral': '/img/productos/tonos/p40_01_elf_camo_concealer__tan_neutral.jpg',
    },
    'p42_01_elf_camo_blush': {
        'Peach Perfect': '/img/productos/tonos/p42_01_elf_camo_blush__peach_perfect.jpg',
        'Dusty Rosé': '/img/productos/tonos/p42_01_elf_camo_blush__dusty_rose.jpg',
        'Suave Mauve': '/img/productos/tonos/p42_01_elf_camo_blush__suave_mauve.jpg',
        'Coral Crush': '/img/productos/tonos/p42_01_elf_camo_blush__coral_crush.jpg',
        'Comin’ in hot Pink': '/img/productos/tonos/p42_01_elf_camo_blush__comin_in_hot_pink.jpg',
        'Berry Well': '/img/productos/tonos/p42_01_elf_camo_blush__berry_well.jpg',
        'Pinky Promise': '/img/productos/tonos/p42_01_elf_camo_blush__pinky_promise.jpg',
    },
    'p43_01_elf_halo_glow_filter': {
        '0 Fair': '/img/productos/tonos/p43_01_elf_halo_glow_filter__0_fair.jpg',
        '0.5 Fair': '/img/productos/tonos/p43_01_elf_halo_glow_filter__0_5_fair.jpg',
        '1 Fair': '/img/productos/tonos/p43_01_elf_halo_glow_filter__1_fair.jpg',
        '2 Fair / Light': '/img/productos/tonos/p43_01_elf_halo_glow_filter__2_fair_light.jpg',
        '4 Medium Neutral': '/img/productos/tonos/p43_01_elf_halo_glow_filter__4_medium_neutral.jpg',
        '5 Medium': '/img/productos/tonos/p43_01_elf_halo_glow_filter__5_medium.jpg',
    },
    'p44_01_elf_lip_liner': {
        'Dark Cocoa': '/img/productos/tonos/p44_01_elf_lip_liner__dark_cocoa.jpg',
        'Truth or Bare': '/img/productos/tonos/p44_01_elf_lip_liner__truth_or_bare.jpg',
        'Spill the tea': '/img/productos/tonos/p44_01_elf_lip_liner__spill_the_tea.jpg',
        'Baddest Beige': '/img/productos/tonos/p44_01_elf_lip_liner__baddest_beige.jpg',
        'Mauve Aside': '/img/productos/tonos/p44_01_elf_lip_liner__mauve_aside.jpg',
    },
    'p45_01_elf_lip_oil': {
        'Pink Quartz': '/img/productos/tonos/p45_01_elf_lip_oil__pink_quartz.jpg',
        'Red Delicious': '/img/productos/tonos/p45_01_elf_lip_oil__red_delicious.jpg',
        'Honey Talks': '/img/productos/tonos/p45_01_elf_lip_oil__honey_talks.jpg',
        'Rose Envy': '/img/productos/tonos/p45_01_elf_lip_oil__rose_envy.jpg',
        'Jam Session': '/img/productos/tonos/p45_01_elf_lip_oil__jam_session.jpg',
    },
    'p46_01_elf_melting_lip_balm': {
        'Vanilla Toffee': '/img/productos/tonos/p46_01_elf_melting_lip_balm__vanilla_toffee.jpg',
        'Yummy Gummy': '/img/productos/tonos/p46_01_elf_melting_lip_balm__yummy_gummy.jpg',
        'Strawberry Shortcake': '/img/productos/tonos/p46_01_elf_melting_lip_balm__strawberry_shortcake.jpg',
        'Wild Cherry': '/img/productos/tonos/p46_01_elf_melting_lip_balm__wild_cherry.jpg',
    },
    'p47_03_elf_squeeze_me_duo': {
        'Mango & Watermelon': '/img/productos/tonos/p47_03_elf_squeeze_me_duo__mango_watermelon.jpg',
        'Bubblegum & Cherry': '/img/productos/tonos/p47_03_elf_squeeze_me_duo__bubblegum_cherry.jpg',
    },
    'p48_01_elf_silky_highlighter': {
        'Soft Pearl Era': '/img/productos/tonos/p48_01_elf_silky_highlighter__soft_pearl_era.jpg',
        'Prosecco Poppin': '/img/productos/tonos/p48_01_elf_silky_highlighter__prosecco_poppin.jpg',
    },
    'p48_02_elf_glow_reviver_slipstick': {
        'Cherry On Top': '/img/productos/tonos/p48_02_elf_glow_reviver_slipstick__cherry_on_top.jpg',
        'Jam Packed': '/img/productos/tonos/p48_02_elf_glow_reviver_slipstick__jam_packed.jpg',
        'Trufflemaker': '/img/productos/tonos/p48_02_elf_glow_reviver_slipstick__trufflemaker.jpg',
        'Mauve Mentality': '/img/productos/tonos/p48_02_elf_glow_reviver_slipstick__mauve_mentality.jpg',
    },
    'p49_01_elf_blush_tint': {
        'Cherry Cola': '/img/productos/tonos/p49_01_elf_blush_tint__cherry_cola.jpg',
        'Left On Read': '/img/productos/tonos/p49_01_elf_blush_tint__left_on_read.jpg',
    },
    'p49_02_elf_camo_bronzer': {
        '1 Fair': '/img/productos/tonos/p49_02_elf_camo_bronzer__1_fair.jpg',
        '2 Fair Light': '/img/productos/tonos/p49_02_elf_camo_bronzer__2_fair_light.jpg',
    },
    'p50_01_sheglam_powder_duo': {
        'Translucent': '/img/productos/tonos/p50_01_sheglam_powder_duo__translucent.jpg',
        'Taro': '/img/productos/tonos/p50_01_sheglam_powder_duo__taro.jpg',
        'Bubblegum': '/img/productos/tonos/p50_01_sheglam_powder_duo__bubblegum.jpg',
    },
    'p51_01_sheglam_color_bloom': {
        'On Point': '/img/productos/tonos/p51_01_sheglam_color_bloom__on_point.jpg',
        'Love Cake': '/img/productos/tonos/p51_01_sheglam_color_bloom__love_cake.jpg',
        'Risky Business': '/img/productos/tonos/p51_01_sheglam_color_bloom__risky_business.jpg',
        'Candy Apple': '/img/productos/tonos/p51_01_sheglam_color_bloom__candy_apple.jpg',
        'Fine Carmine': '/img/productos/tonos/p51_01_sheglam_color_bloom__fine_carmine.jpg',
        'Devoted': '/img/productos/tonos/p51_01_sheglam_color_bloom__devoted.jpg',
    },
    'p52_01_missha_bb_cream': {
        '#13 Bright Beige': '/img/productos/tonos/p52_01_missha_bb_cream__13_bright_beige.jpg?v=msh2',
        '#21 Light Beige': '/img/productos/tonos/p52_01_missha_bb_cream__21_light_beige.jpg?v=msh2',
        '#23 Natural Beige': '/img/productos/tonos/p52_01_missha_bb_cream__23_natural_beige.jpg?v=msh2',
        '#25 Warm Beige': '/img/productos/tonos/p52_01_missha_bb_cream__25_warm_beige.jpg?v=msh2',
        '#27 Honey Beige': '/img/productos/tonos/p52_01_missha_bb_cream__27_honey_beige.jpg',
        '#29 Caramel Beige': '/img/productos/tonos/p52_01_missha_bb_cream__29_caramel_beige.jpg',
    },
    'p53_01_etude_water_tint': {
        'Orange Ade': '/img/productos/tonos/p53_01_etude_water_tint__orange_ade.jpg',
        'Cherry Ade': '/img/productos/tonos/p53_01_etude_water_tint__cherry_ade.jpg',
        'Red Grapefruit Ade': '/img/productos/tonos/p53_01_etude_water_tint__red_grapefruit_ade.jpg',
    },
    'p54_01_tirtir_red_cushion': {
        '17C Porcelain': '/img/productos/tonos/p54_01_tirtir_red_cushion__17c_porcelain.jpg',
        '21N Ivory': '/img/productos/tonos/p54_01_tirtir_red_cushion__21n_ivory.jpg',
        '23N Sand': '/img/productos/tonos/p54_01_tirtir_red_cushion__23n_sand.jpg',
        '25N Mocha': '/img/productos/tonos/p54_01_tirtir_red_cushion__25n_mocha.jpg',
        '29N Natural Beige': '/img/productos/tonos/p54_01_tirtir_red_cushion__29n_natural_beige.jpg',
    },
    'p54_01_tirtir_mini': {
        '17C Porcelain': '/img/productos/tonos/p54_01_tirtir_mini__17c_porcelain.jpg',
        '21N Ivory': '/img/productos/tonos/p54_01_tirtir_mini__21n_ivory.jpg',
        '23N Sand': '/img/productos/tonos/p54_01_tirtir_mini__23n_sand.jpg',
        '25N Mocha': '/img/productos/tonos/p54_01_tirtir_mini__25n_mocha.jpg',
        '29N Natural Beige': '/img/productos/tonos/p54_01_tirtir_mini__29n_natural_beige.jpg',
    },
    'p56_03_vaseline_lip_therapy': {
        'Original': '/img/productos/tonos/p56_03_vaseline_lip_therapy__original.jpg',
        'Rosy Lips': '/img/productos/tonos/p56_03_vaseline_lip_therapy__rosy_lips.jpg',
        'Aloe Vera': '/img/productos/tonos/p56_03_vaseline_lip_therapy__aloe_vera.jpg',
        'Cocoa Butter': '/img/productos/tonos/p56_03_vaseline_lip_therapy__cocoa_butter.jpg',
    },
    'p57_03_maybelline_teddy_tint': {
        'Petalcore': '/img/productos/tonos/p57_03_maybelline_teddy_tint__petalcore.jpg',
        'Mascara Tear': '/img/productos/tonos/p57_03_maybelline_teddy_tint__mascara_tear.jpg',
    },
    'p59_01_maybelline_matte_ink': {
        'Savant': '/img/productos/tonos/p59_01_maybelline_matte_ink__savant.jpg',
        'Exhilarator': '/img/productos/tonos/p59_01_maybelline_matte_ink__exhilarator.jpg',
        'Charmer': '/img/productos/tonos/p59_01_maybelline_matte_ink__charmer.jpg',
    },
    'p60_01_maybelline_lifter_gloss': {
        'Pearl': '/img/productos/tonos/p60_01_maybelline_lifter_gloss__pearl.jpg',
        'Moon': '/img/productos/tonos/p60_01_maybelline_lifter_gloss__moon.jpg',
        'Stone': '/img/productos/tonos/p60_01_maybelline_lifter_gloss__stone.jpg',
        'Petal': '/img/productos/tonos/p60_01_maybelline_lifter_gloss__petal.jpg',
        'Heat': '/img/productos/tonos/p60_01_maybelline_lifter_gloss__heat.jpg',
        'Sweetheart': '/img/productos/tonos/p60_01_maybelline_lifter_gloss__sweetheart.jpg',
    },
    'p61_01_maybelline_vinyl_ink': {
        'Lippy': '/img/productos/tonos/p61_01_maybelline_vinyl_ink__lippy.jpg',
        'Peachy': '/img/productos/tonos/p61_01_maybelline_vinyl_ink__peachy.jpg',
        'Coy': '/img/productos/tonos/p61_01_maybelline_vinyl_ink__coy.jpg',
        'Red-Hot': '/img/productos/tonos/p61_01_maybelline_vinyl_ink__red_hot.jpg',
        'Witty': '/img/productos/tonos/p61_01_maybelline_vinyl_ink__witty.jpg',
        'Royal': '/img/productos/tonos/p61_01_maybelline_vinyl_ink__royal.jpg',
        'Fearless': '/img/productos/tonos/p61_01_maybelline_vinyl_ink__fearless.jpg',
    },
    'p62_01_maybelline_fitme_powder': {
        '05 Fair': '/img/productos/tonos/p62_01_maybelline_fitme_powder__05_fair.jpg?v=may2',
        '10 Fair Light': '/img/productos/tonos/p62_01_maybelline_fitme_powder__10_fair_light.jpg?v=may2',
        '15 Light': '/img/productos/tonos/p62_01_maybelline_fitme_powder__15_light.jpg?v=may2',
        '20 Light Medium': '/img/productos/tonos/p62_01_maybelline_fitme_powder__20_light_medium.jpg?v=may2',
    },
    'p63_01_maybelline_fitme_foundation': {
        '124': '/img/productos/tonos/p63_01_maybelline_fitme_foundation__124.jpg',
        '222': '/img/productos/tonos/p63_01_maybelline_fitme_foundation__222.jpg',
        '228': '/img/productos/tonos/p63_01_maybelline_fitme_foundation__228.jpg',
        '235': '/img/productos/tonos/p63_01_maybelline_fitme_foundation__235.jpg',
        '310': '/img/productos/tonos/p63_01_maybelline_fitme_foundation__310.jpg',
    },
    'p64_01_maybelline_lumi_matte': {
        '110': '/img/productos/tonos/p64_01_maybelline_lumi_matte__110.jpg',
        '120': '/img/productos/tonos/p64_01_maybelline_lumi_matte__120.jpg',
        '128': '/img/productos/tonos/p64_01_maybelline_lumi_matte__128.jpg',
        '220': '/img/productos/tonos/p64_01_maybelline_lumi_matte__220.jpg',
        '250': '/img/productos/tonos/p64_01_maybelline_lumi_matte__250.jpg',
    },
    'p65_01_pixi_ontheglow_blush': {
        'Fleur': '/img/productos/tonos/p65_01_pixi_ontheglow_blush__fleur.jpg',
        'CheekTone': '/img/productos/tonos/p65_01_pixi_ontheglow_blush__cheektone.jpg',
        'Juicy': '/img/productos/tonos/p65_01_pixi_ontheglow_blush__juicy.jpg',
        'Ruby': '/img/productos/tonos/p65_01_pixi_ontheglow_blush__ruby.jpg',
    },
    'p66_01_tocobo_plumping_lip_oil': {
        '00 Frozen Berry': '/img/productos/tonos/p66_01_tocobo_plumping_lip_oil__00_frozen_berry.jpg',
        '04 Bitter Brown': '/img/productos/tonos/p66_01_tocobo_plumping_lip_oil__04_bitter_brown.jpg',
        '05 Rosy Girl': '/img/productos/tonos/p66_01_tocobo_plumping_lip_oil__05_rosy_girl.jpg',
        '06 Berry Candy': '/img/productos/tonos/p66_01_tocobo_plumping_lip_oil__06_berry_candy.jpg',
        '13 Choco Berry': '/img/productos/tonos/p66_01_tocobo_plumping_lip_oil__13_choco_berry.jpg',
        '18 Cozy Pink': '/img/productos/tonos/p66_01_tocobo_plumping_lip_oil__18_cozy_pink.jpg',
    },
    'p67_01_rhode_peptide_tint': {
        'Ribbon': '/img/productos/tonos/p67_01_rhode_peptide_tint__ribbon.jpg',
        'Toast': '/img/productos/tonos/p67_01_rhode_peptide_tint__toast.jpg',
        'Raspberry Jelly': '/img/productos/tonos/p67_01_rhode_peptide_tint__raspberry_jelly.jpg',
        'Espresso': '/img/productos/tonos/p67_01_rhode_peptide_tint__espresso.jpg',
        'PBJ': '/img/productos/tonos/p67_01_rhode_peptide_tint__pbj.jpg',
    },
    'p71_02_treehut_coco_colada': {
        'Coco Colada': '/img/productos/p71_02_treehut_coco_colada.jpg',
        'Vanilla': '/img/productos/p71_03_treehut_vanilla.jpg',
        'Strawberry': '/img/productos/p72_01_treehut_strawberry.jpg',
        'Watermelon': '/img/productos/p72_02_treehut_watermelon.jpg',
        'Pineapple': '/img/productos/p72_03_treehut_pineapple.jpg',
    },
    'p73_01_eos_vanilla_cashmere': {
        'Vanilla Cashmere': '/img/productos/p73_01_eos_vanilla_cashmere.jpg',
        'Coconut Waters': '/img/productos/p73_02_eos_coconut_waters.jpg',
        'Fresh & Cozy': '/img/productos/p73_03_eos_fresh_cozy.jpg',
    },
    'nov_02_nyx_jelly_job': {
        'Jellybean': '/img/productos/tonos/nov_02_nyx_jelly_job__jellybean.jpg',
        'Cherry Jelly': '/img/productos/tonos/nov_02_nyx_jelly_job__cherry_jelly.jpg',
        'Jelly Filled': '/img/productos/tonos/nov_02_nyx_jelly_job__jelly_filled.jpg',
    },
    'nov_03_patrick_ta_mini_blush': {
        'She Goes To The Gym': '/img/productos/tonos/nov_03_patrick_ta_mini_blush__she_goes_to_the_gym.jpg',
        "She's That Girl": '/img/productos/tonos/nov_03_patrick_ta_mini_blush__shes_that_girl.jpg',
        "She's Blushing": '/img/productos/tonos/nov_03_patrick_ta_mini_blush__shes_blushing.jpg',
    },
    'nov_04_huda_easy_bake_mini': {
        'Cherry Blossom': '/img/productos/tonos/nov_04_huda_easy_bake_mini__cherry_blossom.jpg',
        'Pound Cake': '/img/productos/tonos/nov_04_huda_easy_bake_mini__pound_cake.jpg',
    },
    'nov_05_elf_soft_glam_blush_stick': {
        'Muted Mauve': '/img/productos/tonos/nov_05_elf_soft_glam_blush_stick__muted_mauve.jpg',
        'Plum Intended': '/img/productos/tonos/nov_05_elf_soft_glam_blush_stick__plum_intended.jpg',
        'Heat Check': '/img/productos/tonos/nov_05_elf_soft_glam_blush_stick__heat_check.jpg',
    },
}

# Fotos HD individuales por tamaño / presentación exacta (36 SKUs en 16 productos agrupados)
SIZE_IMAGES_BY_SKU = {
    'SKN-ORD-001': '/img/productos/tamanos/skn_ord_001_240ml.jpg',
    'SKN-ORD-002': '/img/productos/tamanos/skn_ord_002_100ml.jpg',
    'SKN-ORD-003': '/img/productos/tamanos/skn_ord_003_30ml.jpg',
    'SKN-ORD-004': '/img/productos/tamanos/skn_ord_004_60ml.jpg',
    'SKN-CRV-001': '/img/productos/tamanos/skn_crv_001_19oz.jpg',
    'SKN-CRV-002': '/img/productos/tamanos/skn_crv_002_16oz.jpg',
    'SKN-CRV-003': '/img/productos/tamanos/skn_crv_003_12oz.jpg',
    'SKN-CRV-004': '/img/productos/tamanos/skn_crv_004_8oz.jpg',
    'SKN-CRV-005': '/img/productos/tamanos/skn_crv_005_3oz.jpg',
    'SKN-CRV-006': '/img/productos/tamanos/skn_crv_006_16oz.jpg',
    'SKN-CRV-007': '/img/productos/tamanos/skn_crv_007_12oz.jpg',
    'SKN-CRV-008': '/img/productos/tamanos/skn_crv_008_8oz.jpg',
    'SKN-CRV-017': '/img/productos/tamanos/skn_crv_017_16oz.jpg',
    'SKN-CRV-018': '/img/productos/tamanos/skn_crv_018_8oz.jpg',
    'SKN-CRV-019': '/img/productos/tamanos/skn_crv_019_16oz.jpg',
    'SKN-CRV-020': '/img/productos/tamanos/skn_crv_020_12oz.jpg',
    'SKN-CTP-001': '/img/productos/tamanos/skn_ctp_001_20oz.jpg',
    'SKN-CTP-002': '/img/productos/tamanos/skn_ctp_002_16oz.jpg',
    'SKN-BDM-001': '/img/productos/tamanos/skn_bdm_001_500ml.jpg',
    'SKN-BDM-002': '/img/productos/tamanos/skn_bdm_002_200ml.jpg',
    'SKN-BDM-003': '/img/productos/tamanos/skn_bdm_003_500ml.jpg',
    'SKN-BDM-004': '/img/productos/tamanos/skn_bdm_004_200ml.jpg',
    'SKN-BDM-005': '/img/productos/p15_03_bioderma_micellar.jpg?v=bdm2',
    'SKN-CSX-002': '/img/productos/tamanos/skn_csx_002_150ml.jpg',
    'SKN-CSX-003': '/img/productos/tamanos/skn_csx_003_50ml.jpg',
    'SKN-S14-004': '/img/productos/tamanos/skn_s14_004_100ml.jpg',
    'SKN-S14-005': '/img/productos/tamanos/skn_s14_005_55ml.jpg',
    'SKN-S14-010': '/img/productos/tamanos/skn_s14_010_100ml.jpg',
    'SKN-S14-011': '/img/productos/tamanos/skn_s14_011_50ml.jpg',
    'SKN-S14-013': '/img/productos/tamanos/skn_s14_013_100ml.jpg',
    'SKN-S14-014': '/img/productos/tamanos/skn_s14_014_50ml.jpg',
    'SKN-BDC-001': '/img/productos/tamanos/skn_bdc_001_1ud.jpg',
    'SKN-BDC-002': '/img/productos/tamanos/skn_bdc_002_set4.jpg',
    'MKP-TIR-001': '/img/productos/tamanos/mkp_tir_001_full.jpg',
    'MKP-TIR-002': '/img/productos/tamanos/mkp_tir_002_mini.jpg',
    'MKP-MAY-004': '/img/productos/tamanos/mkp_may_004_waterproof.jpg',
    'MKP-MAY-005': '/img/productos/tamanos/mkp_may_005_washable.jpg',
    'MKP-MAY-009': '/img/productos/p62_01_maybelline_fitme_powder.jpg?v=may2',
    'MKP-MSH-001': '/img/productos/p52_01_missha_bb_cream.jpg?v=msh2',
}

def _make_product(
    sku, nombre, marca, categoria, linea, precio_usd, img_slug,
    descripcion, tamano=None, tono=None, descuento=0,
    es_nuevo=False, es_destacado=False, beneficios=None, ingredientes=None,
    imagenes_tonos=None
):
    precio_venta = round(float(precio_usd) * USD_TO_NIO, 2)
    inv_rec = NOVEMBER_2026_INVENTORY.get(sku)
    if inv_rec and inv_rec.get('cost_usd') and float(inv_rec['cost_usd']) > 0:
        precio_costo = round(float(inv_rec['cost_usd']) * USD_TO_NIO, 2)
        porcentaje_ganancia = round(((precio_venta - precio_costo) / precio_costo) * 100.0, 2)
    else:
        precio_costo = round(precio_venta / (1.0 + DEFAULT_MARGIN_PCT / 100.0), 2)
        porcentaje_ganancia = DEFAULT_MARGIN_PCT

    if inv_rec:
        stock_fisico = int(inv_rec.get('fisico', 0))
        stock_online = int(inv_rec.get('online', 0))
        stock_tonos = {k: dict(v) for k, v in inv_rec['tonos'].items()} if inv_rec.get('tonos') else None
    else:
        stock_fisico = DEFAULT_STOCK_FISICO
        stock_online = DEFAULT_STOCK_ONLINE
        stock_tonos = None

    code_rec = PRODUCT_EXCEL_CODES.get(sku) or {}
    codigo_val = (code_rec.get('codigo') or '').strip().upper() or None
    codigos_tonos_val = dict(code_rec['codigos_tonos']) if code_rec.get('codigos_tonos') else None

    default_shades_key = 'p54_01_tirtir_mini' if sku == 'MKP-TIR-002' else img_slug
    return {
        'sku': sku,
        'codigo': codigo_val,
        'codigos_tonos': codigos_tonos_val,
        'nombre': nombre,
        'marca': marca,
        'categoria': categoria,
        'linea': linea,
        'tamano': tamano,
        'tono': tono,
        'fecha_vencimiento': None,
        'precio_usd': float(precio_usd),
        'precio_costo': precio_costo,
        'porcentaje_ganancia': porcentaje_ganancia,
        'precio_venta': precio_venta,
        'descuento': float(descuento or 0),
        'stock_fisico': stock_fisico,
        'stock_online': stock_online,
        'stock': stock_fisico + stock_online,
        'stock_minimo': DEFAULT_STOCK_MINIMO,
        'stock_tonos': stock_tonos,
        'descripcion': descripcion,
        'beneficios': beneficios,
        'ingredientes': ingredientes,
        'imagen_url': SIZE_IMAGES_BY_SKU.get(sku, f'/img/productos/{img_slug}' if '.jpg' in img_slug else f'/img/productos/{img_slug}.jpg'),
        'imagen_url2': None,
        'imagenes_tonos': imagenes_tonos if imagenes_tonos is not None else dict(SHADE_IMAGES_BY_SLUG.get(default_shades_key, {})),
        'es_nuevo': bool(es_nuevo),
        'es_destacado': bool(es_destacado),
        'activo': True,
    }


# 175 productos/SKUs exactos del Catálogo Shiny Skin 2026 (73 páginas)
PRODUCTS_DATA = [
    # ==================== SKINCARE (Páginas 3–34) ====================
    # Página 3 — The Ordinary
    _make_product(
        'SKN-ORD-001', 'The Ordinary Glycolic Acid 7% Toning Solution (240 ml)', 'The Ordinary',
        'Tónicos', 'Skincare', 23, 'p03_01_glycolic_acid_7',
        'Solución exfoliante con ácido glicólico al 7% que elimina células muertas, mejora la textura, ilumina y ayuda a disminuir manchas para una piel más uniforme y radiante.',
        tamano='240 ml', es_destacado=True,
        beneficios='Exfolia suavemente · Mejora textura · Ilumina y atenúa manchas',
        ingredientes='Ácido Glicólico 7%, Aminoácidos, Aloe Vera, Raíz de Ginseng'
    ),
    _make_product(
        'SKN-ORD-002', 'The Ordinary Glycolic Acid 7% Toning Solution (100 ml)', 'The Ordinary',
        'Tónicos', 'Skincare', 16, 'p03_01_glycolic_acid_7',
        'Solución exfoliante con ácido glicólico al 7% que elimina células muertas, mejora la textura, ilumina y ayuda a disminuir manchas para una piel más uniforme y radiante.',
        tamano='100 ml',
        beneficios='Exfolia suavemente · Mejora textura · Ilumina y atenúa manchas',
        ingredientes='Ácido Glicólico 7%, Aminoácidos, Aloe Vera, Raíz de Ginseng'
    ),
    _make_product(
        'SKN-ORD-003', 'The Ordinary Niacinamide 10% + Zinc 1% (30 ml)', 'The Ordinary',
        'Sueros & Esencias', 'Skincare', 15, 'p03_02_niacinamide_10',
        'Suero ligero con 10% de Niacinamida y zinc que ayuda a controlar el exceso de grasa, minimizar poros, reducir imperfecciones y mejorar el tono desigual de la piel.',
        tamano='30 ml', es_destacado=True,
        beneficios='Controla exceso de grasa · Minimiza poros · Reduce imperfecciones',
        ingredientes='Niacinamida 10%, Zinc PCA 1%'
    ),
    _make_product(
        'SKN-ORD-004', 'The Ordinary Niacinamide 10% + Zinc 1% (60 ml)', 'The Ordinary',
        'Sueros & Esencias', 'Skincare', 20, 'p03_02_niacinamide_10',
        'Suero ligero con 10% de Niacinamida y zinc que ayuda a controlar el exceso de grasa, minimizar poros, reducir imperfecciones y mejorar el tono desigual de la piel.',
        tamano='60 ml',
        beneficios='Controla exceso de grasa · Minimiza poros · Formato ahorro 60 ml',
        ingredientes='Niacinamida 10%, Zinc PCA 1%'
    ),
    _make_product(
        'SKN-ORD-005', 'The Ordinary Hyaluronic Acid 2% + B5', 'The Ordinary',
        'Sueros & Esencias', 'Skincare', 18, 'p03_03_hyaluronic_acid_2',
        'Sérum con ácido hialurónico al 2% y vitamina B5 que hidrata profundamente, rellena la piel y ayuda a mantenerla suave y fresca.',
        tamano='30 ml',
        beneficios='Hidratación profunda · Efecto relleno · Piel suave y fresca',
        ingredientes='Ácido Hialurónico 2%, Vitamina B5 (Pantenol)'
    ),

    # Página 4 — The Ordinary
    _make_product(
        'SKN-ORD-006', 'The Ordinary AHA 30% + BHA 2% Peeling Solution', 'The Ordinary',
        'Sueros & Esencias', 'Skincare', 18, 'p04_01_aha_bha_peeling',
        'Exfoliante con 30% de AHA y 2% de BHA que elimina células muertas, destapa poros y mejora la textura y luminosidad de la piel.',
        tamano='30 ml',
        beneficios='Exfoliación intensiva · Destapa poros · Mejora luminosidad',
        ingredientes='AHA 30% (Ácido Glicólico, Láctico), BHA 2% (Ácido Salicílico)'
    ),
    _make_product(
        'SKN-ORD-007', 'The Ordinary Caffeine Solution 5% + EGCG', 'The Ordinary',
        'Sueros & Esencias', 'Skincare', 16, 'p04_02_caffeine_5',
        'Sérum ligero con cafeína al 5% y EGCG que ayuda a reducir la hinchazón y la apariencia de ojeras, mejorando el aspecto fresco y descansado del contorno de ojos.',
        tamano='30 ml',
        beneficios='Reduce hinchazón · Atenúa ojeras · Mirada fresca y descansada',
        ingredientes='Cafeína 5%, EGCG (Extracto de Té Verde)'
    ),
    _make_product(
        'SKN-ORD-008', 'The Ordinary Salicylic Acid 2% Solution', 'The Ordinary',
        'Sueros & Esencias', 'Skincare', 14, 'p04_03_salicylic_acid_2',
        'Sérum con ácido salicílico al 2% que exfolia suavemente, ayuda a destapar poros, reducir imperfecciones y prevenir brotes para una piel más limpia y uniforme.',
        tamano='30 ml',
        beneficios='Destapa poros · Reduce imperfecciones · Previene brotes',
        ingredientes='Ácido Salicílico 2% (BHA)'
    ),

    # Página 5 — The Ordinary
    _make_product(
        'SKN-ORD-009', 'The Ordinary Retinol 0.5% in Squalane', 'The Ordinary',
        'Sueros & Esencias', 'Skincare', 15, 'p05_01_retinol_05',
        'Sérum con retinol al 0.5% en escualano que estimula la renovación celular, mejora la firmeza, suaviza líneas finas y unifica el tono mientras hidrata la piel.',
        tamano='30 ml',
        beneficios='Renovación celular · Mejora firmeza · Suaviza líneas finas',
        ingredientes='Retinol 0.5%, Escualano vegetal'
    ),
    _make_product(
        'SKN-ORD-010', 'The Ordinary Retinol 1% in Squalane', 'The Ordinary',
        'Sueros & Esencias', 'Skincare', 15, 'p05_02_retinol_1',
        'Sérum con 1% de retinol que ayuda a mejorar la textura de la piel, reducir líneas de expresión y unificar el tono. Ideal para uso nocturno.',
        tamano='30 ml', es_nuevo=True,
        beneficios='Mejora textura · Reduce líneas de expresión · Uso nocturno',
        ingredientes='Retinol 1%, Escualano vegetal'
    ),
    _make_product(
        'SKN-ORD-011', 'The Ordinary Lactic Acid 10% + HA', 'The Ordinary',
        'Sueros & Esencias', 'Skincare', 15, 'p05_03_lactic_acid_10',
        'Sérum exfoliante con ácido láctico al 10% y ácido hialurónico que suaviza la piel, mejora la luminosidad y ayuda a reducir manchas.',
        tamano='30 ml', descuento=20,
        beneficios='Exfoliación suave · Mejora luminosidad · Reduce manchas',
        ingredientes='Ácido Láctico 10%, Ácido Hialurónico'
    ),

    # Página 6 — The Ordinary
    _make_product(
        'SKN-ORD-012', 'The Ordinary Azelaic Acid Suspension 10%', 'The Ordinary',
        'Hidratantes & Cremas', 'Skincare', 20, 'p06_01_azelaic_acid_10',
        'Crema con 10% de ácido azelaico que ayuda a reducir manchas, unificar el tono y mejorar la textura de la piel. Ideal para piel con imperfecciones y enrojecimiento.',
        tamano='30 ml', es_nuevo=True,
        beneficios='Reduce manchas · Calma rojeces · Unifica el tono',
        ingredientes='Ácido Azelaico 10%'
    ),
    _make_product(
        'SKN-ORD-013', 'The Ordinary Vitamin C Suspension 23% + HA Spheres 2%', 'The Ordinary',
        'Sueros & Esencias', 'Skincare', 15, 'p06_02_vitamin_c_23',
        'Suspensión con vitamina C pura al 23% y esferas de ácido hialurónico al 2% que ilumina, unifica el tono, suaviza la textura y aporta hidratación para una piel más radiante y firme.',
        tamano='30 ml',
        beneficios='Ilumina intensamente · Antioxidante · Piel más radiante y firme',
        ingredientes='Vitamina C Pura (Ácido L-Ascórbico) 23%, Esferas de Ácido Hialurónico 2%'
    ),
    _make_product(
        'SKN-ORD-014', 'The Ordinary Multi-Peptide Lash and Brow Serum', 'The Ordinary',
        'Sueros & Esencias', 'Skincare', 26, 'p06_03_lash_brow_serum',
        'Sérum con múltiples péptidos que fortalece y nutre pestañas y cejas, favoreciendo su grosor, densidad y apariencia saludable.',
        tamano='5 ml', descuento=20,
        beneficios='Fortalece pestañas y cejas · Mayor grosor y densidad · Fórmula ligera',
        ingredientes='Complejo Multi-Péptidos, Cafeína, Extractos botánicos'
    ),

    # Página 7 — The Ordinary SET
    _make_product(
        'SKN-ORD-015', 'The Ordinary The Acne Set (3 Productos)', 'The Ordinary',
        'Sets & Kits', 'Skincare', 35, 'p07_01_the_acne_set',
        'Set diseñado para piel con tendencia acneica que ayuda a limpiar, destapar poros, reducir imperfecciones y controlar el exceso de grasa. Incluye: 1. Glucoside Foaming Cleanser, 2. Salicylic Acid 2% Solution y 3. Natural Moisturizing Factors + Beta Glucan.',
        tamano='SET (3 pcs)',
        beneficios='Rutina anti-acné completa · Destapa poros · Fortalece barrera cutánea',
        ingredientes='Glucoside Cleanser, Ácido Salicílico 2%, Beta Glucano'
    ),

    # Página 8 — CeraVe
    _make_product(
        'SKN-CRV-001', 'CeraVe Foaming Facial Cleanser (19 oz)', 'CeraVe',
        'Limpiadores', 'Skincare', 35, 'p08_01_foaming_cleanser',
        'Limpiador facial espumoso con ceramidas, niacinamida y ácido hialurónico que elimina suavemente la suciedad y el exceso de grasa sin alterar la barrera natural de la piel.',
        tamano='19 oz',
        beneficios='Control de grasa · Respeta barrera cutánea · Formato familiar 19 oz',
        ingredientes='3 Ceramidas Esenciales, Niacinamida, Ácido Hialurónico'
    ),
    _make_product(
        'SKN-CRV-002', 'CeraVe Foaming Facial Cleanser (16 oz)', 'CeraVe',
        'Limpiadores', 'Skincare', 29, 'p08_01_foaming_cleanser',
        'Limpiador facial espumoso con ceramidas, niacinamida y ácido hialurónico que elimina suavemente la suciedad y el exceso de grasa sin alterar la barrera natural de la piel.',
        tamano='16 oz', es_destacado=True,
        beneficios='Control de grasa · Respeta barrera cutánea · Uso diario',
        ingredientes='3 Ceramidas Esenciales, Niacinamida, Ácido Hialurónico'
    ),
    _make_product(
        'SKN-CRV-003', 'CeraVe Foaming Facial Cleanser (12 oz)', 'CeraVe',
        'Limpiadores', 'Skincare', 26, 'p08_01_foaming_cleanser',
        'Limpiador facial espumoso con ceramidas, niacinamida y ácido hialurónico que elimina suavemente la suciedad y el exceso de grasa sin alterar la barrera natural de la piel.',
        tamano='12 oz',
        beneficios='Control de grasa · Respeta barrera cutánea · Uso diario',
        ingredientes='3 Ceramidas Esenciales, Niacinamida, Ácido Hialurónico'
    ),
    _make_product(
        'SKN-CRV-004', 'CeraVe Foaming Facial Cleanser (8 oz)', 'CeraVe',
        'Limpiadores', 'Skincare', 23, 'p08_01_foaming_cleanser',
        'Limpiador facial espumoso con ceramidas, niacinamida y ácido hialurónico que elimina suavemente la suciedad y el exceso de grasa sin alterar la barrera natural de la piel.',
        tamano='8 oz',
        beneficios='Control de grasa · Respeta barrera cutánea · Uso diario',
        ingredientes='3 Ceramidas Esenciales, Niacinamida, Ácido Hialurónico'
    ),
    _make_product(
        'SKN-CRV-005', 'CeraVe Foaming Facial Cleanser (3 oz)', 'CeraVe',
        'Limpiadores', 'Skincare', 10, 'p08_01_foaming_cleanser',
        'Limpiador facial espumoso con ceramidas, niacinamida y ácido hialurónico que elimina suavemente la suciedad y el exceso de grasa sin alterar la barrera natural de la piel.',
        tamano='3 oz',
        beneficios='Control de grasa · Respeta barrera cutánea · Tamaño viaje 3 oz',
        ingredientes='3 Ceramidas Esenciales, Niacinamida, Ácido Hialurónico'
    ),
    _make_product(
        'SKN-CRV-006', 'CeraVe Acne Control Cleanser (16 oz)', 'CeraVe',
        'Limpiadores', 'Skincare', 29, 'p08_02_acne_control_cleanser',
        'Limpiador con ácido salicílico al 2% que exfolia suavemente, destapa poros y ayuda a reducir y prevenir el acné, mientras las ceramidas restauran la barrera protectora de la piel.',
        tamano='16 oz',
        beneficios='Ácido Salicílico 2% · Destapa poros · Previene brotes de acné',
        ingredientes='Ácido Salicílico 2%, Arcilla Purificante, Niacinamida, 3 Ceramidas'
    ),
    _make_product(
        'SKN-CRV-007', 'CeraVe Acne Control Cleanser (12 oz)', 'CeraVe',
        'Limpiadores', 'Skincare', 26, 'p08_02_acne_control_cleanser',
        'Limpiador con ácido salicílico al 2% que exfolia suavemente, destapa poros y ayuda a reducir y prevenir el acné, mientras las ceramidas restauran la barrera protectora de la piel.',
        tamano='12 oz',
        beneficios='Ácido Salicílico 2% · Destapa poros · Previene brotes de acné',
        ingredientes='Ácido Salicílico 2%, Arcilla Purificante, Niacinamida, 3 Ceramidas'
    ),
    _make_product(
        'SKN-CRV-008', 'CeraVe Acne Control Cleanser (8 oz)', 'CeraVe',
        'Limpiadores', 'Skincare', 23, 'p08_02_acne_control_cleanser',
        'Limpiador con ácido salicílico al 2% que exfolia suavemente, destapa poros y ayuda a reducir y prevenir el acné, mientras las ceramidas restauran la barrera protectora de la piel.',
        tamano='8 oz',
        beneficios='Ácido Salicílico 2% · Destapa poros · Previene brotes de acné',
        ingredientes='Ácido Salicílico 2%, Arcilla Purificante, Niacinamida, 3 Ceramidas'
    ),
    _make_product(
        'SKN-CRV-009', 'CeraVe Acne Foaming Cream Cleanser', 'CeraVe',
        'Limpiadores', 'Skincare', 25, 'p08_03_acne_foaming_cream',
        'Limpiador en crema con 4% de peróxido de benzoilo que combate el acné, limpia los poros y ayuda a prevenir nuevos brotes sin resecar la piel.',
        tamano='150 ml', descuento=10,
        beneficios='Peróxido de Benzoilo 4% · Combate acné · Sin resecar la piel',
        ingredientes='Peróxido de Benzoilo 4%, Ácido Hialurónico, Niacinamida, Ceramidas'
    ),

    # Página 9 — CeraVe
    _make_product(
        'SKN-CRV-010', 'CeraVe Resurfacing Retinol Serum', 'CeraVe',
        'Sueros & Esencias', 'Skincare', 27, 'p09_01_resurfacing_retinol',
        'Sérum con retinol encapsulado que ayuda a suavizar marcas post-acné, mejorar la textura y unificar el tono, mientras las ceramidas restauran la barrera protectora de la piel.',
        tamano='30 ml',
        beneficios='Suaviza marcas post-acné · Mejora textura · Restaura barrera cutánea',
        ingredientes='Retinol Encapsulado, Extracto de Raíz de Regaliz, Niacinamida, Ceramidas'
    ),
    _make_product(
        'SKN-CRV-011', 'CeraVe Acne Control Gel', 'CeraVe',
        'Sueros & Esencias', 'Skincare', 26, 'p09_02_acne_control_gel',
        'Gel con ácido salicílico al 2% que exfolia, destapa poros y ayuda a reducir imperfecciones y prevenir brotes, mientras las ceramidas mantienen la piel hidratada y protegida.',
        tamano='40 ml',
        beneficios='Tratamiento anti-imperfecciones · Destapa poros · Hidrata sin resecar',
        ingredientes='Ácido Salicílico 2%, AHA (Ácido Glicólico y Láctico), Ceramidas'
    ),
    _make_product(
        'SKN-CRV-012', 'CeraVe Eye Repair Cream', 'CeraVe',
        'Hidratantes & Cremas', 'Skincare', 26, 'p09_03_eye_repair_cream',
        'Crema para el contorno de ojos con ceramidas, ácido hialurónico y niacinamida que hidrata, reduce ojeras e hinchazón, y ayuda a restaurar la barrera protectora de la piel.',
        tamano='14.2 g', descuento=10,
        beneficios='Reduce ojeras e hinchazón · Hidrata contorno · Restaura barrera',
        ingredientes='3 Ceramidas Esenciales, Ácido Hialurónico, Niacinamida'
    ),

    # Página 10 — CeraVe
    _make_product(
        'SKN-CRV-013', 'CeraVe Daily Moisturizing Lotion', 'CeraVe',
        'Hidratantes & Cremas', 'Skincare', 25, 'p10_01_daily_moisturizing_lotion',
        'Hidratación ligera y duradera con ceramidas y ácido hialurónico. Ideal para piel sensible, uso diario en rostro y cuerpo.',
        tamano='12 oz',
        beneficios='Hidratación ligera 24h · Apto rostro y cuerpo · Piel sensible',
        ingredientes='3 Ceramidas Esenciales, Ácido Hialurónico'
    ),
    _make_product(
        'SKN-CRV-014', 'CeraVe Moisturizing Cream', 'CeraVe',
        'Hidratantes & Cremas', 'Skincare', 32, 'p10_02_moisturizing_cream',
        'Crema hidratante con ceramidas y ácido hialurónico que hidrata profundamente, fortalece la barrera de la piel y ayuda a aliviar la resequedad.',
        tamano='19 oz', descuento=10, es_nuevo=True,
        beneficios='Hidratación profunda · Alivia resequedad · Fortalece barrera cutánea',
        ingredientes='3 Ceramidas Esenciales, Ácido Hialurónico'
    ),
    _make_product(
        'SKN-CRV-015', 'CeraVe AM Facial Moisturizing Lotion with SPF 30', 'CeraVe',
        'Hidratantes & Cremas', 'Skincare', 23, 'p10_03_am_lotion_spf30',
        'Loción facial hidratante con SPF 30 que protege del sol, hidrata durante todo el día y ayuda a fortalecer la barrera natural de la piel.',
        tamano='89 ml', es_nuevo=True,
        beneficios='Hidratación de día · Protección solar SPF 30 · No comedogénica',
        ingredientes='Filtros SPF 30, 3 Ceramidas Esenciales, Niacinamida, Ácido Hialurónico'
    ),

    # Página 11 — CeraVe
    _make_product(
        'SKN-CRV-016', 'CeraVe PM Facial Moisturizing Lotion', 'CeraVe',
        'Hidratantes & Cremas', 'Skincare', 23, 'p11_01_pm_lotion',
        'Loción facial de noche con ceramidas, niacinamida y ácido hialurónico que hidrata, calma y ayuda a reparar la barrera de la piel.',
        tamano='89 ml', descuento=10, es_nuevo=True,
        beneficios='Hidratación nocturna · Calma la piel · Repara barrera cutánea',
        ingredientes='3 Ceramidas Esenciales, Niacinamida, Ácido Hialurónico'
    ),
    _make_product(
        'SKN-CRV-017', 'CeraVe Renewing SA Cleanser (16 oz)', 'CeraVe',
        'Limpiadores', 'Skincare', 29, 'p11_02_renewing_sa_cleanser',
        'Limpiador con ácido salicílico que exfolia suavemente, limpia los poros y mejora la textura de la piel sin alterar la barrera cutánea.',
        tamano='16 oz',
        beneficios='Exfoliación suave diaria · Mejora textura · Sin fragancia',
        ingredientes='Ácido Salicílico, 3 Ceramidas Esenciales, Ácido Hialurónico, Niacinamida'
    ),
    _make_product(
        'SKN-CRV-018', 'CeraVe Renewing SA Cleanser (8 oz)', 'CeraVe',
        'Limpiadores', 'Skincare', 23, 'p11_02_renewing_sa_cleanser',
        'Limpiador con ácido salicílico que exfolia suavemente, limpia los poros y mejora la textura de la piel sin alterar la barrera cutánea.',
        tamano='8 oz',
        beneficios='Exfoliación suave diaria · Mejora textura · Sin fragancia',
        ingredientes='Ácido Salicílico, 3 Ceramidas Esenciales, Ácido Hialurónico, Niacinamida'
    ),
    _make_product(
        'SKN-CRV-019', 'CeraVe Hydrating Facial Cleanser (16 oz)', 'CeraVe',
        'Limpiadores', 'Skincare', 29, 'p11_03_hydrating_cleanser',
        'Limpiador hidratante con ceramidas y ácido hialurónico que limpia suavemente mientras mantiene la hidratación y protege la barrera de la piel.',
        tamano='16 oz',
        beneficios='Limpieza sin resecar · Piel normal a seca · Protege barrera',
        ingredientes='3 Ceramidas Esenciales, Ácido Hialurónico'
    ),
    _make_product(
        'SKN-CRV-020', 'CeraVe Hydrating Facial Cleanser (12 oz)', 'CeraVe',
        'Limpiadores', 'Skincare', 26, 'p11_03_hydrating_cleanser',
        'Limpiador hidratante con ceramidas y ácido hialurónico que limpia suavemente mientras mantiene la hidratación y protege la barrera de la piel.',
        tamano='12 oz',
        beneficios='Limpieza sin resecar · Piel normal a seca · Protege barrera',
        ingredientes='3 Ceramidas Esenciales, Ácido Hialurónico'
    ),

    # Página 12 — Neutrogena & Cetaphil
    _make_product(
        'SKN-NTG-001', 'Neutrogena Hydro Boost City Shield SPF 25', 'Neutrogena',
        'Hidratantes & Cremas', 'Skincare', 28, 'p12_01_hydro_boost_spf25',
        'Gel hidratante con SPF 25 que hidrata, protege del sol y ayuda a mantener la piel fresca y saludable durante el día.',
        tamano='1.7 oz', es_nuevo=True,
        beneficios='Hidratación en gel · Protección SPF 25 · Piel fresca todo el día',
        ingredientes='Ácido Hialurónico, Antioxidantes, Filtros SPF 25'
    ),
    _make_product(
        'SKN-NTG-002', 'Neutrogena Ultra Sheer Dry-Touch Sunscreen SPF 70', 'Neutrogena',
        'Protectores Solares', 'Skincare', 18, 'p12_02_ultra_sheer_spf70',
        'Protector solar de amplio espectro SPF 70 con acabado seco y ligero que protege contra los rayos UVA/UVB sin dejar sensación grasosa.',
        tamano='88 ml', es_nuevo=True,
        beneficios='SPF 70 amplio espectro · Acabado seco Dry-Touch · Sin grasa',
        ingredientes='Helioplex Broad Spectrum UVA/UVB'
    ),
    _make_product(
        'SKN-CTP-001', 'Cetaphil Daily Facial Cleanser (20 oz)', 'Cetaphil',
        'Limpiadores', 'Skincare', 29, 'p12_03_cetaphil_daily_cleanser',
        'Limpiador facial suave sin fragancia para piel normal a grasa. Elimina impurezas y exceso de grasa sin resecar, dejando la piel fresca y equilibrada.',
        tamano='20 oz',
        beneficios='Piel normal a grasa · Sin fragancia · Limpieza equilibrada',
        ingredientes='Niacinamida, Pantenol, Glicerina hidratante'
    ),
    _make_product(
        'SKN-CTP-002', 'Cetaphil Daily Facial Cleanser (16 oz)', 'Cetaphil',
        'Limpiadores', 'Skincare', 26, 'p12_03_cetaphil_daily_cleanser',
        'Limpiador facial suave sin fragancia para piel normal a grasa. Elimina impurezas y exceso de grasa sin resecar, dejando la piel fresca y equilibrada.',
        tamano='16 oz',
        beneficios='Piel normal a grasa · Sin fragancia · Limpieza equilibrada',
        ingredientes='Niacinamida, Pantenol, Glicerina hidratante'
    ),

    # Página 13 — Eucerin
    _make_product(
        'SKN-EUC-001', 'Eucerin Sun Oil Control FPS 50+ Sin Color', 'Eucerin',
        'Protectores Solares', 'Skincare', 23, 'p13_01_eucerin_oil_control',
        'Protector solar facial para piel grasa o con acné. Textura gel-crema ligera, toque seco y efecto mate hasta 8 h. Oil-free, no comedogénico y resistente al agua.',
        tamano='50 ml', es_destacado=True,
        beneficios='Toque seco mate 8h · Oil-free no comedogénico · Resistente al agua',
        ingredientes='L-Carnitina, Licochalcona A, Ácido Glicirretínico, Filtros FPS 50+'
    ),
    _make_product(
        'SKN-EUC-002', 'Eucerin Sun Oil Control FPS 50+ Con Color', 'Eucerin',
        'Protectores Solares', 'Skincare', 23, 'p13_02_eucerin_oil_control_color',
        'Protector solar facial con color para piel grasa o con acné. Alta protección UVA/UVB, efecto mate hasta 12 h y control de brillo. Unifica el tono y es no comedogénico.',
        tamano='50 ml', tono='Claro, Medio',
        beneficios='Efecto mate 12h · Unifica el tono · No comedogénico',
        ingredientes='Pigmentos minerales de color, L-Carnitina, Licochalcona A, FPS 50+'
    ),
    _make_product(
        'SKN-EUC-003', 'Eucerin Photoaging Control Fluid FPS 50+', 'Eucerin',
        'Protectores Solares', 'Skincare', 23, 'p13_03_eucerin_photoaging',
        'Protector solar facial ligero que protege contra UVA/UVB y luz visible HEVIS. Ayuda a reducir arrugas y reparar la piel, ideal para piel sensible.',
        tamano='50 ml',
        beneficios='Protección UVA/UVB + HEVIS · Reduce arrugas · Apto piel sensible',
        ingredientes='Ácido Hialurónico, Licochalcona A, Ácido Glicirretínico'
    ),

    # Página 14 — Eucerin & La Roche-Posay
    _make_product(
        'SKN-EUC-004', 'Eucerin Pigment Control Fluid FPS 50+', 'Eucerin',
        'Protectores Solares', 'Skincare', 23, 'p14_01_eucerin_pigment_control',
        'Protector solar facial que ayuda a reducir manchas oscuras y previene su reaparición. Con Thiamidol, Licochalcona A y ácido glicirretínico. Ligero y apto para piel sensible.',
        tamano='50 ml',
        beneficios='Reduce manchas oscuras · Previene reaparición · Apto piel sensible',
        ingredientes='Thiamidol, Licochalcona A, Ácido Glicirretínico, Filtros FPS 50+'
    ),
    _make_product(
        'SKN-LRP-001', 'La Roche-Posay Effaclar Purifying Foaming Gel Cleanser', 'La Roche-Posay',
        'Limpiadores', 'Skincare', 40, 'p14_02_lrp_effaclar_gel',
        'Gel limpiador para piel grasa que elimina impurezas y exceso de grasa, ayudando a mantener los poros limpios sin resecar la piel.',
        tamano='400 ml', descuento=15,
        beneficios='Purifica poros · Control de sebo · Sin resecar la piel',
        ingredientes='Agua Termal de La Roche-Posay, Zinc PCA, Agentes limpiadores suaves'
    ),
    _make_product(
        'SKN-LRP-002', 'La Roche-Posay Toleriane Purifying Foaming Facial Cleanser', 'La Roche-Posay',
        'Limpiadores', 'Skincare', 30, 'p14_03_lrp_toleriane_cleanser',
        'Limpiador facial para piel normal a grasa que elimina impurezas y exceso de grasa mientras respeta la barrera natural de la piel.',
        tamano='400 ml',
        beneficios='Piel normal a grasa · Respeta barrera natural · Alta tolerancia',
        ingredientes='Agua Termal Prebiótica, Ceramida-3, Niacinamida, Glicerina'
    ),

    # Página 15 — Bioderma
    _make_product(
        'SKN-BDM-001', 'Bioderma Sensibio Gel Moussant (500 ml)', 'Bioderma',
        'Limpiadores', 'Skincare', 33, 'p15_01_bioderma_sensibio',
        'Gel limpiador suave para piel sensible que elimina impurezas, calma la piel y mantiene su hidratación natural sin irritar.',
        tamano='500 ml',
        beneficios='Apto piel sensible · Calma e hidrata · Limpieza sin irritación',
        ingredientes='Complejo DAF, Coco-Glucósido, Gliceril Oleato'
    ),
    _make_product(
        'SKN-BDM-002', 'Bioderma Sensibio Gel Moussant (200 ml)', 'Bioderma',
        'Limpiadores', 'Skincare', 27, 'p15_01_bioderma_sensibio',
        'Gel limpiador suave para piel sensible que elimina impurezas, calma la piel y mantiene su hidratación natural sin irritar.',
        tamano='200 ml',
        beneficios='Apto piel sensible · Calma e hidrata · Limpieza sin irritación',
        ingredientes='Complejo DAF, Coco-Glucósido, Gliceril Oleato'
    ),
    _make_product(
        'SKN-BDM-003', 'Bioderma Sébium Gel Moussant (500 ml)', 'Bioderma',
        'Limpiadores', 'Skincare', 33, 'p15_02_bioderma_sebium',
        'Gel limpiador para piel mixta a grasa que elimina el exceso de grasa, limpia los poros y ayuda a prevenir imperfecciones sin resecar la piel.',
        tamano='500 ml',
        beneficios='Piel mixta a grasa · Purifica poros · Previene imperfecciones',
        ingredientes='Sulfato de Zinc, Sulfato de Cobre, Complejo DAF'
    ),
    _make_product(
        'SKN-BDM-004', 'Bioderma Sébium Gel Moussant (200 ml)', 'Bioderma',
        'Limpiadores', 'Skincare', 27, 'p15_02_bioderma_sebium',
        'Gel limpiador para piel mixta a grasa que elimina el exceso de grasa, limpia los poros y ayuda a prevenir imperfecciones sin resecar la piel.',
        tamano='200 ml',
        beneficios='Piel mixta a grasa · Purifica poros · Previene imperfecciones',
        ingredientes='Sulfato de Zinc, Sulfato de Cobre, Complejo DAF'
    ),
    _make_product(
        'SKN-BDM-005', 'Bioderma H2O Micellar Water Sébium / Sensibio', 'Bioderma',
        'Limpiadores', 'Skincare', 12, 'p15_03_bioderma_micellar',
        'Agua micelar que limpia, desmaquilla y elimina impurezas. Sébium ideal para piel mixta/grasa; Sensibio para piel sensible.',
        tamano='100 ml', tono='Sébium (Piel Mixta/Grasa), Sensibio (Piel Sensible)', descuento=10, es_nuevo=True,
        beneficios='Desmaquilla y limpia · Sin enjuague · Apto ojos y rostro',
        ingredientes='Micelas dermatológicas de ésteres de ácidos grasos'
    ),

    # Página 16 — Good Molecules
    _make_product(
        'SKN-GDM-001', 'Good Molecules Niacinamide Serum', 'Good Molecules',
        'Sueros & Esencias', 'Skincare', 15, 'p16_01_gm_niacinamide',
        'Suero ligero con 10% niacinamida que reduce poros, controla grasa y mejora el tono de piel. Ideal para piel grasa y con imperfecciones.',
        tamano='30 ml',
        beneficios='10% Niacinamida · Minimiza poros · Controla exceso de grasa',
        ingredientes='Niacinamida 10%'
    ),
    _make_product(
        'SKN-GDM-002', 'Good Molecules Hyaluronic Acid Serum', 'Good Molecules',
        'Sueros & Esencias', 'Skincare', 14, 'p16_02_gm_hyaluronic',
        'Suero hidratante ligero con ácido hialurónico que atrae y retiene la humedad, dejando la piel suave y rellena. Ideal para todo tipo de piel.',
        tamano='30 ml',
        beneficios='Retiene humedad · Piel suave y rellena · Todo tipo de piel',
        ingredientes='Ácido Hialurónico de peso molecular balanceado'
    ),
    _make_product(
        'SKN-GDM-003', 'Good Molecules Gentle Retinol Cream', 'Good Molecules',
        'Hidratantes & Cremas', 'Skincare', 18, 'p16_03_gm_retinol_cream',
        'Crema suave con retinol que ayuda a reducir arrugas y mejorar la textura de la piel, ideal para piel sensible. Estimula la renovación celular sin causar irritación.',
        tamano='30 ml',
        beneficios='Retinol suave 0.1% · Apto piel sensible · Reduce arrugas sin irritar',
        ingredientes='Retinol 0.1%, Bakuchiol, Aceite de Semilla de Uva'
    ),

    # Página 17 — Good Molecules
    _make_product(
        'SKN-GDM-004', 'Good Molecules Discoloration Correcting Serum', 'Good Molecules',
        'Sueros & Esencias', 'Skincare', 22, 'p17_01_gm_discoloration_serum',
        'Sérum con ingredientes iluminadores que ayuda a reducir manchas, unificar el tono y mejorar la apariencia de la piel.',
        tamano='30 ml', descuento=15,
        beneficios='Reduce manchas oscuras · Unifica tono · Fórmula iluminadora',
        ingredientes='Ácido Tranexámico (Cetyl Tranexamate Mesylate), Niacinamida 4%'
    ),
    _make_product(
        'SKN-GDM-005', 'Good Molecules Discoloration Correcting Body Treatment', 'Good Molecules',
        'Hidratantes & Cremas', 'Skincare', 26, 'p17_02_gm_discoloration_body',
        'Tratamiento corporal que ayuda a reducir manchas, mejorar el tono desigual y dejar la piel más uniforme y luminosa.',
        tamano='120 ml',
        beneficios='Unifica tono corporal · Reduce manchas · Piel luminosa',
        ingredientes='Ácido Tranexámico, Niacinamida, Ácido Salicílico suave'
    ),
    _make_product(
        'SKN-GDM-006', 'Good Molecules Pimple Patches', 'Good Molecules',
        'Mascarillas & Parches', 'Skincare', 16, 'p17_03_gm_pimple_patches',
        'Parches hidrocoloides que ayudan a reducir granitos, absorber impurezas y proteger la piel para una recuperación más rápida.',
        tamano='60 uds',
        beneficios='Absorbe impurezas · Protege granitos · Recuperación rápida',
        ingredientes='Hidrocoloide de grado cosmético'
    ),

    # Página 18 — Good Molecules
    _make_product(
        'SKN-GDM-007', 'Good Molecules Hydrating Facial Cleansing Gel', 'Good Molecules',
        'Limpiadores', 'Skincare', 22, 'p18_01_gm_cleansing_gel',
        'Gel limpiador suave que elimina impurezas sin resecar, hidratando la piel para dejarla fresca y equilibrada. Ideal para todo tipo de piel.',
        tamano='200 ml', descuento=15,
        beneficios='Limpieza hidratante · No reseca · Todo tipo de piel',
        ingredientes='Agua de Rosas, Extracto de Piña, Limpiadores suaves sin sulfatos'
    ),
    _make_product(
        'SKN-GDM-008', 'Good Molecules Niacinamide Brightening Toner', 'Good Molecules',
        'Tónicos', 'Skincare', 26, 'p18_02_gm_brightening_toner',
        'Tónico ligero con niacinamida que ayuda a iluminar la piel, reducir manchas y unificar el tono. Refresca y prepara la piel para el siguiente paso de la rutina.',
        tamano='120 ml', descuento=15,
        beneficios='Ilumina y unifica tono · Reduce manchas · Prepara la piel',
        ingredientes='Niacinamida, Vitamina C, Arbutina, Extracto de Regaliz'
    ),
    _make_product(
        'SKN-GDM-009', 'Good Molecules Yerba Mate Wake Up Eye Gel', 'Good Molecules',
        'Hidratantes & Cremas', 'Skincare', 13, 'p18_03_gm_yerba_mate_eye',
        'Gel ligero para el contorno de ojos con yerba mate, que ayuda a reducir la hinchazón y refrescar la mirada. Hidratante y energizante, ideal para piel cansada.',
        tamano='15 ml',
        beneficios='Descongestiona bolsas · Refresca la mirada · Energizante e hidratante',
        ingredientes='Extracto de Yerba Mate, Cafeína, Péptidos, Ácido Hialurónico'
    ),

    # Página 19 — TOCOBO
    _make_product(
        'SKN-TCB-001', 'TOCOBO Cotton Soft Sun Stick SPF50+ PA++++', 'TOCOBO',
        'Protectores Solares', 'Skincare', 23, 'p19_01_tocobo_cotton_stick',
        'Protector solar en barra de textura suave que protege contra los rayos UVA/UVB, controla el brillo y deja un acabado cómodo y sedoso.',
        tamano='19 g',
        beneficios='Acabado sedoso mate · Controla el brillo · Fácil reaplicación en barra',
        ingredientes='Extracto de Algodón, Complejo Herb AC, Filtros UVA/UVB'
    ),
    _make_product(
        'SKN-TCB-002', 'TOCOBO Bio Watery Sun Cream SPF50+ PA++++', 'TOCOBO',
        'Protectores Solares', 'Skincare', 23, 'p19_02_tocobo_bio_watery',
        'Protector solar ligero con textura acuosa que hidrata y protege la piel de los rayos UVA/UVB, dejando un acabado fresco y sin sensación pesada.',
        tamano='50 ml',
        beneficios='Textura acuosa ligera · Hidratante · Sin sensación pesada',
        ingredientes='Ácido Bio-Hialurónico, Extracto de Frijol Mungo, Filtros UVA/UVB'
    ),
    _make_product(
        'SKN-TCB-003', 'TOCOBO Cica Cooling Sun Stick SPF50+ PA++++', 'TOCOBO',
        'Protectores Solares', 'Skincare', 23, 'p19_03_tocobo_cica_stick',
        'Protector solar en barra con centella asiática que refresca, calma e hidrata la piel mientras brinda protección UVA/UVB.',
        tamano='19 g',
        beneficios='Efecto refrescante inmediato · Calma piel sensible · Formato barra',
        ingredientes='Centella Asiática fermentada, Ácido Hialurónico, Polvo refrescante'
    ),
    _make_product(
        'SKN-TCB-004', 'TOCOBO Cica Calming Sun Serum SPF50+ PA++++', 'TOCOBO',
        'Protectores Solares', 'Skincare', 23, 'p19_04_tocobo_cica_serum',
        'Sérum protector solar con centella asiática que hidrata, calma la piel y brinda protección UVA/UVB con una textura ligera.',
        tamano='50 ml',
        beneficios='Textura sérum ultraligera · Calma rojeces · Alta protección UV',
        ingredientes='Centella Asiática fermentada, 10 tipos de Ácido Hialurónico, Aloe'
    ),

    # Página 20 — Beauty of Joseon
    _make_product(
        'SKN-BOJ-001', 'Beauty of Joseon Matte Sun Stick Mugwort + Camelia', 'Beauty of Joseon',
        'Protectores Solares', 'Skincare', 23, 'p20_01_boj_matte_stick',
        'Protector solar en barra con artemisa y camelia que controla el brillo, calma la piel y ofrece protección UVA/UVB con acabado mate y ligero.',
        tamano='18 g',
        beneficios='Acabado mate sedoso · Controla sebo · Reaplicable sobre maquillaje',
        ingredientes='Extracto de Artemisa (Mugwort), Extracto de Camelia, Sílice matificante'
    ),
    _make_product(
        'SKN-BOJ-002', 'Beauty of Joseon Relief Sun Aqua-Fresh SPF50+ PA++++', 'Beauty of Joseon',
        'Protectores Solares', 'Skincare', 22, 'p20_02_boj_aqua_fresh',
        'Protector solar ligero con textura acuosa que hidrata la piel y brinda protección UVA/UVB con un acabado fresco y natural.',
        tamano='50 ml',
        beneficios='Textura acuosa fresca · Cero rastro blanco · Acabado natural',
        ingredientes='Agua de Semilla de Arroz, Pantenol, Filtros UV fotoestables'
    ),
    _make_product(
        'SKN-BOJ-003', 'Beauty of Joseon Relief Sun Rice + Probiotics SPF50+ PA++++', 'Beauty of Joseon',
        'Protectores Solares', 'Skincare', 22, 'p20_03_boj_rice_probiotics',
        'Protector solar hidratante con arroz y probióticos que nutre, ilumina y protege la piel de los rayos UVA/UVB con un acabado ligero y natural.',
        tamano='50 ml', es_nuevo=True, es_destacado=True,
        beneficios='SPF50+ PA++++ · Nutre e ilumina · Textura crema hidratante ligera',
        ingredientes='Extracto de Arroz 30%, Probióticos de Granos Fermentados, Niacinamida'
    ),

    # Página 21 — COSRX
    _make_product(
        'SKN-CSX-001', 'COSRX Acne Pimple Master Patch', 'COSRX',
        'Mascarillas & Parches', 'Skincare', 6, 'p21_01_cosrx_pimple_patch',
        'Parches hidrocoloide que protegen y ayudan a curar granos rápidamente, absorbiendo impurezas y reduciendo la inflamación sin resecar la piel.',
        tamano='24 uds',
        beneficios='Cura granos rápido · Absorbe impurezas · Reduce inflamación',
        ingredientes='Hidrocoloide de grado médico'
    ),
    _make_product(
        'SKN-CSX-002', 'COSRX Low pH Good Morning Gel Cleanser (150 ml)', 'COSRX',
        'Limpiadores', 'Skincare', 19, 'p21_02_cosrx_low_ph_cleanser',
        'Limpiador facial suave con pH bajo que respeta el equilibrio natural de la piel. Elimina impurezas y exceso de grasa sin resecar, dejando la piel fresca y calmada. Ideal para uso diario.',
        tamano='150 ml', descuento=15,
        beneficios='pH balanceado suave · Elimina exceso de grasa · Uso diario',
        ingredientes='Aceite de Árbol de Té, Betaine Salicylate (BHA), Extractos botánicos'
    ),
    _make_product(
        'SKN-CSX-003', 'COSRX Low pH Good Morning Gel Cleanser (50 ml)', 'COSRX',
        'Limpiadores', 'Skincare', 12, 'p21_02_cosrx_low_ph_cleanser',
        'Limpiador facial suave con pH bajo que respeta el equilibrio natural de la piel. Elimina impurezas y exceso de grasa sin resecar, dejando la piel fresca y calmada. Ideal para uso diario.',
        tamano='50 ml', descuento=15,
        beneficios='pH balanceado suave · Tamaño práctico 50 ml · Uso diario',
        ingredientes='Aceite de Árbol de Té, Betaine Salicylate (BHA), Extractos botánicos'
    ),
    _make_product(
        'SKN-CSX-004', 'COSRX Centella Water Alcohol-Free Toner', 'COSRX',
        'Tónicos', 'Skincare', 18, 'p21_03_cosrx_centella_toner',
        'Tónico suave sin alcohol con extracto de centella asiática. Calma, hidrata y ayuda a fortalecer la barrera cutánea, ideal para piel sensible o irritada.',
        tamano='150 ml', descuento=15,
        beneficios='Sin alcohol · Calma irritaciones · Fortalece barrera cutánea',
        ingredientes='Agua de Hoja de Centella Asiática, Agua Mineral de Jeju'
    ),

    # Página 22 — COSRX
    _make_product(
        'SKN-CSX-005', 'COSRX Aloe Soothing Sun Cream SPF50+ PA+++', 'COSRX',
        'Protectores Solares', 'Skincare', 16, 'p22_01_cosrx_aloe_sun',
        'Protector solar facial con aloe vera que hidrata y calma la piel mientras ofrece alta protección UVA/UVB. Textura ligera, de rápida absorción y apta para uso diario.',
        tamano='50 ml',
        beneficios='Hidrata y calma con aloe · Rápida absorción · Uso diario',
        ingredientes='Extracto de Hoja de Aloe Arborescens, Filtros UVA/UVB'
    ),
    _make_product(
        'SKN-CSX-006', 'COSRX Advanced Snail 92 All in One Cream', 'COSRX',
        'Hidratantes & Cremas', 'Skincare', 25, 'p22_02_cosrx_snail_92',
        'Crema hidratante con 92% de filtrado de baba de caracol que repara, nutre y mejora la elasticidad de la piel. Textura ligera, no grasa y apta para todo tipo de piel.',
        tamano='100 g', es_destacado=True,
        beneficios='92% mucina de caracol · Repara y nutre · Mejora elasticidad',
        ingredientes='Snail Secretion Filtrate 92%, Hialuronato de Sodio, Alantoína, Pantenol'
    ),
    _make_product(
        'SKN-CSX-007', 'COSRX Centella Blemish Cream', 'COSRX',
        'Hidratantes & Cremas', 'Skincare', 21, 'p22_03_cosrx_centella_blemish',
        'Crema reparadora con extracto de centella asiática que calma irritaciones, reduce rojeces y ayuda a mejorar la apariencia de marcas e imperfecciones. Ideal para piel sensible o con acné.',
        tamano='30 g', descuento=15, es_nuevo=True,
        beneficios='Calma rojeces · Atenúa marcas de acné · Apto piel sensible',
        ingredientes='Agua de Centella Asiática, Óxido de Zinc, Aceite de Árbol de Té'
    ),

    # Página 23 — SKIN1004
    _make_product(
        'SKN-S14-001', 'SKIN1004 Madagascar Centella Light Cleansing Oil', 'SKIN1004',
        'Limpiadores', 'Skincare', 20, 'p23_01_s1004_cleansing_oil',
        'Aceite limpiador ligero que elimina maquillaje e impurezas sin resecar. Enriquecido con centella asiática, calma y nutre la piel, ideal para piel sensible y seca.',
        tamano='200 ml', descuento=15,
        beneficios='Doble limpieza suave · Retira maquillaje · Calma y nutre',
        ingredientes='Centella Asiática de Madagascar, Aceites botánicos ligeros'
    ),
    _make_product(
        'SKN-S14-002', 'SKIN1004 Madagascar Centella Ampoule Foam', 'SKIN1004',
        'Limpiadores', 'Skincare', 16, 'p23_02_s1004_ampoule_foam',
        'Espuma limpiadora suave con extracto de centella asiática que calma, hidrata y purifica la piel, ideal para piel sensible y dañada.',
        tamano='125 ml', descuento=15,
        beneficios='Espuma suave pH 5 · Purifica sin irritar · Apto piel sensible',
        ingredientes='Centella Asiática de Madagascar, Surfactantes derivados del coco'
    ),
    _make_product(
        'SKN-S14-003', 'SKIN1004 Madagascar Centella Double Cleansing Duo', 'SKIN1004',
        'Sets & Kits', 'Skincare', 33, 'p23_03_s1004_double_cleansing_duo',
        'Dúo de limpieza que incluye aceite y espuma para eliminar maquillaje, suciedad y exceso de grasa. Limpia profundamente sin resecar, dejando la piel fresca y equilibrada.',
        tamano='SET (2 pcs)',
        beneficios='Doble limpieza coreana completa · Sin resecar · Piel equilibrada',
        ingredientes='Centella Asiática de Madagascar (Cleansing Oil + Ampoule Foam)'
    ),

    # Página 24 — SKIN1004
    _make_product(
        'SKN-S14-004', 'SKIN1004 Madagascar Centella Ampoule (100 ml)', 'SKIN1004',
        'Sueros & Esencias', 'Skincare', 25, 'p24_01_s1004_centella_ampoule',
        'Sérum concentrado con extracto de centella asiática que calma, hidrata y ayuda a reparar la piel sensible o irritada, mejorando su textura y salud.',
        tamano='100 ml',
        beneficios='100% Extracto de Centella · Calma rojeces · Repara barrera cutánea',
        ingredientes='Extracto de Centella Asiática de Madagascar 100%'
    ),
    _make_product(
        'SKN-S14-005', 'SKIN1004 Madagascar Centella Ampoule (55 ml)', 'SKIN1004',
        'Sueros & Esencias', 'Skincare', 19, 'p24_01_s1004_centella_ampoule',
        'Sérum concentrado con extracto de centella asiática que calma, hidrata y ayuda a reparar la piel sensible o irritada, mejorando su textura y salud.',
        tamano='55 ml', descuento=15,
        beneficios='100% Extracto de Centella · Calma rojeces · Repara barrera cutánea',
        ingredientes='Extracto de Centella Asiática de Madagascar 100%'
    ),
    _make_product(
        'SKN-S14-006', 'SKIN1004 Madagascar Centella Travel Kit', 'SKIN1004',
        'Sets & Kits', 'Skincare', 27, 'p24_02_s1004_centella_travel_kit',
        'Kit facial de 5 productos con centella asiática que calma, hidrata y ayuda a mantener la piel equilibrada y saludable.',
        tamano='KIT (5 pcs)',
        beneficios='Rutina completa de 5 pasos · Ideal para viajar o probar · Calma e hidrata',
        ingredientes='Centella Asiática de Madagascar'
    ),
    _make_product(
        'SKN-S14-007', 'SKIN1004 Madagascar Centella Ampoule Kit', 'SKIN1004',
        'Sets & Kits', 'Skincare', 34, 'p24_03_s1004_ampoule_kit',
        'Kit con 4 ampoules a base de centella asiática que calman, hidratan y reparan la piel sensible, mejorando su salud y apariencia.',
        tamano='KIT (4 ampoules)', descuento=20,
        beneficios='4 tratamientos concentrados · Calma, ilumina y minimiza poros · Ideal regalo',
        ingredientes='Centella Asiática, Niacinamida, Péptidos, Extracto de Árbol de Té'
    ),

    # Página 25 — SKIN1004
    _make_product(
        'SKN-S14-008', 'SKIN1004 Madagascar Centella Air-Fit Suncream Light SPF30', 'SKIN1004',
        'Protectores Solares', 'Skincare', 16, 'p25_01_s1004_airfit_spf30',
        'Protector solar ligero con Centella Asiática que ayuda a proteger la piel de los rayos UV mientras la calma e hidrata. Su textura cómoda y de acabado natural es ideal para uso diario.',
        tamano='50 ml', es_nuevo=True,
        beneficios='Filtro mineral suave SPF30 · Calma piel sensible · Acabado natural',
        ingredientes='Centella Asiática de Madagascar, Óxido de Zinc'
    ),
    _make_product(
        'SKN-S14-009', 'SKIN1004 Tone Brightening Tone-Up Sunscreen SPF50+ PA++++', 'SKIN1004',
        'Protectores Solares', 'Skincare', 16, 'p25_02_s1004_tone_up_sun',
        'Protector solar con efecto tone-up que ilumina y unifica visualmente el tono de la piel, mientras brinda alta protección UVA/UVB. Su fórmula ayuda a dejar un acabado fresco y luminoso.',
        tamano='50 ml', es_nuevo=True,
        beneficios='Efecto tone-up iluminador · Unifica el tono · Alta protección UVA/UVB',
        ingredientes='MadeWhite, Centella Asiática, Niacinamida, Ácido Tranexámico'
    ),

    # Página 26 — SKIN1004
    _make_product(
        'SKN-S14-010', 'SKIN1004 Tone Brightening Capsule Ampoule (100 ml)', 'SKIN1004',
        'Sueros & Esencias', 'Skincare', 25, 'p26_01_s1004_tone_bright_ampoule',
        'Sérum iluminador con cápsulas activas que ayudan a reducir manchas, unificar el tono y aportar luminosidad, dejando la piel más radiante y uniforme.',
        tamano='100 ml',
        beneficios='Cápsulas iluminadoras MadeWhite · Reduce manchas · Piel radiante',
        ingredientes='MadeWhite, Niacinamida 4%, Ácido Tranexámico 2%, Centella Asiática'
    ),
    _make_product(
        'SKN-S14-011', 'SKIN1004 Tone Brightening Capsule Ampoule (50 ml)', 'SKIN1004',
        'Sueros & Esencias', 'Skincare', 19, 'p26_01_s1004_tone_bright_ampoule',
        'Sérum iluminador con cápsulas activas que ayudan a reducir manchas, unificar el tono y aportar luminosidad, dejando la piel más radiante y uniforme.',
        tamano='50 ml', descuento=15,
        beneficios='Cápsulas iluminadoras MadeWhite · Reduce manchas · Piel radiante',
        ingredientes='MadeWhite, Niacinamida 4%, Ácido Tranexámico 2%, Centella Asiática'
    ),
    _make_product(
        'SKN-S14-012', 'SKIN1004 Hyalu-Cica Water-Fit Sun Serum Twin Pack', 'SKIN1004',
        'Sets & Kits', 'Skincare', 30, 'p26_02_s1004_hyalucica_twin',
        'Protector solar en formato dúo con ácido hialurónico y centella asiática que hidrata, calma y protege la piel con una textura ligera y fresca.',
        tamano='Pack 2u × 50 ml', descuento=15,
        beneficios='Pack ahorro 2 unidades · Textura sérum acuosa · Cero white-cast',
        ingredientes='Complejo Hyalu-Cica, Ácido Hialurónico, Centella Asiática'
    ),
    _make_product(
        'SKN-S14-013', 'SKIN1004 Hyalu-Cica Water-Fit Sun Serum SPF50+ PA++++ (100 ml)', 'SKIN1004',
        'Protectores Solares', 'Skincare', 28, 'p26_03_s1004_hyalucica_sun',
        'Protector solar ligero con ácido hialurónico y centella asiática que hidrata, calma y protege la piel de los rayos UVA/UVB con acabado fresco.',
        tamano='100 ml',
        beneficios='Formato grande 100 ml · Textura sérum hidratante · SPF50+ PA++++',
        ingredientes='Complejo Hyalu-Cica, Ácido Hialurónico, Centella Asiática'
    ),
    _make_product(
        'SKN-S14-014', 'SKIN1004 Hyalu-Cica Water-Fit Sun Serum SPF50+ PA++++ (50 ml)', 'SKIN1004',
        'Protectores Solares', 'Skincare', 16, 'p26_03_s1004_hyalucica_sun',
        'Protector solar ligero con ácido hialurónico y centella asiática que hidrata, calma y protege la piel de los rayos UVA/UVB con acabado fresco.',
        tamano='50 ml', es_destacado=True,
        beneficios='Textura sérum hidratante · Calma rojeces · SPF50+ PA++++',
        ingredientes='Complejo Hyalu-Cica, Ácido Hialurónico, Centella Asiática'
    ),

    # Página 27 — SKIN1004
    _make_product(
        'SKN-S14-015', 'SKIN1004 Hyalu-Cica Travel Kit', 'SKIN1004',
        'Sets & Kits', 'Skincare', 27, 'p27_01_s1004_hyalucica_travel_kit',
        'Kit facial con 4 productos que hidratan, calman y ayudan a fortalecer la barrera de la piel con centella asiática y ácido hialurónico.',
        tamano='KIT (4 pcs)', es_nuevo=True,
        beneficios='Hidratación profunda 4 pasos · Fortalece barrera · Formato viaje',
        ingredientes='Complejo Hyalu-Cica, Ácido Hialurónico, Centella Asiática'
    ),
    _make_product(
        'SKN-S14-016', 'SKIN1004 Poremizing Travel Kit', 'SKIN1004',
        'Sets & Kits', 'Skincare', 27, 'p27_02_s1004_poremizing_travel_kit',
        'Kit facial con 4 productos que ayudan a controlar el exceso de grasa, minimizar la apariencia de poros y equilibrar la piel con centella asiática.',
        tamano='KIT (4 pcs)', es_nuevo=True,
        beneficios='Control de poros y grasa · 4 pasos completos · Piel equilibrada',
        ingredientes='Sal Rosa del Himalaya, Centella Asiática, Péptidos'
    ),
    _make_product(
        'SKN-S14-017', 'SKIN1004 Poremizing Fresh Ampoule', 'SKIN1004',
        'Sueros & Esencias', 'Skincare', 21, 'p27_03_s1004_poremizing_ampoule',
        'Sérum refrescante que ayuda a minimizar la apariencia de poros, equilibrar la grasa y dejar la piel suave y purificada.',
        tamano='100 ml',
        beneficios='Minimiza poros visibles · Equilibra grasa · Textura acuosa fresca',
        ingredientes='Sal Rosa del Himalaya, Complejo de 9 Péptidos, Centella Asiática'
    ),

    # Página 28 — SKIN1004
    _make_product(
        'SKN-S14-018', 'SKIN1004 Poremizing Light Gel Cream', 'SKIN1004',
        'Hidratantes & Cremas', 'Skincare', 18, 'p28_01_s1004_poremizing_gel_cream',
        'Gel hidratante ligero con centella asiática que ayuda a controlar el brillo, minimizar la apariencia de poros y mantener la piel fresca.',
        tamano='75 ml', es_nuevo=True,
        beneficios='Gel ligero sin grasa · Controla brillo · Minimiza poros',
        ingredientes='Sal Rosa del Himalaya, Centella Asiática, Extracto de Ciprés'
    ),
    _make_product(
        'SKN-S14-019', 'SKIN1004 Poremizing Quick Clay Stick Mask', 'SKIN1004',
        'Mascarillas & Parches', 'Skincare', 20, 'p28_02_s1004_clay_stick_mask',
        'Mascarilla en barra con arcilla que limpia profundamente, minimiza poros y controla el exceso de grasa, dejando la piel fresca y suave.',
        tamano='27 g',
        beneficios='Limpieza profunda de poros · Aplicación en barra sin ensuciar · Controla sebo',
        ingredientes='5 tipos de Arcilla, Polvo de Frijol Rojo, Centella Asiática'
    ),
    _make_product(
        'SKN-S14-020', 'SKIN1004 Poremizing Velvet Finish Sunscreen SPF50+ PA++++', 'SKIN1004',
        'Protectores Solares', 'Skincare', 20, 'p28_03_s1004_velvet_sunscreen',
        'Protector solar con centella asiática que controla el brillo, ayuda a disimular poros y deja un acabado aterciopelado y mate.',
        tamano='50 ml', es_nuevo=True,
        beneficios='Acabado mate aterciopelado · Disimula poros · Controla brillo',
        ingredientes='Centella Asiática, Sal Rosa del Himalaya, Polvos matificantes'
    ),

    # Página 29 — SKIN1004 & K-SECRET
    _make_product(
        'SKN-S14-021', 'SKIN1004 Tea-Trica Relief Ampoule', 'SKIN1004',
        'Sueros & Esencias', 'Skincare', 25, 'p29_01_s1004_teatrica_ampoule',
        'Sérum con centella asiática y activos calmantes que ayuda a controlar imperfecciones, reducir rojeces y equilibrar la piel.',
        tamano='100 ml',
        beneficios='Calma piel con brotes · Reduce rojeces · No comedogénico',
        ingredientes='Complejo Pino-Árbol de Té, Centella Asiática de Madagascar'
    ),
    _make_product(
        'SKN-S14-022', 'SKIN1004 Probio-Cica Bakuchiol Eye Cream', 'SKIN1004',
        'Hidratantes & Cremas', 'Skincare', 18, 'p29_02_s1004_probiocica_eye',
        'Crema de ojos con bakuchiol y centella asiática que ayuda a reducir líneas finas, hidratar y mejorar la apariencia del contorno de ojos.',
        tamano='20 ml', es_nuevo=True,
        beneficios='Suaviza líneas finas · Retinol vegetal sin irritar · Hidrata contorno',
        ingredientes='Bakuchiol, Centella Asiática Fermentada, Ceramidas'
    ),
    _make_product(
        'SKN-KSC-001', 'K-SECRET SEOUL 1988 Eye Cream Retinal Liposome 4%', 'K-SECRET',
        'Hidratantes & Cremas', 'Skincare', 22, 'p29_03_ksecret_eye_retinal',
        'Crema de ojos con retinal y extracto de frijol fermentado que ayuda a reducir líneas finas, mejorar la firmeza e iluminar el contorno de ojos.',
        tamano='20 ml', es_nuevo=True,
        beneficios='Retinal liposomal 4% · Mejora firmeza · Ilumina contorno de ojos',
        ingredientes='Retinal Liposome 4%, Extracto de Frijol Fermentado, Bakuchiol, Vitamina C'
    ),

    # Página 30 — Elizavecca & celimax
    _make_product(
        'SKN-ELZ-001', 'Elizavecca Witch Piggy Hell Pore Blemish Spot Patch', 'Elizavecca',
        'Mascarillas & Parches', 'Skincare', 10, 'p30_01_elizavecca_spot_patch',
        'Parches transparentes que protegen granos y aceleran su curación, absorbiendo impurezas y reduciendo la inflamación de forma discreta.',
        tamano='44 uds',
        beneficios='44 parches discretos · Acelera curación · Absorbe impurezas',
        ingredientes='Hidrocoloide transparente'
    ),
    _make_product(
        'SKN-CLX-001', 'celimax The Real Noni Acne Bubble Cleanser', 'celimax',
        'Limpiadores', 'Skincare', 20, 'p30_02_celimax_noni_cleanser',
        'Limpiador facial espumoso con extracto de noni que elimina impurezas, hidrata y revitaliza la piel, dejando una sensación fresca y limpia.',
        tamano='155 ml', descuento=15,
        beneficios='Espuma suave con noni · Revitaliza e hidrata · Limpieza profunda',
        ingredientes='Extracto de Fruta de Noni, Ácido Salicílico suave'
    ),
    _make_product(
        'SKN-CLX-002', 'celimax The Real Noni Energy Ampoule', 'celimax',
        'Sueros & Esencias', 'Skincare', 25, 'p30_03_celimax_noni_ampoule',
        'Ampoule con 71.77% de extracto de noni, rica en nutrientes que hidratan, calman y mejoran la elasticidad de la piel, aportando un brillo saludable y uniforme.',
        tamano='30 ml', descuento=20,
        beneficios='71.77% extracto de noni · Calma y nutre · Brillo saludable',
        ingredientes='Extracto de Noni 71.77%, Aceite de Semilla de Noni, Adenosina'
    ),

    # Página 31 — Anua & Purito Seoul
    _make_product(
        'SKN-ANU-001', 'Anua Niacinamide 10% + TXA 4% Dark Spot Correcting Serum', 'Anua',
        'Sueros & Esencias', 'Skincare', 28, 'p31_01_anua_niacinamide_txa',
        'Suero concentrado con niacinamida y ácido tranexámico que ayuda a reducir manchas oscuras, unificar el tono y mejorar la luminosidad de la piel.',
        tamano='30 ml', descuento=15, es_destacado=True,
        beneficios='Despigmentante potente · Reduce manchas oscuras · Mejora luminosidad',
        ingredientes='Niacinamida 10%, Ácido Tranexámico (TXA) 4%, Arbutina 2%'
    ),
    _make_product(
        'SKN-ANU-002', 'Anua Azelaic Acid 10 Hyaluron Redness Soothing Serum', 'Anua',
        'Sueros & Esencias', 'Skincare', 28, 'p31_02_anua_azelaic_10',
        'Sérum con ácido azelaico al 10% y ácido hialurónico que ayuda a reducir rojeces, calmar la piel y mejorar el tono y textura.',
        tamano='30 ml', es_nuevo=True,
        beneficios='Ácido Azelaico 10% · Calma rojeces · Hidrata con ácido hialurónico',
        ingredientes='Ácido Azelaico 10%, Ácido Hialurónico, Centella Asiática'
    ),
    _make_product(
        'SKN-PRT-001', 'Purito Seoul Mighty Bamboo Panthenol Cream', 'Purito Seoul',
        'Hidratantes & Cremas', 'Skincare', 25, 'p31_03_purito_bamboo_cream',
        'Crema hidratante con 10% de pantenol y extracto de bambú que refuerza la barrera cutánea y aporta hidratación profunda para una piel saludable y luminosa.',
        tamano='100 ml', descuento=15,
        beneficios='10% Pantenol reparador · Refuerza barrera · Hidratación profunda',
        ingredientes='Pantenol 10%, Extracto de Bambú de Damyang, Escualano, Niacinamida'
    ),

    # Página 32 — #OOTD, Dr. Althea & medicube
    _make_product(
        'SKN-OTD-001', '#OOTD Star Spot Patch', 'OOTD' if False else '#OOTD',
        'Mascarillas & Parches', 'Skincare', 18, 'p32_01_ootd_star_patch',
        'Parches transparentes que protegen y aceleran la curación de granos, absorbiendo impurezas y reduciendo inflamación de forma discreta y efectiva.',
        tamano='80 uds',
        beneficios='80 parches estrella · Protege y desinflama · Absorbe impurezas',
        ingredientes='Hidrocoloide, Ácido Salicílico, Árbol de Té'
    ),
    _make_product(
        'SKN-DRA-001', 'Dr. Althea 345 Relief Cream', 'Dr. Althea',
        'Hidratantes & Cremas', 'Skincare', 29, 'p32_02_dralthea_345_cream',
        'Crema nutritiva diseñada para tratar eficazmente la piel postacneica. Contiene una rica mezcla de ingredientes que tratan los problemas de la piel, la calman y la nutren.',
        tamano='50 ml',
        beneficios='Especial piel post-acné · Calma y nutre · Textura gel-crema ligera',
        ingredientes='Niacinamida, Resveratrol, Pantenol, Extracto de Centella y Hibisco'
    ),
    _make_product(
        'SKN-MDC-001', 'medicube Collagen Jelly Cream', 'medicube',
        'Hidratantes & Cremas', 'Skincare', 30, 'p32_03_medicube_collagen_jelly',
        'Hidrata en profundidad y ayuda a mejorar la firmeza y elasticidad de la piel, dejando el rostro suave, luminoso y con un acabado pulido y saludable.',
        tamano='55 g', descuento=15,
        beneficios='Efecto glass skin · Mejora firmeza y elasticidad · Hidratación profunda',
        ingredientes='Colágeno Hidrolizado, Niacinamida, Escualano, Elastina'
    ),

    # Página 33 — medicube
    _make_product(
        'SKN-MDC-002', 'medicube PDRN Pink Collagen Capsule Cream', 'medicube',
        'Hidratantes & Cremas', 'Skincare', 30, 'p33_01_medicube_pdrn_capsule',
        'Hidrata profundamente, mejora la elasticidad y unifica el tono de la piel, reduciendo manchas y dejando un acabado firme, suave y con un brillo juvenil.',
        tamano='55 g', descuento=15, es_destacado=True,
        beneficios='Cápsulas de PDRN y Colágeno · Mejora elasticidad · Brillo juvenil',
        ingredientes='PDRN de Salmón, Colágeno, Niacinamida, Ácido Hialurónico'
    ),
    _make_product(
        'SKN-MDC-003', 'medicube TXA Niacinamide Capsule Cream', 'medicube',
        'Hidratantes & Cremas', 'Skincare', 30, 'p33_02_medicube_txa_capsule',
        'Hidrata intensamente mientras ayuda a unificar el tono, reducir manchas y suavizar cicatrices de acné, dejando la piel luminosa y radiante.',
        tamano='55 g', descuento=15,
        beneficios='Reduce manchas y marcas · Unifica el tono · Hidratación intensa',
        ingredientes='Ácido Tranexámico (TXA), Niacinamida, Glutatión, Alfa-Arbutina'
    ),
    _make_product(
        'SKN-MDC-004', 'medicube Deep Vita C Capsule Cream', 'medicube',
        'Hidratantes & Cremas', 'Skincare', 30, 'p33_03_medicube_vitac_capsule',
        'Crema con vitamina C que ayuda a iluminar la piel, mejorar el tono desigual y aportar hidratación para una apariencia más radiante.',
        tamano='55 g', descuento=15,
        beneficios='Cápsulas de Vitamina C · Ilumina piel opaca · Unifica el tono',
        ingredientes='Vitamina C (Agua de Espino Amarillo), Niacinamida, Vitamina E'
    ),

    # Página 34 — medicube, Biodance & JUMISO
    _make_product(
        'SKN-MDC-005', 'medicube PDRN Pink Collagen Volume Multi Balm Stick', 'medicube',
        'Hidratantes & Cremas', 'Skincare', 26, 'p34_01_medicube_multi_balm',
        'Bálsamo multiuso con PDRN y colágeno que hidrata y aporta luminosidad, ayudando a mejorar la apariencia de líneas finas. Ideal para labios, contorno de ojos, frente y cuello.',
        tamano='Stick multiuso', es_nuevo=True,
        beneficios='Bálsamo glow multiuso · Suaviza líneas finas · Labios, ojos y cuello',
        ingredientes='PDRN de Salmón, Colágeno, Péptidos, Aceites hidratantes'
    ),
    _make_product(
        'SKN-BDC-001', 'Biodance Bio-Collagen Real Deep Mask (Unidad)', 'Biodance',
        'Mascarillas & Parches', 'Skincare', 6, 'p34_02_biodance_mask',
        'Mascarilla facial hidratante y reafirmante de hidrogel que contiene colágeno para mejorar la elasticidad y nutrición profunda de la piel, dejando un aspecto más firme y radiante.',
        tamano='1 unidad',
        beneficios='Mascarilla de hidrogel overnight · Firmeza y elasticidad · Efecto glass skin',
        ingredientes='Bio-Colágeno de bajo peso molecular, Oligo-Ácido Hialurónico, Galactomyces'
    ),
    _make_product(
        'SKN-BDC-002', 'Biodance Bio-Collagen Real Deep Mask (SET x 4 uds)', 'Biodance',
        'Mascarillas & Parches', 'Skincare', 20, 'p34_02_biodance_mask',
        'Caja set con 4 mascarillas faciales hidratantes y reafirmantes de bio-colágeno que mejoran la elasticidad y nutrición profunda de la piel para un aspecto firme y radiante.',
        tamano='SET (4 unidades)', es_destacado=True,
        beneficios='Caja de 4 mascarillas · Nutrición intensiva · Efecto glass skin',
        ingredientes='Bio-Colágeno de bajo peso molecular, Oligo-Ácido Hialurónico, Galactomyces'
    ),
    _make_product(
        'SKN-JMS-001', 'JUMISO Niacinamide 20% Serum', 'JUMISO',
        'Sueros & Esencias', 'Skincare', 24, 'p34_03_jumiso_niacinamide_20',
        'Sérum con 20% de niacinamida que ayuda a controlar el exceso de grasa, minimizar poros, mejorar manchas y unificar el tono de la piel.',
        tamano='30 ml', es_nuevo=True,
        beneficios='Alta concentración 20% Niacinamida · Control de poros y grasa · Atenúa manchas',
        ingredientes='Niacinamida 20%, Centella Asiática, Glutatión'
    ),

    # ==================== MAKEUP (Páginas 36–67) ====================
    # Página 36 — NYX Professional Makeup
    _make_product(
        'MKP-NYX-001', 'NYX Fat Oil Lip Drip', 'NYX Professional Makeup',
        'Labios', 'Makeup', 15, 'p36_01_nyx_fat_oil',
        'Aceite labial hidratante con brillo intenso que suaviza los labios, aporta color y deja un acabado jugoso sin sensación pegajosa.',
        tono='02 Missed Call, 03 Supermodel, 04 That’s Chic, 05 Newsfeed, 07 Scrollin, 08 Status Update',
        descuento=20, es_destacado=True,
        beneficios='Brillo espejo intenso · Hidratación 12h · Sin sensación pegajosa',
        ingredientes='Escualano, Aceite de Mora de los Pantanos, Aceite de Frambuesa'
    ),

    # Página 37 — NYX Professional Makeup
    _make_product(
        'MKP-NYX-002', 'NYX Buttermelt Blush', 'NYX Professional Makeup',
        'Rostro', 'Makeup', 23, 'p37_01_nyx_buttermelt_blush',
        'Rubor en polvo de textura suave y cremosa que aporta color intenso, fácil difuminado y un acabado natural a la piel.',
        tono='U Know Butta, Had Butta, Getting Butta, Feeling Butta',
        descuento=20,
        beneficios='Textura mantecosa fácil de difuminar · Alta pigmentación · Duración 12h',
        ingredientes='Manteca de Mango, Manteca de Karité, Manteca de Almendra'
    ),
    _make_product(
        'MKP-NYX-003', "NYX Buttermelt Bronzer – All Butta'd Up", 'NYX Professional Makeup',
        'Rostro', 'Makeup', 23, 'p37_02_nyx_buttermelt_bronzer',
        'Bronceador en polvo de textura suave y cremosa que aporta calidez bronceada, fácil difuminado y un acabado natural de larga duración.',
        tono="All Butta'd Up", descuento=20, es_nuevo=True,
        beneficios='Efecto bronceado natural · Textura cremosa · Fácil de difuminar',
        ingredientes='Manteca de Mango, Manteca de Karité, Manteca de Almendra'
    ),

    # Página 38 — NYX Professional Makeup
    _make_product(
        'MKP-NYX-004', 'NYX Epic Ink Waterproof Liquid Eyeliner', 'NYX Professional Makeup',
        'Cejas & Ojos', 'Makeup', 18, 'p38_01_nyx_epic_ink',
        'Delineador líquido waterproof de alta precisión con pigmento intenso en una sola pasada. Su pincel flexible permite trazos finos o gruesos de larga duración, ideales para looks sutiles o un cat eye perfecto.',
        descuento=20,
        beneficios='Resistente al agua · Pincel de alta precisión · Pigmento negro intenso',
        ingredientes='Fórmula líquida waterproof vegana'
    ),
    _make_product(
        'MKP-NYX-005', 'NYX The Brow Glue Instant Brow Styler', 'NYX Professional Makeup',
        'Cejas & Ojos', 'Makeup', 15, 'p38_02_nyx_brow_glue',
        'Gel fijador para cejas de larga duración que mantiene los vellos en su lugar con un acabado natural, sin residuos ni sensación pegajosa.',
        tono='Transparente',
        beneficios='Fijación extrema hasta 16h · Efecto laminado · Sin residuos blancos',
        ingredientes='Fórmula en gel transparente no pegajosa'
    ),

    # Página 39 — Rare Beauty
    _make_product(
        'MKP-RRE-001', 'Rare Beauty Soft Pinch Liquid Blush Mini', 'Rare Beauty',
        'Rostro', 'Makeup', 24, 'p39_01_rare_soft_pinch_mini',
        'Rubor líquido en tamaño mini de Rare Beauty, que aporta un toque de color fresco y luminoso. Fórmula ligera que se funde fácilmente para un look natural.',
        tamano='3.2 ml (Mini)', tono='Joy, Hope, Grateful, Happy',
        descuento=20, es_destacado=True,
        beneficios='Ultra pigmentado · Se difumina sin esfuerzo · Acabado fresco duradero',
        ingredientes='Mezcla botánica de Loto, Gardenia y Nenúfar Blanco'
    ),

    # Páginas 40–41 — e.l.f.
    _make_product(
        'MKP-ELF-001', 'e.l.f. Hydrating Camo Concealer', 'e.l.f.',
        'Rostro', 'Makeup', 13, 'p40_01_elf_camo_concealer',
        'Corrector líquido de alta cobertura con acabado satinado, diseñado para cubrir imperfecciones, ojeras y enrojecimientos mientras hidrata la piel.',
        tono='Fair Rose, Fair Warm, Fair Beige, Light Ivory, Light Sand, Light Peach, Light Beige, Medium Sand, Medium Beige, Medium Warm, Medium Golden, Medium Neutral, Tan Neutral',
        beneficios='Alta cobertura sin cuartearse · Acabado satinado hidratante · 13 tonos',
        ingredientes='Hialuronato de Sodio, Agua de Flor de Rosa'
    ),

    # Página 42 — e.l.f.
    _make_product(
        'MKP-ELF-002', 'e.l.f. Camo Liquid Blush', 'e.l.f.',
        'Rostro', 'Makeup', 15, 'p42_01_elf_camo_blush',
        'Rubor líquido altamente pigmentado, de acabado jugoso y modulable, que hidrata y aporta un aspecto natural y luminoso a las mejillas.',
        tono='Peach Perfect, Dusty Rosé, Suave Mauve, Coral Crush, Comin’ in hot Pink, Berry Well, Pinky Promise',
        es_destacado=True,
        beneficios='Alta pigmentación modulable · Acabado jugoso luminoso · Larga duración',
        ingredientes='Fórmula hidratante vegana y cruelty-free'
    ),

    # Página 43 — e.l.f.
    _make_product(
        'MKP-ELF-003', 'e.l.f. Halo Glow Liquid Filter', 'e.l.f.',
        'Rostro', 'Makeup', 25, 'p43_01_elf_halo_glow_filter',
        'Líquido iluminador multifuncional que aporta un acabado radiante y luminoso, difumina imperfecciones y puede usarse solo, bajo la base o como iluminador.',
        tono='0 Fair, 0.5 Fair, 1 Fair, 2 Fair / Light, 4 Medium Neutral, 5 Medium',
        descuento=20,
        beneficios='Efecto filtro radiante · 4 formas de uso · Hidrata y suaviza',
        ingredientes='Escualano, Ácido Hialurónico, Polvos finamente molidos'
    ),

    # Página 44 — e.l.f.
    _make_product(
        'MKP-ELF-004', 'e.l.f. Cream Glide Lip Liner', 'e.l.f.',
        'Labios', 'Makeup', 7, 'p44_01_elf_lip_liner',
        'Delineador cremoso, pigmentado y de acabado semi-mate que define y rellena los labios con facilidad, ofreciendo un acabado preciso y duradero.',
        tono='Dark Cocoa, Truth or Bare, Spill the tea, Baddest Beige, Mauve Aside',
        beneficios='Textura ultra cremosa · Acabado semi-mate · Define y rellena',
        ingredientes='Fórmula vegana de deslizamiento suave'
    ),

    # Página 45 — e.l.f.
    _make_product(
        'MKP-ELF-005', 'e.l.f. Glow Reviver Lip Oil', 'e.l.f.',
        'Labios', 'Makeup', 16, 'p45_01_elf_lip_oil',
        'Aceite labial hidratante con ingredientes nutritivos que suaviza, acondiciona y aporta un brillo intenso con acabado jugoso y cómodo. Ayuda a mantener los labios hidratados mientras añade un toque de color luminoso.',
        tono='Pink Quartz, Red Delicious, Honey Talks, Rose Envy, Jam Session',
        descuento=10,
        beneficios='Brillo jugoso no pegajoso · Nutre y acondiciona · Aroma fresco a menta',
        ingredientes='Escualano, Aceite de Albaricoque, Aceite de Aguacate, Aceite de Jojoba'
    ),

    # Página 46 — e.l.f.
    _make_product(
        'MKP-ELF-006', 'e.l.f. Glow Reviver Melting Lip Balm', 'e.l.f.',
        'Labios', 'Makeup', 15, 'p46_01_elf_melting_lip_balm',
        'Bálsamo labial cremoso con color modulable y acabado brillante, enriquecido con mantecas nutritivas y ácido hialurónico para hidratar y suavizar los labios.',
        tono='Vanilla Toffee, Yummy Gummy, Strawberry Shortcake, Wild Cherry',
        descuento=20,
        beneficios='Color modulable brillante · Hidratación cremosa · Nutre los labios',
        ingredientes='Manteca de Karité, Manteca de Mango, Ácido Hialurónico'
    ),

    # Página 47 — e.l.f.
    _make_product(
        'MKP-ELF-007', 'e.l.f. Power Grip Primer', 'e.l.f.',
        'Rostro', 'Makeup', 16, 'p47_01_elf_power_grip',
        'Prebase en gel que crea una capa adherente para que el maquillaje dure más tiempo, a la vez que hidrata y suaviza la piel con ácido hialurónico.',
        tamano='24 ml',
        beneficios='Efecto grip de larga duración · Hidrata la piel · Acabado translúcido',
        ingredientes='Ácido Hialurónico, Glicerina'
    ),
    _make_product(
        'MKP-ELF-008', 'e.l.f. Power Grip Primer + 4% Niacinamide', 'e.l.f.',
        'Rostro', 'Makeup', 16, 'p47_02_elf_power_grip_niacinamide',
        'Prebase en gel que fija el maquillaje, hidrata y mejora el tono de la piel gracias al 4% de niacinamida.',
        tamano='24 ml',
        beneficios='Fija el maquillaje todo el día · Ilumina y unifica tono · 4% Niacinamida',
        ingredientes='Niacinamida 4%, Ácido Hialurónico'
    ),
    _make_product(
        'MKP-ELF-009', 'e.l.f. Squeeze Me More Lip Balm Duo', 'e.l.f.',
        'Labios', 'Makeup', 15, 'p47_03_elf_squeeze_me_duo',
        'Dúo de bálsamos labiales hidratantes que ayudan a mantener los labios suaves y nutridos, con un acabado brillante y cómodo. Perfectos para usar a diario.',
        tamano='Duo (2 uds)', tono='Mango & Watermelon, Bubblegum & Cherry', es_nuevo=True,
        beneficios='Pack dúo hidratante · Brillo natural cómodo · Aromas frutales',
        ingredientes='Manteca de Karité, Ácido Hialurónico, Bayas de Goji'
    ),

    # Página 48 — e.l.f.
    _make_product(
        'MKP-ELF-010', 'e.l.f. Halo Glow Silky Powder Highlighter', 'e.l.f.',
        'Rostro', 'Makeup', 16, 'p48_01_elf_silky_highlighter',
        'Iluminador en polvo de textura sedosa que aporta un brillo luminoso y elegante a la piel. Fácil de difuminar, ideal para resaltar los puntos altos del rostro.',
        tono='Soft Pearl Era, Prosecco Poppin', descuento=10,
        beneficios='Brillo luminoso elegante · Textura sedosa · Fácil de difuminar',
        ingredientes='Pigmentos perlados finos, Fórmula vegana'
    ),
    _make_product(
        'MKP-ELF-011', 'e.l.f. Glow Reviver Slipstick', 'e.l.f.',
        'Labios', 'Makeup', 18, 'p48_02_elf_glow_reviver_slipstick',
        'Aceite labial en formato stick que hidrata y aporta un brillo luminoso a los labios. Su textura suave y confortable deja un acabado jugoso y natural.',
        tono='Cherry On Top, Jam Packed, Trufflemaker, Mauve Mentality', es_nuevo=True,
        beneficios='Aceite labial en stick · Hidratación confortable · Brillo jugoso natural',
        ingredientes='Escualano, Aceites nutritivos vegetales'
    ),

    # Página 49 — e.l.f.
    _make_product(
        'MKP-ELF-012', 'e.l.f. Sheer For It Blush Tint', 'e.l.f.',
        'Rostro', 'Makeup', 12, 'p49_01_elf_blush_tint',
        'Dale un toque natural y fresco a labios y mejillas con este tint líquido hidratante, modulable y de larga duración, perfecto para un look no-makeup makeup.',
        tono='Cherry Cola, Left On Read',
        beneficios='2 en 1 Labios y Mejillas · Acabado acuoso natural · Larga duración',
        ingredientes='Ácido Hialurónico, Glicerina hidratante'
    ),
    _make_product(
        'MKP-ELF-013', 'e.l.f. Camo Liquid Bronzer & Contour', 'e.l.f.',
        'Rostro', 'Makeup', 16, 'p49_02_elf_camo_bronzer',
        'Bronceador y contorno líquido de fácil difuminado que aporta calidez y definición al rostro. Su fórmula ligera permite crear desde un acabado natural hasta un contorno más marcado.',
        tono='1 Fair, 2 Fair Light', descuento=10, es_nuevo=True,
        beneficios='Contorno y bronceado modulable · Fácil difuminado · Larga duración',
        ingredientes='Fórmula líquida pigmentada vegana'
    ),
    _make_product(
        'MKP-ELF-014', 'e.l.f. Instant Lift Brow Pencil', 'e.l.f.',
        'Cejas & Ojos', 'Makeup', 8, 'p49_03_elf_brow_pencil',
        'Define, da forma y rellena tus cejas al instante con un acabado natural. Su diseño de doble punta permite aplicar color con precisión y peinar para un arco perfecto.',
        beneficios='Doble punta con cepillo · Trazo preciso · Acabado natural',
        ingredientes='Aceite de Semilla de Uva, Vitamina E'
    ),

    # Página 50 — SHEGLAM
    _make_product(
        'MKP-SHG-001', 'SHEGLAM Insta-Ready Face & Under Eye Setting Powder Duo', 'SHEGLAM',
        'Rostro', 'Makeup', 13, 'p50_01_sheglam_powder_duo',
        'Dúo de polvos fijadores: uno compacto para suavizar y sellar el contorno de ojos y otro suelto para controlar el brillo en el rostro, dejando un acabado natural, uniforme y de larga duración.',
        tono='Translucent, Taro, Bubblegum',
        beneficios='2 en 1 Polvo compacto + suelto · Sella ojeras sin pliegues · Controla brillo',
        ingredientes='Polvos minerales ultrafinos absorbentes de brillo'
    ),

    # Página 51 — SHEGLAM
    _make_product(
        'MKP-SHG-002', 'SHEGLAM Color Bloom Liquid Blush', 'SHEGLAM',
        'Rostro', 'Makeup', 12, 'p51_01_sheglam_color_bloom',
        'Rubor líquido ligero y pigmentado, fácil de difuminar, que aporta un acabado natural y de larga duración en las mejillas.',
        tono='On Point, Love Cake, Risky Business, Candy Apple, Fine Carmine, Devoted',
        descuento=15,
        beneficios='Aplicador esponja práctico · Acabado gel-crema ligero · Alta pigmentación',
        ingredientes='Vitamina C, Fórmula gel hidratante'
    ),

    # Página 52 — MISSHA
    _make_product(
        'MKP-MSH-001', 'MISSHA M Perfect Cover BB Cream SPF 42 PA+++', 'MISSHA',
        'Rostro', 'Makeup', 21, 'p52_01_missha_bb_cream',
        'BB Cream coreana que unifica el tono, cubre imperfecciones y protege la piel con alta protección solar SPF 42 PA+++, dejando un acabado natural y luminoso.',
        tamano='50 ml',
        tono='#13 Bright Beige, #21 Light Beige, #23 Natural Beige, #25 Warm Beige, #27 Honey Beige, #29 Caramel Beige',
        descuento=20,
        beneficios='Cobertura natural + skincare · SPF 42 PA+++ · Acabado luminoso',
        ingredientes='Ácido Hialurónico, Ceramidas, Extracto de Romero y Manzanilla'
    ),

    # Página 53 — ETUDE
    _make_product(
        'MKP-ETD-001', 'ETUDE Dear Darling Water Tint', 'ETUDE',
        'Labios', 'Makeup', 9, 'p53_01_etude_water_tint',
        'Tinte ligero y refrescante a base de agua que aporta un color jugoso y duradero a labios y mejillas, con acabado natural y sensación hidratante.',
        tono='Orange Ade, Cherry Ade, Red Grapefruit Ade',
        beneficios='Tinta acuosa refrescante · Labios y mejillas · Color duradero',
        ingredientes='Extracto de Granada, Extracto de Pomelo, Vitaminas'
    ),

    # Página 54 — TIRTIR
    _make_product(
        'MKP-TIR-001', 'TIRTIR Mask Fit Red Cushion (Full Size)', 'TIRTIR',
        'Rostro', 'Makeup', 28, 'p54_01_tirtir_red_cushion',
        'Base cushion coreana de alta cobertura y larga duración que unifica el tono y disimula imperfecciones, dejando un acabado natural y luminoso, resistente al sudor y la transferencia.',
        tamano='Full Size (18 g)',
        tono='17C Porcelain, 21N Ivory, 23N Sand, 25N Mocha, 29N Natural Beige',
        descuento=20, es_destacado=True,
        beneficios='Cobertura 72 horas · Resistente a transferencia · Acabado semi-mate glow',
        ingredientes='Extracto de Hibisco, Propóleo Rojo, Astaxantina, SPF40 PA++'
    ),
    _make_product(
        'MKP-TIR-002', 'TIRTIR Mask Fit Red Cushion (Mini Size)', 'TIRTIR',
        'Rostro', 'Makeup', 18, 'p54_01_tirtir_red_cushion',
        'Base cushion coreana en formato mini de alta cobertura y larga duración que unifica el tono y disimula imperfecciones, resistente al sudor y la transferencia.',
        tamano='Mini Size (4.5 g)',
        tono='17C Porcelain, 21N Ivory, 23N Sand, 25N Mocha, 29N Natural Beige',
        descuento=20,
        beneficios='Formato mini para bolso · Cobertura 72h · Resistente a transferencia',
        ingredientes='Extracto de Hibisco, Propóleo Rojo, Astaxantina, SPF40 PA++'
    ),

    # Página 55 — TIRTIR, got2b & L'Oréal Paris
    _make_product(
        'MKP-TIR-003', 'TIRTIR Mask Fit Makeup Fixer', 'TIRTIR',
        'Rostro', 'Makeup', 20, 'p55_01_tirtir_makeup_fixer',
        'Spray fijador de maquillaje que prolonga la duración de la base, controla el exceso de grasa y mantiene la piel fresca, dejando un acabado natural y sin sensación pegajosa.',
        tamano='80 ml', descuento=15,
        beneficios='Prolonga duración del maquillaje · Controla brillo · Bruma fresca ligera',
        ingredientes='Extracto de Centella Asiática, Polímeros fijadores ligeros'
    ),
    _make_product(
        'MKP-G2B-001', 'got2b Glued 4 Brows & Edges 2in1 Gel', 'got2b',
        'Cejas & Ojos', 'Makeup', 12, 'p55_02_got2b_brows_gel',
        'Gel fijador dual que define cejas y controla los cabellos sueltos, ofreciendo fijación fuerte y duradera sin dejar residuos, para un acabado pulido y limpio.',
        tamano='16 ml',
        beneficios='Fijación ultra fuerte · 2 en 1 cejas y baby hairs · Sin residuos',
        ingredientes='Fórmula en gel transparente de secado rápido'
    ),
    _make_product(
        'MKP-LOR-001', "L'ORÉAL PARIS Infallible 3-Second Setting Spray", "L'ORÉAL PARIS",
        'Rostro', 'Makeup', 20, 'p55_03_loreal_setting_spray',
        'Spray fijador con bruma ultrafina que ayuda a mantener el maquillaje intacto hasta por 36 horas, con un acabado ligero y sin sensación pegajosa.',
        tamano='1.76 oz',
        beneficios='Fijación hasta 36 horas · Secado en 3 segundos · A prueba de transferencia',
        ingredientes='Micro-bruma fijadora resistente al sudor'
    ),

    # Página 56 — L'Oréal Paris, Aquaphor & Vaseline
    _make_product(
        'MKP-LOR-002', "L'ORÉAL PARIS Telescopic Mascara Waterproof", "L'ORÉAL PARIS",
        'Cejas & Ojos', 'Makeup', 20, 'p56_01_loreal_telescopic',
        'Máscara waterproof que alarga las pestañas hasta un 50%, definiéndolas y separándolas una a una para un acabado limpio y sin grumos. Resistente al agua y apta para ojos sensibles.',
        beneficios='Alarga hasta +50% · Sin grumos · Resistente al agua',
        ingredientes='Ceras alargadoras resistentes al agua'
    ),
    _make_product(
        'MKP-AQP-001', 'Aquaphor Lip Repair Stick', 'Aquaphor',
        'Labios', 'Makeup', 8, 'p56_02_aquaphor_lip_stick',
        'Bálsamo labial hidratante que ayuda a reparar y proteger los labios secos y agrietados, dejando una sensación suave y confortable. Ideal para uso diario.',
        tamano='4.8 g',
        beneficios='Repara labios agrietados · Sin fragancia · Alivio inmediato',
        ingredientes='Vitaminas C y E, Manteca de Karité, Aceite de Jojoba'
    ),
    _make_product(
        'MKP-VSL-001', 'Vaseline Lip Therapy Stick', 'Vaseline',
        'Labios', 'Makeup', 2.5, 'p56_03_vaseline_lip_therapy',
        'Bálsamo hidratante que ayuda a aliviar y proteger los labios secos, dejándolos suaves, hidratados y con una sensación de confort duradero.',
        tamano='4.8 g', tono='Original, Rosy Lips, Aloe Vera, Cocoa Butter',
        beneficios='Retiene humedad · Suaviza labios secos · 4 variantes disponibles',
        ingredientes='Vaselina Pura Triple Purificada, Vitamina E'
    ),

    # Página 57 — BS-MALL, ONE/SIZE & Maybelline
    _make_product(
        'MKP-BSM-001', 'BS-MALL Makeup Brush Set 18 Pcs Professional', 'BS-MALL',
        'Brochas & Accesorios', 'Makeup', 22, 'p57_01_bsmall_brush_set',
        'Set de 18 brochas de maquillaje con cerdas suaves y sintéticas, ideal para aplicar y difuminar base, corrector, polvo, sombras y otros productos.',
        tamano='Set 18 piezas',
        beneficios='18 brochas rostro y ojos · Cerdas sintéticas suaves · Cruelty-free',
        ingredientes='Fibras sintéticas premium de alta densidad'
    ),
    _make_product(
        'MKP-OSZ-001', "ONE/SIZE Mini On 'Til Dawn Mattifying Waterproof Setting Spray", 'ONE/SIZE',
        'Rostro', 'Makeup', 29, 'p57_02_onesize_setting_spray',
        'Spray fijador matificante y resistente al agua que ayuda a mantener el maquillaje intacto por horas, controlando el brillo y dejando un acabado mate de larga duración.',
        tamano='Mini',
        beneficios='Control extremo de brillo · Waterproof · Acabado mate 16h',
        ingredientes='Extracto de Té Verde, Hamamelis'
    ),
    _make_product(
        'MKP-MAY-001', 'Maybelline Super Stay Teddy Lip Tint', 'Maybelline New York',
        'Labios', 'Makeup', 16, 'p57_03_maybelline_teddy_tint',
        'Tinta labial ligera con acabado suave y efecto difuminado. Aporta un color intenso y cómodo, ideal para un look natural o más definido durante todo el día.',
        tono='Petalcore, Mascara Tear', descuento=15,
        beneficios='Acabado aterciopelado difuminado · Duración 12h · Sensación ligera',
        ingredientes='Pigmentos flexibles no transferibles'
    ),

    # Página 58 — Maybelline New York
    _make_product(
        'MKP-MAY-002', 'Maybelline Sunkisser Liquid Blush – Shades On', 'Maybelline New York',
        'Rostro', 'Makeup', 16, 'p58_01_maybelline_sunkisser_shades',
        'Rubor líquido que aporta un color natural y luminoso a las mejillas, con fórmula ligera y de larga duración, fácil de difuminar para un acabado fresco y radiante.',
        tono='Shades On', descuento=20,
        beneficios='Efecto glow besado por el sol · Fórmula ligera 12h · Fácil difuminado',
        ingredientes='Vitamina E, Perlas iluminadoras ultrafinas'
    ),
    _make_product(
        'MKP-MAY-003', 'Maybelline Sunkisser Liquid Blush – City Sizzle', 'Maybelline New York',
        'Rostro', 'Makeup', 16, 'p58_02_maybelline_sunkisser_city',
        'Rubor líquido que aporta un color fresco y natural a las mejillas, con acabado ligero y luminoso, fácil de difuminar y de larga duración.',
        tono='City Sizzle',
        beneficios='Efecto glow natural · Fórmula ligera 12h · Fácil difuminado',
        ingredientes='Vitamina E, Perlas iluminadoras ultrafinas'
    ),
    _make_product(
        'MKP-MAY-004', 'Maybelline Lash Sensational Sky High (Waterproof)', 'Maybelline New York',
        'Cejas & Ojos', 'Makeup', 18, 'p58_03_maybelline_sky_high',
        'Máscara de pestañas resistente al agua que alarga y da volumen sin límite con cepillo flexible, ofreciendo un efecto definido y duradero todo el día.',
        tono='Waterproof (A prueba de agua)',
        beneficios='Longitud y volumen extremo · Resistente al agua · Cepillo Flex Tower',
        ingredientes='Extracto de Bambú, Fibras alargadoras'
    ),
    _make_product(
        'MKP-MAY-005', 'Maybelline Lash Sensational Sky High (Washable)', 'Maybelline New York',
        'Cejas & Ojos', 'Makeup', 16, 'p58_03_maybelline_sky_high',
        'Alarga y da volumen a las pestañas, ofreciendo un efecto definido, natural y flexible, con una fórmula lavable que permite removerla fácilmente.',
        tono='Washable (Lavable)',
        beneficios='Longitud y volumen extremo · Fácil de remover · Apto ojos sensibles',
        ingredientes='Extracto de Bambú, Fibras alargadoras'
    ),

    # Página 59 — Maybelline New York
    _make_product(
        'MKP-MAY-006', 'Maybelline Super Stay Matte Ink Liquid Lipstick', 'Maybelline New York',
        'Labios', 'Makeup', 16, 'p59_01_maybelline_matte_ink',
        'Labial líquido de alta pigmentación con acabado mate y duración de hasta 16 horas. Su fórmula de larga duración brinda un color intenso que no se transfiere fácilmente y se mantiene impecable por horas.',
        tono='Savant, Exhilarator, Charmer', es_nuevo=True,
        beneficios='Duración hasta 16 horas · Acabado mate intenso · No transfiere',
        ingredientes='Pigmentos líquidos de alta fijación'
    ),

    # Página 60 — Maybelline New York
    _make_product(
        'MKP-MAY-007', 'Maybelline Lifter Gloss', 'Maybelline New York',
        'Labios', 'Makeup', 16, 'p60_01_maybelline_lifter_gloss',
        'Brillo labial que hidrata y aporta volumen gracias al ácido hialurónico, dejando los labios suaves, luminosos y con un acabado jugoso.',
        tono='Pearl, Moon, Stone, Petal, Heat, Sweetheart',
        descuento=20, es_destacado=True,
        beneficios='Hidrata con Ácido Hialurónico · Efecto volumen jugoso · Brillo luminoso',
        ingredientes='Ácido Hialurónico, Pigmentos luminosos'
    ),

    # Página 61 — Maybelline New York
    _make_product(
        'MKP-MAY-008', 'Maybelline Super Stay Vinyl Ink', 'Maybelline New York',
        'Labios', 'Makeup', 16, 'p61_01_maybelline_vinyl_ink',
        'Labial líquido de larga duración que ofrece un acabado brillante tipo vinilo, con color intenso y resistente a lo largo del día.',
        tono='Lippy, Peachy, Coy, Red-Hot, Witty, Royal, Fearless',
        beneficios='Acabado vinilo brillante · Hasta 16h sin transferencia · Color intenso',
        ingredientes='Tecnología Color Lock, Vitamina E, Aloe'
    ),

    # Página 62 — Maybelline New York
    _make_product(
        'MKP-MAY-009', 'Maybelline Fit Me Loose Finishing Powder', 'Maybelline New York',
        'Rostro', 'Makeup', 16, 'p62_01_maybelline_fitme_powder',
        'Polvo suelto que fija el maquillaje, controla el brillo y deja un acabado suave y natural, ideal para todo tipo de piel.',
        tamano='20 g', tono='05 Fair, 10 Fair Light, 15 Light, 20 Light Medium',
        beneficios='Fija el maquillaje · Controla brillo · Suaviza la textura',
        ingredientes='Polvos minerales finos'
    ),

    # Página 63 — Maybelline New York (corregido título duplicado del catálogo)
    _make_product(
        'MKP-MAY-010', 'Maybelline Fit Me Matte + Poreless Foundation', 'Maybelline New York',
        'Rostro', 'Makeup', 16, 'p63_01_maybelline_fitme_foundation',
        'La base Fit Me Matte + Poreless matifica la piel y refina los poros para un acabado naturalmente hermoso e impecable. Cobertura media construible. Se ajusta al tipo de piel y controla el brillo.',
        tamano='30 ml', tono='124, 222, 228, 235, 310', descuento=20,
        beneficios='Matifica y difumina poros · Cobertura media construible · Controla brillo',
        ingredientes='Micro-polvos absorbentes, Pigmentos adaptables al tono'
    ),

    # Página 64 — Maybelline New York
    _make_product(
        'MKP-MAY-011', 'Maybelline Super Stay Lumi-Matte Foundation', 'Maybelline New York',
        'Rostro', 'Makeup', 22, 'p64_01_maybelline_lumi_matte',
        'Base de maquillaje de cobertura media a alta, modulable y de larga duración. Ofrece un acabado lumi-mate que unifica el tono de la piel sin sentirse pesada, manteniéndose impecable hasta por 30 horas.',
        tamano='30 ml', tono='110, 120, 128, 220, 250', es_nuevo=True,
        beneficios='Acabado lumi-mate ligero · Duración hasta 30 horas · Resistente al sudor',
        ingredientes='Aminoácidos, Tecnología Lightwear'
    ),

    # Página 65 — Pixi
    _make_product(
        'MKP-PIX-001', 'Pixi On-the-Glow Blush', 'Pixi',
        'Rostro', 'Makeup', 32, 'p65_01_pixi_ontheglow_blush',
        'Rubor en barra hidratante que aporta un toque de color natural y luminoso, dejando las mejillas con un acabado fresco y saludable. Su fórmula cremosa se difumina fácilmente y ayuda a mantener la piel hidratada.',
        tono='Fleur, CheekTone, Juicy, Ruby', descuento=20,
        beneficios='Rubor en barra hidratante · Acabado jugoso saludable · Labios y mejillas',
        ingredientes='Ginseng, Aloe Vera, Mezcla de extractos frutales'
    ),

    # Página 66 — TOCOBO
    _make_product(
        'MKP-TCB-001', 'TOCOBO Juicy Berry Plumping Lip Oil', 'TOCOBO',
        'Labios', 'Makeup', 15, 'p66_01_tocobo_plumping_lip_oil',
        'Aceite labial con efecto volumen que hidrata y nutre los labios, aportando brillo jugoso, suavidad y una apariencia más llena y saludable.',
        tono='00 Frozen Berry, 04 Bitter Brown, 05 Rosy Girl, 06 Berry Candy, 13 Choco Berry, 18 Cozy Pink',
        beneficios='Efecto plumping volumen · Brillo jugoso · Nutre y suaviza labios',
        ingredientes='Extractos de frutos rojos, Aceites vegetales nutritivos'
    ),

    # Página 67 — rhode
    _make_product(
        'MKP-RHD-001', 'rhode Peptide Lip Tint', 'rhode',
        'Labios', 'Makeup', 30, 'p67_01_rhode_peptide_tint',
        'Tratamiento labial con péptidos que hidrata, suaviza y ayuda a mejorar la apariencia de los labios mientras aporta un toque de color y brillo natural.',
        tono='Ribbon, Toast, Raspberry Jelly, Espresso, PBJ',
        descuento=20, es_destacado=True,
        beneficios='Tratamiento con péptidos · Color modulable brillante · Restaura labios',
        ingredientes='Péptidos, Manteca de Karité, Cupuaçu, Babassu'
    ),

    # ==================== SELF-CARE (Páginas 69–73) ====================
    # Página 69 — MIELLE & Elizavecca
    _make_product(
        'SLF-MIE-001', 'MIELLE Rosemary Mint Scalp & Hair Strengthening Oil', 'MIELLE',
        'Cuidado Capilar', 'Selfcare', 18, 'p69_01_mielle_rosemary_oil',
        'Aceite fortalecedor que nutre el cuero cabelludo, estimula el crecimiento del cabello y reduce la rotura, dejando el cabello más fuerte, brillante y suave.',
        tamano='59 ml',
        beneficios='Estimula crecimiento capilar · Nutre cuero cabelludo · Reduce rotura',
        ingredientes='Aceite de Romero, Aceite de Menta, Biotina, Más de 30 aceites esenciales'
    ),
    _make_product(
        'SLF-ELZ-001', 'Elizavecca CER-100 Collagen Coating Hair Protein Treatment', 'Elizavecca',
        'Cuidado Capilar', 'Selfcare', 15, 'p69_02_elizavecca_cer100_treatment.jpg?v=elz2',
        'Tratamiento capilar proteico que repara y fortalece el cabello dañado. Enriquecido con colágeno y ceramidas, ayuda a restaurar la elasticidad, suavidad y brillo, dejando el cabello más fuerte y saludable.',
        tamano='100 ml',
        beneficios='Repara cabello dañado · Restaura elasticidad y brillo · Resultados en 5 min',
        ingredientes='Colágeno Hidrolizado, Ceramida 3, Proteínas de Seda y Queratina'
    ),
    _make_product(
        'SLF-ELZ-002', 'Elizavecca CER-100 Collagen Coating Protein Ion Injection', 'Elizavecca',
        'Cuidado Capilar', 'Selfcare', 15, 'p69_03_elizavecca_cer100_ion',
        'Tratamiento capilar intensivo sin enjuague que fortalece y repara el cabello dañado, aportando colágeno para mayor elasticidad, suavidad y brillo.',
        tamano='50 ml',
        beneficios='Esencia reparadora sin enjuague · Protege puntas · Suavidad y brillo',
        ingredientes='Colágeno Hidrolizado, Proteínas de Seda, Extractos botánicos'
    ),

    # Página 70 — Sol de Janeiro
    _make_product(
        'SLF-SDJ-001', 'Sol de Janeiro Cheirosa 40 Perfume Mist', 'Sol de Janeiro',
        'Fragancias & Mists', 'Selfcare', 41, 'p70_01_sdj_cheirosa_40',
        'Bruma perfumada dulce, afrutada y floral, con notas cálidas de ciruela negra, flores blancas y un toque cremoso de vainilla que deja una sensación envolvente en la piel.',
        tamano='90 ml', descuento=10,
        beneficios='Aroma dulce floral cálido · Apto cuerpo y cabello · Larga duración',
        ingredientes='Notas de Ciruela Negra, Crema de Cassis, Orquídea de Vainilla'
    ),
    _make_product(
        'SLF-SDJ-002', 'Sol de Janeiro Cheirosa 59 Perfume Mist', 'Sol de Janeiro',
        'Fragancias & Mists', 'Selfcare', 41, 'p70_02_sdj_cheirosa_59',
        'Bruma perfumada cálida, dulce y acogedora con notas cremosas de vainilla, orquídea azucarada y sándalo suave que envuelven la piel.',
        tamano='90 ml', descuento=10,
        beneficios='Aroma dulce y amaderado suave · Apto cuerpo y cabello · Sensación cálida',
        ingredientes='Notas de Orquídea de Vainilla, Violeta Azucarada, Sándalo'
    ),
    _make_product(
        'SLF-SDJ-003', 'Sol de Janeiro Cheirosa 62 Perfume Mist', 'Sol de Janeiro',
        'Fragancias & Mists', 'Selfcare', 41, 'p70_03_sdj_cheirosa_62',
        'Icónica bruma perfumada cálida, dulce y tropical con notas irresistibles de pistacho, almendra, caramelo salado y vainilla que evocan el verano brasileño.',
        tamano='90 ml', descuento=10, es_destacado=True,
        beneficios='Fragancia icónica tropical · Apto cuerpo y cabello · Notas de pistacho y caramelo',
        ingredientes='Notas de Pistacho, Almendra, Caramelo Salado, Vainilla, Sándalo'
    ),

    # Página 71 — Sol de Janeiro & Tree Hut
    _make_product(
        'SLF-SDJ-004', 'Sol de Janeiro Cheirosa 68 Perfume Mist', 'Sol de Janeiro',
        'Fragancias & Mists', 'Selfcare', 41, 'p71_01_sdj_cheirosa_68',
        'Bruma perfumada fresca, floral y afrutada con notas vibrantes de jazmín brasileño, fruta del dragón rosa y un toque suave y dulce en la piel.',
        tamano='90 ml', descuento=10,
        beneficios='Aroma floral afrutado vibrante · Apto cuerpo y cabello · Frescura duradera',
        ingredientes='Notas de Fruta del Dragón Rosa, Lichi, Jazmín Brasileño, Vainilla'
    ),
    # Páginas 71–72 — Tree Hut (5 aromas en 1 producto con foto dinámica por aroma)
    _make_product(
        'SLF-TRH-001', 'Tree Hut Shea Sugar Scrub', 'Tree Hut',
        'Exfoliantes Corporales', 'Selfcare', 20, 'p71_02_treehut_coco_colada',
        'Exfoliante corporal que combina azúcar natural, manteca de karité y una mezcla de aceites naturales para eliminar células muertas, suavizar, nutrir e hidratar la piel con un glow irresistible. Disponible en 5 aromas deliciosos.',
        tamano='510 g', tono='Coco Colada, Vanilla, Strawberry, Watermelon, Pineapple', descuento=15,
        beneficios='Exfolia y suaviza · Hidrata con manteca de karité · 5 aromas irresistibles',
        ingredientes='Azúcar Natural, Manteca de Karité, Aceites Naturales (Onagra, Aguacate, Macadamia, Almendra Dulce)'
    ),

    # Página 73 — eos (3 aromas en 1 producto con foto dinámica por aroma)
    _make_product(
        'SLF-EOS-001', 'eos Shea Better Body Lotion', 'eos',
        'Cremas Corporales', 'Selfcare', 20, 'p73_01_eos_vanilla_cashmere',
        'Loción corporal de hidratación intensa por hasta 24 horas, enriquecida con manteca y aceite de karité 100% natural. Deja la piel suave, tersa y profundamente hidratada con rápida absorción. Disponible en 3 aromas virales.',
        tamano='473 ml', tono='Vanilla Cashmere, Coconut Waters, Fresh & Cozy', es_nuevo=True, es_destacado=True,
        beneficios='Hidratación 24 horas · Rápida absorción no grasa · 3 aromas icónicos',
        ingredientes='Manteca de Karité 100% natural, Aceite de Karité, Vitamina E'
    ),

    # ==================== NOVIEMBRE 2026 — INGRESOS ADICIONALES (9 SKUs) ====================
    _make_product(
        'MKP-G2B-002', 'got2b Glued Styling Spiking Glue', 'got2b',
        'Cejas & Ojos', 'Makeup', 9, 'nov_01_got2b_spiking_glue',
        'Gel fijador de agarre extremo resistente al agua en presentación de viaje (1.25 oz). Ideal para laminar y fijar cejas o baby hairs durante todo el día sin dejar residuos.',
        tamano='35 g / 1.25 oz', es_nuevo=True,
        beneficios='Fijación extrema todo el día · Resistente al agua · Ideal para laminado de cejas y baby hairs',
        ingredientes='Fórmula fijadora de alta retención resistente a la humedad'
    ),
    _make_product(
        'MKP-NYX-006', 'NYX Jelly Job Lip Gloss', 'NYX Professional Makeup',
        'Labios', 'Makeup', 18, 'nov_02_nyx_jelly_job',
        'Brillo labial de textura jelly ligera y no pegajosa con efecto espejo y volumen jugoso. Enriquecido con aceite de cereza dulce y complejo de péptidos para hidratar y suavizar los labios.',
        tamano='7.5 ml', tono='Jellybean, Cherry Jelly, Jelly Filled', es_nuevo=True, es_destacado=True,
        beneficios='Brillo efecto vidrio sin sensación pegajosa · Con aceite de cereza y péptidos · Aplicador espátula flexible',
        ingredientes='Aceite de Cereza Dulce, Complejo de Péptidos, Escualano'
    ),
    _make_product(
        'MKP-PTK-001', 'PATRICK TA Mini Major Headlines Double-Take Crème & Powder Blush Duo', 'PATRICK TA',
        'Rostro', 'Makeup', 35, 'nov_03_patrick_ta_mini_blush',
        'Icónico dúo de rubor en formato mini de viaje que combina un rubor en polvo aterciopelado con un rubor en crema luminoso para lograr un rubor multidimensional de larga duración.',
        tamano='4.4 g', tono="She Goes To The Gym, She's That Girl, She's Blushing", es_nuevo=True, es_destacado=True,
        beneficios='Fórmula doble crema + polvo · Acabado luminoso multidimensional · Formato mini de lujo',
        ingredientes='Pigmentos micronizados, Emolientes hidratantes de efecto dewy'
    ),
    _make_product(
        'MKP-HDA-001', 'HUDA BEAUTY Easy Bake Loose Baking & Setting Powder (Mini)', 'HUDA BEAUTY',
        'Rostro', 'Makeup', 35, 'nov_04_huda_easy_bake_mini',
        'Polvo suelto ultrafino en formato mini (Baby Bake) que sella el maquillaje, ilumina la zona de las ojeras, difumina poros y controla el brillo con un acabado suave tipo filtro sin flashback.',
        tamano='6 g', tono='Cherry Blossom, Pound Cake', es_nuevo=True, es_destacado=True,
        beneficios='Difumina poros y líneas finas · Ilumina y sella hasta 10h · Incluye mini esponja aplicadora',
        ingredientes='Vitamina E, Polvo de Almidón de Arroz, Pigmentos ultrafinos'
    ),
    _make_product(
        'MKP-ELF-015', 'e.l.f. Soft Glam Cream Blush Stick', 'e.l.f.',
        'Rostro', 'Makeup', 13, 'nov_05_elf_soft_glam_blush_stick',
        'Rubor en barra cremoso y modulable de acabado satinado difuminado. Se desliza suavemente y se funde con la piel para un toque de color natural enriquecido con manteca de karité.',
        tamano='6.5 g', tono='Muted Mauve, Plum Intended, Heat Check', es_nuevo=True,
        beneficios='Textura cremosa fácil de difuminar · Acabado satinado soft-glam · Vegano y cruelty-free',
        ingredientes='Manteca de Karité 2%, Aceite de Semilla de Girasol 1%, Vitamina E'
    ),
    _make_product(
        'SKN-DRA-002', 'Dr. Althea 345 Relief Cream Mist', 'Dr. Althea',
        'Hidratantes & Cremas', 'Skincare', 25, 'nov_06_dr_althea_345_mist',
        'Bruma facial bifásica que combina una capa de crema nutritiva con esencia hidratante en micro-rocío para calmar rojeces, refrescar e hidratar la barrera cutánea en cualquier momento del día.',
        tamano='100 ml', es_nuevo=True,
        beneficios='Fórmula bifásica crema + esencia · Calma y fortalece la barrera · Uso antes o después del maquillaje',
        ingredientes='Centella Asiática, Pantenol, Ácido Hialurónico, Ceramidas'
    ),
    _make_product(
        'SKN-MDC-006', 'medicube PDRN Pink Collagen Gel Mask (Unidad)', 'medicube',
        'Mascarillas & Parches', 'Skincare', 6, 'nov_07_medicube_pdrn_gel_mask',
        'Mascarilla facial de hidrogel que pasa de rosado a transparente al absorberse, infusionada con PDRN de salmón y colágeno de bajo peso molecular para un efecto glass skin y mayor elasticidad.',
        tamano='28 g (1 ud)', es_nuevo=True,
        beneficios='Efecto glass skin inmediato · Mejora elasticidad y luminosidad · Hidrogel que cambia a transparente',
        ingredientes='Salmón PDRN, Colágeno Hidrolizado de bajo peso molecular, Niacinamida, Péptidos'
    ),
    _make_product(
        'SKN-VCH-001', 'Vichy Minéral 89 Hyaluronic Acid Booster', 'Vichy',
        'Sueros & Esencias', 'Skincare', 27, 'nov_08_vichy_mineral_89',
        'Concentrado fortificante e hidratante diario formulado con 89% de Agua Volcánica de Vichy y ácido hialurónico puro. Rellena, hidrata y protege la barrera cutánea frente a agresiones externas.',
        tamano='50 ml', es_nuevo=True,
        beneficios='Hidrata y rellena al instante · Fortalece la barrera cutánea · Fórmula minimalista sin fragancia',
        ingredientes='89% Agua Volcánica de Vichy (15 minerales), Ácido Hialurónico Puro'
    ),
    _make_product(
        'SKN-MXS-001', 'mixsoon Bean Essence', 'mixsoon',
        'Sueros & Esencias', 'Skincare', 23, 'nov_09_mixsoon_bean_essence',
        'Esencia coreana viral 2 en 1 a base de extracto de soya fermentada que hidrata profundamente, equilibra la producción de sebo y exfolia suavemente células muertas sin irritar la piel.',
        tamano='50 ml', es_nuevo=True, es_destacado=True,
        beneficios='Hidratación profunda + exfoliación suave · Mejora textura y poros · Fórmula vegana',
        ingredientes='Extracto Fermentado de Soya, Cebada, Granada y Pera'
    ),
]
