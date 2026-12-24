/**
 * SISCO – Shiny Skin | api.js (v2.1)
 * Cliente HTTP unificado multi-dispositivo + detección real de servidor +
 * respaldo de demostración local únicamente cuando no existe backend configurado.
 */

function resolveApiConfig() {
  // 1. Permitir enlazar backend vía parámetro ?api=https://tu-servidor.onrender.com
  try {
    const urlParam = new URLSearchParams(window.location.search).get('api');
    if (urlParam && /^https?:\/\//i.test(urlParam.trim())) {
      const clean = urlParam.trim().replace(/\/+$/, '').replace(/\/api$/i, '');
      localStorage.setItem('sisco_api_server_url', clean);
    }
  } catch {}

  // 2. Configuración explícita en frontend/js/config.js
  const fromConfig = (window.SISCO_CONFIG && window.SISCO_CONFIG.API_SERVER_URL)
    ? String(window.SISCO_CONFIG.API_SERVER_URL).trim().replace(/\/+$/, '').replace(/\/api$/i, '')
    : '';

  // 3. URL guardada manualmente desde el Panel Admin
  let fromStorage = '';
  try {
    const saved = (localStorage.getItem('sisco_api_server_url') || '').trim();
    if (/^https?:\/\//i.test(saved)) {
      fromStorage = saved.replace(/\/+$/, '').replace(/\/api$/i, '');
    }
  } catch {}

  const explicitOrigin = fromConfig || fromStorage;
  if (explicitOrigin) {
    return {
      apiBase: `${explicitOrigin}/api`,
      backendOrigin: explicitOrigin,
      isStaticWithoutBackend: false,
      isFileProtocol: false
    };
  }

  const host = (window.location.hostname || '').toLowerCase();
  const isStaticHost =
    host.endsWith('github.io') ||
    host.endsWith('netlify.app') ||
    host.endsWith('vercel.app') ||
    host.endsWith('pages.dev');

  if (isStaticHost) {
    return {
      apiBase: null,
      backendOrigin: window.location.origin,
      isStaticWithoutBackend: true,
      isFileProtocol: false
    };
  }

  if (window.location.protocol === 'file:') {
    return {
      apiBase: 'http://localhost:5000/api',
      backendOrigin: 'http://localhost:5000',
      isStaticWithoutBackend: false,
      isFileProtocol: true
    };
  }

  // Si se abre con Live Server (5500, 3000, etc.) en localhost o en IP Wi-Fi LAN (192.168.x.x)
  if (window.location.port && !['5000', '80', '443'].includes(window.location.port)) {
    const origin = `${window.location.protocol}//${window.location.hostname}:5000`;
    return {
      apiBase: `${origin}/api`,
      backendOrigin: origin,
      isStaticWithoutBackend: false,
      isFileProtocol: false
    };
  }

  // Despliegue integrado: Flask sirve frontend + /api en el mismo dominio (Render, VPS, LAN, localhost:5000)
  return {
    apiBase: '/api',
    backendOrigin: window.location.origin,
    isStaticWithoutBackend: false,
    isFileProtocol: false
  };
}

const SISCO_NET = resolveApiConfig();
const API_BASE = SISCO_NET.apiBase || '/api';
const BACKEND_ORIGIN = SISCO_NET.backendOrigin;
const FALLBACK_PRODUCT_IMG = '/img/SHINY LOGO 1.jpg';
const LOCAL_DB_KEY = 'sisco_local_db_v16';
const MY_ORDERS_KEY = 'sisco_my_orders_v1';

window.SISCO_MODE = SISCO_NET.isStaticWithoutBackend ? 'local' : 'checking';
window.SISCO_SERVER_INFO = null;

// ---- Escape HTML anti-XSS ----
function escapeHtml(val) {
  return String(val ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

// ---- Íconos SVG minimalistas (monocromos, estilo editorial) ----
const UI_ICON_PATHS = {
  bag: '<path d="M6 2 3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4Z"/><path d="M3 6h18"/><path d="M16 10a4 4 0 0 1-8 0"/>',
  cart: '<circle cx="8" cy="21" r="1"/><circle cx="19" cy="21" r="1"/><path d="M2.05 2.05h2l2.66 12.42a2 2 0 0 0 2 1.58h9.78a2 2 0 0 0 1.95-1.57l1.65-7.43H5.12"/>',
  search: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
  user: '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
  users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
  bell: '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>',
  volume: '<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/>',
  volumeOff: '<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><line x1="22" x2="16" y1="9" y2="15"/><line x1="16" x2="22" y1="9" y2="15"/>',
  check: '<polyline points="20 6 9 17 4 12"/>',
  checkCircle: '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>',
  alert: '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
  info: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/>',
  edit: '<path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/><path d="m15 5 4 4"/>',
  trash: '<path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/>',
  eye: '<path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/>',
  plus: '<path d="M5 12h14"/><path d="M12 5v14"/>',
  download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" x2="12" y1="15" y2="3"/>',
  printer: '<polyline points="6 9 6 2 18 2 18 9"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><rect width="12" height="8" x="6" y="14"/>',
  refresh: '<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M8 16H3v5"/>',
  lock: '<rect width="18" height="11" x="3" y="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
  unlock: '<rect width="18" height="11" x="3" y="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 9.9-1"/>',
  shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
  key: '<circle cx="7.5" cy="15.5" r="5.5"/><path d="m21 2-9.6 9.6"/><path d="m15.5 7.5 3 3L22 7l-3-3"/>',
  truck: '<path d="M14 18V6a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v11a1 1 0 0 0 1 1h2"/><path d="M15 18H9"/><path d="M19 18h2a1 1 0 0 0 1-1v-3.65a1 1 0 0 0-.22-.624l-3.48-4.35A1 1 0 0 0 17.52 8H14"/><circle cx="17" cy="18" r="2"/><circle cx="7" cy="18" r="2"/>',
  store: '<path d="m2 7 4.41-4.41A2 2 0 0 1 7.83 2h8.34a2 2 0 0 1 1.42.59L22 7"/><path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8"/><path d="M15 22v-4a2 2 0 0 0-2-2h-2a2 2 0 0 0-2 2v4"/><path d="M2 7h20"/>',
  home: '<path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/>',
  globe: '<circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"/><path d="M2 12h20"/>',
  tag: '<path d="M12 2H2v10l9.29 9.29c.94.94 2.48.94 3.42 0l6.58-6.58c.94-.94.94-2.48 0-3.42L12 2Z"/><path d="M7 7h.01"/>',
  star: '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>',
  award: '<circle cx="12" cy="8" r="6"/><path d="M15.477 12.89 17 22l-5-3-5 3 1.523-9.11"/>',
  fileText: '<path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z"/><polyline points="14 2 14 8 20 8"/><line x1="16" x2="8" y1="13" y2="13"/><line x1="16" x2="8" y1="17" y2="17"/>',
  chart: '<path d="M3 3v18h18"/><path d="m19 9-5 5-4-4-3 3"/>',
  barChart: '<line x1="18" x2="18" y1="20" y2="10"/><line x1="12" x2="12" y1="20" y2="4"/><line x1="6" x2="6" y1="20" y2="14"/>',
  receipt: '<path d="M4 2v20l2-1 2 1 2-1 2 1 2-1 2 1 2-1 2 1V2l-2 1-2-1-2 1-2-1-2 1-2-1-2 1Z"/><path d="M16 8h-6a2 2 0 1 0 0 4h4a2 2 0 1 1 0 4H8"/><path d="M12 17.5v-11"/>',
  package: '<path d="m7.5 4.27 9 5.15"/><path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/><path d="m3.3 7 8.7 5 8.7-5"/><path d="M12 22V12"/>',
  layers: '<polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/>',
  wallet: '<path d="M21 12V7H5a2 2 0 0 1 0-4h14v4"/><path d="M3 5v14a2 2 0 0 0 2 2h16v-5"/><path d="M18 12a2 2 0 0 0 0 4h4v-4Z"/>',
  creditCard: '<rect width="20" height="14" x="2" y="5" rx="2"/><line x1="2" x2="22" y1="10" y2="10"/>',
  dollar: '<line x1="12" x2="12" y1="2" y2="22"/><path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/>',
  clock: '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
  calendar: '<rect width="18" height="18" x="3" y="4" rx="2" ry="2"/><line x1="16" x2="16" y1="2" y2="6"/><line x1="8" x2="8" y1="2" y2="6"/><line x1="3" x2="21" y1="10" y2="10"/>',
  mail: '<rect width="20" height="16" x="2" y="4" rx="2"/><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"/>',
  message: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
  logout: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" x2="9" y1="12" y2="12"/>',
  sliders: '<line x1="4" x2="4" y1="21" y2="14"/><line x1="4" x2="4" y1="10" y2="3"/><line x1="12" x2="12" y1="21" y2="12"/><line x1="12" x2="12" y1="8" y2="3"/><line x1="20" x2="20" y1="21" y2="16"/><line x1="20" x2="20" y1="12" y2="3"/><line x1="2" x2="6" y1="14" y2="14"/><line x1="10" x2="14" y1="8" y2="8"/><line x1="18" x2="22" y1="16" y2="16"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
  plane: '<path d="M17.8 19.2 16 11l3.5-3.5C21 6 21.5 4 21 3c-1-.5-3 0-4.5 1.5L13 8 4.8 6.2c-.5-.1-.9.1-1.1.5l-.3.5c-.2.5-.1 1 .3 1.3L9 12l-2 3H4l-1 1 3 2 2 3 1-1v-3l3-2 3.5 5.3c.3.4.8.5 1.3.3l.5-.2c.4-.3.6-.7.5-1.2z"/>',
  droplet: '<path d="M12 2.69l5.66 5.66a8 8 0 1 1-11.31 0z"/>',
  database: '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14a9 3 0 0 0 18 0V5"/><path d="M3 12a9 3 0 0 0 18 0"/>',
  percent: '<line x1="19" x2="5" y1="5" y2="19"/><circle cx="6.5" cy="6.5" r="2.5"/><circle cx="17.5" cy="17.5" r="2.5"/>',
  external: '<path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" x2="21" y1="14" y2="3"/>',
  camera: '<path d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z"/><circle cx="12" cy="13" r="3"/>',
  gift: '<polyline points="20 12 20 22 4 22 4 12"/><rect width="20" height="5" x="2" y="7"/><line x1="12" x2="12" y1="22" y2="7"/><path d="M12 7H7.5a2.5 2.5 0 0 1 0-5C11 2 12 7 12 7z"/><path d="M12 7h4.5a2.5 2.5 0 0 0 0-5C13 2 12 7 12 7z"/>',
  ribbon: '<path d="M12 15l-3.5 7L7 19l-3 1 3.5-7"/><path d="M12 15l3.5 7L17 19l3 1-3.5-7"/><circle cx="12" cy="9" r="6"/>',
  snowflake: '<line x1="2" x2="22" y1="12" y2="12"/><line x1="12" x2="12" y1="2" y2="22"/><path d="m20 16-4-4 4-4"/><path d="m4 8 4 4-4 4"/><path d="m16 4-4 4-4-4"/><path d="m8 20 4-4 4 4"/>',
  pine: '<path d="m12 2 5 7h-3l4 6h-4l4 5H6l4-5H6l4-6H7l5-7Z"/><line x1="12" x2="12" y1="20" y2="22"/>'
};

function uiIcon(name, size = 16) {
  const path = UI_ICON_PATHS[name] || UI_ICON_PATHS.info;
  return `<svg class="ui-icon" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${path}</svg>`;
}

// ---- Normalización segura de números de WhatsApp (Nicaragua + Internacional) ----
function formatWhatsAppPhone(rawPhone) {
  const raw = String(rawPhone || '').trim();
  if (!raw) return '';
  const hasIntlPrefix = raw.startsWith('+') || raw.startsWith('00');
  let digits = raw.replace(/\D/g, '');
  if (!digits) return '';
  if (raw.startsWith('00')) digits = digits.replace(/^00/, '');
  if (hasIntlPrefix) return digits;
  // Número local estándar de Nicaragua (8 dígitos, incluso si empieza por 505)
  if (digits.length === 8) return '505' + digits;
  // Número de Nicaragua ya con código 505 (11 dígitos)
  if (digits.length === 11 && digits.startsWith('505')) return digits;
  return digits;
}

function getStoreWhatsApp() {
  const cfg = (window.SISCO_CONFIG && window.SISCO_CONFIG.STORE_WHATSAPP) || '50581679324';
  return formatWhatsAppPhone(cfg) || '50581679324';
}

// ---- Validadores estrictos: Nombre completo (solo letras) y Teléfono Nicaragüense (+505) ----
const FULL_NAME_REGEX = /^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+(?:\s+[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+)*$/;
const NI_LOCAL_PHONE_REGEX = /^[2578]\d{7}$/;

function validateFullName(raw, required = true, label = 'El nombre completo') {
  const cleaned = String(raw || '').trim().replace(/\s+/g, ' ');
  if (!cleaned) {
    return required
      ? { valid: false, value: '', error: `${label} es obligatorio.` }
      : { valid: true, value: '', error: null };
  }
  if (cleaned.length < 2 || cleaned.length > 100) {
    return { valid: false, value: cleaned, error: `${label} debe tener entre 2 y 100 caracteres.` };
  }
  if (!FULL_NAME_REGEX.test(cleaned)) {
    return { valid: false, value: cleaned, error: `${label} solo debe contener letras y espacios (sin números ni símbolos).` };
  }
  return { valid: true, value: cleaned, error: null };
}

function validateNicaraguaPhone(raw, required = true, label = 'El número telefónico') {
  const str = String(raw || '').trim();
  if (!str) {
    return required
      ? { valid: false, value: '', error: `${label} es obligatorio.` }
      : { valid: true, value: '', error: null };
  }
  const errMsg = `${label} debe ser un número de Nicaragua válido (8 dígitos iniciando en 2, 5, 7 u 8, opcional +505).`;
  if (!/^\+?[\d\s\-()]+$/.test(str)) {
    return { valid: false, value: str, error: errMsg };
  }
  const digits = str.replace(/\D/g, '');
  if (str.startsWith('+') && !digits.startsWith('505')) {
    return { valid: false, value: str, error: errMsg };
  }
  let local = '';
  if (digits.length === 11 && digits.startsWith('505')) local = digits.slice(3);
  else if (digits.length === 8) local = digits;
  else return { valid: false, value: str, error: errMsg };

  if (!NI_LOCAL_PHONE_REGEX.test(local)) {
    return { valid: false, value: str, error: errMsg };
  }
  return { valid: true, value: `${local.slice(0, 4)}-${local.slice(4)}`, digits: `505${local}`, error: null };
}

function sanitizeFullNameInput(el) {
  if (!el) return;
  const clean = el.value.replace(/[^A-Za-zÁÉÍÓÚÜÑáéíóúüñ\s]/g, '');
  if (el.value !== clean) el.value = clean;
}

function sanitizeNiPhoneInput(el) {
  if (!el) return;
  let clean = el.value.replace(/[^\d+\-\s()]/g, '');
  if (clean.indexOf('+', 1) !== -1) {
    clean = (clean.startsWith('+') ? '+' : '') + clean.replace(/\+/g, '');
  }
  if (el.value !== clean) el.value = clean;
}

function buildWhatsAppUrl(rawPhone, message) {
  const phone = formatWhatsAppPhone(rawPhone);
  if (!phone) return '';
  return `https://api.whatsapp.com/send?phone=${phone}&text=${encodeURIComponent(message)}`;
}

function formatPaymentMethodLabel(metodo) {
  const map = {
    efectivo_entrega: 'Efectivo contra entrega',
    efectivo: 'Efectivo en caja',
    transferencia: 'Transferencia bancaria (LAFISE / BAC / Banpro)',
    tarjeta: 'Tarjeta POS Bancario',
    whatsapp: 'Coordinar pago por WhatsApp'
  };
  return map[metodo] || metodo || 'Efectivo';
}

function buildOrderWhatsAppMessage(o) {
  if (!o) return '';
  const nombre = o.nombre_cliente || 'Cliente';
  const codigo = o.numero_pedido || '';
  const estado = String(o.estado || 'pendiente').toLowerCase();

  const headers = {
    pendiente: {
      titulo: '¡PEDIDO RECIBIDO!',
      intro: `Hola *${nombre}*, ¡gracias por comprar en *Shiny Skin*!\nHemos recibido tu pedido y en este momento estamos verificando tus productos para confirmarte el despacho.`
    },
    confirmado: {
      titulo: '¡PEDIDO CONFIRMADO!',
      intro: `Hola *${nombre}*, ¡excelentes noticias!\nTu pedido ya está *CONFIRMADO* y nuestro equipo lo está preparando con mucho cuidado para su entrega.`
    },
    en_camino: {
      titulo: '¡TU PEDIDO VA EN CAMINO!',
      intro: `Hola *${nombre}*, ¡tu pedido de Shiny Skin ya salió hacia ti!\nTu pedido se encuentra *EN CAMINO*${o.motorizado_nombre ? ` con nuestro repartidor *${o.motorizado_nombre}*` : ''}.`
    },
    entregado: {
      titulo: '¡PEDIDO ENTREGADO!',
      intro: `Hola *${nombre}*, tu pedido figura como *ENTREGADO*.\n¡Esperamos que disfrutes al máximo tus productos de *Shiny Skin*!`
    },
    cancelado: {
      titulo: 'ACTUALIZACION DE PEDIDO',
      intro: `Hola *${nombre}*, te informamos que tu pedido fue marcado como *CANCELADO*.\nSi deseas reactivarlo o realizar un nuevo pedido, con gusto te ayudamos por aquí.`
    }
  };

  const h = headers[estado] || headers.pendiente;
  const items = Array.isArray(o.items) ? o.items : [];
  const itemsLines = items.length
    ? items.map(it => `- ${it.cantidad}x ${it.nombre_producto} (${formatCurrency(it.subtotal)})`).join('\n')
    : '- Productos seleccionados en tu compra';

  const subtotal = Number(o.subtotal || 0);
  const descuento = Number(o.descuento || 0);
  const envio = Number(o.costo_envio || 0);
  const total = Number(o.total || 0);
  const isRetiro = o.metodo_entrega === 'retiro';
  const subNeto = Math.max(0, subtotal - descuento);
  const envioPending = !isRetiro && envio === 0 && subNeto < 1500;
  const envioText = isRetiro
    ? '*Sin costo (retiro en tienda)*'
    : (envio > 0
      ? formatCurrency(envio)
      : (subNeto >= 1500 ? '*GRATIS (compra mayor a C$ 1,500)*' : '*Por consultar según dirección*'));

  const pagoLines = [
    `- Subtotal: ${formatCurrency(subtotal)}`,
    ...(descuento > 0 ? [`- Descuento aplicado: *-${formatCurrency(descuento)}*`] : []),
    `- Envío: ${envioText}`,
    `- *${envioPending ? 'TOTAL PRODUCTOS' : 'TOTAL'}: ${formatCurrency(total)}*${envioPending ? ' (+ delivery por consultar)' : ''}`,
    `- Método de pago: ${formatPaymentMethodLabel(o.metodo_pago)}`
  ];

  if (o.monto_pago_cliente && Number(o.monto_pago_cliente) > 0) {
    const vuelto = Math.max(0, Number(o.cambio_entregar ?? (Number(o.monto_pago_cliente) - total)));
    pagoLines.push(`- Paga con: ${formatCurrency(o.monto_pago_cliente)} (Vuelto: *${formatCurrency(vuelto)}*)`);
  }

  const entregaLines = isRetiro
    ? [
        '- Modalidad: *Retiro en Concept Store*',
        '- Ubicación: Camino de Oriente, Managua'
      ]
    : [
        '- Modalidad: *Envío a domicilio*',
        `- Dirección: ${o.direccion_entrega || 'Por confirmar'}`
      ];

  if (o.motorizado_nombre) {
    entregaLines.push(`- Repartidor: *${o.motorizado_nombre}*${o.motorizado_telefono ? ` (${o.motorizado_telefono})` : ''}`);
  }

  const footers = {
    pendiente: '_En breve te confirmaremos la salida de tu pedido. ¡Gracias por tu preferencia!_',
    confirmado: '_Te avisaremos en cuanto salga a ruta. Si necesitas ajustar algún dato, respóndenos por aquí._',
    en_camino: '_Por favor mantente pendiente de tu teléfono para recibir tu entrega sin demoras._',
    entregado: '_¡Gracias por confiar en Shiny Skin para tu rutina de skincare y maquillaje! Vuelve pronto._',
    cancelado: '_Quedamos a tu orden para cualquier consulta en Shiny Skin._'
  };

  return [
    '*SHINY SKIN | SKINCARE & MAKEUP*',
    '================================',
    `*${h.titulo}*`,
    '',
    h.intro,
    '',
    '*DETALLE DEL PEDIDO*',
    '--------------------------------',
    `- *Código:* \`${codigo}\``,
    `- *Estado:* *${estado.replace('_', ' ').toUpperCase()}*`,
    ...(o.fecha ? [`- *Fecha:* ${formatDateTime(o.fecha)}`] : []),
    '',
    '*PRODUCTOS:*',
    itemsLines,
    '',
    '*RESUMEN DE PAGO:*',
    ...pagoLines,
    '',
    '*DATOS DE ENTREGA:*',
    ...entregaLines,
    '',
    '================================',
    footers[estado] || footers.pendiente
  ].join('\n');
}

// ---- Descuento General de Tienda (habilitado únicamente por la Administradora) ----
let _activeStorePromoCache = null;

function getCachedStorePromo() {
  if (_activeStorePromoCache && _activeStorePromoCache.activo && _activeStorePromoCache.codigo && Number(_activeStorePromoCache.porcentaje) > 0) {
    return _activeStorePromoCache;
  }
  return null;
}

function setCachedStorePromo(promo) {
  if (promo && promo.activo && promo.codigo && Number(promo.porcentaje) > 0) {
    _activeStorePromoCache = {
      activo: true,
      codigo: String(promo.codigo).trim().toUpperCase(),
      porcentaje: Number(promo.porcentaje),
      descripcion: promo.descripcion || `${Number(promo.porcentaje)}% OFF en toda la tienda`
    };
    // Si había un cupón guardado en el navegador que ya no coincide, limpiarlo o sincronizar porcentaje
    try {
      const saved = JSON.parse(localStorage.getItem('sisco_coupon') || 'null');
      if (saved) {
        if (String(saved.code || '').toUpperCase() === _activeStorePromoCache.codigo) {
          localStorage.setItem('sisco_coupon', JSON.stringify({
            code: _activeStorePromoCache.codigo,
            pct: _activeStorePromoCache.porcentaje,
            label: _activeStorePromoCache.descripcion
          }));
        } else {
          localStorage.removeItem('sisco_coupon');
        }
      }
    } catch {}
  } else {
    _activeStorePromoCache = { activo: false, codigo: null, porcentaje: 0, descripcion: '' };
    try { localStorage.removeItem('sisco_coupon'); } catch {}
  }
  return getCachedStorePromo();
}

async function fetchActiveStorePromo() {
  try {
    const res = await api.promocion.get();
    return setCachedStorePromo(res);
  } catch {
    return setCachedStorePromo(null);
  }
}

// ---- Club Shiny Points (1 pt por $1 / C$ 36.62 · 250 pts = $10 / C$ 366.20) ----
let _loyaltyConfigCache = null;
let _myLoyaltyCache = null;

function getCachedLoyaltyConfig() {
  return _loyaltyConfigCache;
}

function getCachedMyLoyalty() {
  return _myLoyaltyCache;
}

function estimatePointsForCordobas(amountCordobas, cfg = _loyaltyConfigCache) {
  const c = cfg || { activo: true, cordobas_por_punto: 36.62 };
  if (!c.activo) return 0;
  const rate = Number(c.cordobas_por_punto || 36.62);
  if (rate <= 0 || Number(amountCordobas || 0) <= 0) return 0;
  return Math.floor(Number(amountCordobas) / rate);
}

async function fetchLoyaltyStatus() {
  let config = { activo: false, tasa_cambio: 36.62, cordobas_por_punto: 36.62, puntos_por_canje: 250, valor_canje_usd: 10, valor_canje_cordobas: 366.2 };
  let account = null;
  try {
    config = await api.puntos.config();
  } catch {}
  _loyaltyConfigCache = config;

  const { token, user } = getActiveSession();
  if (token && user) {
    try {
      account = await api.puntos.miCuenta();
      if (account && account.config) _loyaltyConfigCache = account.config;
    } catch {
      account = null;
    }
  }
  _myLoyaltyCache = account;
  return { config: _loyaltyConfigCache, account };
}

// ---- Semilla Inicial para Base de Datos Local (solo modo demo sin servidor) ----
const INITIAL_PRODUCTS = [
  {"id": 1, "nombre": "The Ordinary Glycolic Acid 7% Toning Solution (240 ml)", "sku": "SKN-ORD-001", "marca": "The Ordinary", "linea": "Skincare", "categoria": "Tónicos", "tamano": "240 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 454.55, "porcentaje_ganancia": 87.22, "precio_venta": 851.0, "precio_final": 851.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": true, "activo": true, "imagen_url": "/img/productos/tamanos/skn_ord_001_240ml.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Solución exfoliante con ácido glicólico al 7% que elimina células muertas, mejora la textura, ilumina y ayuda a disminuir manchas para una piel más uniforme y radiante.", "beneficios": "Exfolia suavemente · Mejora textura · Ilumina y atenúa manchas", "ingredientes": "Ácido Glicólico 7%, Aminoácidos, Aloe Vera, Raíz de Ginseng"},
  {"id": 2, "nombre": "The Ordinary Glycolic Acid 7% Toning Solution (100 ml)", "sku": "SKN-ORD-002", "marca": "The Ordinary", "linea": "Skincare", "categoria": "Tónicos", "tamano": "100 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 345.65, "porcentaje_ganancia": 71.27, "precio_venta": 592.0, "precio_final": 592.0, "descuento": 0.0, "stock": 5, "stock_fisico": 5, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_ord_002_100ml.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Solución exfoliante con ácido glicólico al 7% que elimina células muertas, mejora la textura, ilumina y ayuda a disminuir manchas para una piel más uniforme y radiante.", "beneficios": "Exfolia suavemente · Mejora textura · Ilumina y atenúa manchas", "ingredientes": "Ácido Glicólico 7%, Aminoácidos, Aloe Vera, Raíz de Ginseng"},
  {"id": 3, "nombre": "The Ordinary Niacinamide 10% + Zinc 1% (30 ml)", "sku": "SKN-ORD-003", "marca": "The Ordinary", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "30 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 225.66, "porcentaje_ganancia": 145.95, "precio_venta": 555.0, "precio_final": 555.0, "descuento": 0.0, "stock": 8, "stock_fisico": 4, "stock_online": 4, "stock_minimo": 5, "es_nuevo": false, "es_destacado": true, "activo": true, "imagen_url": "/img/productos/tamanos/skn_ord_003_30ml.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Suero ligero con 10% de Niacinamida y zinc que ayuda a controlar el exceso de grasa, minimizar poros, reducir imperfecciones y mejorar el tono desigual de la piel.", "beneficios": "Controla exceso de grasa · Minimiza poros · Reduce imperfecciones", "ingredientes": "Niacinamida 10%, Zinc PCA 1%"},
  {"id": 4, "nombre": "The Ordinary Niacinamide 10% + Zinc 1% (60 ml)", "sku": "SKN-ORD-004", "marca": "The Ordinary", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "60 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 427.57, "porcentaje_ganancia": 73.07, "precio_venta": 740.0, "precio_final": 740.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_ord_004_60ml.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Suero ligero con 10% de Niacinamida y zinc que ayuda a controlar el exceso de grasa, minimizar poros, reducir imperfecciones y mejorar el tono desigual de la piel.", "beneficios": "Controla exceso de grasa · Minimiza poros · Formato ahorro 60 ml", "ingredientes": "Niacinamida 10%, Zinc PCA 1%"},
  {"id": 5, "nombre": "The Ordinary Hyaluronic Acid 2% + B5", "sku": "SKN-ORD-005", "marca": "The Ordinary", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "30 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 352.85, "porcentaje_ganancia": 88.75, "precio_venta": 666.0, "precio_final": 666.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p03_03_hyaluronic_acid_2.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Sérum con ácido hialurónico al 2% y vitamina B5 que hidrata profundamente, rellena la piel y ayuda a mantenerla suave y fresca.", "beneficios": "Hidratación profunda · Efecto relleno · Piel suave y fresca", "ingredientes": "Ácido Hialurónico 2%, Vitamina B5 (Pantenol)"},
  {"id": 6, "nombre": "The Ordinary AHA 30% + BHA 2% Peeling Solution", "sku": "SKN-ORD-006", "marca": "The Ordinary", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "30 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 376.1, "porcentaje_ganancia": 77.08, "precio_venta": 666.0, "precio_final": 666.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p04_01_aha_bha_peeling.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Exfoliante con 30% de AHA y 2% de BHA que elimina células muertas, destapa poros y mejora la textura y luminosidad de la piel.", "beneficios": "Exfoliación intensiva · Destapa poros · Mejora luminosidad", "ingredientes": "AHA 30% (Ácido Glicólico, Láctico), BHA 2% (Ácido Salicílico)"},
  {"id": 7, "nombre": "The Ordinary Caffeine Solution 5% + EGCG", "sku": "SKN-ORD-007", "marca": "The Ordinary", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "30 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 327.81, "porcentaje_ganancia": 80.59, "precio_venta": 592.0, "precio_final": 592.0, "descuento": 0.0, "stock": 4, "stock_fisico": 4, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p04_02_caffeine_5.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Sérum ligero con cafeína al 5% y EGCG que ayuda a reducir la hinchazón y la apariencia de ojeras, mejorando el aspecto fresco y descansado del contorno de ojos.", "beneficios": "Reduce hinchazón · Atenúa ojeras · Mirada fresca y descansada", "ingredientes": "Cafeína 5%, EGCG (Extracto de Té Verde)"},
  {"id": 8, "nombre": "The Ordinary Salicylic Acid 2% Solution", "sku": "SKN-ORD-008", "marca": "The Ordinary", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "30 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 265.25, "porcentaje_ganancia": 95.29, "precio_venta": 518.0, "precio_final": 518.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p04_03_salicylic_acid_2.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Sérum con ácido salicílico al 2% que exfolia suavemente, ayuda a destapar poros, reducir imperfecciones y prevenir brotes para una piel más limpia y uniforme.", "beneficios": "Destapa poros · Reduce imperfecciones · Previene brotes", "ingredientes": "Ácido Salicílico 2% (BHA)"},
  {"id": 9, "nombre": "The Ordinary Retinol 0.5% in Squalane", "sku": "SKN-ORD-009", "marca": "The Ordinary", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "30 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 313.13, "porcentaje_ganancia": 77.24, "precio_venta": 555.0, "precio_final": 555.0, "descuento": 0.0, "stock": 3, "stock_fisico": 3, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p05_01_retinol_05.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Sérum con retinol al 0.5% en escualano que estimula la renovación celular, mejora la firmeza, suaviza líneas finas y unifica el tono mientras hidrata la piel.", "beneficios": "Renovación celular · Mejora firmeza · Suaviza líneas finas", "ingredientes": "Retinol 0.5%, Escualano vegetal"},
  {"id": 10, "nombre": "The Ordinary Retinol 1% in Squalane", "sku": "SKN-ORD-010", "marca": "The Ordinary", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "30 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 333.33, "porcentaje_ganancia": 66.5, "precio_venta": 555.0, "precio_final": 555.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p05_02_retinol_1.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Sérum con 1% de retinol que ayuda a mejorar la textura de la piel, reducir líneas de expresión y unificar el tono. Ideal para uso nocturno.", "beneficios": "Mejora textura · Reduce líneas de expresión · Uso nocturno", "ingredientes": "Retinol 1%, Escualano vegetal"},
  {"id": 11, "nombre": "The Ordinary Lactic Acid 10% + HA", "sku": "SKN-ORD-011", "marca": "The Ordinary", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "30 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 364.23, "porcentaje_ganancia": 52.38, "precio_venta": 555.0, "precio_final": 444.0, "descuento": 20.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p05_03_lactic_acid_10.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Sérum exfoliante con ácido láctico al 10% y ácido hialurónico que suaviza la piel, mejora la luminosidad y ayuda a reducir manchas.", "beneficios": "Exfoliación suave · Mejora luminosidad · Reduce manchas", "ingredientes": "Ácido Láctico 10%, Ácido Hialurónico"},
  {"id": 12, "nombre": "The Ordinary Azelaic Acid Suspension 10%", "sku": "SKN-ORD-012", "marca": "The Ordinary", "linea": "Skincare", "categoria": "Hidratantes & Cremas", "tamano": "30 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 371.75, "porcentaje_ganancia": 99.06, "precio_venta": 740.0, "precio_final": 740.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p06_01_azelaic_acid_10.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Crema con 10% de ácido azelaico que ayuda a reducir manchas, unificar el tono y mejorar la textura de la piel. Ideal para piel con imperfecciones y enrojecimiento.", "beneficios": "Reduce manchas · Calma rojeces · Unifica el tono", "ingredientes": "Ácido Azelaico 10%"},
  {"id": 13, "nombre": "The Ordinary Vitamin C Suspension 23% + HA Spheres 2%", "sku": "SKN-ORD-013", "marca": "The Ordinary", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "30 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 320.68, "porcentaje_ganancia": 73.07, "precio_venta": 555.0, "precio_final": 555.0, "descuento": 0.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p06_02_vitamin_c_23.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Suspensión con vitamina C pura al 23% y esferas de ácido hialurónico al 2% que ilumina, unifica el tono, suaviza la textura y aporta hidratación para una piel más radiante y firme.", "beneficios": "Ilumina intensamente · Antioxidante · Piel más radiante y firme", "ingredientes": "Vitamina C Pura (Ácido L-Ascórbico) 23%, Esferas de Ácido Hialurónico 2%"},
  {"id": 14, "nombre": "The Ordinary Multi-Peptide Lash and Brow Serum", "sku": "SKN-ORD-014", "marca": "The Ordinary", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "5 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 551.3, "porcentaje_ganancia": 74.5, "precio_venta": 962.0, "precio_final": 769.6, "descuento": 20.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p06_03_lash_brow_serum.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Sérum con múltiples péptidos que fortalece y nutre pestañas y cejas, favoreciendo su grosor, densidad y apariencia saludable.", "beneficios": "Fortalece pestañas y cejas · Mayor grosor y densidad · Fórmula ligera", "ingredientes": "Complejo Multi-Péptidos, Cafeína, Extractos botánicos"},
  {"id": 15, "nombre": "The Ordinary The Acne Set (3 Productos)", "sku": "SKN-ORD-015", "marca": "The Ordinary", "linea": "Skincare", "categoria": "Sets & Kits", "tamano": "SET (3 pcs)", "tono": "", "fecha_vencimiento": "", "precio_costo": 509.13, "porcentaje_ganancia": 154.36, "precio_venta": 1295.0, "precio_final": 1295.0, "descuento": 0.0, "stock": 3, "stock_fisico": 3, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p07_01_the_acne_set.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Set diseñado para piel con tendencia acneica que ayuda a limpiar, destapar poros, reducir imperfecciones y controlar el exceso de grasa. Incluye: 1. Glucoside Foaming Cleanser, 2. Salicylic Acid 2% Solution y 3. Natural Moisturizing Factors + Beta Glucan.", "beneficios": "Rutina anti-acné completa · Destapa poros · Fortalece barrera cutánea", "ingredientes": "Glucoside Cleanser, Ácido Salicílico 2%, Beta Glucano"},
  {"id": 16, "nombre": "CeraVe Foaming Facial Cleanser (19 oz)", "sku": "SKN-CRV-001", "marca": "CeraVe", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "19 oz", "tono": "", "fecha_vencimiento": "", "precio_costo": 627.89, "porcentaje_ganancia": 106.25, "precio_venta": 1295.0, "precio_final": 1295.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_crv_001_19oz.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Limpiador facial espumoso con ceramidas, niacinamida y ácido hialurónico que elimina suavemente la suciedad y el exceso de grasa sin alterar la barrera natural de la piel.", "beneficios": "Control de grasa · Respeta barrera cutánea · Formato familiar 19 oz", "ingredientes": "3 Ceramidas Esenciales, Niacinamida, Ácido Hialurónico"},
  {"id": 17, "nombre": "CeraVe Foaming Facial Cleanser (16 oz)", "sku": "SKN-CRV-002", "marca": "CeraVe", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "16 oz", "tono": "", "fecha_vencimiento": "", "precio_costo": 554.63, "porcentaje_ganancia": 93.46, "precio_venta": 1073.0, "precio_final": 1073.0, "descuento": 0.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": true, "activo": true, "imagen_url": "/img/productos/tamanos/skn_crv_002_16oz.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Limpiador facial espumoso con ceramidas, niacinamida y ácido hialurónico que elimina suavemente la suciedad y el exceso de grasa sin alterar la barrera natural de la piel.", "beneficios": "Control de grasa · Respeta barrera cutánea · Uso diario", "ingredientes": "3 Ceramidas Esenciales, Niacinamida, Ácido Hialurónico"},
  {"id": 18, "nombre": "CeraVe Foaming Facial Cleanser (12 oz)", "sku": "SKN-CRV-003", "marca": "CeraVe", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "12 oz", "tono": "", "fecha_vencimiento": "", "precio_costo": 541.59, "porcentaje_ganancia": 77.63, "precio_venta": 962.0, "precio_final": 962.0, "descuento": 0.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_crv_003_12oz.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Limpiador facial espumoso con ceramidas, niacinamida y ácido hialurónico que elimina suavemente la suciedad y el exceso de grasa sin alterar la barrera natural de la piel.", "beneficios": "Control de grasa · Respeta barrera cutánea · Uso diario", "ingredientes": "3 Ceramidas Esenciales, Niacinamida, Ácido Hialurónico"},
  {"id": 19, "nombre": "CeraVe Foaming Facial Cleanser (8 oz)", "sku": "SKN-CRV-004", "marca": "CeraVe", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "8 oz", "tono": "", "fecha_vencimiento": "", "precio_costo": 415.88, "porcentaje_ganancia": 104.63, "precio_venta": 851.0, "precio_final": 851.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_crv_004_8oz.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Limpiador facial espumoso con ceramidas, niacinamida y ácido hialurónico que elimina suavemente la suciedad y el exceso de grasa sin alterar la barrera natural de la piel.", "beneficios": "Control de grasa · Respeta barrera cutánea · Uso diario", "ingredientes": "3 Ceramidas Esenciales, Niacinamida, Ácido Hialurónico"},
  {"id": 20, "nombre": "CeraVe Foaming Facial Cleanser (3 oz)", "sku": "SKN-CRV-005", "marca": "CeraVe", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "3 oz", "tono": "", "fecha_vencimiento": "", "precio_costo": 196.76, "porcentaje_ganancia": 88.05, "precio_venta": 370.0, "precio_final": 370.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_crv_005_3oz.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Limpiador facial espumoso con ceramidas, niacinamida y ácido hialurónico que elimina suavemente la suciedad y el exceso de grasa sin alterar la barrera natural de la piel.", "beneficios": "Control de grasa · Respeta barrera cutánea · Tamaño viaje 3 oz", "ingredientes": "3 Ceramidas Esenciales, Niacinamida, Ácido Hialurónico"},
  {"id": 21, "nombre": "CeraVe Acne Control Cleanser (16 oz)", "sku": "SKN-CRV-006", "marca": "CeraVe", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "16 oz", "tono": "", "fecha_vencimiento": "", "precio_costo": 554.63, "porcentaje_ganancia": 93.46, "precio_venta": 1073.0, "precio_final": 1073.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_crv_006_16oz.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Limpiador con ácido salicílico al 2% que exfolia suavemente, destapa poros y ayuda a reducir y prevenir el acné, mientras las ceramidas restauran la barrera protectora de la piel.", "beneficios": "Ácido Salicílico 2% · Destapa poros · Previene brotes de acné", "ingredientes": "Ácido Salicílico 2%, Arcilla Purificante, Niacinamida, 3 Ceramidas"},
  {"id": 22, "nombre": "CeraVe Acne Control Cleanser (12 oz)", "sku": "SKN-CRV-007", "marca": "CeraVe", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "12 oz", "tono": "", "fecha_vencimiento": "", "precio_costo": 642.94, "porcentaje_ganancia": 49.63, "precio_venta": 962.0, "precio_final": 962.0, "descuento": 0.0, "stock": 4, "stock_fisico": 4, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_crv_007_12oz.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Limpiador con ácido salicílico al 2% que exfolia suavemente, destapa poros y ayuda a reducir y prevenir el acné, mientras las ceramidas restauran la barrera protectora de la piel.", "beneficios": "Ácido Salicílico 2% · Destapa poros · Previene brotes de acné", "ingredientes": "Ácido Salicílico 2%, Arcilla Purificante, Niacinamida, 3 Ceramidas"},
  {"id": 23, "nombre": "CeraVe Acne Control Cleanser (8 oz)", "sku": "SKN-CRV-008", "marca": "CeraVe", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "8 oz", "tono": "", "fecha_vencimiento": "", "precio_costo": 393.68, "porcentaje_ganancia": 116.17, "precio_venta": 851.0, "precio_final": 851.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_crv_008_8oz.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Limpiador con ácido salicílico al 2% que exfolia suavemente, destapa poros y ayuda a reducir y prevenir el acné, mientras las ceramidas restauran la barrera protectora de la piel.", "beneficios": "Ácido Salicílico 2% · Destapa poros · Previene brotes de acné", "ingredientes": "Ácido Salicílico 2%, Arcilla Purificante, Niacinamida, 3 Ceramidas"},
  {"id": 24, "nombre": "CeraVe Acne Foaming Cream Cleanser", "sku": "SKN-CRV-009", "marca": "CeraVe", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "150 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 471.38, "porcentaje_ganancia": 96.23, "precio_venta": 925.0, "precio_final": 832.5, "descuento": 10.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p08_03_acne_foaming_cream.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Limpiador en crema con 4% de peróxido de benzoilo que combate el acné, limpia los poros y ayuda a prevenir nuevos brotes sin resecar la piel.", "beneficios": "Peróxido de Benzoilo 4% · Combate acné · Sin resecar la piel", "ingredientes": "Peróxido de Benzoilo 4%, Ácido Hialurónico, Niacinamida, Ceramidas"},
  {"id": 25, "nombre": "CeraVe Resurfacing Retinol Serum", "sku": "SKN-CRV-010", "marca": "CeraVe", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "30 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 554.63, "porcentaje_ganancia": 80.12, "precio_venta": 999.0, "precio_final": 999.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p09_01_resurfacing_retinol.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Sérum con retinol encapsulado que ayuda a suavizar marcas post-acné, mejorar la textura y unificar el tono, mientras las ceramidas restauran la barrera protectora de la piel.", "beneficios": "Suaviza marcas post-acné · Mejora textura · Restaura barrera cutánea", "ingredientes": "Retinol Encapsulado, Extracto de Raíz de Regaliz, Niacinamida, Ceramidas"},
  {"id": 26, "nombre": "CeraVe Acne Control Gel", "sku": "SKN-CRV-011", "marca": "CeraVe", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "40 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 486.92, "porcentaje_ganancia": 97.57, "precio_venta": 962.0, "precio_final": 962.0, "descuento": 0.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p09_02_acne_control_gel.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Gel con ácido salicílico al 2% que exfolia, destapa poros y ayuda a reducir imperfecciones y prevenir brotes, mientras las ceramidas mantienen la piel hidratada y protegida.", "beneficios": "Tratamiento anti-imperfecciones · Destapa poros · Hidrata sin resecar", "ingredientes": "Ácido Salicílico 2%, AHA (Ácido Glicólico y Láctico), Ceramidas"},
  {"id": 27, "nombre": "CeraVe Eye Repair Cream", "sku": "SKN-CRV-012", "marca": "CeraVe", "linea": "Skincare", "categoria": "Hidratantes & Cremas", "tamano": "14.2 g", "tono": "", "fecha_vencimiento": "", "precio_costo": 509.12, "porcentaje_ganancia": 88.95, "precio_venta": 962.0, "precio_final": 865.8, "descuento": 10.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p09_03_eye_repair_cream.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Crema para el contorno de ojos con ceramidas, ácido hialurónico y niacinamida que hidrata, reduce ojeras e hinchazón, y ayuda a restaurar la barrera protectora de la piel.", "beneficios": "Reduce ojeras e hinchazón · Hidrata contorno · Restaura barrera", "ingredientes": "3 Ceramidas Esenciales, Ácido Hialurónico, Niacinamida"},
  {"id": 28, "nombre": "CeraVe Daily Moisturizing Lotion", "sku": "SKN-CRV-013", "marca": "CeraVe", "linea": "Skincare", "categoria": "Hidratantes & Cremas", "tamano": "12 oz", "tono": "", "fecha_vencimiento": "", "precio_costo": 488.18, "porcentaje_ganancia": 89.48, "precio_venta": 925.0, "precio_final": 925.0, "descuento": 0.0, "stock": 5, "stock_fisico": 2, "stock_online": 3, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p10_01_daily_moisturizing_lotion.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Hidratación ligera y duradera con ceramidas y ácido hialurónico. Ideal para piel sensible, uso diario en rostro y cuerpo.", "beneficios": "Hidratación ligera 24h · Apto rostro y cuerpo · Piel sensible", "ingredientes": "3 Ceramidas Esenciales, Ácido Hialurónico"},
  {"id": 29, "nombre": "CeraVe Moisturizing Cream", "sku": "SKN-CRV-014", "marca": "CeraVe", "linea": "Skincare", "categoria": "Hidratantes & Cremas", "tamano": "19 oz", "tono": "", "fecha_vencimiento": "", "precio_costo": 592.74, "porcentaje_ganancia": 99.75, "precio_venta": 1184.0, "precio_final": 1065.6, "descuento": 10.0, "stock": 3, "stock_fisico": 1, "stock_online": 2, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p10_02_moisturizing_cream.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Crema hidratante con ceramidas y ácido hialurónico que hidrata profundamente, fortalece la barrera de la piel y ayuda a aliviar la resequedad.", "beneficios": "Hidratación profunda · Alivia resequedad · Fortalece barrera cutánea", "ingredientes": "3 Ceramidas Esenciales, Ácido Hialurónico"},
  {"id": 30, "nombre": "CeraVe AM Facial Moisturizing Lotion with SPF 30", "sku": "SKN-CRV-015", "marca": "CeraVe", "linea": "Skincare", "categoria": "Hidratantes & Cremas", "tamano": "89 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 528.36, "porcentaje_ganancia": 61.06, "precio_venta": 851.0, "precio_final": 851.0, "descuento": 0.0, "stock": 3, "stock_fisico": 1, "stock_online": 2, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p10_03_am_lotion_spf30.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Loción facial hidratante con SPF 30 que protege del sol, hidrata durante todo el día y ayuda a fortalecer la barrera natural de la piel.", "beneficios": "Hidratación de día · Protección solar SPF 30 · No comedogénica", "ingredientes": "Filtros SPF 30, 3 Ceramidas Esenciales, Niacinamida, Ácido Hialurónico"},
  {"id": 31, "nombre": "CeraVe PM Facial Moisturizing Lotion", "sku": "SKN-CRV-016", "marca": "CeraVe", "linea": "Skincare", "categoria": "Hidratantes & Cremas", "tamano": "89 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 553.89, "porcentaje_ganancia": 53.64, "precio_venta": 851.0, "precio_final": 765.9, "descuento": 10.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p11_01_pm_lotion.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Loción facial de noche con ceramidas, niacinamida y ácido hialurónico que hidrata, calma y ayuda a reparar la barrera de la piel.", "beneficios": "Hidratación nocturna · Calma la piel · Repara barrera cutánea", "ingredientes": "3 Ceramidas Esenciales, Niacinamida, Ácido Hialurónico"},
  {"id": 32, "nombre": "CeraVe Renewing SA Cleanser (16 oz)", "sku": "SKN-CRV-017", "marca": "CeraVe", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "16 oz", "tono": "", "fecha_vencimiento": "", "precio_costo": 554.63, "porcentaje_ganancia": 93.46, "precio_venta": 1073.0, "precio_final": 1073.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_crv_017_16oz.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Limpiador con ácido salicílico que exfolia suavemente, limpia los poros y mejora la textura de la piel sin alterar la barrera cutánea.", "beneficios": "Exfoliación suave diaria · Mejora textura · Sin fragancia", "ingredientes": "Ácido Salicílico, 3 Ceramidas Esenciales, Ácido Hialurónico, Niacinamida"},
  {"id": 33, "nombre": "CeraVe Renewing SA Cleanser (8 oz)", "sku": "SKN-CRV-018", "marca": "CeraVe", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "8 oz", "tono": "", "fecha_vencimiento": "", "precio_costo": 457.69, "porcentaje_ganancia": 85.93, "precio_venta": 851.0, "precio_final": 851.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_crv_018_8oz.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Limpiador con ácido salicílico que exfolia suavemente, limpia los poros y mejora la textura de la piel sin alterar la barrera cutánea.", "beneficios": "Exfoliación suave diaria · Mejora textura · Sin fragancia", "ingredientes": "Ácido Salicílico, 3 Ceramidas Esenciales, Ácido Hialurónico, Niacinamida"},
  {"id": 34, "nombre": "CeraVe Hydrating Facial Cleanser (16 oz)", "sku": "SKN-CRV-019", "marca": "CeraVe", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "16 oz", "tono": "", "fecha_vencimiento": "", "precio_costo": 526.88, "porcentaje_ganancia": 103.65, "precio_venta": 1073.0, "precio_final": 1073.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_crv_019_16oz.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Limpiador hidratante con ceramidas y ácido hialurónico que limpia suavemente mientras mantiene la hidratación y protege la barrera de la piel.", "beneficios": "Limpieza sin resecar · Piel normal a seca · Protege barrera", "ingredientes": "3 Ceramidas Esenciales, Ácido Hialurónico"},
  {"id": 35, "nombre": "CeraVe Hydrating Facial Cleanser (12 oz)", "sku": "SKN-CRV-020", "marca": "CeraVe", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "12 oz", "tono": "", "fecha_vencimiento": "", "precio_costo": 549.71, "porcentaje_ganancia": 75.0, "precio_venta": 962.0, "precio_final": 962.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_crv_020_12oz.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Limpiador hidratante con ceramidas y ácido hialurónico que limpia suavemente mientras mantiene la hidratación y protege la barrera de la piel.", "beneficios": "Limpieza sin resecar · Piel normal a seca · Protege barrera", "ingredientes": "3 Ceramidas Esenciales, Ácido Hialurónico"},
  {"id": 36, "nombre": "Neutrogena Hydro Boost City Shield SPF 25", "sku": "SKN-NTG-001", "marca": "Neutrogena", "linea": "Skincare", "categoria": "Hidratantes & Cremas", "tamano": "1.7 oz", "tono": "", "fecha_vencimiento": "", "precio_costo": 738.89, "porcentaje_ganancia": 40.21, "precio_venta": 1036.0, "precio_final": 1036.0, "descuento": 0.0, "stock": 4, "stock_fisico": 4, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p12_01_hydro_boost_spf25.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Gel hidratante con SPF 25 que hidrata, protege del sol y ayuda a mantener la piel fresca y saludable durante el día.", "beneficios": "Hidratación en gel · Protección SPF 25 · Piel fresca todo el día", "ingredientes": "Ácido Hialurónico, Antioxidantes, Filtros SPF 25"},
  {"id": 37, "nombre": "Neutrogena Ultra Sheer Dry-Touch Sunscreen SPF 70", "sku": "SKN-NTG-002", "marca": "Neutrogena", "linea": "Skincare", "categoria": "Protectores Solares", "tamano": "88 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 365.56, "porcentaje_ganancia": 82.19, "precio_venta": 666.0, "precio_final": 666.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p12_02_ultra_sheer_spf70.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Protector solar de amplio espectro SPF 70 con acabado seco y ligero que protege contra los rayos UVA/UVB sin dejar sensación grasosa.", "beneficios": "SPF 70 amplio espectro · Acabado seco Dry-Touch · Sin grasa", "ingredientes": "Helioplex Broad Spectrum UVA/UVB"},
  {"id": 38, "nombre": "Cetaphil Daily Facial Cleanser (20 oz)", "sku": "SKN-CTP-001", "marca": "Cetaphil", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "20 oz", "tono": "", "fecha_vencimiento": "", "precio_costo": 475.45, "porcentaje_ganancia": 125.68, "precio_venta": 1073.0, "precio_final": 1073.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_ctp_001_20oz.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Limpiador facial suave sin fragancia para piel normal a grasa. Elimina impurezas y exceso de grasa sin resecar, dejando la piel fresca y equilibrada.", "beneficios": "Piel normal a grasa · Sin fragancia · Limpieza equilibrada", "ingredientes": "Niacinamida, Pantenol, Glicerina hidratante"},
  {"id": 39, "nombre": "Cetaphil Daily Facial Cleanser (16 oz)", "sku": "SKN-CTP-002", "marca": "Cetaphil", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "16 oz", "tono": "", "fecha_vencimiento": "", "precio_costo": 418.84, "porcentaje_ganancia": 129.68, "precio_venta": 962.0, "precio_final": 962.0, "descuento": 0.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_ctp_002_16oz.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Limpiador facial suave sin fragancia para piel normal a grasa. Elimina impurezas y exceso de grasa sin resecar, dejando la piel fresca y equilibrada.", "beneficios": "Piel normal a grasa · Sin fragancia · Limpieza equilibrada", "ingredientes": "Niacinamida, Pantenol, Glicerina hidratante"},
  {"id": 40, "nombre": "Eucerin Sun Oil Control FPS 50+ Sin Color", "sku": "SKN-EUC-001", "marca": "Eucerin", "linea": "Skincare", "categoria": "Protectores Solares", "tamano": "50 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 495.09, "porcentaje_ganancia": 71.89, "precio_venta": 851.0, "precio_final": 851.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": true, "activo": true, "imagen_url": "/img/productos/p13_01_eucerin_oil_control.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Protector solar facial para piel grasa o con acné. Textura gel-crema ligera, toque seco y efecto mate hasta 8 h. Oil-free, no comedogénico y resistente al agua.", "beneficios": "Toque seco mate 8h · Oil-free no comedogénico · Resistente al agua", "ingredientes": "L-Carnitina, Licochalcona A, Ácido Glicirretínico, Filtros FPS 50+"},
  {"id": 41, "nombre": "Eucerin Sun Oil Control FPS 50+ Con Color", "sku": "SKN-EUC-002", "marca": "Eucerin", "linea": "Skincare", "categoria": "Protectores Solares", "tamano": "50 ml", "tono": "Claro, Medio", "fecha_vencimiento": "", "precio_costo": 486.29, "porcentaje_ganancia": 75.0, "precio_venta": 851.0, "precio_final": 851.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p13_02_eucerin_oil_control_color.jpg", "imagenes_tonos": {"Claro": "/img/productos/tonos/p13_02_eucerin_oil_control_color__claro.jpg", "Medio": "/img/productos/tonos/p13_02_eucerin_oil_control_color__medio.jpg"}, "stock_tonos": {"Claro": {"fisico": 0, "online": 0, "stock": 0}, "Medio": {"fisico": 0, "online": 0, "stock": 0}}, "descripcion": "Protector solar facial con color para piel grasa o con acné. Alta protección UVA/UVB, efecto mate hasta 12 h y control de brillo. Unifica el tono y es no comedogénico.", "beneficios": "Efecto mate 12h · Unifica el tono · No comedogénico", "ingredientes": "Pigmentos minerales de color, L-Carnitina, Licochalcona A, FPS 50+"},
  {"id": 42, "nombre": "Eucerin Photoaging Control Fluid FPS 50+", "sku": "SKN-EUC-003", "marca": "Eucerin", "linea": "Skincare", "categoria": "Protectores Solares", "tamano": "50 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 524.29, "porcentaje_ganancia": 62.31, "precio_venta": 851.0, "precio_final": 851.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p13_03_eucerin_photoaging.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Protector solar facial ligero que protege contra UVA/UVB y luz visible HEVIS. Ayuda a reducir arrugas y reparar la piel, ideal para piel sensible.", "beneficios": "Protección UVA/UVB + HEVIS · Reduce arrugas · Apto piel sensible", "ingredientes": "Ácido Hialurónico, Licochalcona A, Ácido Glicirretínico"},
  {"id": 43, "nombre": "Eucerin Pigment Control Fluid FPS 50+", "sku": "SKN-EUC-004", "marca": "Eucerin", "linea": "Skincare", "categoria": "Protectores Solares", "tamano": "50 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 566.84, "porcentaje_ganancia": 50.13, "precio_venta": 851.0, "precio_final": 851.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p14_01_eucerin_pigment_control.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Protector solar facial que ayuda a reducir manchas oscuras y previene su reaparición. Con Thiamidol, Licochalcona A y ácido glicirretínico. Ligero y apto para piel sensible.", "beneficios": "Reduce manchas oscuras · Previene reaparición · Apto piel sensible", "ingredientes": "Thiamidol, Licochalcona A, Ácido Glicirretínico, Filtros FPS 50+"},
  {"id": 44, "nombre": "La Roche-Posay Effaclar Purifying Foaming Gel Cleanser", "sku": "SKN-LRP-001", "marca": "La Roche-Posay", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "400 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 924.63, "porcentaje_ganancia": 60.06, "precio_venta": 1480.0, "precio_final": 1258.0, "descuento": 15.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p14_02_lrp_effaclar_gel.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Gel limpiador para piel grasa que elimina impurezas y exceso de grasa, ayudando a mantener los poros limpios sin resecar la piel.", "beneficios": "Purifica poros · Control de sebo · Sin resecar la piel", "ingredientes": "Agua Termal de La Roche-Posay, Zinc PCA, Agentes limpiadores suaves"},
  {"id": 45, "nombre": "La Roche-Posay Toleriane Purifying Foaming Facial Cleanser", "sku": "SKN-LRP-002", "marca": "La Roche-Posay", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "400 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 739.63, "porcentaje_ganancia": 50.08, "precio_venta": 1110.0, "precio_final": 1110.0, "descuento": 0.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p14_03_lrp_toleriane_cleanser.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Limpiador facial para piel normal a grasa que elimina impurezas y exceso de grasa mientras respeta la barrera natural de la piel.", "beneficios": "Piel normal a grasa · Respeta barrera natural · Alta tolerancia", "ingredientes": "Agua Termal Prebiótica, Ceramida-3, Niacinamida, Glicerina"},
  {"id": 46, "nombre": "Bioderma Sensibio Gel Moussant (500 ml)", "sku": "SKN-BDM-001", "marca": "Bioderma", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "500 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 767.38, "porcentaje_ganancia": 59.11, "precio_venta": 1221.0, "precio_final": 1221.0, "descuento": 0.0, "stock": 5, "stock_fisico": 3, "stock_online": 2, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_bdm_001_500ml.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Gel limpiador suave para piel sensible que elimina impurezas, calma la piel y mantiene su hidratación natural sin irritar.", "beneficios": "Apto piel sensible · Calma e hidrata · Limpieza sin irritación", "ingredientes": "Complejo DAF, Coco-Glucósido, Gliceril Oleato"},
  {"id": 47, "nombre": "Bioderma Sensibio Gel Moussant (200 ml)", "sku": "SKN-BDM-002", "marca": "Bioderma", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "200 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 635.4, "porcentaje_ganancia": 57.22, "precio_venta": 999.0, "precio_final": 999.0, "descuento": 0.0, "stock": 13, "stock_fisico": 4, "stock_online": 9, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_bdm_002_200ml.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Gel limpiador suave para piel sensible que elimina impurezas, calma la piel y mantiene su hidratación natural sin irritar.", "beneficios": "Apto piel sensible · Calma e hidrata · Limpieza sin irritación", "ingredientes": "Complejo DAF, Coco-Glucósido, Gliceril Oleato"},
  {"id": 48, "nombre": "Bioderma Sébium Gel Moussant (500 ml)", "sku": "SKN-BDM-003", "marca": "Bioderma", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "500 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 785.88, "porcentaje_ganancia": 55.37, "precio_venta": 1221.0, "precio_final": 1221.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_bdm_003_500ml.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Gel limpiador para piel mixta a grasa que elimina el exceso de grasa, limpia los poros y ayuda a prevenir imperfecciones sin resecar la piel.", "beneficios": "Piel mixta a grasa · Purifica poros · Previene imperfecciones", "ingredientes": "Sulfato de Zinc, Sulfato de Cobre, Complejo DAF"},
  {"id": 49, "nombre": "Bioderma Sébium Gel Moussant (200 ml)", "sku": "SKN-BDM-004", "marca": "Bioderma", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "200 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 628.63, "porcentaje_ganancia": 58.92, "precio_venta": 999.0, "precio_final": 999.0, "descuento": 0.0, "stock": 5, "stock_fisico": 2, "stock_online": 3, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_bdm_004_200ml.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Gel limpiador para piel mixta a grasa que elimina el exceso de grasa, limpia los poros y ayuda a prevenir imperfecciones sin resecar la piel.", "beneficios": "Piel mixta a grasa · Purifica poros · Previene imperfecciones", "ingredientes": "Sulfato de Zinc, Sulfato de Cobre, Complejo DAF"},
  {"id": 50, "nombre": "Bioderma H2O Micellar Water Sébium / Sensibio", "sku": "SKN-BDM-005", "marca": "Bioderma", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "100 ml", "tono": "Sébium (Piel Mixta/Grasa), Sensibio (Piel Sensible)", "fecha_vencimiento": "", "precio_costo": 258.63, "porcentaje_ganancia": 71.67, "precio_venta": 444.0, "precio_final": 399.6, "descuento": 10.0, "stock": 5, "stock_fisico": 1, "stock_online": 4, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p15_03_bioderma_micellar.jpg?v=bdm2", "imagenes_tonos": {"Sébium (Piel Mixta/Grasa)": "/img/productos/tonos/p15_03_bioderma_micellar__sebium_piel_mixta_grasa.jpg?v=bdm2", "Sensibio (Piel Sensible)": "/img/productos/tonos/p15_03_bioderma_micellar__sensibio_piel_sensible.jpg?v=bdm2"}, "stock_tonos": {"Sébium (Piel Mixta/Grasa)": {"fisico": 1, "online": 2, "stock": 3}, "Sensibio (Piel Sensible)": {"fisico": 0, "online": 2, "stock": 2}}, "descripcion": "Agua micelar que limpia, desmaquilla y elimina impurezas. Sébium ideal para piel mixta/grasa; Sensibio para piel sensible.", "beneficios": "Desmaquilla y limpia · Sin enjuague · Apto ojos y rostro", "ingredientes": "Micelas dermatológicas de ésteres de ácidos grasos"},
  {"id": 51, "nombre": "Good Molecules Niacinamide Serum", "sku": "SKN-GDM-001", "marca": "Good Molecules", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "30 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 220.89, "porcentaje_ganancia": 151.26, "precio_venta": 555.0, "precio_final": 555.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p16_01_gm_niacinamide.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Suero ligero con 10% niacinamida que reduce poros, controla grasa y mejora el tono de piel. Ideal para piel grasa y con imperfecciones.", "beneficios": "10% Niacinamida · Minimiza poros · Controla exceso de grasa", "ingredientes": "Niacinamida 10%"},
  {"id": 52, "nombre": "Good Molecules Hyaluronic Acid Serum", "sku": "SKN-GDM-002", "marca": "Good Molecules", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "30 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 220.89, "porcentaje_ganancia": 134.51, "precio_venta": 518.0, "precio_final": 518.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p16_02_gm_hyaluronic.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Suero hidratante ligero con ácido hialurónico que atrae y retiene la humedad, dejando la piel suave y rellena. Ideal para todo tipo de piel.", "beneficios": "Retiene humedad · Piel suave y rellena · Todo tipo de piel", "ingredientes": "Ácido Hialurónico de peso molecular balanceado"},
  {"id": 53, "nombre": "Good Molecules Gentle Retinol Cream", "sku": "SKN-GDM-003", "marca": "Good Molecules", "linea": "Skincare", "categoria": "Hidratantes & Cremas", "tamano": "30 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 296.0, "porcentaje_ganancia": 125.0, "precio_venta": 666.0, "precio_final": 666.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p16_03_gm_retinol_cream.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Crema suave con retinol que ayuda a reducir arrugas y mejorar la textura de la piel, ideal para piel sensible. Estimula la renovación celular sin causar irritación.", "beneficios": "Retinol suave 0.1% · Apto piel sensible · Reduce arrugas sin irritar", "ingredientes": "Retinol 0.1%, Bakuchiol, Aceite de Semilla de Uva"},
  {"id": 54, "nombre": "Good Molecules Discoloration Correcting Serum", "sku": "SKN-GDM-004", "marca": "Good Molecules", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "30 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 442.89, "porcentaje_ganancia": 83.79, "precio_venta": 814.0, "precio_final": 691.9, "descuento": 15.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p17_01_gm_discoloration_serum.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Sérum con ingredientes iluminadores que ayuda a reducir manchas, unificar el tono y mejorar la apariencia de la piel.", "beneficios": "Reduce manchas oscuras · Unifica tono · Fórmula iluminadora", "ingredientes": "Ácido Tranexámico (Cetyl Tranexamate Mesylate), Niacinamida 4%"},
  {"id": 55, "nombre": "Good Molecules Discoloration Correcting Body Treatment", "sku": "SKN-GDM-005", "marca": "Good Molecules", "linea": "Skincare", "categoria": "Hidratantes & Cremas", "tamano": "120 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 555.0, "porcentaje_ganancia": 73.33, "precio_venta": 962.0, "precio_final": 962.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p17_02_gm_discoloration_body.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Tratamiento corporal que ayuda a reducir manchas, mejorar el tono desigual y dejar la piel más uniforme y luminosa.", "beneficios": "Unifica tono corporal · Reduce manchas · Piel luminosa", "ingredientes": "Ácido Tranexámico, Niacinamida, Ácido Salicílico suave"},
  {"id": 56, "nombre": "Good Molecules Pimple Patches", "sku": "SKN-GDM-006", "marca": "Good Molecules", "linea": "Skincare", "categoria": "Mascarillas & Parches", "tamano": "60 uds", "tono": "", "fecha_vencimiento": "", "precio_costo": 294.89, "porcentaje_ganancia": 100.75, "precio_venta": 592.0, "precio_final": 592.0, "descuento": 0.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p17_03_gm_pimple_patches.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Parches hidrocoloides que ayudan a reducir granitos, absorber impurezas y proteger la piel para una recuperación más rápida.", "beneficios": "Absorbe impurezas · Protege granitos · Recuperación rápida", "ingredientes": "Hidrocoloide de grado cosmético"},
  {"id": 57, "nombre": "Good Molecules Hydrating Facial Cleansing Gel", "sku": "SKN-GDM-007", "marca": "Good Molecules", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "200 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 444.0, "porcentaje_ganancia": 83.33, "precio_venta": 814.0, "precio_final": 691.9, "descuento": 15.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p18_01_gm_cleansing_gel.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Gel limpiador suave que elimina impurezas sin resecar, hidratando la piel para dejarla fresca y equilibrada. Ideal para todo tipo de piel.", "beneficios": "Limpieza hidratante · No reseca · Todo tipo de piel", "ingredientes": "Agua de Rosas, Extracto de Piña, Limpiadores suaves sin sulfatos"},
  {"id": 58, "nombre": "Good Molecules Niacinamide Brightening Toner", "sku": "SKN-GDM-008", "marca": "Good Molecules", "linea": "Skincare", "categoria": "Tónicos", "tamano": "120 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 518.0, "porcentaje_ganancia": 85.71, "precio_venta": 962.0, "precio_final": 817.7, "descuento": 15.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p18_02_gm_brightening_toner.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Tónico ligero con niacinamida que ayuda a iluminar la piel, reducir manchas y unificar el tono. Refresca y prepara la piel para el siguiente paso de la rutina.", "beneficios": "Ilumina y unifica tono · Reduce manchas · Prepara la piel", "ingredientes": "Niacinamida, Vitamina C, Arbutina, Extracto de Regaliz"},
  {"id": 59, "nombre": "Good Molecules Yerba Mate Wake Up Eye Gel", "sku": "SKN-GDM-009", "marca": "Good Molecules", "linea": "Skincare", "categoria": "Hidratantes & Cremas", "tamano": "15 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 220.89, "porcentaje_ganancia": 117.76, "precio_venta": 481.0, "precio_final": 481.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p18_03_gm_yerba_mate_eye.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Gel ligero para el contorno de ojos con yerba mate, que ayuda a reducir la hinchazón y refrescar la mirada. Hidratante y energizante, ideal para piel cansada.", "beneficios": "Descongestiona bolsas · Refresca la mirada · Energizante e hidratante", "ingredientes": "Extracto de Yerba Mate, Cafeína, Péptidos, Ácido Hialurónico"},
  {"id": 60, "nombre": "TOCOBO Cotton Soft Sun Stick SPF50+ PA++++", "sku": "SKN-TCB-001", "marca": "TOCOBO", "linea": "Skincare", "categoria": "Protectores Solares", "tamano": "19 g", "tono": "", "fecha_vencimiento": "", "precio_costo": 514.3, "porcentaje_ganancia": 65.47, "precio_venta": 851.0, "precio_final": 851.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p19_01_tocobo_cotton_stick.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Protector solar en barra de textura suave que protege contra los rayos UVA/UVB, controla el brillo y deja un acabado cómodo y sedoso.", "beneficios": "Acabado sedoso mate · Controla el brillo · Fácil reaplicación en barra", "ingredientes": "Extracto de Algodón, Complejo Herb AC, Filtros UVA/UVB"},
  {"id": 61, "nombre": "TOCOBO Bio Watery Sun Cream SPF50+ PA++++", "sku": "SKN-TCB-002", "marca": "TOCOBO", "linea": "Skincare", "categoria": "Protectores Solares", "tamano": "50 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 466.2, "porcentaje_ganancia": 82.54, "precio_venta": 851.0, "precio_final": 851.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p19_02_tocobo_bio_watery.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Protector solar ligero con textura acuosa que hidrata y protege la piel de los rayos UVA/UVB, dejando un acabado fresco y sin sensación pesada.", "beneficios": "Textura acuosa ligera · Hidratante · Sin sensación pesada", "ingredientes": "Ácido Bio-Hialurónico, Extracto de Frijol Mungo, Filtros UVA/UVB"},
  {"id": 62, "nombre": "TOCOBO Cica Cooling Sun Stick SPF50+ PA++++", "sku": "SKN-TCB-003", "marca": "TOCOBO", "linea": "Skincare", "categoria": "Protectores Solares", "tamano": "19 g", "tono": "", "fecha_vencimiento": "", "precio_costo": 375.55, "porcentaje_ganancia": 126.6, "precio_venta": 851.0, "precio_final": 851.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p19_03_tocobo_cica_stick.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Protector solar en barra con centella asiática que refresca, calma e hidrata la piel mientras brinda protección UVA/UVB.", "beneficios": "Efecto refrescante inmediato · Calma piel sensible · Formato barra", "ingredientes": "Centella Asiática fermentada, Ácido Hialurónico, Polvo refrescante"},
  {"id": 63, "nombre": "TOCOBO Cica Calming Sun Serum SPF50+ PA++++", "sku": "SKN-TCB-004", "marca": "TOCOBO", "linea": "Skincare", "categoria": "Protectores Solares", "tamano": "50 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 426.57, "porcentaje_ganancia": 99.5, "precio_venta": 851.0, "precio_final": 851.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p19_04_tocobo_cica_serum.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Sérum protector solar con centella asiática que hidrata, calma la piel y brinda protección UVA/UVB con una textura ligera.", "beneficios": "Textura sérum ultraligera · Calma rojeces · Alta protección UV", "ingredientes": "Centella Asiática fermentada, 10 tipos de Ácido Hialurónico, Aloe"},
  {"id": 64, "nombre": "Beauty of Joseon Matte Sun Stick Mugwort + Camelia", "sku": "SKN-BOJ-001", "marca": "Beauty of Joseon", "linea": "Skincare", "categoria": "Protectores Solares", "tamano": "18 g", "tono": "", "fecha_vencimiento": "", "precio_costo": 463.45, "porcentaje_ganancia": 83.62, "precio_venta": 851.0, "precio_final": 851.0, "descuento": 0.0, "stock": 3, "stock_fisico": 2, "stock_online": 1, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p20_01_boj_matte_stick.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Protector solar en barra con artemisa y camelia que controla el brillo, calma la piel y ofrece protección UVA/UVB con acabado mate y ligero.", "beneficios": "Acabado mate sedoso · Controla sebo · Reaplicable sobre maquillaje", "ingredientes": "Extracto de Artemisa (Mugwort), Extracto de Camelia, Sílice matificante"},
  {"id": 65, "nombre": "Beauty of Joseon Relief Sun Aqua-Fresh SPF50+ PA++++", "sku": "SKN-BOJ-002", "marca": "Beauty of Joseon", "linea": "Skincare", "categoria": "Protectores Solares", "tamano": "50 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 458.36, "porcentaje_ganancia": 77.59, "precio_venta": 814.0, "precio_final": 814.0, "descuento": 0.0, "stock": 4, "stock_fisico": 3, "stock_online": 1, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p20_02_boj_aqua_fresh.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Protector solar ligero con textura acuosa que hidrata la piel y brinda protección UVA/UVB con un acabado fresco y natural.", "beneficios": "Textura acuosa fresca · Cero rastro blanco · Acabado natural", "ingredientes": "Agua de Semilla de Arroz, Pantenol, Filtros UV fotoestables"},
  {"id": 66, "nombre": "Beauty of Joseon Relief Sun Rice + Probiotics SPF50+ PA++++", "sku": "SKN-BOJ-003", "marca": "Beauty of Joseon", "linea": "Skincare", "categoria": "Protectores Solares", "tamano": "50 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 459.14, "porcentaje_ganancia": 77.29, "precio_venta": 814.0, "precio_final": 814.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": true, "activo": true, "imagen_url": "/img/productos/p20_03_boj_rice_probiotics.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Protector solar hidratante con arroz y probióticos que nutre, ilumina y protege la piel de los rayos UVA/UVB con un acabado ligero y natural.", "beneficios": "SPF50+ PA++++ · Nutre e ilumina · Textura crema hidratante ligera", "ingredientes": "Extracto de Arroz 30%, Probióticos de Granos Fermentados, Niacinamida"},
  {"id": 67, "nombre": "COSRX Acne Pimple Master Patch", "sku": "SKN-CSX-001", "marca": "COSRX", "linea": "Skincare", "categoria": "Mascarillas & Parches", "tamano": "24 uds", "tono": "", "fecha_vencimiento": "", "precio_costo": 144.94, "porcentaje_ganancia": 53.17, "precio_venta": 222.0, "precio_final": 222.0, "descuento": 0.0, "stock": 23, "stock_fisico": 14, "stock_online": 9, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p21_01_cosrx_pimple_patch.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Parches hidrocoloide que protegen y ayudan a curar granos rápidamente, absorbiendo impurezas y reduciendo la inflamación sin resecar la piel.", "beneficios": "Cura granos rápido · Absorbe impurezas · Reduce inflamación", "ingredientes": "Hidrocoloide de grado médico"},
  {"id": 68, "nombre": "COSRX Low pH Good Morning Gel Cleanser (150 ml)", "sku": "SKN-CSX-002", "marca": "COSRX", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "150 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 325.83, "porcentaje_ganancia": 115.76, "precio_venta": 703.0, "precio_final": 597.55, "descuento": 15.0, "stock": 2, "stock_fisico": 0, "stock_online": 2, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_csx_002_150ml.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Limpiador facial suave con pH bajo que respeta el equilibrio natural de la piel. Elimina impurezas y exceso de grasa sin resecar, dejando la piel fresca y calmada. Ideal para uso diario.", "beneficios": "pH balanceado suave · Elimina exceso de grasa · Uso diario", "ingredientes": "Aceite de Árbol de Té, Betaine Salicylate (BHA), Extractos botánicos"},
  {"id": 69, "nombre": "COSRX Low pH Good Morning Gel Cleanser (50 ml)", "sku": "SKN-CSX-003", "marca": "COSRX", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "50 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 206.83, "porcentaje_ganancia": 114.67, "precio_venta": 444.0, "precio_final": 377.4, "descuento": 15.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_csx_003_50ml.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Limpiador facial suave con pH bajo que respeta el equilibrio natural de la piel. Elimina impurezas y exceso de grasa sin resecar, dejando la piel fresca y calmada. Ideal para uso diario.", "beneficios": "pH balanceado suave · Tamaño práctico 50 ml · Uso diario", "ingredientes": "Aceite de Árbol de Té, Betaine Salicylate (BHA), Extractos botánicos"},
  {"id": 70, "nombre": "COSRX Centella Water Alcohol-Free Toner", "sku": "SKN-CSX-004", "marca": "COSRX", "linea": "Skincare", "categoria": "Tónicos", "tamano": "150 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 352.24, "porcentaje_ganancia": 89.08, "precio_venta": 666.0, "precio_final": 566.1, "descuento": 15.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p21_03_cosrx_centella_toner.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Tónico suave sin alcohol con extracto de centella asiática. Calma, hidrata y ayuda a fortalecer la barrera cutánea, ideal para piel sensible o irritada.", "beneficios": "Sin alcohol · Calma irritaciones · Fortalece barrera cutánea", "ingredientes": "Agua de Hoja de Centella Asiática, Agua Mineral de Jeju"},
  {"id": 71, "nombre": "COSRX Aloe Soothing Sun Cream SPF50+ PA+++", "sku": "SKN-CSX-005", "marca": "COSRX", "linea": "Skincare", "categoria": "Protectores Solares", "tamano": "50 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 320.41, "porcentaje_ganancia": 84.76, "precio_venta": 592.0, "precio_final": 592.0, "descuento": 0.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p22_01_cosrx_aloe_sun.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Protector solar facial con aloe vera que hidrata y calma la piel mientras ofrece alta protección UVA/UVB. Textura ligera, de rápida absorción y apta para uso diario.", "beneficios": "Hidrata y calma con aloe · Rápida absorción · Uso diario", "ingredientes": "Extracto de Hoja de Aloe Arborescens, Filtros UVA/UVB"},
  {"id": 72, "nombre": "COSRX Advanced Snail 92 All in One Cream", "sku": "SKN-CSX-006", "marca": "COSRX", "linea": "Skincare", "categoria": "Hidratantes & Cremas", "tamano": "100 g", "tono": "", "fecha_vencimiento": "", "precio_costo": 658.78, "porcentaje_ganancia": 40.41, "precio_venta": 925.0, "precio_final": 925.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": true, "activo": true, "imagen_url": "/img/productos/p22_02_cosrx_snail_92.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Crema hidratante con 92% de filtrado de baba de caracol que repara, nutre y mejora la elasticidad de la piel. Textura ligera, no grasa y apta para todo tipo de piel.", "beneficios": "92% mucina de caracol · Repara y nutre · Mejora elasticidad", "ingredientes": "Snail Secretion Filtrate 92%, Hialuronato de Sodio, Alantoína, Pantenol"},
  {"id": 73, "nombre": "COSRX Centella Blemish Cream", "sku": "SKN-CSX-007", "marca": "COSRX", "linea": "Skincare", "categoria": "Hidratantes & Cremas", "tamano": "30 g", "tono": "", "fecha_vencimiento": "", "precio_costo": 468.42, "porcentaje_ganancia": 65.88, "precio_venta": 777.0, "precio_final": 660.45, "descuento": 15.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p22_03_cosrx_centella_blemish.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Crema reparadora con extracto de centella asiática que calma irritaciones, reduce rojeces y ayuda a mejorar la apariencia de marcas e imperfecciones. Ideal para piel sensible o con acné.", "beneficios": "Calma rojeces · Atenúa marcas de acné · Apto piel sensible", "ingredientes": "Agua de Centella Asiática, Óxido de Zinc, Aceite de Árbol de Té"},
  {"id": 74, "nombre": "SKIN1004 Madagascar Centella Light Cleansing Oil", "sku": "SKN-S14-001", "marca": "SKIN1004", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "200 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 366.81, "porcentaje_ganancia": 101.74, "precio_venta": 740.0, "precio_final": 629.0, "descuento": 15.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p23_01_s1004_cleansing_oil.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Aceite limpiador ligero que elimina maquillaje e impurezas sin resecar. Enriquecido con centella asiática, calma y nutre la piel, ideal para piel sensible y seca.", "beneficios": "Doble limpieza suave · Retira maquillaje · Calma y nutre", "ingredientes": "Centella Asiática de Madagascar, Aceites botánicos ligeros"},
  {"id": 75, "nombre": "SKIN1004 Madagascar Centella Ampoule Foam", "sku": "SKN-S14-002", "marca": "SKIN1004", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "125 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 263.58, "porcentaje_ganancia": 124.6, "precio_venta": 592.0, "precio_final": 503.2, "descuento": 15.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p23_02_s1004_ampoule_foam.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Espuma limpiadora suave con extracto de centella asiática que calma, hidrata y purifica la piel, ideal para piel sensible y dañada.", "beneficios": "Espuma suave pH 5 · Purifica sin irritar · Apto piel sensible", "ingredientes": "Centella Asiática de Madagascar, Surfactantes derivados del coco"},
  {"id": 76, "nombre": "SKIN1004 Madagascar Centella Double Cleansing Duo", "sku": "SKN-S14-003", "marca": "SKIN1004", "linea": "Skincare", "categoria": "Sets & Kits", "tamano": "SET (2 pcs)", "tono": "", "fecha_vencimiento": "", "precio_costo": 586.08, "porcentaje_ganancia": 108.33, "precio_venta": 1221.0, "precio_final": 1221.0, "descuento": 0.0, "stock": 6, "stock_fisico": 5, "stock_online": 1, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p23_03_s1004_double_cleansing_duo.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Dúo de limpieza que incluye aceite y espuma para eliminar maquillaje, suciedad y exceso de grasa. Limpia profundamente sin resecar, dejando la piel fresca y equilibrada.", "beneficios": "Doble limpieza coreana completa · Sin resecar · Piel equilibrada", "ingredientes": "Centella Asiática de Madagascar (Cleansing Oil + Ampoule Foam)"},
  {"id": 77, "nombre": "SKIN1004 Madagascar Centella Ampoule (100 ml)", "sku": "SKN-S14-004", "marca": "SKIN1004", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "100 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 419.63, "porcentaje_ganancia": 120.43, "precio_venta": 925.0, "precio_final": 925.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_s14_004_100ml.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Sérum concentrado con extracto de centella asiática que calma, hidrata y ayuda a reparar la piel sensible o irritada, mejorando su textura y salud.", "beneficios": "100% Extracto de Centella · Calma rojeces · Repara barrera cutánea", "ingredientes": "Extracto de Centella Asiática de Madagascar 100%"},
  {"id": 78, "nombre": "SKIN1004 Madagascar Centella Ampoule (55 ml)", "sku": "SKN-S14-005", "marca": "SKIN1004", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "55 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 291.69, "porcentaje_ganancia": 141.01, "precio_venta": 703.0, "precio_final": 597.55, "descuento": 15.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_s14_005_55ml.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Sérum concentrado con extracto de centella asiática que calma, hidrata y ayuda a reparar la piel sensible o irritada, mejorando su textura y salud.", "beneficios": "100% Extracto de Centella · Calma rojeces · Repara barrera cutánea", "ingredientes": "Extracto de Centella Asiática de Madagascar 100%"},
  {"id": 79, "nombre": "SKIN1004 Madagascar Centella Travel Kit", "sku": "SKN-S14-006", "marca": "SKIN1004", "linea": "Skincare", "categoria": "Sets & Kits", "tamano": "KIT (5 pcs)", "tono": "", "fecha_vencimiento": "", "precio_costo": 551.57, "porcentaje_ganancia": 81.12, "precio_venta": 999.0, "precio_final": 999.0, "descuento": 0.0, "stock": 2, "stock_fisico": 0, "stock_online": 2, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p24_02_s1004_centella_travel_kit.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Kit facial de 5 productos con centella asiática que calma, hidrata y ayuda a mantener la piel equilibrada y saludable.", "beneficios": "Rutina completa de 5 pasos · Ideal para viajar o probar · Calma e hidrata", "ingredientes": "Centella Asiática de Madagascar"},
  {"id": 80, "nombre": "SKIN1004 Madagascar Centella Ampoule Kit", "sku": "SKN-S14-007", "marca": "SKIN1004", "linea": "Skincare", "categoria": "Sets & Kits", "tamano": "KIT (4 ampoules)", "tono": "", "fecha_vencimiento": "", "precio_costo": 671.18, "porcentaje_ganancia": 87.43, "precio_venta": 1258.0, "precio_final": 1006.4, "descuento": 20.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p24_03_s1004_ampoule_kit.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Kit con 4 ampoules a base de centella asiática que calman, hidratan y reparan la piel sensible, mejorando su salud y apariencia.", "beneficios": "4 tratamientos concentrados · Calma, ilumina y minimiza poros · Ideal regalo", "ingredientes": "Centella Asiática, Niacinamida, Péptidos, Extracto de Árbol de Té"},
  {"id": 81, "nombre": "SKIN1004 Madagascar Centella Air-Fit Suncream Light SPF30", "sku": "SKN-S14-008", "marca": "SKIN1004", "linea": "Skincare", "categoria": "Protectores Solares", "tamano": "50 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 307.84, "porcentaje_ganancia": 92.31, "precio_venta": 592.0, "precio_final": 592.0, "descuento": 0.0, "stock": 3, "stock_fisico": 1, "stock_online": 2, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p25_01_s1004_airfit_spf30.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Protector solar ligero con Centella Asiática que ayuda a proteger la piel de los rayos UV mientras la calma e hidrata. Su textura cómoda y de acabado natural es ideal para uso diario.", "beneficios": "Filtro mineral suave SPF30 · Calma piel sensible · Acabado natural", "ingredientes": "Centella Asiática de Madagascar, Óxido de Zinc"},
  {"id": 82, "nombre": "SKIN1004 Tone Brightening Tone-Up Sunscreen SPF50+ PA++++", "sku": "SKN-S14-009", "marca": "SKIN1004", "linea": "Skincare", "categoria": "Protectores Solares", "tamano": "50 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 342.99, "porcentaje_ganancia": 72.6, "precio_venta": 592.0, "precio_final": 592.0, "descuento": 0.0, "stock": 3, "stock_fisico": 1, "stock_online": 2, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p25_02_s1004_tone_up_sun.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Protector solar con efecto tone-up que ilumina y unifica visualmente el tono de la piel, mientras brinda alta protección UVA/UVB. Su fórmula ayuda a dejar un acabado fresco y luminoso.", "beneficios": "Efecto tone-up iluminador · Unifica el tono · Alta protección UVA/UVB", "ingredientes": "MadeWhite, Centella Asiática, Niacinamida, Ácido Tranexámico"},
  {"id": 83, "nombre": "SKIN1004 Tone Brightening Capsule Ampoule (100 ml)", "sku": "SKN-S14-010", "marca": "SKIN1004", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "100 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 410.53, "porcentaje_ganancia": 125.32, "precio_venta": 925.0, "precio_final": 925.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_s14_010_100ml.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Sérum iluminador con cápsulas activas que ayudan a reducir manchas, unificar el tono y aportar luminosidad, dejando la piel más radiante y uniforme.", "beneficios": "Cápsulas iluminadoras MadeWhite · Reduce manchas · Piel radiante", "ingredientes": "MadeWhite, Niacinamida 4%, Ácido Tranexámico 2%, Centella Asiática"},
  {"id": 84, "nombre": "SKIN1004 Tone Brightening Capsule Ampoule (50 ml)", "sku": "SKN-S14-011", "marca": "SKIN1004", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "50 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 287.58, "porcentaje_ganancia": 144.45, "precio_venta": 703.0, "precio_final": 597.55, "descuento": 15.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_s14_011_50ml.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Sérum iluminador con cápsulas activas que ayudan a reducir manchas, unificar el tono y aportar luminosidad, dejando la piel más radiante y uniforme.", "beneficios": "Cápsulas iluminadoras MadeWhite · Reduce manchas · Piel radiante", "ingredientes": "MadeWhite, Niacinamida 4%, Ácido Tranexámico 2%, Centella Asiática"},
  {"id": 85, "nombre": "SKIN1004 Hyalu-Cica Water-Fit Sun Serum Twin Pack", "sku": "SKN-S14-012", "marca": "SKIN1004", "linea": "Skincare", "categoria": "Sets & Kits", "tamano": "Pack 2u × 50 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 542.79, "porcentaje_ganancia": 104.5, "precio_venta": 1110.0, "precio_final": 943.5, "descuento": 15.0, "stock": 3, "stock_fisico": 3, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p26_02_s1004_hyalucica_twin.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Protector solar en formato dúo con ácido hialurónico y centella asiática que hidrata, calma y protege la piel con una textura ligera y fresca.", "beneficios": "Pack ahorro 2 unidades · Textura sérum acuosa · Cero white-cast", "ingredientes": "Complejo Hyalu-Cica, Ácido Hialurónico, Centella Asiática"},
  {"id": 86, "nombre": "SKIN1004 Hyalu-Cica Water-Fit Sun Serum SPF50+ PA++++ (100 ml)", "sku": "SKN-S14-013", "marca": "SKIN1004", "linea": "Skincare", "categoria": "Protectores Solares", "tamano": "100 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 557.22, "porcentaje_ganancia": 85.92, "precio_venta": 1036.0, "precio_final": 1036.0, "descuento": 0.0, "stock": 2, "stock_fisico": 0, "stock_online": 2, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_s14_013_100ml.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Protector solar ligero con ácido hialurónico y centella asiática que hidrata, calma y protege la piel de los rayos UVA/UVB con acabado fresco.", "beneficios": "Formato grande 100 ml · Textura sérum hidratante · SPF50+ PA++++", "ingredientes": "Complejo Hyalu-Cica, Ácido Hialurónico, Centella Asiática"},
  {"id": 87, "nombre": "SKIN1004 Hyalu-Cica Water-Fit Sun Serum SPF50+ PA++++ (50 ml)", "sku": "SKN-S14-014", "marca": "SKIN1004", "linea": "Skincare", "categoria": "Protectores Solares", "tamano": "50 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 284.64, "porcentaje_ganancia": 107.98, "precio_venta": 592.0, "precio_final": 592.0, "descuento": 0.0, "stock": 4, "stock_fisico": 4, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": true, "activo": true, "imagen_url": "/img/productos/tamanos/skn_s14_014_50ml.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Protector solar ligero con ácido hialurónico y centella asiática que hidrata, calma y protege la piel de los rayos UVA/UVB con acabado fresco.", "beneficios": "Textura sérum hidratante · Calma rojeces · SPF50+ PA++++", "ingredientes": "Complejo Hyalu-Cica, Ácido Hialurónico, Centella Asiática"},
  {"id": 88, "nombre": "SKIN1004 Hyalu-Cica Travel Kit", "sku": "SKN-S14-015", "marca": "SKIN1004", "linea": "Skincare", "categoria": "Sets & Kits", "tamano": "KIT (4 pcs)", "tono": "", "fecha_vencimiento": "", "precio_costo": 669.44, "porcentaje_ganancia": 49.23, "precio_venta": 999.0, "precio_final": 999.0, "descuento": 0.0, "stock": 3, "stock_fisico": 2, "stock_online": 1, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p27_01_s1004_hyalucica_travel_kit.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Kit facial con 4 productos que hidratan, calman y ayudan a fortalecer la barrera de la piel con centella asiática y ácido hialurónico.", "beneficios": "Hidratación profunda 4 pasos · Fortalece barrera · Formato viaje", "ingredientes": "Complejo Hyalu-Cica, Ácido Hialurónico, Centella Asiática"},
  {"id": 89, "nombre": "SKIN1004 Poremizing Travel Kit", "sku": "SKN-S14-016", "marca": "SKIN1004", "linea": "Skincare", "categoria": "Sets & Kits", "tamano": "KIT (4 pcs)", "tono": "", "fecha_vencimiento": "", "precio_costo": 586.08, "porcentaje_ganancia": 70.45, "precio_venta": 999.0, "precio_final": 999.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p27_02_s1004_poremizing_travel_kit.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Kit facial con 4 productos que ayudan a controlar el exceso de grasa, minimizar la apariencia de poros y equilibrar la piel con centella asiática.", "beneficios": "Control de poros y grasa · 4 pasos completos · Piel equilibrada", "ingredientes": "Sal Rosa del Himalaya, Centella Asiática, Péptidos"},
  {"id": 90, "nombre": "SKIN1004 Poremizing Fresh Ampoule", "sku": "SKN-S14-017", "marca": "SKIN1004", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "100 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 349.2, "porcentaje_ganancia": 122.51, "precio_venta": 777.0, "precio_final": 777.0, "descuento": 0.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p27_03_s1004_poremizing_ampoule.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Sérum refrescante que ayuda a minimizar la apariencia de poros, equilibrar la grasa y dejar la piel suave y purificada.", "beneficios": "Minimiza poros visibles · Equilibra grasa · Textura acuosa fresca", "ingredientes": "Sal Rosa del Himalaya, Complejo de 9 Péptidos, Centella Asiática"},
  {"id": 91, "nombre": "SKIN1004 Poremizing Light Gel Cream", "sku": "SKN-S14-018", "marca": "SKIN1004", "linea": "Skincare", "categoria": "Hidratantes & Cremas", "tamano": "75 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 335.96, "porcentaje_ganancia": 98.24, "precio_venta": 666.0, "precio_final": 666.0, "descuento": 0.0, "stock": 3, "stock_fisico": 1, "stock_online": 2, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p28_01_s1004_poremizing_gel_cream.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Gel hidratante ligero con centella asiática que ayuda a controlar el brillo, minimizar la apariencia de poros y mantener la piel fresca.", "beneficios": "Gel ligero sin grasa · Controla brillo · Minimiza poros", "ingredientes": "Sal Rosa del Himalaya, Centella Asiática, Extracto de Ciprés"},
  {"id": 92, "nombre": "SKIN1004 Poremizing Quick Clay Stick Mask", "sku": "SKN-S14-019", "marca": "SKIN1004", "linea": "Skincare", "categoria": "Mascarillas & Parches", "tamano": "27 g", "tono": "", "fecha_vencimiento": "", "precio_costo": 322.53, "porcentaje_ganancia": 129.44, "precio_venta": 740.0, "precio_final": 740.0, "descuento": 0.0, "stock": 1, "stock_fisico": 0, "stock_online": 1, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p28_02_s1004_clay_stick_mask.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Mascarilla en barra con arcilla que limpia profundamente, minimiza poros y controla el exceso de grasa, dejando la piel fresca y suave.", "beneficios": "Limpieza profunda de poros · Aplicación en barra sin ensuciar · Controla sebo", "ingredientes": "5 tipos de Arcilla, Polvo de Frijol Rojo, Centella Asiática"},
  {"id": 93, "nombre": "SKIN1004 Poremizing Velvet Finish Sunscreen SPF50+ PA++++", "sku": "SKN-S14-020", "marca": "SKIN1004", "linea": "Skincare", "categoria": "Protectores Solares", "tamano": "50 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 376.81, "porcentaje_ganancia": 96.39, "precio_venta": 740.0, "precio_final": 740.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p28_03_s1004_velvet_sunscreen.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Protector solar con centella asiática que controla el brillo, ayuda a disimular poros y deja un acabado aterciopelado y mate.", "beneficios": "Acabado mate aterciopelado · Disimula poros · Controla brillo", "ingredientes": "Centella Asiática, Sal Rosa del Himalaya, Polvos matificantes"},
  {"id": 94, "nombre": "SKIN1004 Tea-Trica Relief Ampoule", "sku": "SKN-S14-021", "marca": "SKIN1004", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "100 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 431.37, "porcentaje_ganancia": 114.43, "precio_venta": 925.0, "precio_final": 925.0, "descuento": 0.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p29_01_s1004_teatrica_ampoule.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Sérum con centella asiática y activos calmantes que ayuda a controlar imperfecciones, reducir rojeces y equilibrar la piel.", "beneficios": "Calma piel con brotes · Reduce rojeces · No comedogénico", "ingredientes": "Complejo Pino-Árbol de Té, Centella Asiática de Madagascar"},
  {"id": 95, "nombre": "SKIN1004 Probio-Cica Bakuchiol Eye Cream", "sku": "SKN-S14-022", "marca": "SKIN1004", "linea": "Skincare", "categoria": "Hidratantes & Cremas", "tamano": "20 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 314.13, "porcentaje_ganancia": 112.01, "precio_venta": 666.0, "precio_final": 666.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p29_02_s1004_probiocica_eye.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Crema de ojos con bakuchiol y centella asiática que ayuda a reducir líneas finas, hidratar y mejorar la apariencia del contorno de ojos.", "beneficios": "Suaviza líneas finas · Retinol vegetal sin irritar · Hidrata contorno", "ingredientes": "Bakuchiol, Centella Asiática Fermentada, Ceramidas"},
  {"id": 96, "nombre": "K-SECRET SEOUL 1988 Eye Cream Retinal Liposome 4%", "sku": "SKN-KSC-001", "marca": "K-SECRET", "linea": "Skincare", "categoria": "Hidratantes & Cremas", "tamano": "20 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 451.91, "porcentaje_ganancia": 80.12, "precio_venta": 814.0, "precio_final": 814.0, "descuento": 0.0, "stock": 3, "stock_fisico": 3, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p29_03_ksecret_eye_retinal.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Crema de ojos con retinal y extracto de frijol fermentado que ayuda a reducir líneas finas, mejorar la firmeza e iluminar el contorno de ojos.", "beneficios": "Retinal liposomal 4% · Mejora firmeza · Ilumina contorno de ojos", "ingredientes": "Retinal Liposome 4%, Extracto de Frijol Fermentado, Bakuchiol, Vitamina C"},
  {"id": 97, "nombre": "Elizavecca Witch Piggy Hell Pore Blemish Spot Patch", "sku": "SKN-ELZ-001", "marca": "Elizavecca", "linea": "Skincare", "categoria": "Mascarillas & Parches", "tamano": "44 uds", "tono": "", "fecha_vencimiento": "", "precio_costo": 208.88, "porcentaje_ganancia": 77.14, "precio_venta": 370.0, "precio_final": 370.0, "descuento": 0.0, "stock": 5, "stock_fisico": 5, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p30_01_elizavecca_spot_patch.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Parches transparentes que protegen granos y aceleran su curación, absorbiendo impurezas y reduciendo la inflamación de forma discreta.", "beneficios": "44 parches discretos · Acelera curación · Absorbe impurezas", "ingredientes": "Hidrocoloide transparente"},
  {"id": 98, "nombre": "celimax The Real Noni Acne Bubble Cleanser", "sku": "SKN-CLX-001", "marca": "celimax", "linea": "Skincare", "categoria": "Limpiadores", "tamano": "155 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 534.65, "porcentaje_ganancia": 38.41, "precio_venta": 740.0, "precio_final": 629.0, "descuento": 15.0, "stock": 4, "stock_fisico": 2, "stock_online": 2, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p30_02_celimax_noni_cleanser.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Limpiador facial espumoso con extracto de noni que elimina impurezas, hidrata y revitaliza la piel, dejando una sensación fresca y limpia.", "beneficios": "Espuma suave con noni · Revitaliza e hidrata · Limpieza profunda", "ingredientes": "Extracto de Fruta de Noni, Ácido Salicílico suave"},
  {"id": 99, "nombre": "celimax The Real Noni Energy Ampoule", "sku": "SKN-CLX-002", "marca": "celimax", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "30 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 606.8, "porcentaje_ganancia": 52.44, "precio_venta": 925.0, "precio_final": 740.0, "descuento": 20.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p30_03_celimax_noni_ampoule.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Ampoule con 71.77% de extracto de noni, rica en nutrientes que hidratan, calman y mejoran la elasticidad de la piel, aportando un brillo saludable y uniforme.", "beneficios": "71.77% extracto de noni · Calma y nutre · Brillo saludable", "ingredientes": "Extracto de Noni 71.77%, Aceite de Semilla de Noni, Adenosina"},
  {"id": 100, "nombre": "Anua Niacinamide 10% + TXA 4% Dark Spot Correcting Serum", "sku": "SKN-ANU-001", "marca": "Anua", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "30 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 658.6, "porcentaje_ganancia": 57.3, "precio_venta": 1036.0, "precio_final": 880.6, "descuento": 15.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": true, "activo": true, "imagen_url": "/img/productos/p31_01_anua_niacinamide_txa.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Suero concentrado con niacinamida y ácido tranexámico que ayuda a reducir manchas oscuras, unificar el tono y mejorar la luminosidad de la piel.", "beneficios": "Despigmentante potente · Reduce manchas oscuras · Mejora luminosidad", "ingredientes": "Niacinamida 10%, Ácido Tranexámico (TXA) 4%, Arbutina 2%"},
  {"id": 101, "nombre": "Anua Azelaic Acid 10 Hyaluron Redness Soothing Serum", "sku": "SKN-ANU-002", "marca": "Anua", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "30 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 623.52, "porcentaje_ganancia": 66.15, "precio_venta": 1036.0, "precio_final": 1036.0, "descuento": 0.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p31_02_anua_azelaic_10.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Sérum con ácido azelaico al 10% y ácido hialurónico que ayuda a reducir rojeces, calmar la piel y mejorar el tono y textura.", "beneficios": "Ácido Azelaico 10% · Calma rojeces · Hidrata con ácido hialurónico", "ingredientes": "Ácido Azelaico 10%, Ácido Hialurónico, Centella Asiática"},
  {"id": 102, "nombre": "Purito Seoul Mighty Bamboo Panthenol Cream", "sku": "SKN-PRT-001", "marca": "Purito Seoul", "linea": "Skincare", "categoria": "Hidratantes & Cremas", "tamano": "100 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 407.0, "porcentaje_ganancia": 127.27, "precio_venta": 925.0, "precio_final": 786.25, "descuento": 15.0, "stock": 4, "stock_fisico": 3, "stock_online": 1, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p31_03_purito_bamboo_cream.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Crema hidratante con 10% de pantenol y extracto de bambú que refuerza la barrera cutánea y aporta hidratación profunda para una piel saludable y luminosa.", "beneficios": "10% Pantenol reparador · Refuerza barrera · Hidratación profunda", "ingredientes": "Pantenol 10%, Extracto de Bambú de Damyang, Escualano, Niacinamida"},
  {"id": 103, "nombre": "#OOTD Star Spot Patch", "sku": "SKN-OTD-001", "marca": "#OOTD", "linea": "Skincare", "categoria": "Mascarillas & Parches", "tamano": "80 uds", "tono": "", "fecha_vencimiento": "", "precio_costo": 277.13, "porcentaje_ganancia": 140.32, "precio_venta": 666.0, "precio_final": 666.0, "descuento": 0.0, "stock": 4, "stock_fisico": 4, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p32_01_ootd_star_patch.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Parches transparentes que protegen y aceleran la curación de granos, absorbiendo impurezas y reduciendo inflamación de forma discreta y efectiva.", "beneficios": "80 parches estrella · Protege y desinflama · Absorbe impurezas", "ingredientes": "Hidrocoloide, Ácido Salicílico, Árbol de Té"},
  {"id": 104, "nombre": "Dr. Althea 345 Relief Cream", "sku": "SKN-DRA-001", "marca": "Dr. Althea", "linea": "Skincare", "categoria": "Hidratantes & Cremas", "tamano": "50 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 696.3, "porcentaje_ganancia": 54.1, "precio_venta": 1073.0, "precio_final": 1073.0, "descuento": 0.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p32_02_dralthea_345_cream.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Crema nutritiva diseñada para tratar eficazmente la piel postacneica. Contiene una rica mezcla de ingredientes que tratan los problemas de la piel, la calman y la nutren.", "beneficios": "Especial piel post-acné · Calma y nutre · Textura gel-crema ligera", "ingredientes": "Niacinamida, Resveratrol, Pantenol, Extracto de Centella y Hibisco"},
  {"id": 105, "nombre": "medicube Collagen Jelly Cream", "sku": "SKN-MDC-001", "marca": "medicube", "linea": "Skincare", "categoria": "Hidratantes & Cremas", "tamano": "55 g", "tono": "", "fecha_vencimiento": "", "precio_costo": 697.75, "porcentaje_ganancia": 59.08, "precio_venta": 1110.0, "precio_final": 943.5, "descuento": 15.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p32_03_medicube_collagen_jelly.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Hidrata en profundidad y ayuda a mejorar la firmeza y elasticidad de la piel, dejando el rostro suave, luminoso y con un acabado pulido y saludable.", "beneficios": "Efecto glass skin · Mejora firmeza y elasticidad · Hidratación profunda", "ingredientes": "Colágeno Hidrolizado, Niacinamida, Escualano, Elastina"},
  {"id": 106, "nombre": "medicube PDRN Pink Collagen Capsule Cream", "sku": "SKN-MDC-002", "marca": "medicube", "linea": "Skincare", "categoria": "Hidratantes & Cremas", "tamano": "55 g", "tono": "", "fecha_vencimiento": "", "precio_costo": 728.22, "porcentaje_ganancia": 52.43, "precio_venta": 1110.0, "precio_final": 943.5, "descuento": 15.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": true, "activo": true, "imagen_url": "/img/productos/p33_01_medicube_pdrn_capsule.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Hidrata profundamente, mejora la elasticidad y unifica el tono de la piel, reduciendo manchas y dejando un acabado firme, suave y con un brillo juvenil.", "beneficios": "Cápsulas de PDRN y Colágeno · Mejora elasticidad · Brillo juvenil", "ingredientes": "PDRN de Salmón, Colágeno, Niacinamida, Ácido Hialurónico"},
  {"id": 107, "nombre": "medicube TXA Niacinamide Capsule Cream", "sku": "SKN-MDC-003", "marca": "medicube", "linea": "Skincare", "categoria": "Hidratantes & Cremas", "tamano": "55 g", "tono": "", "fecha_vencimiento": "", "precio_costo": 683.02, "porcentaje_ganancia": 62.51, "precio_venta": 1110.0, "precio_final": 943.5, "descuento": 15.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p33_02_medicube_txa_capsule.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Hidrata intensamente mientras ayuda a unificar el tono, reducir manchas y suavizar cicatrices de acné, dejando la piel luminosa y radiante.", "beneficios": "Reduce manchas y marcas · Unifica el tono · Hidratación intensa", "ingredientes": "Ácido Tranexámico (TXA), Niacinamida, Glutatión, Alfa-Arbutina"},
  {"id": 108, "nombre": "medicube Deep Vita C Capsule Cream", "sku": "SKN-MDC-004", "marca": "medicube", "linea": "Skincare", "categoria": "Hidratantes & Cremas", "tamano": "55 g", "tono": "", "fecha_vencimiento": "", "precio_costo": 683.02, "porcentaje_ganancia": 62.51, "precio_venta": 1110.0, "precio_final": 943.5, "descuento": 15.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p33_03_medicube_vitac_capsule.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Crema con vitamina C que ayuda a iluminar la piel, mejorar el tono desigual y aportar hidratación para una apariencia más radiante.", "beneficios": "Cápsulas de Vitamina C · Ilumina piel opaca · Unifica el tono", "ingredientes": "Vitamina C (Agua de Espino Amarillo), Niacinamida, Vitamina E"},
  {"id": 109, "nombre": "medicube PDRN Pink Collagen Volume Multi Balm Stick", "sku": "SKN-MDC-005", "marca": "medicube", "linea": "Skincare", "categoria": "Hidratantes & Cremas", "tamano": "Stick multiuso", "tono": "", "fecha_vencimiento": "", "precio_costo": 671.99, "porcentaje_ganancia": 43.16, "precio_venta": 962.0, "precio_final": 962.0, "descuento": 0.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p34_01_medicube_multi_balm.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Bálsamo multiuso con PDRN y colágeno que hidrata y aporta luminosidad, ayudando a mejorar la apariencia de líneas finas. Ideal para labios, contorno de ojos, frente y cuello.", "beneficios": "Bálsamo glow multiuso · Suaviza líneas finas · Labios, ojos y cuello", "ingredientes": "PDRN de Salmón, Colágeno, Péptidos, Aceites hidratantes"},
  {"id": 110, "nombre": "Biodance Bio-Collagen Real Deep Mask (Unidad)", "sku": "SKN-BDC-001", "marca": "Biodance", "linea": "Skincare", "categoria": "Mascarillas & Parches", "tamano": "1 unidad", "tono": "", "fecha_vencimiento": "", "precio_costo": 144.91, "porcentaje_ganancia": 53.2, "precio_venta": 222.0, "precio_final": 222.0, "descuento": 0.0, "stock": 7, "stock_fisico": 3, "stock_online": 4, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/skn_bdc_001_1ud.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Mascarilla facial hidratante y reafirmante de hidrogel que contiene colágeno para mejorar la elasticidad y nutrición profunda de la piel, dejando un aspecto más firme y radiante.", "beneficios": "Mascarilla de hidrogel overnight · Firmeza y elasticidad · Efecto glass skin", "ingredientes": "Bio-Colágeno de bajo peso molecular, Oligo-Ácido Hialurónico, Galactomyces"},
  {"id": 111, "nombre": "Biodance Bio-Collagen Real Deep Mask (SET x 4 uds)", "sku": "SKN-BDC-002", "marca": "Biodance", "linea": "Skincare", "categoria": "Mascarillas & Parches", "tamano": "SET (4 unidades)", "tono": "", "fecha_vencimiento": "", "precio_costo": 422.86, "porcentaje_ganancia": 75.0, "precio_venta": 740.0, "precio_final": 740.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": true, "activo": true, "imagen_url": "/img/productos/tamanos/skn_bdc_002_set4.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Caja set con 4 mascarillas faciales hidratantes y reafirmantes de bio-colágeno que mejoran la elasticidad y nutrición profunda de la piel para un aspecto firme y radiante.", "beneficios": "Caja de 4 mascarillas · Nutrición intensiva · Efecto glass skin", "ingredientes": "Bio-Colágeno de bajo peso molecular, Oligo-Ácido Hialurónico, Galactomyces"},
  {"id": 112, "nombre": "JUMISO Niacinamide 20% Serum", "sku": "SKN-JMS-001", "marca": "JUMISO", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "30 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 492.99, "porcentaje_ganancia": 80.13, "precio_venta": 888.0, "precio_final": 888.0, "descuento": 0.0, "stock": 3, "stock_fisico": 3, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p34_03_jumiso_niacinamide_20.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Sérum con 20% de niacinamida que ayuda a controlar el exceso de grasa, minimizar poros, mejorar manchas y unificar el tono de la piel.", "beneficios": "Alta concentración 20% Niacinamida · Control de poros y grasa · Atenúa manchas", "ingredientes": "Niacinamida 20%, Centella Asiática, Glutatión"},
  {"id": 113, "nombre": "NYX Fat Oil Lip Drip", "sku": "MKP-NYX-001", "marca": "NYX Professional Makeup", "linea": "Makeup", "categoria": "Labios", "tamano": "", "tono": "02 Missed Call, 03 Supermodel, 04 That’s Chic, 05 Newsfeed, 07 Scrollin, 08 Status Update", "fecha_vencimiento": "", "precio_costo": 283.85, "porcentaje_ganancia": 95.53, "precio_venta": 555.0, "precio_final": 444.0, "descuento": 20.0, "stock": 6, "stock_fisico": 6, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": true, "activo": true, "imagen_url": "/img/productos/p36_01_nyx_fat_oil.jpg", "imagenes_tonos": {"02 Missed Call": "/img/productos/tonos/p36_01_nyx_fat_oil__02_missed_call.jpg", "03 Supermodel": "/img/productos/tonos/p36_01_nyx_fat_oil__03_supermodel.jpg", "04 That’s Chic": "/img/productos/tonos/p36_01_nyx_fat_oil__04_that_s_chic.jpg", "05 Newsfeed": "/img/productos/tonos/p36_01_nyx_fat_oil__05_newsfeed.jpg", "07 Scrollin": "/img/productos/tonos/p36_01_nyx_fat_oil__07_scrollin.jpg", "08 Status Update": "/img/productos/tonos/p36_01_nyx_fat_oil__08_status_update.jpg"}, "stock_tonos": {"02 Missed Call": {"fisico": 0, "online": 0, "stock": 0}, "03 Supermodel": {"fisico": 0, "online": 0, "stock": 0}, "04 That’s Chic": {"fisico": 3, "online": 0, "stock": 3}, "05 Newsfeed": {"fisico": 0, "online": 0, "stock": 0}, "07 Scrollin": {"fisico": 1, "online": 0, "stock": 1}, "08 Status Update": {"fisico": 2, "online": 0, "stock": 2}}, "descripcion": "Aceite labial hidratante con brillo intenso que suaviza los labios, aporta color y deja un acabado jugoso sin sensación pegajosa.", "beneficios": "Brillo espejo intenso · Hidratación 12h · Sin sensación pegajosa", "ingredientes": "Escualano, Aceite de Mora de los Pantanos, Aceite de Frambuesa"},
  {"id": 114, "nombre": "NYX Buttermelt Blush", "sku": "MKP-NYX-002", "marca": "NYX Professional Makeup", "linea": "Makeup", "categoria": "Rostro", "tamano": "", "tono": "U Know Butta, Had Butta, Getting Butta, Feeling Butta", "fecha_vencimiento": "", "precio_costo": 394.71, "porcentaje_ganancia": 115.6, "precio_venta": 851.0, "precio_final": 680.8, "descuento": 20.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p37_01_nyx_buttermelt_blush.jpg", "imagenes_tonos": {"U Know Butta": "/img/productos/tonos/p37_01_nyx_buttermelt_blush__u_know_butta.jpg", "Had Butta": "/img/productos/tonos/p37_01_nyx_buttermelt_blush__had_butta.jpg", "Getting Butta": "/img/productos/tonos/p37_01_nyx_buttermelt_blush__getting_butta.jpg", "Feeling Butta": "/img/productos/tonos/p37_01_nyx_buttermelt_blush__feeling_butta.jpg"}, "stock_tonos": {"U Know Butta": {"fisico": 0, "online": 0, "stock": 0}, "Had Butta": {"fisico": 1, "online": 0, "stock": 1}, "Getting Butta": {"fisico": 0, "online": 0, "stock": 0}, "Feeling Butta": {"fisico": 1, "online": 0, "stock": 1}}, "descripcion": "Rubor en polvo de textura suave y cremosa que aporta color intenso, fácil difuminado y un acabado natural a la piel.", "beneficios": "Textura mantecosa fácil de difuminar · Alta pigmentación · Duración 12h", "ingredientes": "Manteca de Mango, Manteca de Karité, Manteca de Almendra"},
  {"id": 115, "nombre": "NYX Buttermelt Bronzer – All Butta'd Up", "sku": "MKP-NYX-003", "marca": "NYX Professional Makeup", "linea": "Makeup", "categoria": "Rostro", "tamano": "", "tono": "All Butta'd Up", "fecha_vencimiento": "", "precio_costo": 394.71, "porcentaje_ganancia": 115.6, "precio_venta": 851.0, "precio_final": 680.8, "descuento": 20.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p37_02_nyx_buttermelt_bronzer.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Bronceador en polvo de textura suave y cremosa que aporta calidez bronceada, fácil difuminado y un acabado natural de larga duración.", "beneficios": "Efecto bronceado natural · Textura cremosa · Fácil de difuminar", "ingredientes": "Manteca de Mango, Manteca de Karité, Manteca de Almendra"},
  {"id": 116, "nombre": "NYX Epic Ink Waterproof Liquid Eyeliner", "sku": "MKP-NYX-004", "marca": "NYX Professional Makeup", "linea": "Makeup", "categoria": "Cejas & Ojos", "tamano": "", "tono": "", "fecha_vencimiento": "", "precio_costo": 364.08, "porcentaje_ganancia": 82.93, "precio_venta": 666.0, "precio_final": 532.8, "descuento": 20.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p38_01_nyx_epic_ink.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Delineador líquido waterproof de alta precisión con pigmento intenso en una sola pasada. Su pincel flexible permite trazos finos o gruesos de larga duración, ideales para looks sutiles o un cat eye perfecto.", "beneficios": "Resistente al agua · Pincel de alta precisión · Pigmento negro intenso", "ingredientes": "Fórmula líquida waterproof vegana"},
  {"id": 117, "nombre": "NYX The Brow Glue Instant Brow Styler", "sku": "MKP-NYX-005", "marca": "NYX Professional Makeup", "linea": "Makeup", "categoria": "Cejas & Ojos", "tamano": "", "tono": "Transparente", "fecha_vencimiento": "", "precio_costo": 368.89, "porcentaje_ganancia": 50.45, "precio_venta": 555.0, "precio_final": 555.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p38_02_nyx_brow_glue.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Gel fijador para cejas de larga duración que mantiene los vellos en su lugar con un acabado natural, sin residuos ni sensación pegajosa.", "beneficios": "Fijación extrema hasta 16h · Efecto laminado · Sin residuos blancos", "ingredientes": "Fórmula en gel transparente no pegajosa"},
  {"id": 118, "nombre": "Rare Beauty Soft Pinch Liquid Blush Mini", "sku": "MKP-RRE-001", "marca": "Rare Beauty", "linea": "Makeup", "categoria": "Rostro", "tamano": "3.2 ml (Mini)", "tono": "Joy, Hope, Grateful, Happy", "fecha_vencimiento": "", "precio_costo": 633.44, "porcentaje_ganancia": 40.19, "precio_venta": 888.0, "precio_final": 710.4, "descuento": 20.0, "stock": 3, "stock_fisico": 3, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": true, "activo": true, "imagen_url": "/img/productos/p39_01_rare_soft_pinch_mini.jpg", "imagenes_tonos": {"Joy": "/img/productos/tonos/p39_01_rare_soft_pinch_mini__joy.jpg", "Hope": "/img/productos/tonos/p39_01_rare_soft_pinch_mini__hope.jpg", "Grateful": "/img/productos/tonos/p39_01_rare_soft_pinch_mini__grateful.jpg", "Happy": "/img/productos/tonos/p39_01_rare_soft_pinch_mini__happy.jpg"}, "stock_tonos": {"Joy": {"fisico": 0, "online": 0, "stock": 0}, "Hope": {"fisico": 1, "online": 0, "stock": 1}, "Grateful": {"fisico": 1, "online": 0, "stock": 1}, "Happy": {"fisico": 1, "online": 0, "stock": 1}}, "descripcion": "Rubor líquido en tamaño mini de Rare Beauty, que aporta un toque de color fresco y luminoso. Fórmula ligera que se funde fácilmente para un look natural.", "beneficios": "Ultra pigmentado · Se difumina sin esfuerzo · Acabado fresco duradero", "ingredientes": "Mezcla botánica de Loto, Gardenia y Nenúfar Blanco"},
  {"id": 119, "nombre": "e.l.f. Hydrating Camo Concealer", "sku": "MKP-ELF-001", "marca": "e.l.f.", "linea": "Makeup", "categoria": "Rostro", "tamano": "", "tono": "Fair Rose, Fair Warm, Fair Beige, Light Ivory, Light Sand, Light Peach, Light Beige, Medium Sand, Medium Beige, Medium Warm, Medium Golden, Medium Neutral, Tan Neutral", "fecha_vencimiento": "", "precio_costo": 284.22, "porcentaje_ganancia": 69.24, "precio_venta": 481.0, "precio_final": 481.0, "descuento": 0.0, "stock": 38, "stock_fisico": 27, "stock_online": 11, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p40_01_elf_camo_concealer.jpg", "imagenes_tonos": {"Fair Rose": "/img/productos/tonos/p40_01_elf_camo_concealer__fair_rose.jpg", "Fair Warm": "/img/productos/tonos/p40_01_elf_camo_concealer__fair_warm.jpg", "Fair Beige": "/img/productos/tonos/p40_01_elf_camo_concealer__fair_beige.jpg", "Light Ivory": "/img/productos/tonos/p40_01_elf_camo_concealer__light_ivory.jpg", "Light Sand": "/img/productos/tonos/p40_01_elf_camo_concealer__light_sand.jpg", "Light Peach": "/img/productos/tonos/p40_01_elf_camo_concealer__light_peach.jpg", "Light Beige": "/img/productos/tonos/p40_01_elf_camo_concealer__light_beige.jpg", "Medium Sand": "/img/productos/tonos/p40_01_elf_camo_concealer__medium_sand.jpg", "Medium Beige": "/img/productos/tonos/p40_01_elf_camo_concealer__medium_beige.jpg", "Medium Warm": "/img/productos/tonos/p40_01_elf_camo_concealer__medium_warm.jpg", "Medium Golden": "/img/productos/tonos/p40_01_elf_camo_concealer__medium_golden.jpg", "Medium Neutral": "/img/productos/tonos/p40_01_elf_camo_concealer__medium_neutral.jpg", "Tan Neutral": "/img/productos/tonos/p40_01_elf_camo_concealer__tan_neutral.jpg"}, "stock_tonos": {"Fair Rose": {"fisico": 0, "online": 1, "stock": 1}, "Fair Warm": {"fisico": 6, "online": 1, "stock": 7}, "Fair Beige": {"fisico": 1, "online": 0, "stock": 1}, "Light Ivory": {"fisico": 1, "online": 1, "stock": 2}, "Light Sand": {"fisico": 3, "online": 1, "stock": 4}, "Light Peach": {"fisico": 2, "online": 1, "stock": 3}, "Light Beige": {"fisico": 2, "online": 1, "stock": 3}, "Medium Sand": {"fisico": 4, "online": 2, "stock": 6}, "Medium Beige": {"fisico": 1, "online": 2, "stock": 3}, "Medium Warm": {"fisico": 3, "online": 0, "stock": 3}, "Medium Golden": {"fisico": 1, "online": 1, "stock": 2}, "Medium Neutral": {"fisico": 3, "online": 0, "stock": 3}, "Tan Neutral": {"fisico": 0, "online": 0, "stock": 0}}, "descripcion": "Corrector líquido de alta cobertura con acabado satinado, diseñado para cubrir imperfecciones, ojeras y enrojecimientos mientras hidrata la piel.", "beneficios": "Alta cobertura sin cuartearse · Acabado satinado hidratante · 13 tonos", "ingredientes": "Hialuronato de Sodio, Agua de Flor de Rosa"},
  {"id": 120, "nombre": "e.l.f. Camo Liquid Blush", "sku": "MKP-ELF-002", "marca": "e.l.f.", "linea": "Makeup", "categoria": "Rostro", "tamano": "", "tono": "Peach Perfect, Dusty Rosé, Suave Mauve, Coral Crush, Comin’ in hot Pink, Berry Well, Pinky Promise", "fecha_vencimiento": "", "precio_costo": 293.9, "porcentaje_ganancia": 88.84, "precio_venta": 555.0, "precio_final": 555.0, "descuento": 0.0, "stock": 9, "stock_fisico": 9, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": true, "activo": true, "imagen_url": "/img/productos/p42_01_elf_camo_blush.jpg", "imagenes_tonos": {"Peach Perfect": "/img/productos/tonos/p42_01_elf_camo_blush__peach_perfect.jpg", "Dusty Rosé": "/img/productos/tonos/p42_01_elf_camo_blush__dusty_rose.jpg", "Suave Mauve": "/img/productos/tonos/p42_01_elf_camo_blush__suave_mauve.jpg", "Coral Crush": "/img/productos/tonos/p42_01_elf_camo_blush__coral_crush.jpg", "Comin’ in hot Pink": "/img/productos/tonos/p42_01_elf_camo_blush__comin_in_hot_pink.jpg", "Berry Well": "/img/productos/tonos/p42_01_elf_camo_blush__berry_well.jpg", "Pinky Promise": "/img/productos/tonos/p42_01_elf_camo_blush__pinky_promise.jpg"}, "stock_tonos": {"Peach Perfect": {"fisico": 1, "online": 0, "stock": 1}, "Dusty Rosé": {"fisico": 0, "online": 0, "stock": 0}, "Suave Mauve": {"fisico": 2, "online": 0, "stock": 2}, "Coral Crush": {"fisico": 2, "online": 0, "stock": 2}, "Comin’ in hot Pink": {"fisico": 2, "online": 0, "stock": 2}, "Berry Well": {"fisico": 2, "online": 0, "stock": 2}, "Pinky Promise": {"fisico": 0, "online": 0, "stock": 0}}, "descripcion": "Rubor líquido altamente pigmentado, de acabado jugoso y modulable, que hidrata y aporta un aspecto natural y luminoso a las mejillas.", "beneficios": "Alta pigmentación modulable · Acabado jugoso luminoso · Larga duración", "ingredientes": "Fórmula hidratante vegana y cruelty-free"},
  {"id": 121, "nombre": "e.l.f. Halo Glow Liquid Filter", "sku": "MKP-ELF-003", "marca": "e.l.f.", "linea": "Makeup", "categoria": "Rostro", "tamano": "", "tono": "0 Fair, 0.5 Fair, 1 Fair, 2 Fair / Light, 4 Medium Neutral, 5 Medium", "fecha_vencimiento": "", "precio_costo": 500.24, "porcentaje_ganancia": 84.91, "precio_venta": 925.0, "precio_final": 740.0, "descuento": 20.0, "stock": 3, "stock_fisico": 3, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p43_01_elf_halo_glow_filter.jpg", "imagenes_tonos": {"0 Fair": "/img/productos/tonos/p43_01_elf_halo_glow_filter__0_fair.jpg", "0.5 Fair": "/img/productos/tonos/p43_01_elf_halo_glow_filter__0_5_fair.jpg", "1 Fair": "/img/productos/tonos/p43_01_elf_halo_glow_filter__1_fair.jpg", "2 Fair / Light": "/img/productos/tonos/p43_01_elf_halo_glow_filter__2_fair_light.jpg", "4 Medium Neutral": "/img/productos/tonos/p43_01_elf_halo_glow_filter__4_medium_neutral.jpg", "5 Medium": "/img/productos/tonos/p43_01_elf_halo_glow_filter__5_medium.jpg"}, "stock_tonos": {"0 Fair": {"fisico": 0, "online": 0, "stock": 0}, "0.5 Fair": {"fisico": 1, "online": 0, "stock": 1}, "1 Fair": {"fisico": 0, "online": 0, "stock": 0}, "2 Fair / Light": {"fisico": 0, "online": 0, "stock": 0}, "4 Medium Neutral": {"fisico": 0, "online": 0, "stock": 0}, "5 Medium": {"fisico": 2, "online": 0, "stock": 2}}, "descripcion": "Líquido iluminador multifuncional que aporta un acabado radiante y luminoso, difumina imperfecciones y puede usarse solo, bajo la base o como iluminador.", "beneficios": "Efecto filtro radiante · 4 formas de uso · Hidrata y suaviza", "ingredientes": "Escualano, Ácido Hialurónico, Polvos finamente molidos"},
  {"id": 122, "nombre": "e.l.f. Cream Glide Lip Liner", "sku": "MKP-ELF-004", "marca": "e.l.f.", "linea": "Makeup", "categoria": "Labios", "tamano": "", "tono": "Dark Cocoa, Truth or Bare, Spill the tea, Baddest Beige, Mauve Aside", "fecha_vencimiento": "", "precio_costo": 79.46, "porcentaje_ganancia": 225.95, "precio_venta": 259.0, "precio_final": 259.0, "descuento": 0.0, "stock": 21, "stock_fisico": 21, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p44_01_elf_lip_liner.jpg", "imagenes_tonos": {"Dark Cocoa": "/img/productos/tonos/p44_01_elf_lip_liner__dark_cocoa.jpg", "Truth or Bare": "/img/productos/tonos/p44_01_elf_lip_liner__truth_or_bare.jpg", "Spill the tea": "/img/productos/tonos/p44_01_elf_lip_liner__spill_the_tea.jpg", "Baddest Beige": "/img/productos/tonos/p44_01_elf_lip_liner__baddest_beige.jpg", "Mauve Aside": "/img/productos/tonos/p44_01_elf_lip_liner__mauve_aside.jpg"}, "stock_tonos": {"Dark Cocoa": {"fisico": 4, "online": 0, "stock": 4}, "Truth or Bare": {"fisico": 6, "online": 0, "stock": 6}, "Spill the tea": {"fisico": 6, "online": 0, "stock": 6}, "Baddest Beige": {"fisico": 2, "online": 0, "stock": 2}, "Mauve Aside": {"fisico": 3, "online": 0, "stock": 3}}, "descripcion": "Delineador cremoso, pigmentado y de acabado semi-mate que define y rellena los labios con facilidad, ofreciendo un acabado preciso y duradero.", "beneficios": "Textura ultra cremosa · Acabado semi-mate · Define y rellena", "ingredientes": "Fórmula vegana de deslizamiento suave"},
  {"id": 123, "nombre": "e.l.f. Glow Reviver Lip Oil", "sku": "MKP-ELF-005", "marca": "e.l.f.", "linea": "Makeup", "categoria": "Labios", "tamano": "", "tono": "Pink Quartz, Red Delicious, Honey Talks, Rose Envy, Jam Session", "fecha_vencimiento": "", "precio_costo": 332.8, "porcentaje_ganancia": 77.88, "precio_venta": 592.0, "precio_final": 532.8, "descuento": 10.0, "stock": 11, "stock_fisico": 10, "stock_online": 1, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p45_01_elf_lip_oil.jpg", "imagenes_tonos": {"Pink Quartz": "/img/productos/tonos/p45_01_elf_lip_oil__pink_quartz.jpg", "Red Delicious": "/img/productos/tonos/p45_01_elf_lip_oil__red_delicious.jpg", "Honey Talks": "/img/productos/tonos/p45_01_elf_lip_oil__honey_talks.jpg", "Rose Envy": "/img/productos/tonos/p45_01_elf_lip_oil__rose_envy.jpg", "Jam Session": "/img/productos/tonos/p45_01_elf_lip_oil__jam_session.jpg"}, "stock_tonos": {"Pink Quartz": {"fisico": 2, "online": 1, "stock": 3}, "Red Delicious": {"fisico": 3, "online": 0, "stock": 3}, "Honey Talks": {"fisico": 3, "online": 0, "stock": 3}, "Rose Envy": {"fisico": 2, "online": 0, "stock": 2}, "Jam Session": {"fisico": 0, "online": 0, "stock": 0}}, "descripcion": "Aceite labial hidratante con ingredientes nutritivos que suaviza, acondiciona y aporta un brillo intenso con acabado jugoso y cómodo. Ayuda a mantener los labios hidratados mientras añade un toque de color luminoso.", "beneficios": "Brillo jugoso no pegajoso · Nutre y acondiciona · Aroma fresco a menta", "ingredientes": "Escualano, Aceite de Albaricoque, Aceite de Aguacate, Aceite de Jojoba"},
  {"id": 124, "nombre": "e.l.f. Glow Reviver Melting Lip Balm", "sku": "MKP-ELF-006", "marca": "e.l.f.", "linea": "Makeup", "categoria": "Labios", "tamano": "", "tono": "Vanilla Toffee, Yummy Gummy, Strawberry Shortcake, Wild Cherry", "fecha_vencimiento": "", "precio_costo": 296.93, "porcentaje_ganancia": 86.91, "precio_venta": 555.0, "precio_final": 444.0, "descuento": 20.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p46_01_elf_melting_lip_balm.jpg", "imagenes_tonos": {"Vanilla Toffee": "/img/productos/tonos/p46_01_elf_melting_lip_balm__vanilla_toffee.jpg", "Yummy Gummy": "/img/productos/tonos/p46_01_elf_melting_lip_balm__yummy_gummy.jpg", "Strawberry Shortcake": "/img/productos/tonos/p46_01_elf_melting_lip_balm__strawberry_shortcake.jpg", "Wild Cherry": "/img/productos/tonos/p46_01_elf_melting_lip_balm__wild_cherry.jpg"}, "stock_tonos": {"Vanilla Toffee": {"fisico": 1, "online": 0, "stock": 1}, "Yummy Gummy": {"fisico": 1, "online": 0, "stock": 1}, "Strawberry Shortcake": {"fisico": 0, "online": 0, "stock": 0}, "Wild Cherry": {"fisico": 0, "online": 0, "stock": 0}}, "descripcion": "Bálsamo labial cremoso con color modulable y acabado brillante, enriquecido con mantecas nutritivas y ácido hialurónico para hidratar y suavizar los labios.", "beneficios": "Color modulable brillante · Hidratación cremosa · Nutre los labios", "ingredientes": "Manteca de Karité, Manteca de Mango, Ácido Hialurónico"},
  {"id": 125, "nombre": "e.l.f. Power Grip Primer", "sku": "MKP-ELF-007", "marca": "e.l.f.", "linea": "Makeup", "categoria": "Rostro", "tamano": "24 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 339.29, "porcentaje_ganancia": 74.48, "precio_venta": 592.0, "precio_final": 592.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p47_01_elf_power_grip.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Prebase en gel que crea una capa adherente para que el maquillaje dure más tiempo, a la vez que hidrata y suaviza la piel con ácido hialurónico.", "beneficios": "Efecto grip de larga duración · Hidrata la piel · Acabado translúcido", "ingredientes": "Ácido Hialurónico, Glicerina"},
  {"id": 126, "nombre": "e.l.f. Power Grip Primer + 4% Niacinamide", "sku": "MKP-ELF-008", "marca": "e.l.f.", "linea": "Makeup", "categoria": "Rostro", "tamano": "24 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 370.0, "porcentaje_ganancia": 60.0, "precio_venta": 592.0, "precio_final": 592.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p47_02_elf_power_grip_niacinamide.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Prebase en gel que fija el maquillaje, hidrata y mejora el tono de la piel gracias al 4% de niacinamida.", "beneficios": "Fija el maquillaje todo el día · Ilumina y unifica tono · 4% Niacinamida", "ingredientes": "Niacinamida 4%, Ácido Hialurónico"},
  {"id": 127, "nombre": "e.l.f. Squeeze Me More Lip Balm Duo", "sku": "MKP-ELF-009", "marca": "e.l.f.", "linea": "Makeup", "categoria": "Labios", "tamano": "Duo (2 uds)", "tono": "Mango & Watermelon, Bubblegum & Cherry", "fecha_vencimiento": "", "precio_costo": 333.0, "porcentaje_ganancia": 66.67, "precio_venta": 555.0, "precio_final": 555.0, "descuento": 0.0, "stock": 4, "stock_fisico": 4, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p47_03_elf_squeeze_me_duo.jpg", "imagenes_tonos": {"Mango & Watermelon": "/img/productos/tonos/p47_03_elf_squeeze_me_duo__mango_watermelon.jpg", "Bubblegum & Cherry": "/img/productos/tonos/p47_03_elf_squeeze_me_duo__bubblegum_cherry.jpg"}, "stock_tonos": {"Mango & Watermelon": {"fisico": 2, "online": 0, "stock": 2}, "Bubblegum & Cherry": {"fisico": 2, "online": 0, "stock": 2}}, "descripcion": "Dúo de bálsamos labiales hidratantes que ayudan a mantener los labios suaves y nutridos, con un acabado brillante y cómodo. Perfectos para usar a diario.", "beneficios": "Pack dúo hidratante · Brillo natural cómodo · Aromas frutales", "ingredientes": "Manteca de Karité, Ácido Hialurónico, Bayas de Goji"},
  {"id": 128, "nombre": "e.l.f. Halo Glow Silky Powder Highlighter", "sku": "MKP-ELF-010", "marca": "e.l.f.", "linea": "Makeup", "categoria": "Rostro", "tamano": "", "tono": "Soft Pearl Era, Prosecco Poppin", "fecha_vencimiento": "", "precio_costo": 333.0, "porcentaje_ganancia": 77.78, "precio_venta": 592.0, "precio_final": 532.8, "descuento": 10.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p48_01_elf_silky_highlighter.jpg", "imagenes_tonos": {"Soft Pearl Era": "/img/productos/tonos/p48_01_elf_silky_highlighter__soft_pearl_era.jpg", "Prosecco Poppin": "/img/productos/tonos/p48_01_elf_silky_highlighter__prosecco_poppin.jpg"}, "stock_tonos": {"Soft Pearl Era": {"fisico": 0, "online": 0, "stock": 0}, "Prosecco Poppin": {"fisico": 0, "online": 0, "stock": 0}}, "descripcion": "Iluminador en polvo de textura sedosa que aporta un brillo luminoso y elegante a la piel. Fácil de difuminar, ideal para resaltar los puntos altos del rostro.", "beneficios": "Brillo luminoso elegante · Textura sedosa · Fácil de difuminar", "ingredientes": "Pigmentos perlados finos, Fórmula vegana"},
  {"id": 129, "nombre": "e.l.f. Glow Reviver Slipstick", "sku": "MKP-ELF-011", "marca": "e.l.f.", "linea": "Makeup", "categoria": "Labios", "tamano": "", "tono": "Cherry On Top, Jam Packed, Trufflemaker, Mauve Mentality", "fecha_vencimiento": "", "precio_costo": 308.21, "porcentaje_ganancia": 116.09, "precio_venta": 666.0, "precio_final": 666.0, "descuento": 0.0, "stock": 3, "stock_fisico": 3, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p48_02_elf_glow_reviver_slipstick.jpg", "imagenes_tonos": {"Cherry On Top": "/img/productos/tonos/p48_02_elf_glow_reviver_slipstick__cherry_on_top.jpg", "Jam Packed": "/img/productos/tonos/p48_02_elf_glow_reviver_slipstick__jam_packed.jpg", "Trufflemaker": "/img/productos/tonos/p48_02_elf_glow_reviver_slipstick__trufflemaker.jpg", "Mauve Mentality": "/img/productos/tonos/p48_02_elf_glow_reviver_slipstick__mauve_mentality.jpg"}, "stock_tonos": {"Cherry On Top": {"fisico": 0, "online": 0, "stock": 0}, "Jam Packed": {"fisico": 0, "online": 0, "stock": 0}, "Trufflemaker": {"fisico": 2, "online": 0, "stock": 2}, "Mauve Mentality": {"fisico": 1, "online": 0, "stock": 1}}, "descripcion": "Aceite labial en formato stick que hidrata y aporta un brillo luminoso a los labios. Su textura suave y confortable deja un acabado jugoso y natural.", "beneficios": "Aceite labial en stick · Hidratación confortable · Brillo jugoso natural", "ingredientes": "Escualano, Aceites nutritivos vegetales"},
  {"id": 130, "nombre": "e.l.f. Sheer For It Blush Tint", "sku": "MKP-ELF-012", "marca": "e.l.f.", "linea": "Makeup", "categoria": "Rostro", "tamano": "", "tono": "Cherry Cola, Left On Read", "fecha_vencimiento": "", "precio_costo": 202.76, "porcentaje_ganancia": 118.98, "precio_venta": 444.0, "precio_final": 444.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p49_01_elf_blush_tint.jpg", "imagenes_tonos": {"Cherry Cola": "/img/productos/tonos/p49_01_elf_blush_tint__cherry_cola.jpg", "Left On Read": "/img/productos/tonos/p49_01_elf_blush_tint__left_on_read.jpg"}, "stock_tonos": {"Cherry Cola": {"fisico": 0, "online": 0, "stock": 0}, "Left On Read": {"fisico": 2, "online": 0, "stock": 2}}, "descripcion": "Dale un toque natural y fresco a labios y mejillas con este tint líquido hidratante, modulable y de larga duración, perfecto para un look no-makeup makeup.", "beneficios": "2 en 1 Labios y Mejillas · Acabado acuoso natural · Larga duración", "ingredientes": "Ácido Hialurónico, Glicerina hidratante"},
  {"id": 131, "nombre": "e.l.f. Camo Liquid Bronzer & Contour", "sku": "MKP-ELF-013", "marca": "e.l.f.", "linea": "Makeup", "categoria": "Rostro", "tamano": "", "tono": "1 Fair, 2 Fair Light", "fecha_vencimiento": "", "precio_costo": 296.0, "porcentaje_ganancia": 100.0, "precio_venta": 592.0, "precio_final": 532.8, "descuento": 10.0, "stock": 3, "stock_fisico": 2, "stock_online": 1, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p49_02_elf_camo_bronzer.jpg", "imagenes_tonos": {"1 Fair": "/img/productos/tonos/p49_02_elf_camo_bronzer__1_fair.jpg", "2 Fair Light": "/img/productos/tonos/p49_02_elf_camo_bronzer__2_fair_light.jpg"}, "stock_tonos": {"1 Fair": {"fisico": 0, "online": 0, "stock": 0}, "2 Fair Light": {"fisico": 2, "online": 1, "stock": 3}}, "descripcion": "Bronceador y contorno líquido de fácil difuminado que aporta calidez y definición al rostro. Su fórmula ligera permite crear desde un acabado natural hasta un contorno más marcado.", "beneficios": "Contorno y bronceado modulable · Fácil difuminado · Larga duración", "ingredientes": "Fórmula líquida pigmentada vegana"},
  {"id": 132, "nombre": "e.l.f. Instant Lift Brow Pencil", "sku": "MKP-ELF-014", "marca": "e.l.f.", "linea": "Makeup", "categoria": "Cejas & Ojos", "tamano": "", "tono": "", "fecha_vencimiento": "", "precio_costo": 148.0, "porcentaje_ganancia": 100.0, "precio_venta": 296.0, "precio_final": 296.0, "descuento": 0.0, "stock": 3, "stock_fisico": 3, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p49_03_elf_brow_pencil.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Define, da forma y rellena tus cejas al instante con un acabado natural. Su diseño de doble punta permite aplicar color con precisión y peinar para un arco perfecto.", "beneficios": "Doble punta con cepillo · Trazo preciso · Acabado natural", "ingredientes": "Aceite de Semilla de Uva, Vitamina E"},
  {"id": 133, "nombre": "SHEGLAM Insta-Ready Face & Under Eye Setting Powder Duo", "sku": "MKP-SHG-001", "marca": "SHEGLAM", "linea": "Makeup", "categoria": "Rostro", "tamano": "", "tono": "Translucent, Taro, Bubblegum", "fecha_vencimiento": "", "precio_costo": 313.94, "porcentaje_ganancia": 53.21, "precio_venta": 481.0, "precio_final": 481.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p50_01_sheglam_powder_duo.jpg", "imagenes_tonos": {"Translucent": "/img/productos/tonos/p50_01_sheglam_powder_duo__translucent.jpg", "Taro": "/img/productos/tonos/p50_01_sheglam_powder_duo__taro.jpg", "Bubblegum": "/img/productos/tonos/p50_01_sheglam_powder_duo__bubblegum.jpg"}, "stock_tonos": {"Translucent": {"fisico": 0, "online": 0, "stock": 0}, "Taro": {"fisico": 1, "online": 0, "stock": 1}, "Bubblegum": {"fisico": 1, "online": 0, "stock": 1}}, "descripcion": "Dúo de polvos fijadores: uno compacto para suavizar y sellar el contorno de ojos y otro suelto para controlar el brillo en el rostro, dejando un acabado natural, uniforme y de larga duración.", "beneficios": "2 en 1 Polvo compacto + suelto · Sella ojeras sin pliegues · Controla brillo", "ingredientes": "Polvos minerales ultrafinos absorbentes de brillo"},
  {"id": 134, "nombre": "SHEGLAM Color Bloom Liquid Blush", "sku": "MKP-SHG-002", "marca": "SHEGLAM", "linea": "Makeup", "categoria": "Rostro", "tamano": "", "tono": "On Point, Love Cake, Risky Business, Candy Apple, Fine Carmine, Devoted", "fecha_vencimiento": "", "precio_costo": 235.75, "porcentaje_ganancia": 88.34, "precio_venta": 444.0, "precio_final": 377.4, "descuento": 15.0, "stock": 12, "stock_fisico": 6, "stock_online": 6, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p51_01_sheglam_color_bloom.jpg", "imagenes_tonos": {"On Point": "/img/productos/tonos/p51_01_sheglam_color_bloom__on_point.jpg", "Love Cake": "/img/productos/tonos/p51_01_sheglam_color_bloom__love_cake.jpg", "Risky Business": "/img/productos/tonos/p51_01_sheglam_color_bloom__risky_business.jpg", "Candy Apple": "/img/productos/tonos/p51_01_sheglam_color_bloom__candy_apple.jpg", "Fine Carmine": "/img/productos/tonos/p51_01_sheglam_color_bloom__fine_carmine.jpg", "Devoted": "/img/productos/tonos/p51_01_sheglam_color_bloom__devoted.jpg"}, "stock_tonos": {"On Point": {"fisico": 1, "online": 3, "stock": 4}, "Love Cake": {"fisico": 0, "online": 0, "stock": 0}, "Risky Business": {"fisico": 1, "online": 1, "stock": 2}, "Candy Apple": {"fisico": 3, "online": 2, "stock": 5}, "Fine Carmine": {"fisico": 0, "online": 0, "stock": 0}, "Devoted": {"fisico": 1, "online": 0, "stock": 1}}, "descripcion": "Rubor líquido ligero y pigmentado, fácil de difuminar, que aporta un acabado natural y de larga duración en las mejillas.", "beneficios": "Aplicador esponja práctico · Acabado gel-crema ligero · Alta pigmentación", "ingredientes": "Vitamina C, Fórmula gel hidratante"},
  {"id": 135, "nombre": "MISSHA M Perfect Cover BB Cream SPF 42 PA+++", "sku": "MKP-MSH-001", "marca": "MISSHA", "linea": "Makeup", "categoria": "Rostro", "tamano": "50 ml", "tono": "#13 Bright Beige, #21 Light Beige, #23 Natural Beige, #25 Warm Beige, #27 Honey Beige, #29 Caramel Beige", "fecha_vencimiento": "", "precio_costo": 286.38, "porcentaje_ganancia": 171.32, "precio_venta": 777.0, "precio_final": 621.6, "descuento": 20.0, "stock": 3, "stock_fisico": 3, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p52_01_missha_bb_cream.jpg?v=msh2", "imagenes_tonos": {"#13 Bright Beige": "/img/productos/tonos/p52_01_missha_bb_cream__13_bright_beige.jpg?v=msh2", "#21 Light Beige": "/img/productos/tonos/p52_01_missha_bb_cream__21_light_beige.jpg?v=msh2", "#23 Natural Beige": "/img/productos/tonos/p52_01_missha_bb_cream__23_natural_beige.jpg?v=msh2", "#25 Warm Beige": "/img/productos/tonos/p52_01_missha_bb_cream__25_warm_beige.jpg?v=msh2", "#27 Honey Beige": "/img/productos/tonos/p52_01_missha_bb_cream__27_honey_beige.jpg", "#29 Caramel Beige": "/img/productos/tonos/p52_01_missha_bb_cream__29_caramel_beige.jpg"}, "stock_tonos": {"#13 Bright Beige": {"fisico": 1, "online": 0, "stock": 1}, "#21 Light Beige": {"fisico": 1, "online": 0, "stock": 1}, "#23 Natural Beige": {"fisico": 0, "online": 0, "stock": 0}, "#25 Warm Beige": {"fisico": 0, "online": 0, "stock": 0}, "#27 Honey Beige": {"fisico": 0, "online": 0, "stock": 0}, "#29 Caramel Beige": {"fisico": 1, "online": 0, "stock": 1}}, "descripcion": "BB Cream coreana que unifica el tono, cubre imperfecciones y protege la piel con alta protección solar SPF 42 PA+++, dejando un acabado natural y luminoso.", "beneficios": "Cobertura natural + skincare · SPF 42 PA+++ · Acabado luminoso", "ingredientes": "Ácido Hialurónico, Ceramidas, Extracto de Romero y Manzanilla"},
  {"id": 136, "nombre": "ETUDE Dear Darling Water Tint", "sku": "MKP-ETD-001", "marca": "ETUDE", "linea": "Makeup", "categoria": "Labios", "tamano": "", "tono": "Orange Ade, Cherry Ade, Red Grapefruit Ade", "fecha_vencimiento": "", "precio_costo": 139.81, "porcentaje_ganancia": 138.18, "precio_venta": 333.0, "precio_final": 333.0, "descuento": 0.0, "stock": 6, "stock_fisico": 6, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p53_01_etude_water_tint.jpg", "imagenes_tonos": {"Orange Ade": "/img/productos/tonos/p53_01_etude_water_tint__orange_ade.jpg", "Cherry Ade": "/img/productos/tonos/p53_01_etude_water_tint__cherry_ade.jpg", "Red Grapefruit Ade": "/img/productos/tonos/p53_01_etude_water_tint__red_grapefruit_ade.jpg"}, "stock_tonos": {"Orange Ade": {"fisico": 2, "online": 0, "stock": 2}, "Cherry Ade": {"fisico": 2, "online": 0, "stock": 2}, "Red Grapefruit Ade": {"fisico": 2, "online": 0, "stock": 2}}, "descripcion": "Tinte ligero y refrescante a base de agua que aporta un color jugoso y duradero a labios y mejillas, con acabado natural y sensación hidratante.", "beneficios": "Tinta acuosa refrescante · Labios y mejillas · Color duradero", "ingredientes": "Extracto de Granada, Extracto de Pomelo, Vitaminas"},
  {"id": 137, "nombre": "TIRTIR Mask Fit Red Cushion (Full Size)", "sku": "MKP-TIR-001", "marca": "TIRTIR", "linea": "Makeup", "categoria": "Rostro", "tamano": "Full Size (18 g)", "tono": "17C Porcelain, 21N Ivory, 23N Sand, 25N Mocha, 29N Natural Beige", "fecha_vencimiento": "", "precio_costo": 653.98, "porcentaje_ganancia": 58.41, "precio_venta": 1036.0, "precio_final": 828.8, "descuento": 20.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": true, "activo": true, "imagen_url": "/img/productos/tamanos/mkp_tir_001_full.jpg", "imagenes_tonos": {"17C Porcelain": "/img/productos/tonos/p54_01_tirtir_red_cushion__17c_porcelain.jpg", "21N Ivory": "/img/productos/tonos/p54_01_tirtir_red_cushion__21n_ivory.jpg", "23N Sand": "/img/productos/tonos/p54_01_tirtir_red_cushion__23n_sand.jpg", "25N Mocha": "/img/productos/tonos/p54_01_tirtir_red_cushion__25n_mocha.jpg", "29N Natural Beige": "/img/productos/tonos/p54_01_tirtir_red_cushion__29n_natural_beige.jpg"}, "stock_tonos": {"17C Porcelain": {"fisico": 0, "online": 0, "stock": 0}, "21N Ivory": {"fisico": 0, "online": 0, "stock": 0}, "23N Sand": {"fisico": 1, "online": 0, "stock": 1}, "25N Mocha": {"fisico": 1, "online": 0, "stock": 1}, "29N Natural Beige": {"fisico": 0, "online": 0, "stock": 0}}, "descripcion": "Base cushion coreana de alta cobertura y larga duración que unifica el tono y disimula imperfecciones, dejando un acabado natural y luminoso, resistente al sudor y la transferencia.", "beneficios": "Cobertura 72 horas · Resistente a transferencia · Acabado semi-mate glow", "ingredientes": "Extracto de Hibisco, Propóleo Rojo, Astaxantina, SPF40 PA++"},
  {"id": 138, "nombre": "TIRTIR Mask Fit Red Cushion (Mini Size)", "sku": "MKP-TIR-002", "marca": "TIRTIR", "linea": "Makeup", "categoria": "Rostro", "tamano": "Mini Size (4.5 g)", "tono": "17C Porcelain, 21N Ivory, 23N Sand, 25N Mocha, 29N Natural Beige", "fecha_vencimiento": "", "precio_costo": 471.75, "porcentaje_ganancia": 41.18, "precio_venta": 666.0, "precio_final": 532.8, "descuento": 20.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/mkp_tir_002_mini.jpg", "imagenes_tonos": {"17C Porcelain": "/img/productos/tonos/p54_01_tirtir_mini__17c_porcelain.jpg", "21N Ivory": "/img/productos/tonos/p54_01_tirtir_mini__21n_ivory.jpg", "23N Sand": "/img/productos/tonos/p54_01_tirtir_mini__23n_sand.jpg", "25N Mocha": "/img/productos/tonos/p54_01_tirtir_mini__25n_mocha.jpg", "29N Natural Beige": "/img/productos/tonos/p54_01_tirtir_mini__29n_natural_beige.jpg"}, "stock_tonos": {"17C Porcelain": {"fisico": 0, "online": 0, "stock": 0}, "21N Ivory": {"fisico": 0, "online": 0, "stock": 0}, "23N Sand": {"fisico": 0, "online": 0, "stock": 0}, "25N Mocha": {"fisico": 1, "online": 0, "stock": 1}, "29N Natural Beige": {"fisico": 0, "online": 0, "stock": 0}}, "descripcion": "Base cushion coreana en formato mini de alta cobertura y larga duración que unifica el tono y disimula imperfecciones, resistente al sudor y la transferencia.", "beneficios": "Formato mini para bolso · Cobertura 72h · Resistente a transferencia", "ingredientes": "Extracto de Hibisco, Propóleo Rojo, Astaxantina, SPF40 PA++"},
  {"id": 139, "nombre": "TIRTIR Mask Fit Makeup Fixer", "sku": "MKP-TIR-003", "marca": "TIRTIR", "linea": "Makeup", "categoria": "Rostro", "tamano": "80 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 271.95, "porcentaje_ganancia": 172.11, "precio_venta": 740.0, "precio_final": 629.0, "descuento": 15.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p55_01_tirtir_makeup_fixer.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Spray fijador de maquillaje que prolonga la duración de la base, controla el exceso de grasa y mantiene la piel fresca, dejando un acabado natural y sin sensación pegajosa.", "beneficios": "Prolonga duración del maquillaje · Controla brillo · Bruma fresca ligera", "ingredientes": "Extracto de Centella Asiática, Polímeros fijadores ligeros"},
  {"id": 140, "nombre": "got2b Glued 4 Brows & Edges 2in1 Gel", "sku": "MKP-G2B-001", "marca": "got2b", "linea": "Makeup", "categoria": "Cejas & Ojos", "tamano": "16 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 257.89, "porcentaje_ganancia": 72.17, "precio_venta": 444.0, "precio_final": 444.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p55_02_got2b_brows_gel.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Gel fijador dual que define cejas y controla los cabellos sueltos, ofreciendo fijación fuerte y duradera sin dejar residuos, para un acabado pulido y limpio.", "beneficios": "Fijación ultra fuerte · 2 en 1 cejas y baby hairs · Sin residuos", "ingredientes": "Fórmula en gel transparente de secado rápido"},
  {"id": 141, "nombre": "L'ORÉAL PARIS Infallible 3-Second Setting Spray", "sku": "MKP-LOR-001", "marca": "L'ORÉAL PARIS", "linea": "Makeup", "categoria": "Rostro", "tamano": "1.76 oz", "tono": "", "fecha_vencimiento": "", "precio_costo": 553.89, "porcentaje_ganancia": 33.6, "precio_venta": 740.0, "precio_final": 740.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p55_03_loreal_setting_spray.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Spray fijador con bruma ultrafina que ayuda a mantener el maquillaje intacto hasta por 36 horas, con un acabado ligero y sin sensación pegajosa.", "beneficios": "Fijación hasta 36 horas · Secado en 3 segundos · A prueba de transferencia", "ingredientes": "Micro-bruma fijadora resistente al sudor"},
  {"id": 142, "nombre": "L'ORÉAL PARIS Telescopic Mascara Waterproof", "sku": "MKP-LOR-002", "marca": "L'ORÉAL PARIS", "linea": "Makeup", "categoria": "Cejas & Ojos", "tamano": "", "tono": "", "fecha_vencimiento": "", "precio_costo": 369.63, "porcentaje_ganancia": 100.2, "precio_venta": 740.0, "precio_final": 740.0, "descuento": 0.0, "stock": 3, "stock_fisico": 3, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p56_01_loreal_telescopic.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Máscara waterproof que alarga las pestañas hasta un 50%, definiéndolas y separándolas una a una para un acabado limpio y sin grumos. Resistente al agua y apta para ojos sensibles.", "beneficios": "Alarga hasta +50% · Sin grumos · Resistente al agua", "ingredientes": "Ceras alargadoras resistentes al agua"},
  {"id": 143, "nombre": "Aquaphor Lip Repair Stick", "sku": "MKP-AQP-001", "marca": "Aquaphor", "linea": "Makeup", "categoria": "Labios", "tamano": "4.8 g", "tono": "", "fecha_vencimiento": "", "precio_costo": 138.01, "porcentaje_ganancia": 114.48, "precio_venta": 296.0, "precio_final": 296.0, "descuento": 0.0, "stock": 4, "stock_fisico": 0, "stock_online": 4, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p56_02_aquaphor_lip_stick.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Bálsamo labial hidratante que ayuda a reparar y proteger los labios secos y agrietados, dejando una sensación suave y confortable. Ideal para uso diario.", "beneficios": "Repara labios agrietados · Sin fragancia · Alivio inmediato", "ingredientes": "Vitaminas C y E, Manteca de Karité, Aceite de Jojoba"},
  {"id": 144, "nombre": "Vaseline Lip Therapy Stick", "sku": "MKP-VSL-001", "marca": "Vaseline", "linea": "Makeup", "categoria": "Labios", "tamano": "4.8 g", "tono": "Original, Rosy Lips, Aloe Vera, Cocoa Butter", "fecha_vencimiento": "", "precio_costo": 38.4, "porcentaje_ganancia": 140.89, "precio_venta": 92.5, "precio_final": 92.5, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p56_03_vaseline_lip_therapy.jpg", "imagenes_tonos": {"Original": "/img/productos/tonos/p56_03_vaseline_lip_therapy__original.jpg", "Rosy Lips": "/img/productos/tonos/p56_03_vaseline_lip_therapy__rosy_lips.jpg", "Aloe Vera": "/img/productos/tonos/p56_03_vaseline_lip_therapy__aloe_vera.jpg", "Cocoa Butter": "/img/productos/tonos/p56_03_vaseline_lip_therapy__cocoa_butter.jpg"}, "stock_tonos": {"Original": {"fisico": 0, "online": 0, "stock": 0}, "Rosy Lips": {"fisico": 0, "online": 0, "stock": 0}, "Aloe Vera": {"fisico": 0, "online": 0, "stock": 0}, "Cocoa Butter": {"fisico": 0, "online": 0, "stock": 0}}, "descripcion": "Bálsamo hidratante que ayuda a aliviar y proteger los labios secos, dejándolos suaves, hidratados y con una sensación de confort duradero.", "beneficios": "Retiene humedad · Suaviza labios secos · 4 variantes disponibles", "ingredientes": "Vaselina Pura Triple Purificada, Vitamina E"},
  {"id": 145, "nombre": "BS-MALL Makeup Brush Set 18 Pcs Professional", "sku": "MKP-BSM-001", "marca": "BS-MALL", "linea": "Makeup", "categoria": "Brochas & Accesorios", "tamano": "Set 18 piezas", "tono": "", "fecha_vencimiento": "", "precio_costo": 456.58, "porcentaje_ganancia": 78.28, "precio_venta": 814.0, "precio_final": 814.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p57_01_bsmall_brush_set.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Set de 18 brochas de maquillaje con cerdas suaves y sintéticas, ideal para aplicar y difuminar base, corrector, polvo, sombras y otros productos.", "beneficios": "18 brochas rostro y ojos · Cerdas sintéticas suaves · Cruelty-free", "ingredientes": "Fibras sintéticas premium de alta densidad"},
  {"id": 146, "nombre": "ONE/SIZE Mini On 'Til Dawn Mattifying Waterproof Setting Spray", "sku": "MKP-OSZ-001", "marca": "ONE/SIZE", "linea": "Makeup", "categoria": "Rostro", "tamano": "Mini", "tono": "", "fecha_vencimiento": "", "precio_costo": 712.62, "porcentaje_ganancia": 50.57, "precio_venta": 1073.0, "precio_final": 1073.0, "descuento": 0.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p57_02_onesize_setting_spray.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Spray fijador matificante y resistente al agua que ayuda a mantener el maquillaje intacto por horas, controlando el brillo y dejando un acabado mate de larga duración.", "beneficios": "Control extremo de brillo · Waterproof · Acabado mate 16h", "ingredientes": "Extracto de Té Verde, Hamamelis"},
  {"id": 147, "nombre": "Maybelline Super Stay Teddy Lip Tint", "sku": "MKP-MAY-001", "marca": "Maybelline New York", "linea": "Makeup", "categoria": "Labios", "tamano": "", "tono": "Petalcore, Mascara Tear", "fecha_vencimiento": "", "precio_costo": 243.46, "porcentaje_ganancia": 143.16, "precio_venta": 592.0, "precio_final": 503.2, "descuento": 15.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p57_03_maybelline_teddy_tint.jpg", "imagenes_tonos": {"Petalcore": "/img/productos/tonos/p57_03_maybelline_teddy_tint__petalcore.jpg", "Mascara Tear": "/img/productos/tonos/p57_03_maybelline_teddy_tint__mascara_tear.jpg"}, "stock_tonos": {"Petalcore": {"fisico": 1, "online": 0, "stock": 1}, "Mascara Tear": {"fisico": 1, "online": 0, "stock": 1}}, "descripcion": "Tinta labial ligera con acabado suave y efecto difuminado. Aporta un color intenso y cómodo, ideal para un look natural o más definido durante todo el día.", "beneficios": "Acabado aterciopelado difuminado · Duración 12h · Sensación ligera", "ingredientes": "Pigmentos flexibles no transferibles"},
  {"id": 148, "nombre": "Maybelline Sunkisser Liquid Blush – Shades On", "sku": "MKP-MAY-002", "marca": "Maybelline New York", "linea": "Makeup", "categoria": "Rostro", "tamano": "", "tono": "Shades On", "fecha_vencimiento": "", "precio_costo": 311.79, "porcentaje_ganancia": 89.87, "precio_venta": 592.0, "precio_final": 473.6, "descuento": 20.0, "stock": 3, "stock_fisico": 2, "stock_online": 1, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p58_01_maybelline_sunkisser_shades.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Rubor líquido que aporta un color natural y luminoso a las mejillas, con fórmula ligera y de larga duración, fácil de difuminar para un acabado fresco y radiante.", "beneficios": "Efecto glow besado por el sol · Fórmula ligera 12h · Fácil difuminado", "ingredientes": "Vitamina E, Perlas iluminadoras ultrafinas"},
  {"id": 149, "nombre": "Maybelline Sunkisser Liquid Blush – City Sizzle", "sku": "MKP-MAY-003", "marca": "Maybelline New York", "linea": "Makeup", "categoria": "Rostro", "tamano": "", "tono": "City Sizzle", "fecha_vencimiento": "", "precio_costo": 333.0, "porcentaje_ganancia": 77.78, "precio_venta": 592.0, "precio_final": 592.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p58_02_maybelline_sunkisser_city.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Rubor líquido que aporta un color fresco y natural a las mejillas, con acabado ligero y luminoso, fácil de difuminar y de larga duración.", "beneficios": "Efecto glow natural · Fórmula ligera 12h · Fácil difuminado", "ingredientes": "Vitamina E, Perlas iluminadoras ultrafinas"},
  {"id": 150, "nombre": "Maybelline Lash Sensational Sky High (Waterproof)", "sku": "MKP-MAY-004", "marca": "Maybelline New York", "linea": "Makeup", "categoria": "Cejas & Ojos", "tamano": "", "tono": "Waterproof (A prueba de agua)", "fecha_vencimiento": "", "precio_costo": 367.11, "porcentaje_ganancia": 81.42, "precio_venta": 666.0, "precio_final": 666.0, "descuento": 0.0, "stock": 2, "stock_fisico": 0, "stock_online": 2, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/mkp_may_004_waterproof.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Máscara de pestañas resistente al agua que alarga y da volumen sin límite con cepillo flexible, ofreciendo un efecto definido y duradero todo el día.", "beneficios": "Longitud y volumen extremo · Resistente al agua · Cepillo Flex Tower", "ingredientes": "Extracto de Bambú, Fibras alargadoras"},
  {"id": 151, "nombre": "Maybelline Lash Sensational Sky High (Washable)", "sku": "MKP-MAY-005", "marca": "Maybelline New York", "linea": "Makeup", "categoria": "Cejas & Ojos", "tamano": "", "tono": "Washable (Lavable)", "fecha_vencimiento": "", "precio_costo": 366.3, "porcentaje_ganancia": 61.62, "precio_venta": 592.0, "precio_final": 592.0, "descuento": 0.0, "stock": 3, "stock_fisico": 0, "stock_online": 3, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/tamanos/mkp_may_005_washable.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Alarga y da volumen a las pestañas, ofreciendo un efecto definido, natural y flexible, con una fórmula lavable que permite removerla fácilmente.", "beneficios": "Longitud y volumen extremo · Fácil de remover · Apto ojos sensibles", "ingredientes": "Extracto de Bambú, Fibras alargadoras"},
  {"id": 152, "nombre": "Maybelline Super Stay Matte Ink Liquid Lipstick", "sku": "MKP-MAY-006", "marca": "Maybelline New York", "linea": "Makeup", "categoria": "Labios", "tamano": "", "tono": "Savant, Exhilarator, Charmer", "fecha_vencimiento": "", "precio_costo": 298.4, "porcentaje_ganancia": 98.39, "precio_venta": 592.0, "precio_final": 592.0, "descuento": 0.0, "stock": 6, "stock_fisico": 6, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p59_01_maybelline_matte_ink.jpg", "imagenes_tonos": {"Savant": "/img/productos/tonos/p59_01_maybelline_matte_ink__savant.jpg", "Exhilarator": "/img/productos/tonos/p59_01_maybelline_matte_ink__exhilarator.jpg", "Charmer": "/img/productos/tonos/p59_01_maybelline_matte_ink__charmer.jpg"}, "stock_tonos": {"Savant": {"fisico": 2, "online": 0, "stock": 2}, "Exhilarator": {"fisico": 3, "online": 0, "stock": 3}, "Charmer": {"fisico": 1, "online": 0, "stock": 1}}, "descripcion": "Labial líquido de alta pigmentación con acabado mate y duración de hasta 16 horas. Su fórmula de larga duración brinda un color intenso que no se transfiere fácilmente y se mantiene impecable por horas.", "beneficios": "Duración hasta 16 horas · Acabado mate intenso · No transfiere", "ingredientes": "Pigmentos líquidos de alta fijación"},
  {"id": 153, "nombre": "Maybelline Lifter Gloss", "sku": "MKP-MAY-007", "marca": "Maybelline New York", "linea": "Makeup", "categoria": "Labios", "tamano": "", "tono": "Pearl, Moon, Stone, Petal, Heat, Sweetheart", "fecha_vencimiento": "", "precio_costo": 337.81, "porcentaje_ganancia": 75.25, "precio_venta": 592.0, "precio_final": 473.6, "descuento": 20.0, "stock": 6, "stock_fisico": 5, "stock_online": 1, "stock_minimo": 5, "es_nuevo": false, "es_destacado": true, "activo": true, "imagen_url": "/img/productos/p60_01_maybelline_lifter_gloss.jpg", "imagenes_tonos": {"Pearl": "/img/productos/tonos/p60_01_maybelline_lifter_gloss__pearl.jpg", "Moon": "/img/productos/tonos/p60_01_maybelline_lifter_gloss__moon.jpg", "Stone": "/img/productos/tonos/p60_01_maybelline_lifter_gloss__stone.jpg", "Petal": "/img/productos/tonos/p60_01_maybelline_lifter_gloss__petal.jpg", "Heat": "/img/productos/tonos/p60_01_maybelline_lifter_gloss__heat.jpg", "Sweetheart": "/img/productos/tonos/p60_01_maybelline_lifter_gloss__sweetheart.jpg"}, "stock_tonos": {"Pearl": {"fisico": 2, "online": 0, "stock": 2}, "Moon": {"fisico": 1, "online": 0, "stock": 1}, "Stone": {"fisico": 0, "online": 0, "stock": 0}, "Petal": {"fisico": 0, "online": 0, "stock": 0}, "Heat": {"fisico": 0, "online": 0, "stock": 0}, "Sweetheart": {"fisico": 2, "online": 1, "stock": 3}}, "descripcion": "Brillo labial que hidrata y aporta volumen gracias al ácido hialurónico, dejando los labios suaves, luminosos y con un acabado jugoso.", "beneficios": "Hidrata con Ácido Hialurónico · Efecto volumen jugoso · Brillo luminoso", "ingredientes": "Ácido Hialurónico, Pigmentos luminosos"},
  {"id": 154, "nombre": "Maybelline Super Stay Vinyl Ink", "sku": "MKP-MAY-008", "marca": "Maybelline New York", "linea": "Makeup", "categoria": "Labios", "tamano": "", "tono": "Lippy, Peachy, Coy, Red-Hot, Witty, Royal, Fearless", "fecha_vencimiento": "", "precio_costo": 335.24, "porcentaje_ganancia": 76.59, "precio_venta": 592.0, "precio_final": 592.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p61_01_maybelline_vinyl_ink.jpg", "imagenes_tonos": {"Lippy": "/img/productos/tonos/p61_01_maybelline_vinyl_ink__lippy.jpg", "Peachy": "/img/productos/tonos/p61_01_maybelline_vinyl_ink__peachy.jpg", "Coy": "/img/productos/tonos/p61_01_maybelline_vinyl_ink__coy.jpg", "Red-Hot": "/img/productos/tonos/p61_01_maybelline_vinyl_ink__red_hot.jpg", "Witty": "/img/productos/tonos/p61_01_maybelline_vinyl_ink__witty.jpg", "Royal": "/img/productos/tonos/p61_01_maybelline_vinyl_ink__royal.jpg", "Fearless": "/img/productos/tonos/p61_01_maybelline_vinyl_ink__fearless.jpg"}, "stock_tonos": {"Lippy": {"fisico": 0, "online": 0, "stock": 0}, "Peachy": {"fisico": 0, "online": 0, "stock": 0}, "Coy": {"fisico": 0, "online": 0, "stock": 0}, "Red-Hot": {"fisico": 1, "online": 0, "stock": 1}, "Witty": {"fisico": 0, "online": 0, "stock": 0}, "Royal": {"fisico": 0, "online": 0, "stock": 0}, "Fearless": {"fisico": 1, "online": 0, "stock": 1}}, "descripcion": "Labial líquido de larga duración que ofrece un acabado brillante tipo vinilo, con color intenso y resistente a lo largo del día.", "beneficios": "Acabado vinilo brillante · Hasta 16h sin transferencia · Color intenso", "ingredientes": "Tecnología Color Lock, Vitamina E, Aloe"},
  {"id": 155, "nombre": "Maybelline Fit Me Loose Finishing Powder", "sku": "MKP-MAY-009", "marca": "Maybelline New York", "linea": "Makeup", "categoria": "Rostro", "tamano": "20 g", "tono": "05 Fair, 10 Fair Light, 15 Light, 20 Light Medium", "fecha_vencimiento": "", "precio_costo": 332.26, "porcentaje_ganancia": 78.17, "precio_venta": 592.0, "precio_final": 592.0, "descuento": 0.0, "stock": 4, "stock_fisico": 4, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p62_01_maybelline_fitme_powder.jpg?v=may2", "imagenes_tonos": {"05 Fair": "/img/productos/tonos/p62_01_maybelline_fitme_powder__05_fair.jpg?v=may2", "10 Fair Light": "/img/productos/tonos/p62_01_maybelline_fitme_powder__10_fair_light.jpg?v=may2", "15 Light": "/img/productos/tonos/p62_01_maybelline_fitme_powder__15_light.jpg?v=may2", "20 Light Medium": "/img/productos/tonos/p62_01_maybelline_fitme_powder__20_light_medium.jpg?v=may2"}, "stock_tonos": {"05 Fair": {"fisico": 0, "online": 0, "stock": 0}, "10 Fair Light": {"fisico": 0, "online": 0, "stock": 0}, "15 Light": {"fisico": 2, "online": 0, "stock": 2}, "20 Light Medium": {"fisico": 2, "online": 0, "stock": 2}}, "descripcion": "Polvo suelto que fija el maquillaje, controla el brillo y deja un acabado suave y natural, ideal para todo tipo de piel.", "beneficios": "Fija el maquillaje · Controla brillo · Suaviza la textura", "ingredientes": "Polvos minerales finos"},
  {"id": 156, "nombre": "Maybelline Fit Me Matte + Poreless Foundation", "sku": "MKP-MAY-010", "marca": "Maybelline New York", "linea": "Makeup", "categoria": "Rostro", "tamano": "30 ml", "tono": "124, 222, 228, 235, 310", "fecha_vencimiento": "", "precio_costo": 262.63, "porcentaje_ganancia": 125.41, "precio_venta": 592.0, "precio_final": 473.6, "descuento": 20.0, "stock": 14, "stock_fisico": 11, "stock_online": 3, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p63_01_maybelline_fitme_foundation.jpg", "imagenes_tonos": {"124": "/img/productos/tonos/p63_01_maybelline_fitme_foundation__124.jpg", "222": "/img/productos/tonos/p63_01_maybelline_fitme_foundation__222.jpg", "228": "/img/productos/tonos/p63_01_maybelline_fitme_foundation__228.jpg", "235": "/img/productos/tonos/p63_01_maybelline_fitme_foundation__235.jpg", "310": "/img/productos/tonos/p63_01_maybelline_fitme_foundation__310.jpg"}, "stock_tonos": {"124": {"fisico": 2, "online": 0, "stock": 2}, "222": {"fisico": 2, "online": 1, "stock": 3}, "228": {"fisico": 2, "online": 1, "stock": 3}, "235": {"fisico": 3, "online": 0, "stock": 3}, "310": {"fisico": 2, "online": 1, "stock": 3}}, "descripcion": "La base Fit Me Matte + Poreless matifica la piel y refina los poros para un acabado naturalmente hermoso e impecable. Cobertura media construible. Se ajusta al tipo de piel y controla el brillo.", "beneficios": "Matifica y difumina poros · Cobertura media construible · Controla brillo", "ingredientes": "Micro-polvos absorbentes, Pigmentos adaptables al tono"},
  {"id": 157, "nombre": "Maybelline Super Stay Lumi-Matte Foundation", "sku": "MKP-MAY-011", "marca": "Maybelline New York", "linea": "Makeup", "categoria": "Rostro", "tamano": "30 ml", "tono": "110, 120, 128, 220, 250", "fecha_vencimiento": "", "precio_costo": 397.1, "porcentaje_ganancia": 104.99, "precio_venta": 814.0, "precio_final": 814.0, "descuento": 0.0, "stock": 8, "stock_fisico": 7, "stock_online": 1, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p64_01_maybelline_lumi_matte.jpg", "imagenes_tonos": {"110": "/img/productos/tonos/p64_01_maybelline_lumi_matte__110.jpg", "120": "/img/productos/tonos/p64_01_maybelline_lumi_matte__120.jpg", "128": "/img/productos/tonos/p64_01_maybelline_lumi_matte__128.jpg", "220": "/img/productos/tonos/p64_01_maybelline_lumi_matte__220.jpg", "250": "/img/productos/tonos/p64_01_maybelline_lumi_matte__250.jpg"}, "stock_tonos": {"110": {"fisico": 1, "online": 0, "stock": 1}, "120": {"fisico": 2, "online": 0, "stock": 2}, "128": {"fisico": 1, "online": 0, "stock": 1}, "220": {"fisico": 1, "online": 0, "stock": 1}, "250": {"fisico": 2, "online": 1, "stock": 3}}, "descripcion": "Base de maquillaje de cobertura media a alta, modulable y de larga duración. Ofrece un acabado lumi-mate que unifica el tono de la piel sin sentirse pesada, manteniéndose impecable hasta por 30 horas.", "beneficios": "Acabado lumi-mate ligero · Duración hasta 30 horas · Resistente al sudor", "ingredientes": "Aminoácidos, Tecnología Lightwear"},
  {"id": 158, "nombre": "Pixi On-the-Glow Blush", "sku": "MKP-PIX-001", "marca": "Pixi", "linea": "Makeup", "categoria": "Rostro", "tamano": "", "tono": "Fleur, CheekTone, Juicy, Ruby", "fecha_vencimiento": "", "precio_costo": 666.0, "porcentaje_ganancia": 77.78, "precio_venta": 1184.0, "precio_final": 947.2, "descuento": 20.0, "stock": 5, "stock_fisico": 3, "stock_online": 2, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p65_01_pixi_ontheglow_blush.jpg", "imagenes_tonos": {"Fleur": "/img/productos/tonos/p65_01_pixi_ontheglow_blush__fleur.jpg", "CheekTone": "/img/productos/tonos/p65_01_pixi_ontheglow_blush__cheektone.jpg", "Juicy": "/img/productos/tonos/p65_01_pixi_ontheglow_blush__juicy.jpg", "Ruby": "/img/productos/tonos/p65_01_pixi_ontheglow_blush__ruby.jpg"}, "stock_tonos": {"Fleur": {"fisico": 1, "online": 0, "stock": 1}, "CheekTone": {"fisico": 1, "online": 0, "stock": 1}, "Juicy": {"fisico": 1, "online": 1, "stock": 2}, "Ruby": {"fisico": 0, "online": 1, "stock": 1}}, "descripcion": "Rubor en barra hidratante que aporta un toque de color natural y luminoso, dejando las mejillas con un acabado fresco y saludable. Su fórmula cremosa se difumina fácilmente y ayuda a mantener la piel hidratada.", "beneficios": "Rubor en barra hidratante · Acabado jugoso saludable · Labios y mejillas", "ingredientes": "Ginseng, Aloe Vera, Mezcla de extractos frutales"},
  {"id": 159, "nombre": "TOCOBO Juicy Berry Plumping Lip Oil", "sku": "MKP-TCB-001", "marca": "TOCOBO", "linea": "Makeup", "categoria": "Labios", "tamano": "", "tono": "00 Frozen Berry, 04 Bitter Brown, 05 Rosy Girl, 06 Berry Candy, 13 Choco Berry, 18 Cozy Pink", "fecha_vencimiento": "", "precio_costo": 377.03, "porcentaje_ganancia": 47.2, "precio_venta": 555.0, "precio_final": 555.0, "descuento": 0.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p66_01_tocobo_plumping_lip_oil.jpg", "imagenes_tonos": {"00 Frozen Berry": "/img/productos/tonos/p66_01_tocobo_plumping_lip_oil__00_frozen_berry.jpg", "04 Bitter Brown": "/img/productos/tonos/p66_01_tocobo_plumping_lip_oil__04_bitter_brown.jpg", "05 Rosy Girl": "/img/productos/tonos/p66_01_tocobo_plumping_lip_oil__05_rosy_girl.jpg", "06 Berry Candy": "/img/productos/tonos/p66_01_tocobo_plumping_lip_oil__06_berry_candy.jpg", "13 Choco Berry": "/img/productos/tonos/p66_01_tocobo_plumping_lip_oil__13_choco_berry.jpg", "18 Cozy Pink": "/img/productos/tonos/p66_01_tocobo_plumping_lip_oil__18_cozy_pink.jpg"}, "stock_tonos": {"00 Frozen Berry": {"fisico": 0, "online": 0, "stock": 0}, "04 Bitter Brown": {"fisico": 0, "online": 0, "stock": 0}, "05 Rosy Girl": {"fisico": 0, "online": 0, "stock": 0}, "06 Berry Candy": {"fisico": 0, "online": 0, "stock": 0}, "13 Choco Berry": {"fisico": 0, "online": 0, "stock": 0}, "18 Cozy Pink": {"fisico": 0, "online": 0, "stock": 0}}, "descripcion": "Aceite labial con efecto volumen que hidrata y nutre los labios, aportando brillo jugoso, suavidad y una apariencia más llena y saludable.", "beneficios": "Efecto plumping volumen · Brillo jugoso · Nutre y suaviza labios", "ingredientes": "Extractos de frutos rojos, Aceites vegetales nutritivos"},
  {"id": 160, "nombre": "rhode Peptide Lip Tint", "sku": "MKP-RHD-001", "marca": "rhode", "linea": "Makeup", "categoria": "Labios", "tamano": "", "tono": "Ribbon, Toast, Raspberry Jelly, Espresso, PBJ", "fecha_vencimiento": "", "precio_costo": 666.0, "porcentaje_ganancia": 66.67, "precio_venta": 1110.0, "precio_final": 888.0, "descuento": 20.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": true, "activo": true, "imagen_url": "/img/productos/p67_01_rhode_peptide_tint.jpg", "imagenes_tonos": {"Ribbon": "/img/productos/tonos/p67_01_rhode_peptide_tint__ribbon.jpg", "Toast": "/img/productos/tonos/p67_01_rhode_peptide_tint__toast.jpg", "Raspberry Jelly": "/img/productos/tonos/p67_01_rhode_peptide_tint__raspberry_jelly.jpg", "Espresso": "/img/productos/tonos/p67_01_rhode_peptide_tint__espresso.jpg", "PBJ": "/img/productos/tonos/p67_01_rhode_peptide_tint__pbj.jpg"}, "stock_tonos": {"Ribbon": {"fisico": 0, "online": 0, "stock": 0}, "Toast": {"fisico": 0, "online": 0, "stock": 0}, "Raspberry Jelly": {"fisico": 0, "online": 0, "stock": 0}, "Espresso": {"fisico": 1, "online": 0, "stock": 1}, "PBJ": {"fisico": 0, "online": 0, "stock": 0}}, "descripcion": "Tratamiento labial con péptidos que hidrata, suaviza y ayuda a mejorar la apariencia de los labios mientras aporta un toque de color y brillo natural.", "beneficios": "Tratamiento con péptidos · Color modulable brillante · Restaura labios", "ingredientes": "Péptidos, Manteca de Karité, Cupuaçu, Babassu"},
  {"id": 161, "nombre": "MIELLE Rosemary Mint Scalp & Hair Strengthening Oil", "sku": "SLF-MIE-001", "marca": "MIELLE", "linea": "Selfcare", "categoria": "Cuidado Capilar", "tamano": "59 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 322.64, "porcentaje_ganancia": 106.42, "precio_venta": 666.0, "precio_final": 666.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p69_01_mielle_rosemary_oil.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Aceite fortalecedor que nutre el cuero cabelludo, estimula el crecimiento del cabello y reduce la rotura, dejando el cabello más fuerte, brillante y suave.", "beneficios": "Estimula crecimiento capilar · Nutre cuero cabelludo · Reduce rotura", "ingredientes": "Aceite de Romero, Aceite de Menta, Biotina, Más de 30 aceites esenciales"},
  {"id": 162, "nombre": "Elizavecca CER-100 Collagen Coating Hair Protein Treatment", "sku": "SLF-ELZ-001", "marca": "Elizavecca", "linea": "Selfcare", "categoria": "Cuidado Capilar", "tamano": "100 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 111.0, "porcentaje_ganancia": 400.0, "precio_venta": 555.0, "precio_final": 555.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p69_02_elizavecca_cer100_treatment.jpg?v=elz2", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Tratamiento capilar proteico que repara y fortalece el cabello dañado. Enriquecido con colágeno y ceramidas, ayuda a restaurar la elasticidad, suavidad y brillo, dejando el cabello más fuerte y saludable.", "beneficios": "Repara cabello dañado · Restaura elasticidad y brillo · Resultados en 5 min", "ingredientes": "Colágeno Hidrolizado, Ceramida 3, Proteínas de Seda y Queratina"},
  {"id": 163, "nombre": "Elizavecca CER-100 Collagen Coating Protein Ion Injection", "sku": "SLF-ELZ-002", "marca": "Elizavecca", "linea": "Selfcare", "categoria": "Cuidado Capilar", "tamano": "50 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 191.66, "porcentaje_ganancia": 189.58, "precio_venta": 555.0, "precio_final": 555.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p69_03_elizavecca_cer100_ion.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Tratamiento capilar intensivo sin enjuague que fortalece y repara el cabello dañado, aportando colágeno para mayor elasticidad, suavidad y brillo.", "beneficios": "Esencia reparadora sin enjuague · Protege puntas · Suavidad y brillo", "ingredientes": "Colágeno Hidrolizado, Proteínas de Seda, Extractos botánicos"},
  {"id": 164, "nombre": "Sol de Janeiro Cheirosa 40 Perfume Mist", "sku": "SLF-SDJ-001", "marca": "Sol de Janeiro", "linea": "Selfcare", "categoria": "Fragancias & Mists", "tamano": "90 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 913.9, "porcentaje_ganancia": 65.99, "precio_venta": 1517.0, "precio_final": 1365.3, "descuento": 10.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p70_01_sdj_cheirosa_40.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Bruma perfumada dulce, afrutada y floral, con notas cálidas de ciruela negra, flores blancas y un toque cremoso de vainilla que deja una sensación envolvente en la piel.", "beneficios": "Aroma dulce floral cálido · Apto cuerpo y cabello · Larga duración", "ingredientes": "Notas de Ciruela Negra, Crema de Cassis, Orquídea de Vainilla"},
  {"id": 165, "nombre": "Sol de Janeiro Cheirosa 59 Perfume Mist", "sku": "SLF-SDJ-002", "marca": "Sol de Janeiro", "linea": "Selfcare", "categoria": "Fragancias & Mists", "tamano": "90 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 913.9, "porcentaje_ganancia": 65.99, "precio_venta": 1517.0, "precio_final": 1365.3, "descuento": 10.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p70_02_sdj_cheirosa_59.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Bruma perfumada cálida, dulce y acogedora con notas cremosas de vainilla, orquídea azucarada y sándalo suave que envuelven la piel.", "beneficios": "Aroma dulce y amaderado suave · Apto cuerpo y cabello · Sensación cálida", "ingredientes": "Notas de Orquídea de Vainilla, Violeta Azucarada, Sándalo"},
  {"id": 166, "nombre": "Sol de Janeiro Cheirosa 62 Perfume Mist", "sku": "SLF-SDJ-003", "marca": "Sol de Janeiro", "linea": "Selfcare", "categoria": "Fragancias & Mists", "tamano": "90 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 913.9, "porcentaje_ganancia": 65.99, "precio_venta": 1517.0, "precio_final": 1365.3, "descuento": 10.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": true, "activo": true, "imagen_url": "/img/productos/p70_03_sdj_cheirosa_62.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Icónica bruma perfumada cálida, dulce y tropical con notas irresistibles de pistacho, almendra, caramelo salado y vainilla que evocan el verano brasileño.", "beneficios": "Fragancia icónica tropical · Apto cuerpo y cabello · Notas de pistacho y caramelo", "ingredientes": "Notas de Pistacho, Almendra, Caramelo Salado, Vainilla, Sándalo"},
  {"id": 167, "nombre": "Sol de Janeiro Cheirosa 68 Perfume Mist", "sku": "SLF-SDJ-004", "marca": "Sol de Janeiro", "linea": "Selfcare", "categoria": "Fragancias & Mists", "tamano": "90 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 913.9, "porcentaje_ganancia": 65.99, "precio_venta": 1517.0, "precio_final": 1365.3, "descuento": 10.0, "stock": 0, "stock_fisico": 0, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p71_01_sdj_cheirosa_68.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Bruma perfumada fresca, floral y afrutada con notas vibrantes de jazmín brasileño, fruta del dragón rosa y un toque suave y dulce en la piel.", "beneficios": "Aroma floral afrutado vibrante · Apto cuerpo y cabello · Frescura duradera", "ingredientes": "Notas de Fruta del Dragón Rosa, Lichi, Jazmín Brasileño, Vainilla"},
  {"id": 168, "nombre": "Tree Hut Shea Sugar Scrub", "sku": "SLF-TRH-001", "marca": "Tree Hut", "linea": "Selfcare", "categoria": "Exfoliantes Corporales", "tamano": "510 g", "tono": "Coco Colada, Vanilla, Strawberry, Watermelon, Pineapple", "fecha_vencimiento": "", "precio_costo": 330.78, "porcentaje_ganancia": 123.71, "precio_venta": 740.0, "precio_final": 629.0, "descuento": 15.0, "stock": 4, "stock_fisico": 4, "stock_online": 0, "stock_minimo": 5, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/p71_02_treehut_coco_colada.jpg", "imagenes_tonos": {"Coco Colada": "/img/productos/p71_02_treehut_coco_colada.jpg", "Vanilla": "/img/productos/p71_03_treehut_vanilla.jpg", "Strawberry": "/img/productos/p72_01_treehut_strawberry.jpg", "Watermelon": "/img/productos/p72_02_treehut_watermelon.jpg", "Pineapple": "/img/productos/p72_03_treehut_pineapple.jpg"}, "stock_tonos": {"Coco Colada": {"fisico": 0, "online": 0, "stock": 0}, "Vanilla": {"fisico": 2, "online": 0, "stock": 2}, "Strawberry": {"fisico": 0, "online": 0, "stock": 0}, "Watermelon": {"fisico": 2, "online": 0, "stock": 2}, "Pineapple": {"fisico": 0, "online": 0, "stock": 0}}, "descripcion": "Exfoliante corporal que combina azúcar natural, manteca de karité y una mezcla de aceites naturales para eliminar células muertas, suavizar, nutrir e hidratar la piel con un glow irresistible. Disponible en 5 aromas deliciosos.", "beneficios": "Exfolia y suaviza · Hidrata con manteca de karité · 5 aromas irresistibles", "ingredientes": "Azúcar Natural, Manteca de Karité, Aceites Naturales (Onagra, Aguacate, Macadamia, Almendra Dulce)"},
  {"id": 169, "nombre": "eos Shea Better Body Lotion", "sku": "SLF-EOS-001", "marca": "eos", "linea": "Selfcare", "categoria": "Cremas Corporales", "tamano": "473 ml", "tono": "Vanilla Cashmere, Coconut Waters, Fresh & Cozy", "fecha_vencimiento": "", "precio_costo": 327.94, "porcentaje_ganancia": 125.65, "precio_venta": 740.0, "precio_final": 740.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": true, "activo": true, "imagen_url": "/img/productos/p73_01_eos_vanilla_cashmere.jpg", "imagenes_tonos": {"Vanilla Cashmere": "/img/productos/p73_01_eos_vanilla_cashmere.jpg", "Coconut Waters": "/img/productos/p73_02_eos_coconut_waters.jpg", "Fresh & Cozy": "/img/productos/p73_03_eos_fresh_cozy.jpg"}, "stock_tonos": {"Vanilla Cashmere": {"fisico": 0, "online": 0, "stock": 0}, "Coconut Waters": {"fisico": 0, "online": 0, "stock": 0}, "Fresh & Cozy": {"fisico": 2, "online": 0, "stock": 2}}, "descripcion": "Loción corporal de hidratación intensa por hasta 24 horas, enriquecida con manteca y aceite de karité 100% natural. Deja la piel suave, tersa y profundamente hidratada con rápida absorción. Disponible en 3 aromas virales.", "beneficios": "Hidratación 24 horas · Rápida absorción no grasa · 3 aromas icónicos", "ingredientes": "Manteca de Karité 100% natural, Aceite de Karité, Vitamina E"},
  {"id": 170, "nombre": "got2b Glued Styling Spiking Glue", "sku": "MKP-G2B-002", "marca": "got2b", "linea": "Makeup", "categoria": "Cejas & Ojos", "tamano": "35 g / 1.25 oz", "tono": "", "fecha_vencimiento": "", "precio_costo": 120.74, "porcentaje_ganancia": 175.8, "precio_venta": 333.0, "precio_final": 333.0, "descuento": 0.0, "stock": 16, "stock_fisico": 7, "stock_online": 9, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/nov_01_got2b_spiking_glue.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Gel fijador de agarre extremo resistente al agua en presentación de viaje (1.25 oz). Ideal para laminar y fijar cejas o baby hairs durante todo el día sin dejar residuos.", "beneficios": "Fijación extrema todo el día · Resistente al agua · Ideal para laminado de cejas y baby hairs", "ingredientes": "Fórmula fijadora de alta retención resistente a la humedad"},
  {"id": 171, "nombre": "NYX Jelly Job Lip Gloss", "sku": "MKP-NYX-006", "marca": "NYX Professional Makeup", "linea": "Makeup", "categoria": "Labios", "tamano": "7.5 ml", "tono": "Jellybean, Cherry Jelly, Jelly Filled", "fecha_vencimiento": "", "precio_costo": 415.39, "porcentaje_ganancia": 60.33, "precio_venta": 666.0, "precio_final": 666.0, "descuento": 0.0, "stock": 6, "stock_fisico": 6, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": true, "activo": true, "imagen_url": "/img/productos/nov_02_nyx_jelly_job.jpg", "imagenes_tonos": {"Jellybean": "/img/productos/tonos/nov_02_nyx_jelly_job__jellybean.jpg", "Cherry Jelly": "/img/productos/tonos/nov_02_nyx_jelly_job__cherry_jelly.jpg", "Jelly Filled": "/img/productos/tonos/nov_02_nyx_jelly_job__jelly_filled.jpg"}, "stock_tonos": {"Jellybean": {"fisico": 3, "online": 0, "stock": 3}, "Cherry Jelly": {"fisico": 2, "online": 0, "stock": 2}, "Jelly Filled": {"fisico": 1, "online": 0, "stock": 1}}, "descripcion": "Brillo labial de textura jelly ligera y no pegajosa con efecto espejo y volumen jugoso. Enriquecido con aceite de cereza dulce y complejo de péptidos para hidratar y suavizar los labios.", "beneficios": "Brillo efecto vidrio sin sensación pegajosa · Con aceite de cereza y péptidos · Aplicador espátula flexible", "ingredientes": "Aceite de Cereza Dulce, Complejo de Péptidos, Escualano"},
  {"id": 172, "nombre": "PATRICK TA Mini Major Headlines Double-Take Crème & Powder Blush Duo", "sku": "MKP-PTK-001", "marca": "PATRICK TA", "linea": "Makeup", "categoria": "Rostro", "tamano": "4.4 g", "tono": "She Goes To The Gym, She's That Girl, She's Blushing", "fecha_vencimiento": "", "precio_costo": 989.75, "porcentaje_ganancia": 30.84, "precio_venta": 1295.0, "precio_final": 1295.0, "descuento": 0.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": true, "activo": true, "imagen_url": "/img/productos/nov_03_patrick_ta_mini_blush.jpg", "imagenes_tonos": {"She Goes To The Gym": "/img/productos/tonos/nov_03_patrick_ta_mini_blush__she_goes_to_the_gym.jpg", "She's That Girl": "/img/productos/tonos/nov_03_patrick_ta_mini_blush__shes_that_girl.jpg", "She's Blushing": "/img/productos/tonos/nov_03_patrick_ta_mini_blush__shes_blushing.jpg"}, "stock_tonos": {"She Goes To The Gym": {"fisico": 1, "online": 0, "stock": 1}, "She's That Girl": {"fisico": 0, "online": 0, "stock": 0}, "She's Blushing": {"fisico": 0, "online": 0, "stock": 0}}, "descripcion": "Icónico dúo de rubor en formato mini de viaje que combina un rubor en polvo aterciopelado con un rubor en crema luminoso para lograr un rubor multidimensional de larga duración.", "beneficios": "Fórmula doble crema + polvo · Acabado luminoso multidimensional · Formato mini de lujo", "ingredientes": "Pigmentos micronizados, Emolientes hidratantes de efecto dewy"},
  {"id": 173, "nombre": "HUDA BEAUTY Easy Bake Loose Baking & Setting Powder (Mini)", "sku": "MKP-HDA-001", "marca": "HUDA BEAUTY", "linea": "Makeup", "categoria": "Rostro", "tamano": "6 g", "tono": "Cherry Blossom, Pound Cake", "fecha_vencimiento": "", "precio_costo": 950.16, "porcentaje_ganancia": 36.29, "precio_venta": 1295.0, "precio_final": 1295.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": true, "activo": true, "imagen_url": "/img/productos/nov_04_huda_easy_bake_mini.jpg", "imagenes_tonos": {"Cherry Blossom": "/img/productos/tonos/nov_04_huda_easy_bake_mini__cherry_blossom.jpg", "Pound Cake": "/img/productos/tonos/nov_04_huda_easy_bake_mini__pound_cake.jpg"}, "stock_tonos": {"Cherry Blossom": {"fisico": 1, "online": 0, "stock": 1}, "Pound Cake": {"fisico": 1, "online": 0, "stock": 1}}, "descripcion": "Polvo suelto ultrafino en formato mini (Baby Bake) que sella el maquillaje, ilumina la zona de las ojeras, difumina poros y controla el brillo con un acabado suave tipo filtro sin flashback.", "beneficios": "Difumina poros y líneas finas · Ilumina y sella hasta 10h · Incluye mini esponja aplicadora", "ingredientes": "Vitamina E, Polvo de Almidón de Arroz, Pigmentos ultrafinos"},
  {"id": 174, "nombre": "e.l.f. Soft Glam Cream Blush Stick", "sku": "MKP-ELF-015", "marca": "e.l.f.", "linea": "Makeup", "categoria": "Rostro", "tamano": "6.5 g", "tono": "Muted Mauve, Plum Intended, Heat Check", "fecha_vencimiento": "", "precio_costo": 259.0, "porcentaje_ganancia": 85.71, "precio_venta": 481.0, "precio_final": 481.0, "descuento": 0.0, "stock": 6, "stock_fisico": 6, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/nov_05_elf_soft_glam_blush_stick.jpg", "imagenes_tonos": {"Muted Mauve": "/img/productos/tonos/nov_05_elf_soft_glam_blush_stick__muted_mauve.jpg", "Plum Intended": "/img/productos/tonos/nov_05_elf_soft_glam_blush_stick__plum_intended.jpg", "Heat Check": "/img/productos/tonos/nov_05_elf_soft_glam_blush_stick__heat_check.jpg"}, "stock_tonos": {"Muted Mauve": {"fisico": 2, "online": 0, "stock": 2}, "Plum Intended": {"fisico": 2, "online": 0, "stock": 2}, "Heat Check": {"fisico": 2, "online": 0, "stock": 2}}, "descripcion": "Rubor en barra cremoso y modulable de acabado satinado difuminado. Se desliza suavemente y se funde con la piel para un toque de color natural enriquecido con manteca de karité.", "beneficios": "Textura cremosa fácil de difuminar · Acabado satinado soft-glam · Vegano y cruelty-free", "ingredientes": "Manteca de Karité 2%, Aceite de Semilla de Girasol 1%, Vitamina E"},
  {"id": 175, "nombre": "Dr. Althea 345 Relief Cream Mist", "sku": "SKN-DRA-002", "marca": "Dr. Althea", "linea": "Skincare", "categoria": "Hidratantes & Cremas", "tamano": "100 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 513.96, "porcentaje_ganancia": 79.98, "precio_venta": 925.0, "precio_final": 925.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/nov_06_dr_althea_345_mist.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Bruma facial bifásica que combina una capa de crema nutritiva con esencia hidratante en micro-rocío para calmar rojeces, refrescar e hidratar la barrera cutánea en cualquier momento del día.", "beneficios": "Fórmula bifásica crema + esencia · Calma y fortalece la barrera · Uso antes o después del maquillaje", "ingredientes": "Centella Asiática, Pantenol, Ácido Hialurónico, Ceramidas"},
  {"id": 176, "nombre": "medicube PDRN Pink Collagen Gel Mask (Unidad)", "sku": "SKN-MDC-006", "marca": "medicube", "linea": "Skincare", "categoria": "Mascarillas & Parches", "tamano": "28 g (1 ud)", "tono": "", "fecha_vencimiento": "", "precio_costo": 155.19, "porcentaje_ganancia": 43.05, "precio_venta": 222.0, "precio_final": 222.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/nov_07_medicube_pdrn_gel_mask.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Mascarilla facial de hidrogel que pasa de rosado a transparente al absorberse, infusionada con PDRN de salmón y colágeno de bajo peso molecular para un efecto glass skin y mayor elasticidad.", "beneficios": "Efecto glass skin inmediato · Mejora elasticidad y luminosidad · Hidrogel que cambia a transparente", "ingredientes": "Salmón PDRN, Colágeno Hidrolizado de bajo peso molecular, Niacinamida, Péptidos"},
  {"id": 177, "nombre": "Vichy Minéral 89 Hyaluronic Acid Booster", "sku": "SKN-VCH-001", "marca": "Vichy", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "50 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 739.63, "porcentaje_ganancia": 35.07, "precio_venta": 999.0, "precio_final": 999.0, "descuento": 0.0, "stock": 1, "stock_fisico": 1, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": false, "activo": true, "imagen_url": "/img/productos/nov_08_vichy_mineral_89.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Concentrado fortificante e hidratante diario formulado con 89% de Agua Volcánica de Vichy y ácido hialurónico puro. Rellena, hidrata y protege la barrera cutánea frente a agresiones externas.", "beneficios": "Hidrata y rellena al instante · Fortalece la barrera cutánea · Fórmula minimalista sin fragancia", "ingredientes": "89% Agua Volcánica de Vichy (15 minerales), Ácido Hialurónico Puro"},
  {"id": 178, "nombre": "mixsoon Bean Essence", "sku": "SKN-MXS-001", "marca": "mixsoon", "linea": "Skincare", "categoria": "Sueros & Esencias", "tamano": "50 ml", "tono": "", "fecha_vencimiento": "", "precio_costo": 513.53, "porcentaje_ganancia": 65.72, "precio_venta": 851.0, "precio_final": 851.0, "descuento": 0.0, "stock": 2, "stock_fisico": 2, "stock_online": 0, "stock_minimo": 5, "es_nuevo": true, "es_destacado": true, "activo": true, "imagen_url": "/img/productos/nov_09_mixsoon_bean_essence.jpg", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Esencia coreana viral 2 en 1 a base de extracto de soya fermentada que hidrata profundamente, equilibra la producción de sebo y exfolia suavemente células muertas sin irritar la piel.", "beneficios": "Hidratación profunda + exfoliación suave · Mejora textura y poros · Fórmula vegana", "ingredientes": "Extracto Fermentado de Soya, Cebada, Granada y Pera"},
  {"id": 179, "nombre": "Combo Skin1004 Sun Serum (Twin Pack) + Parches para Acné", "sku": "NAV-CMB-001", "marca": "SKIN1004", "linea": "Navidad", "categoria": "Combos Skincare", "tamano": "Combo 2 piezas", "tono": null, "fecha_vencimiento": null, "precio_costo": 687.73, "porcentaje_ganancia": 50.64, "precio_venta": 1332.0, "precio_final": 1036.0, "descuento": 22.22, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": true, "activo": true, "imagen_url": "/img/navidad/combo_01_skin1004_sun_serum_parches.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Dúo esencial coreano para proteger tu piel todos los días y tratar brotes puntuales. Incluye el famoso Twin Pack de protector solar Hyalu-Cica de SKIN1004 más los parches hidrocoloides originales de COSRX. Listo para regalar en edición navideña.", "beneficios": "Ahorro navideño de $8 USD (antes $36) · Protección SPF 50+ PA++++ sin rastro blanco · Parches hidrocoloides que protegen y desinflaman brotes · Stock limitado", "ingredientes": "SKIN1004 Hyalu-Cica Water-Fit Sun Serum Twin Pack (2 x 50 ml) + COSRX Acne Pimple Master Patch (24 parches)"},
  {"id": 180, "nombre": "Combo Base Fit Me + Blush SHEGLAM + Lip Liner", "sku": "NAV-CMB-002", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Makeup", "tamano": "Combo 3 piezas", "tono": "Tono Base Maybelline Fit Me (30 ml): 124, 222, 228, 235, 310 | Tono Blush SHEGLAM: On Point, Risky Business, Candy Apple, Devoted | Tono Lip Liner e.l.f.: Dark Cocoa, Truth or Bare, Spill the tea, Baddest Beige, Mauve Aside", "fecha_vencimiento": null, "precio_costo": 577.84, "porcentaje_ganancia": 60.08, "precio_venta": 1295.0, "precio_final": 925.0, "descuento": 28.57, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": true, "activo": true, "imagen_url": "/img/navidad/combo_02_base_blush_lipliner_maybelline.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Set completo de maquillaje diario con tres favoritos virales: base matificante Maybelline Fit Me, rubor líquido SHEGLAM Color Bloom y delineador cremoso de labios e.l.f. Ideal para regalar un look fresco y pulido.", "beneficios": "Ahorro navideño de $10 USD (antes $35) · Acabado natural mate + rubor luminoso · Delineador cremoso de larga duración · Listo para regalar", "ingredientes": "Maybelline Fit Me Matte + Poreless Foundation + SHEGLAM Color Bloom Liquid Blush + e.l.f. Cream Glide Lip Liner", "combo_opciones": [{"label": "Tono Base Maybelline Fit Me (30 ml)", "options": [{"imagen": "/img/productos/tonos/p63_01_maybelline_fitme_foundation__124.jpg", "sku": "MKP-MAY-010", "stock": 2, "value": "124"}, {"imagen": "/img/productos/tonos/p63_01_maybelline_fitme_foundation__222.jpg", "sku": "MKP-MAY-010", "stock": 3, "value": "222"}, {"imagen": "/img/productos/tonos/p63_01_maybelline_fitme_foundation__228.jpg", "sku": "MKP-MAY-010", "stock": 3, "value": "228"}, {"imagen": "/img/productos/tonos/p63_01_maybelline_fitme_foundation__235.jpg", "sku": "MKP-MAY-010", "stock": 3, "value": "235"}, {"imagen": "/img/productos/tonos/p63_01_maybelline_fitme_foundation__310.jpg", "sku": "MKP-MAY-010", "stock": 3, "value": "310"}]}, {"label": "Tono Blush SHEGLAM", "options": [{"imagen": "/img/productos/tonos/p51_01_sheglam_color_bloom__on_point.jpg", "sku": "MKP-SHG-002", "stock": 4, "value": "On Point"}, {"imagen": "/img/productos/tonos/p51_01_sheglam_color_bloom__risky_business.jpg", "sku": "MKP-SHG-002", "stock": 2, "value": "Risky Business"}, {"imagen": "/img/productos/tonos/p51_01_sheglam_color_bloom__candy_apple.jpg", "sku": "MKP-SHG-002", "stock": 5, "value": "Candy Apple"}, {"imagen": "/img/productos/tonos/p51_01_sheglam_color_bloom__devoted.jpg", "sku": "MKP-SHG-002", "stock": 1, "value": "Devoted"}]}, {"label": "Tono Lip Liner e.l.f.", "options": [{"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__dark_cocoa.jpg", "sku": "MKP-ELF-004", "stock": 4, "value": "Dark Cocoa"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__truth_or_bare.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Truth or Bare"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__spill_the_tea.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Spill the tea"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__baddest_beige.jpg", "sku": "MKP-ELF-004", "stock": 2, "value": "Baddest Beige"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__mauve_aside.jpg", "sku": "MKP-ELF-004", "stock": 3, "value": "Mauve Aside"}]}]},
  {"id": 181, "nombre": "Combo Skin 1004 Double Cleansing", "sku": "NAV-CMB-003", "marca": "SKIN1004", "linea": "Navidad", "categoria": "Combos Skincare", "tamano": "Combo 2 piezas", "tono": null, "fecha_vencimiento": null, "precio_costo": 586.08, "porcentaje_ganancia": 70.45, "precio_venta": 1221.0, "precio_final": 999.0, "descuento": 18.18, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": true, "activo": true, "imagen_url": "/img/navidad/combo_03_skin1004_double_cleansing.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "El ritual clásico de doble limpieza coreana con Centella Asiática de Madagascar: disuelve protector solar, maquillaje e impurezas con el aceite limpiador ligero y limpia poros a profundidad sin resecar con la espuma calmante.", "beneficios": "Ahorro navideño de $6 USD (antes $33) · Doble limpieza completa para todo tipo de piel · Calma rojeces y limpia poros sin sensación tirante", "ingredientes": "SKIN1004 Madagascar Centella Light Cleansing Oil (200 ml) + SKIN1004 Madagascar Centella Ampoule Foam (125 ml)"},
  {"id": 182, "nombre": "Madagascar Centella Ampoule Kit (Edición Navideña)", "sku": "NAV-CMB-004", "marca": "SKIN1004", "linea": "Navidad", "categoria": "Combos Skincare", "tamano": "Kit 4 piezas", "tono": null, "fecha_vencimiento": null, "precio_costo": 671.18, "porcentaje_ganancia": 26.79, "precio_venta": 1258.0, "precio_final": 851.0, "descuento": 32.35, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": true, "activo": true, "imagen_url": "/img/navidad/combo_04_skin1004_centella_ampoule_kit.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Estuche coleccionable de regalo con las 4 ampoules icónicas de SKIN1004 para probar y alternar según lo que tu piel necesite: Centella calmante, Tone Brightening iluminadora, Poremizing minimizadora de poros y Tea-Trica para piel con tendencia a imperfecciones.", "beneficios": "Ahorro navideño de $11 USD (antes $34) · 4 tratamientos coreanos en formato regalo · Ideal para descubrir la línea completa de SKIN1004", "ingredientes": "4 Ampoules SKIN1004 Madagascar Centella (Centella, Tone Brightening, Poremizing y Tea-Trica · 30 ml c/u)"},
  {"id": 183, "nombre": "Combo Bioderma Foaming 500ml + Desmaquillante Micelar", "sku": "NAV-CMB-005", "marca": "Bioderma", "linea": "Navidad", "categoria": "Combos Skincare", "tamano": "Combo 2 piezas", "tono": "Versión Gel Bioderma (500 ml): Sensibio (Piel Sensible) | Agua Micelar Bioderma (100 ml): Sébium (Piel Mixta/Grasa), Sensibio (Piel Sensible)", "fecha_vencimiento": null, "precio_costo": 1026.01, "porcentaje_ganancia": 26.22, "precio_venta": 1665.0, "precio_final": 1295.0, "descuento": 22.22, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_05_bioderma_500_micelar.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Dúo dermatológico francés pensado para pieles sensibles y reactivas. Combina el gel espumoso limpiador Bioderma Sensibio tamaño grande de 500 ml con el agua micelar Sensibio H2O para desmaquillar suavemente rostro y ojos.", "beneficios": "Ahorro navideño de $10 USD (antes $45) · Formato familiar de 500 ml + agua micelar · Alta tolerancia dermatológica sin fragancia", "ingredientes": "Bioderma Sensibio Gel Moussant (500 ml) + Bioderma Sensibio H2O Agua Micelar Desmaquillante", "combo_opciones": [{"label": "Versión Gel Bioderma (500 ml)", "options": [{"imagen": "/img/productos/tamanos/skn_bdm_001_500ml.jpg", "sku": "SKN-BDM-001", "stock": 5, "value": "Sensibio (Piel Sensible)"}]}, {"label": "Agua Micelar Bioderma (100 ml)", "options": [{"imagen": "/img/productos/tonos/p15_03_bioderma_micellar__sebium_piel_mixta_grasa.jpg?v=bdm2", "sku": "SKN-BDM-005", "stock": 3, "value": "Sébium (Piel Mixta/Grasa)"}, {"imagen": "/img/productos/tonos/p15_03_bioderma_micellar__sensibio_piel_sensible.jpg?v=bdm2", "sku": "SKN-BDM-005", "stock": 2, "value": "Sensibio (Piel Sensible)"}]}]},
  {"id": 184, "nombre": "Combo Setting Powder HUDA BEAUTY + Lip Liner", "sku": "NAV-CMB-006", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Makeup", "tamano": "Combo 2 piezas", "tono": "Tono Polvo HUDA BEAUTY (6 g): Cherry Blossom, Pound Cake | Tono Lip Liner e.l.f.: Dark Cocoa, Truth or Bare, Spill the tea, Baddest Beige, Mauve Aside", "fecha_vencimiento": null, "precio_costo": 1029.62, "porcentaje_ganancia": 25.77, "precio_venta": 1554.0, "precio_final": 1295.0, "descuento": 16.67, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": true, "activo": true, "imagen_url": "/img/navidad/combo_06_huda_setting_powder_lipliner.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Combo de lujo para sellar el maquillaje con efecto filtro y definir los labios. Incluye el icónico polvo suelto HUDA BEAUTY Easy Bake Mini junto al delineador cremoso e.l.f. Cream Glide Lip Liner.", "beneficios": "Ahorro navideño de $7 USD (antes $42) · Polvo ultrafino que ilumina ojeras sin flashback · Delineador cremoso de trazo preciso", "ingredientes": "HUDA BEAUTY Easy Bake Loose Baking & Setting Powder (Mini) + e.l.f. Cream Glide Lip Liner", "combo_opciones": [{"label": "Tono Polvo HUDA BEAUTY (6 g)", "options": [{"imagen": "/img/productos/tonos/nov_04_huda_easy_bake_mini__cherry_blossom.jpg", "sku": "MKP-HDA-001", "stock": 1, "value": "Cherry Blossom"}, {"imagen": "/img/productos/tonos/nov_04_huda_easy_bake_mini__pound_cake.jpg", "sku": "MKP-HDA-001", "stock": 1, "value": "Pound Cake"}]}, {"label": "Tono Lip Liner e.l.f.", "options": [{"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__dark_cocoa.jpg", "sku": "MKP-ELF-004", "stock": 4, "value": "Dark Cocoa"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__truth_or_bare.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Truth or Bare"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__spill_the_tea.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Spill the tea"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__baddest_beige.jpg", "sku": "MKP-ELF-004", "stock": 2, "value": "Baddest Beige"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__mauve_aside.jpg", "sku": "MKP-ELF-004", "stock": 3, "value": "Mauve Aside"}]}]},
  {"id": 185, "nombre": "Combo Vitamina C The Ordinary + Tónico COSRX", "sku": "NAV-CMB-007", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Skincare", "tamano": "Combo 2 piezas", "tono": null, "fecha_vencimiento": null, "precio_costo": 672.92, "porcentaje_ganancia": 37.46, "precio_venta": 1221.0, "precio_final": 925.0, "descuento": 24.24, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_07_vitamina_c_tonico.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Rutina enfocada en luminosidad, textura uniforme y calma facial. Une la potente Vitamina C Suspension 23% + Esferas de Ácido Hialurónico de The Ordinary con el tónico refrescante en bruma COSRX Centella Water Alcohol-Free.", "beneficios": "Ahorro navideño de $8 USD (antes $33) · Combate opacidad y tono desigual · Tónico calmante sin alcohol con agua de centella", "ingredientes": "The Ordinary Vitamin C Suspension 23% + HA Spheres 2% + COSRX Centella Water Alcohol-Free Toner (150 ml)"},
  {"id": 186, "nombre": "Combo Calmante Purito + Mascarilla Biodance", "sku": "NAV-CMB-008", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Skincare", "tamano": "Combo 2 piezas", "tono": null, "fecha_vencimiento": null, "precio_costo": 551.91, "porcentaje_ganancia": 67.6, "precio_venta": 1221.0, "precio_final": 925.0, "descuento": 24.24, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_08_calmante_purito_biodance.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Regalo perfecto para restaurar la barrera cutánea y lograr efecto glass skin. Combina la crema reparadora con pantenol y bambú de Purito Seoul con la mascarilla de hidrogel viral Bio-Collagen Real Deep Mask de Biodance.", "beneficios": "Ahorro navideño de $8 USD (antes $33) · Repara e hidrata pieles sensibles · Mascarilla de colágeno de efecto luminosidad inmediata", "ingredientes": "Purito Seoul Mighty Bamboo Panthenol Cream (100 ml) + Biodance Bio-Collagen Real Deep Mask"},
  {"id": 187, "nombre": "Combo Cuidado para el Cabello (MIELLE + Elizavecca)", "sku": "NAV-CMB-009", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Self-Care", "tamano": "Combo 2 piezas", "tono": null, "fecha_vencimiento": null, "precio_costo": 433.64, "porcentaje_ganancia": 113.31, "precio_venta": 1221.0, "precio_final": 925.0, "descuento": 24.24, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": true, "activo": true, "imagen_url": "/img/navidad/combo_09_cuidado_cabello_mielle_elizavecca.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "El dúo capilar más buscado para fortalecer desde la raíz y reparar puntas dañadas. Incluye el aceite fortalecedor de romero y menta MIELLE junto al tratamiento intensivo de colágeno y proteínas Elizavecca CER-100.", "beneficios": "Ahorro navideño de $8 USD (antes $33) · Estimula el cuero cabelludo con romero y biotina · Repara suavidad y brillo desde el primer uso", "ingredientes": "MIELLE Rosemary Mint Scalp & Hair Strengthening Oil (59 ml) + Elizavecca CER-100 Collagen Coating Hair Protein Treatment (100 ml)"},
  {"id": 188, "nombre": "Combo Base SPF 42 MISSHA + Blush + Lip Liner", "sku": "NAV-CMB-010", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Makeup", "tamano": "Combo 3 piezas", "tono": "Tono MISSHA BB Cream SPF 42 (50 ml): #13 Bright Beige, #21 Light Beige, #29 Caramel Beige | Tono Blush SHEGLAM: On Point, Risky Business, Candy Apple, Devoted | Tono Lip Liner e.l.f.: Dark Cocoa, Truth or Bare, Spill the tea, Baddest Beige, Mauve Aside", "fecha_vencimiento": null, "precio_costo": 601.59, "porcentaje_ganancia": 59.91, "precio_venta": 1517.0, "precio_final": 962.0, "descuento": 36.59, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_10_missha_bb_blush_lipliner.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Uno de los mayores ahorros de la temporada: la clásica BB Cream coreana MISSHA M Perfect Cover SPF 42 PA+++ combinada con el rubor líquido SHEGLAM Color Bloom y el lápiz labial e.l.f. Cream Glide.", "beneficios": "Ahorro navideño de $15 USD (antes $41) · Cobertura natural con protección solar SPF 42 · Set completo de rostro y labios listo para regalar", "ingredientes": "MISSHA M Perfect Cover BB Cream SPF 42 PA+++ + SHEGLAM Color Bloom Liquid Blush + e.l.f. Cream Glide Lip Liner", "combo_opciones": [{"label": "Tono MISSHA BB Cream SPF 42 (50 ml)", "options": [{"imagen": "/img/productos/tonos/p52_01_missha_bb_cream__13_bright_beige.jpg?v=msh2", "sku": "MKP-MSH-001", "stock": 1, "value": "#13 Bright Beige"}, {"imagen": "/img/productos/tonos/p52_01_missha_bb_cream__21_light_beige.jpg?v=msh2", "sku": "MKP-MSH-001", "stock": 1, "value": "#21 Light Beige"}, {"imagen": "/img/productos/tonos/p52_01_missha_bb_cream__29_caramel_beige.jpg", "sku": "MKP-MSH-001", "stock": 1, "value": "#29 Caramel Beige"}]}, {"label": "Tono Blush SHEGLAM", "options": [{"imagen": "/img/productos/tonos/p51_01_sheglam_color_bloom__on_point.jpg", "sku": "MKP-SHG-002", "stock": 4, "value": "On Point"}, {"imagen": "/img/productos/tonos/p51_01_sheglam_color_bloom__risky_business.jpg", "sku": "MKP-SHG-002", "stock": 2, "value": "Risky Business"}, {"imagen": "/img/productos/tonos/p51_01_sheglam_color_bloom__candy_apple.jpg", "sku": "MKP-SHG-002", "stock": 5, "value": "Candy Apple"}, {"imagen": "/img/productos/tonos/p51_01_sheglam_color_bloom__devoted.jpg", "sku": "MKP-SHG-002", "stock": 1, "value": "Devoted"}]}, {"label": "Tono Lip Liner e.l.f.", "options": [{"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__dark_cocoa.jpg", "sku": "MKP-ELF-004", "stock": 4, "value": "Dark Cocoa"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__truth_or_bare.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Truth or Bare"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__spill_the_tea.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Spill the tea"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__baddest_beige.jpg", "sku": "MKP-ELF-004", "stock": 2, "value": "Baddest Beige"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__mauve_aside.jpg", "sku": "MKP-ELF-004", "stock": 3, "value": "Mauve Aside"}]}]},
  {"id": 189, "nombre": "Combo Elizavecca Protein Ion Injection + Hair Protein Treatment", "sku": "NAV-CMB-011", "marca": "Elizavecca", "linea": "Navidad", "categoria": "Combos Self-Care", "tamano": "Combo 2 piezas", "tono": null, "fecha_vencimiento": null, "precio_costo": 302.66, "porcentaje_ganancia": 144.5, "precio_venta": 1110.0, "precio_final": 740.0, "descuento": 33.33, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_11_elizavecca_duo_cabello.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Tratamiento capilar completo de la línea viral CER-100 de Elizavecca: mascarilla con colágeno para la ducha más esencia reparadora sin enjuague Protein Ion Injection para proteger el cabello del calor y el frizz.", "beneficios": "Ahorro navideño de $10 USD (antes $30) · Reparación intensiva de proteínas y ceramidas · Cabello suave, manejable y con brillo", "ingredientes": "Elizavecca CER-100 Collagen Coating Hair Protein Treatment (100 ml) + Elizavecca CER-100 Collagen Coating Protein Ion Injection (50 ml)"},
  {"id": 190, "nombre": "Combo Coreano de Bolsillo (Beauty of Joseon + ETUDE)", "sku": "NAV-CMB-012", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Skincare", "tamano": "Combo 2 piezas", "tono": "Tono ETUDE Dear Darling Water Tint: Orange Ade, Cherry Ade, Red Grapefruit Ade", "fecha_vencimiento": null, "precio_costo": 603.26, "porcentaje_ganancia": 47.2, "precio_venta": 1184.0, "precio_final": 888.0, "descuento": 25.0, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_12_coreano_bolsillo_boj_etude.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Dos esenciales coreanos prácticos para llevar siempre en la cartera: el bloqueador solar en barra mate Beauty of Joseon para reaplicar sin brillo y la tinta labial ETUDE Dear Darling Water Tint de larga duración.", "beneficios": "Ahorro navideño de $8 USD (antes $32) · Reaplicación solar mate sobre maquillaje · Color ligero y duradero para labios y mejillas", "ingredientes": "Beauty of Joseon Matte Sun Stick Mugwort + Camelia SPF50+ PA++++ + ETUDE Dear Darling Water Tint", "combo_opciones": [{"label": "Tono ETUDE Dear Darling Water Tint", "options": [{"imagen": "/img/productos/tonos/p53_01_etude_water_tint__orange_ade.jpg", "sku": "MKP-ETD-001", "stock": 2, "value": "Orange Ade"}, {"imagen": "/img/productos/tonos/p53_01_etude_water_tint__cherry_ade.jpg", "sku": "MKP-ETD-001", "stock": 2, "value": "Cherry Ade"}, {"imagen": "/img/productos/tonos/p53_01_etude_water_tint__red_grapefruit_ade.jpg", "sku": "MKP-ETD-001", "stock": 2, "value": "Red Grapefruit Ade"}]}]},
  {"id": 191, "nombre": "Combo Anti Acné (celimax Noni + Parches COSRX)", "sku": "NAV-CMB-013", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Skincare", "tamano": "Combo 2 piezas", "tono": null, "fecha_vencimiento": null, "precio_costo": 679.59, "porcentaje_ganancia": 19.78, "precio_venta": 962.0, "precio_final": 814.0, "descuento": 15.38, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_13_anti_acne_celimax_cosrx.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Dúo específico para pieles mixtas a grasas o con brotes activos. Combina la espuma limpiadora con extracto de noni y ácido salicílico de celimax con los parches hidrocoloides COSRX para acelerar la recuperación de granitos.", "beneficios": "Ahorro navideño de $4 USD (antes $26) · Limpieza suave anti-imperfecciones sin resecar · Protección higiénica para brotes puntuales", "ingredientes": "celimax The Real Noni Acne Bubble Cleanser (155 ml) + COSRX Acne Pimple Master Patch (24 parches)"},
  {"id": 192, "nombre": "Combo Contorno + Blush e.l.f. Camo", "sku": "NAV-CMB-014", "marca": "e.l.f.", "linea": "Navidad", "categoria": "Combos Makeup", "tamano": "Combo 2 piezas", "tono": "Tono Contorno e.l.f. Camo: 2 Fair Light | Tono Blush e.l.f. Camo: Peach Perfect, Suave Mauve, Coral Crush, Comin’ in hot Pink, Berry Well", "fecha_vencimiento": null, "precio_costo": 589.9, "porcentaje_ganancia": 50.53, "precio_venta": 1147.0, "precio_final": 888.0, "descuento": 22.58, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_14_contorno_blush_elf.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Dúo de rostro líquido de alta pigmentación de e.l.f.: Camo Liquid Bronzer & Contour para esculpir facciones con facilidad y Camo Liquid Blush para un toque de color fresco y modulable que dura todo el día.", "beneficios": "Ahorro navideño de $7 USD (antes $31) · Fórmulas líquidas fáciles de difuminar · Alta pigmentación con acabado natural", "ingredientes": "e.l.f. Camo Liquid Bronzer & Contour + e.l.f. Camo Liquid Blush", "combo_opciones": [{"label": "Tono Contorno e.l.f. Camo", "options": [{"imagen": "/img/productos/tonos/p49_02_elf_camo_bronzer__2_fair_light.jpg", "sku": "MKP-ELF-013", "stock": 3, "value": "2 Fair Light"}]}, {"label": "Tono Blush e.l.f. Camo", "options": [{"imagen": "/img/productos/tonos/p42_01_elf_camo_blush__peach_perfect.jpg", "sku": "MKP-ELF-002", "stock": 1, "value": "Peach Perfect"}, {"imagen": "/img/productos/tonos/p42_01_elf_camo_blush__suave_mauve.jpg", "sku": "MKP-ELF-002", "stock": 2, "value": "Suave Mauve"}, {"imagen": "/img/productos/tonos/p42_01_elf_camo_blush__coral_crush.jpg", "sku": "MKP-ELF-002", "stock": 2, "value": "Coral Crush"}, {"imagen": "/img/productos/tonos/p42_01_elf_camo_blush__comin_in_hot_pink.jpg", "sku": "MKP-ELF-002", "stock": 2, "value": "Comin’ in hot Pink"}, {"imagen": "/img/productos/tonos/p42_01_elf_camo_blush__berry_well.jpg", "sku": "MKP-ELF-002", "stock": 2, "value": "Berry Well"}]}]},
  {"id": 193, "nombre": "Combo Cushion TIRTIR + Blush e.l.f. + Lip Liner", "sku": "NAV-CMB-015", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Makeup", "tamano": "Combo 3 piezas", "tono": "Tono TIRTIR Cushion Mini (4.5 g): 25N Mocha | Tono Blush e.l.f. Camo: Peach Perfect, Suave Mauve, Coral Crush, Comin’ in hot Pink, Berry Well | Tono Lip Liner e.l.f.: Dark Cocoa, Truth or Bare, Spill the tea, Baddest Beige, Mauve Aside", "fecha_vencimiento": null, "precio_costo": 845.11, "porcentaje_ganancia": 13.83, "precio_venta": 1369.0, "precio_final": 962.0, "descuento": 29.73, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_15_cushion_mini_blush_lipliner_tirtir.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Set viral de maquillaje con el TIRTIR Mask Fit Red Cushion (Mini Size) de acabado semi-mate hasta 72 horas, acompañado del rubor líquido e.l.f. Camo Liquid Blush y delineador de labios e.l.f. Cream Glide.", "beneficios": "Ahorro navideño de $11 USD (antes $37) · Base cushion coreana de larga duración · Trío práctico ideal para cartera y regalos", "ingredientes": "TIRTIR Mask Fit Red Cushion (Mini Size) + e.l.f. Camo Liquid Blush + e.l.f. Cream Glide Lip Liner", "combo_opciones": [{"label": "Tono TIRTIR Cushion Mini (4.5 g)", "options": [{"imagen": "/img/productos/tonos/p54_01_tirtir_mini__25n_mocha.jpg", "sku": "MKP-TIR-002", "stock": 1, "value": "25N Mocha"}]}, {"label": "Tono Blush e.l.f. Camo", "options": [{"imagen": "/img/productos/tonos/p42_01_elf_camo_blush__peach_perfect.jpg", "sku": "MKP-ELF-002", "stock": 1, "value": "Peach Perfect"}, {"imagen": "/img/productos/tonos/p42_01_elf_camo_blush__suave_mauve.jpg", "sku": "MKP-ELF-002", "stock": 2, "value": "Suave Mauve"}, {"imagen": "/img/productos/tonos/p42_01_elf_camo_blush__coral_crush.jpg", "sku": "MKP-ELF-002", "stock": 2, "value": "Coral Crush"}, {"imagen": "/img/productos/tonos/p42_01_elf_camo_blush__comin_in_hot_pink.jpg", "sku": "MKP-ELF-002", "stock": 2, "value": "Comin’ in hot Pink"}, {"imagen": "/img/productos/tonos/p42_01_elf_camo_blush__berry_well.jpg", "sku": "MKP-ELF-002", "stock": 2, "value": "Berry Well"}]}, {"label": "Tono Lip Liner e.l.f.", "options": [{"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__dark_cocoa.jpg", "sku": "MKP-ELF-004", "stock": 4, "value": "Dark Cocoa"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__truth_or_bare.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Truth or Bare"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__spill_the_tea.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Spill the tea"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__baddest_beige.jpg", "sku": "MKP-ELF-004", "stock": 2, "value": "Baddest Beige"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__mauve_aside.jpg", "sku": "MKP-ELF-004", "stock": 3, "value": "Mauve Aside"}]}]},
  {"id": 194, "nombre": "Combo Lip Gloss NYX Jelly Job + Liquid Blush Maybelline", "sku": "NAV-CMB-016", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Makeup", "tamano": "Combo 2 piezas", "tono": "Tono NYX Jelly Job Lip Gloss (7.5 ml): Jellybean, Cherry Jelly, Jelly Filled | Tono Maybelline Sunkisser Blush: Shades On", "fecha_vencimiento": null, "precio_costo": 727.18, "porcentaje_ganancia": 37.38, "precio_venta": 1258.0, "precio_final": 999.0, "descuento": 20.59, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_16_lip_gloss_liquid_blush_nyx.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Combinación jugosa y luminosa para labios y mejillas: brillo labial NYX Jelly Job con efecto espejo no pegajoso más el rubor líquido Maybelline Sunkisser de acabado radiante.", "beneficios": "Ahorro navideño de $7 USD (antes $34) · Brillo efecto vidrio con péptidos y aceite de cereza · Rubor líquido ligero modulable hasta 12 horas", "ingredientes": "NYX Jelly Job Lip Gloss + Maybelline Sunkisser Liquid Blush", "combo_opciones": [{"label": "Tono NYX Jelly Job Lip Gloss (7.5 ml)", "options": [{"imagen": "/img/productos/tonos/nov_02_nyx_jelly_job__jellybean.jpg", "sku": "MKP-NYX-006", "stock": 3, "value": "Jellybean"}, {"imagen": "/img/productos/tonos/nov_02_nyx_jelly_job__cherry_jelly.jpg", "sku": "MKP-NYX-006", "stock": 2, "value": "Cherry Jelly"}, {"imagen": "/img/productos/tonos/nov_02_nyx_jelly_job__jelly_filled.jpg", "sku": "MKP-NYX-006", "stock": 1, "value": "Jelly Filled"}]}, {"label": "Tono Maybelline Sunkisser Blush", "options": [{"imagen": "/img/productos/p58_01_maybelline_sunkisser_shades.jpg", "sku": "MKP-MAY-002", "stock": 3, "value": "Shades On"}]}]},
  {"id": 195, "nombre": "Combo Good Molecules: Cleansing o Discoloration + Hyaluronic Acid", "sku": "NAV-CMB-017", "marca": "Good Molecules", "linea": "Navidad", "categoria": "Combos Skincare", "tamano": "Combo 2 piezas (a elegir)", "tono": "Primer producto Good Molecules: Hydrating Facial Cleansing Gel (200 ml), Discoloration Correcting Serum (30 ml)", "fecha_vencimiento": null, "precio_costo": 664.89, "porcentaje_ganancia": 50.25, "precio_venta": 1332.0, "precio_final": 999.0, "descuento": 25.0, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_17_good_molecules_hydrating_hyaluronic.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Arma tu dúo de Good Molecules eligiendo entre el gel limpiador facial hidratante (Hydrating Facial Cleansing Gel) o el suero antimanchas (Discoloration Correcting Serum), siempre acompañado del Hyaluronic Acid Serum para hidratación profunda.", "beneficios": "Ahorro navideño de $9 USD (antes $36) · Elige tu combinación preferida · Fórmulas limpias con activos efectivos para uso diario", "ingredientes": "A elegir: Good Molecules Hydrating Facial Cleansing Gel o Discoloration Correcting Serum + Good Molecules Hyaluronic Acid Serum", "combo_opciones": [{"label": "Primer producto Good Molecules", "options": [{"imagen": "/img/productos/p18_01_gm_cleansing_gel.jpg", "sku": "SKN-GDM-007", "stock": 1, "value": "Hydrating Facial Cleansing Gel (200 ml)"}, {"imagen": "/img/productos/p17_01_gm_discoloration_serum.jpg", "sku": "SKN-GDM-004", "stock": 1, "value": "Discoloration Correcting Serum (30 ml)"}]}]},
  {"id": 196, "nombre": "Combo Ampoule Calming celimax + Parches para Acné", "sku": "NAV-CMB-018", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Skincare", "tamano": "Combo 2 piezas", "tono": null, "fecha_vencimiento": null, "precio_costo": 815.68, "porcentaje_ganancia": 27.01, "precio_venta": 1295.0, "precio_final": 1036.0, "descuento": 20.0, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_18_celimax_ampoule_parches_acne.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Dúo calmante coreano ideal para pieles sensibles o con brotes: combina la ampolla antioxidante celimax The Real Noni Energy Ampoule con los parches hidrocoloides Elizavecca Witch Piggy Hell Pore Blemish Spot Patch.", "beneficios": "Ahorro navideño de $7 USD (antes $35) · Calma rojeces y revitaliza con extracto de noni · Parches discretos para brotes localizados", "ingredientes": "celimax The Real Noni Energy Ampoule (30 ml) + Elizavecca Witch Piggy Hell Pore Blemish Spot Patch"},
  {"id": 197, "nombre": "Lip Combo 1: NYX Fat Oil Lip Drip + Lip Liner", "sku": "NAV-CMB-019", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Makeup", "tamano": "Combo 2 piezas", "tono": "Tono NYX Fat Oil Lip Drip: 04 That’s Chic, 07 Scrollin, 08 Status Update | Tono Lip Liner e.l.f.: Dark Cocoa, Truth or Bare, Spill the tea, Baddest Beige, Mauve Aside", "fecha_vencimiento": null, "precio_costo": 363.31, "porcentaje_ganancia": 62.95, "precio_venta": 814.0, "precio_final": 592.0, "descuento": 27.27, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_19_lip_combo_1_nyx.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Dúo labial súper accesible y listo para regalar: une el aceite labial viral NYX Fat Oil Lip Drip de hidratación brillante con el delineador cremoso e.l.f. Cream Glide Lip Liner.", "beneficios": "Ahorro navideño de $6 USD (antes $22) · Regalo ideal por menos de $20 USD · Brillo hidratante hasta 12 horas con definición precisa", "ingredientes": "NYX Fat Oil Lip Drip + e.l.f. Cream Glide Lip Liner", "combo_opciones": [{"label": "Tono NYX Fat Oil Lip Drip", "options": [{"imagen": "/img/productos/tonos/p36_01_nyx_fat_oil__04_that_s_chic.jpg", "sku": "MKP-NYX-001", "stock": 3, "value": "04 That’s Chic"}, {"imagen": "/img/productos/tonos/p36_01_nyx_fat_oil__07_scrollin.jpg", "sku": "MKP-NYX-001", "stock": 1, "value": "07 Scrollin"}, {"imagen": "/img/productos/tonos/p36_01_nyx_fat_oil__08_status_update.jpg", "sku": "MKP-NYX-001", "stock": 2, "value": "08 Status Update"}]}, {"label": "Tono Lip Liner e.l.f.", "options": [{"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__dark_cocoa.jpg", "sku": "MKP-ELF-004", "stock": 4, "value": "Dark Cocoa"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__truth_or_bare.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Truth or Bare"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__spill_the_tea.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Spill the tea"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__baddest_beige.jpg", "sku": "MKP-ELF-004", "stock": 2, "value": "Baddest Beige"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__mauve_aside.jpg", "sku": "MKP-ELF-004", "stock": 3, "value": "Mauve Aside"}]}]},
  {"id": 198, "nombre": "Lip Combo 2: e.l.f. Lip Oil + Lip Liner (5 opciones)", "sku": "NAV-CMB-020", "marca": "e.l.f.", "linea": "Navidad", "categoria": "Combos Makeup", "tamano": "Combo 2 piezas", "tono": "Tono e.l.f. Glow Reviver Lip Oil: Pink Quartz, Red Delicious, Honey Talks, Rose Envy | Tono Lip Liner e.l.f.: Dark Cocoa, Truth or Bare, Spill the tea, Baddest Beige, Mauve Aside", "fecha_vencimiento": null, "precio_costo": 412.26, "porcentaje_ganancia": 61.55, "precio_venta": 851.0, "precio_final": 666.0, "descuento": 21.74, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_20_lip_combo_2_elf.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Dúo de labios e.l.f. con acabado ultra brillante y nutritivo. Elige tu tono favorito entre las 5 opciones de e.l.f. Glow Reviver Lip Oil acompañado del lápiz labial Cream Glide Lip Liner.", "beneficios": "Ahorro navideño de $5 USD (antes $23) · Elegir entre 5 tonos de Glow Reviver Lip Oil · Fórmula nutritiva con escualano y aceites vegetales", "ingredientes": "e.l.f. Glow Reviver Lip Oil (a elegir entre 5 tonos) + e.l.f. Cream Glide Lip Liner", "combo_opciones": [{"label": "Tono e.l.f. Glow Reviver Lip Oil", "options": [{"imagen": "/img/productos/tonos/p45_01_elf_lip_oil__pink_quartz.jpg", "sku": "MKP-ELF-005", "stock": 3, "value": "Pink Quartz"}, {"imagen": "/img/productos/tonos/p45_01_elf_lip_oil__red_delicious.jpg", "sku": "MKP-ELF-005", "stock": 3, "value": "Red Delicious"}, {"imagen": "/img/productos/tonos/p45_01_elf_lip_oil__honey_talks.jpg", "sku": "MKP-ELF-005", "stock": 3, "value": "Honey Talks"}, {"imagen": "/img/productos/tonos/p45_01_elf_lip_oil__rose_envy.jpg", "sku": "MKP-ELF-005", "stock": 2, "value": "Rose Envy"}]}, {"label": "Tono Lip Liner e.l.f.", "options": [{"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__dark_cocoa.jpg", "sku": "MKP-ELF-004", "stock": 4, "value": "Dark Cocoa"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__truth_or_bare.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Truth or Bare"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__spill_the_tea.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Spill the tea"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__baddest_beige.jpg", "sku": "MKP-ELF-004", "stock": 2, "value": "Baddest Beige"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__mauve_aside.jpg", "sku": "MKP-ELF-004", "stock": 3, "value": "Mauve Aside"}]}]},
  {"id": 199, "nombre": "Lip Combo 3: rhode Peptide Lip Tint + Lip Liner", "sku": "NAV-CMB-021", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Makeup", "tamano": "Combo 2 piezas", "tono": "Tono rhode Peptide Lip Tint: Espresso | Tono Lip Liner e.l.f.: Dark Cocoa, Truth or Bare, Spill the tea, Baddest Beige, Mauve Aside", "fecha_vencimiento": null, "precio_costo": 745.46, "porcentaje_ganancia": 43.94, "precio_venta": 1369.0, "precio_final": 1073.0, "descuento": 21.62, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": true, "activo": true, "imagen_url": "/img/navidad/combo_21_lip_combo_3_rhode.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "El dúo labial más deseado de la temporada: el viral rhode Peptide Lip Tint con péptidos y manteca de karité junto al delineador cremoso e.l.f. Cream Glide Lip Liner para unos labios definidos y luminosos.", "beneficios": "Ahorro navideño de $8 USD (antes $37) · Hidratación restauradora con color translúcido · Edición limitada de Navidad", "ingredientes": "rhode Peptide Lip Tint + e.l.f. Cream Glide Lip Liner", "combo_opciones": [{"label": "Tono rhode Peptide Lip Tint", "options": [{"imagen": "/img/productos/tonos/p67_01_rhode_peptide_tint__espresso.jpg", "sku": "MKP-RHD-001", "stock": 1, "value": "Espresso"}]}, {"label": "Tono Lip Liner e.l.f.", "options": [{"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__dark_cocoa.jpg", "sku": "MKP-ELF-004", "stock": 4, "value": "Dark Cocoa"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__truth_or_bare.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Truth or Bare"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__spill_the_tea.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Spill the tea"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__baddest_beige.jpg", "sku": "MKP-ELF-004", "stock": 2, "value": "Baddest Beige"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__mauve_aside.jpg", "sku": "MKP-ELF-004", "stock": 3, "value": "Mauve Aside"}]}]},
  {"id": 200, "nombre": "Combo Blush SHEGLAM + Lápiz Labial e.l.f.", "sku": "NAV-CMB-022", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Makeup", "tamano": "Combo 2 piezas", "tono": "Tono Blush SHEGLAM: On Point, Risky Business, Candy Apple, Devoted | Tono Lip Liner e.l.f.: Dark Cocoa, Truth or Bare, Spill the tea, Baddest Beige, Mauve Aside", "fecha_vencimiento": null, "precio_costo": 315.21, "porcentaje_ganancia": 76.07, "precio_venta": 740.0, "precio_final": 555.0, "descuento": 25.0, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_22_blush_lapiz_labial_sheglam.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "El detalle navideño perfecto para amigo secreto o autorregalo: combina el rubor líquido SHEGLAM Color Bloom de textura gel-crema con el lápiz labial cremoso e.l.f. Cream Glide Lip Liner.", "beneficios": "Ahorro navideño de $5 USD (antes $20) · Combo regalo súper accesible por $15 USD · Dos básicos de maquillaje en un regalo listo", "ingredientes": "SHEGLAM Color Bloom Liquid Blush + e.l.f. Cream Glide Lip Liner", "combo_opciones": [{"label": "Tono Blush SHEGLAM", "options": [{"imagen": "/img/productos/tonos/p51_01_sheglam_color_bloom__on_point.jpg", "sku": "MKP-SHG-002", "stock": 4, "value": "On Point"}, {"imagen": "/img/productos/tonos/p51_01_sheglam_color_bloom__risky_business.jpg", "sku": "MKP-SHG-002", "stock": 2, "value": "Risky Business"}, {"imagen": "/img/productos/tonos/p51_01_sheglam_color_bloom__candy_apple.jpg", "sku": "MKP-SHG-002", "stock": 5, "value": "Candy Apple"}, {"imagen": "/img/productos/tonos/p51_01_sheglam_color_bloom__devoted.jpg", "sku": "MKP-SHG-002", "stock": 1, "value": "Devoted"}]}, {"label": "Tono Lip Liner e.l.f.", "options": [{"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__dark_cocoa.jpg", "sku": "MKP-ELF-004", "stock": 4, "value": "Dark Cocoa"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__truth_or_bare.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Truth or Bare"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__spill_the_tea.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Spill the tea"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__baddest_beige.jpg", "sku": "MKP-ELF-004", "stock": 2, "value": "Baddest Beige"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__mauve_aside.jpg", "sku": "MKP-ELF-004", "stock": 3, "value": "Mauve Aside"}]}]},
  {"id": 201, "nombre": "Combo Blush Pixi On-the-Glow + Lip Liner", "sku": "NAV-CMB-023", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Makeup", "tamano": "Combo 2 piezas", "tono": "Tono Pixi On-the-Glow Blush: Fleur, CheekTone, Juicy, Ruby | Tono Lip Liner e.l.f.: Dark Cocoa, Truth or Bare, Spill the tea, Baddest Beige, Mauve Aside", "fecha_vencimiento": null, "precio_costo": 745.46, "porcentaje_ganancia": 38.97, "precio_venta": 1369.0, "precio_final": 1036.0, "descuento": 24.32, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_23_blush_lipliner_pixi.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Rubor en barra hidratante Pixi On-the-Glow enriquecido con ginseng, aloe vera y extractos frutales, combinado con el lápiz delineador de labios e.l.f. Cream Glide para un look fresco en segundos.", "beneficios": "Ahorro navideño de $9 USD (antes $37) · Rubor en barra hidratante apto para mejillas y labios · Acabado glow saludable", "ingredientes": "Pixi On-the-Glow Blush + e.l.f. Cream Glide Lip Liner", "combo_opciones": [{"label": "Tono Pixi On-the-Glow Blush", "options": [{"imagen": "/img/productos/tonos/p65_01_pixi_ontheglow_blush__fleur.jpg", "sku": "MKP-PIX-001", "stock": 1, "value": "Fleur"}, {"imagen": "/img/productos/tonos/p65_01_pixi_ontheglow_blush__cheektone.jpg", "sku": "MKP-PIX-001", "stock": 1, "value": "CheekTone"}, {"imagen": "/img/productos/tonos/p65_01_pixi_ontheglow_blush__juicy.jpg", "sku": "MKP-PIX-001", "stock": 2, "value": "Juicy"}, {"imagen": "/img/productos/tonos/p65_01_pixi_ontheglow_blush__ruby.jpg", "sku": "MKP-PIX-001", "stock": 1, "value": "Ruby"}]}, {"label": "Tono Lip Liner e.l.f.", "options": [{"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__dark_cocoa.jpg", "sku": "MKP-ELF-004", "stock": 4, "value": "Dark Cocoa"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__truth_or_bare.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Truth or Bare"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__spill_the_tea.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Spill the tea"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__baddest_beige.jpg", "sku": "MKP-ELF-004", "stock": 2, "value": "Baddest Beige"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__mauve_aside.jpg", "sku": "MKP-ELF-004", "stock": 3, "value": "Mauve Aside"}]}]},
  {"id": 202, "nombre": "Combo Halo Glow + Gloss + Lip Liner e.l.f.", "sku": "NAV-CMB-024", "marca": "e.l.f.", "linea": "Navidad", "categoria": "Combos Makeup", "tamano": "Combo 3 piezas", "tono": "Tono e.l.f. Halo Glow (31.5 ml): 0.5 Fair, 5 Medium | Tono e.l.f. Lip Oil: Pink Quartz, Red Delicious, Honey Talks, Rose Envy | Tono Lip Liner e.l.f.: Dark Cocoa, Truth or Bare, Spill the tea, Baddest Beige, Mauve Aside", "fecha_vencimiento": null, "precio_costo": 738.0, "porcentaje_ganancia": 75.47, "precio_venta": 1776.0, "precio_final": 1295.0, "descuento": 27.08, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_24_base_gloss_lipliner_elf.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Trío completo de maquillaje e.l.f. con ahorro especial de $13 USD: incluye la base iluminadora viral e.l.f. Halo Glow Liquid Filter, el aceite labial brillante Glow Reviver Lip Oil y el lápiz labial Cream Glide.", "beneficios": "Ahorro navideño de $13 USD (antes $48) · Look completo de rostro luminoso y labios glossy · Fórmulas veganas y cruelty-free", "ingredientes": "e.l.f. Halo Glow Liquid Filter + e.l.f. Glow Reviver Lip Oil + e.l.f. Cream Glide Lip Liner", "combo_opciones": [{"label": "Tono e.l.f. Halo Glow (31.5 ml)", "options": [{"imagen": "/img/productos/tonos/p43_01_elf_halo_glow_filter__0_5_fair.jpg", "sku": "MKP-ELF-003", "stock": 1, "value": "0.5 Fair"}, {"imagen": "/img/productos/tonos/p43_01_elf_halo_glow_filter__5_medium.jpg", "sku": "MKP-ELF-003", "stock": 2, "value": "5 Medium"}]}, {"label": "Tono e.l.f. Lip Oil", "options": [{"imagen": "/img/productos/tonos/p45_01_elf_lip_oil__pink_quartz.jpg", "sku": "MKP-ELF-005", "stock": 3, "value": "Pink Quartz"}, {"imagen": "/img/productos/tonos/p45_01_elf_lip_oil__red_delicious.jpg", "sku": "MKP-ELF-005", "stock": 3, "value": "Red Delicious"}, {"imagen": "/img/productos/tonos/p45_01_elf_lip_oil__honey_talks.jpg", "sku": "MKP-ELF-005", "stock": 3, "value": "Honey Talks"}, {"imagen": "/img/productos/tonos/p45_01_elf_lip_oil__rose_envy.jpg", "sku": "MKP-ELF-005", "stock": 2, "value": "Rose Envy"}]}, {"label": "Tono Lip Liner e.l.f.", "options": [{"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__dark_cocoa.jpg", "sku": "MKP-ELF-004", "stock": 4, "value": "Dark Cocoa"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__truth_or_bare.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Truth or Bare"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__spill_the_tea.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Spill the tea"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__baddest_beige.jpg", "sku": "MKP-ELF-004", "stock": 2, "value": "Baddest Beige"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__mauve_aside.jpg", "sku": "MKP-ELF-004", "stock": 3, "value": "Mauve Aside"}]}]},
  {"id": 203, "nombre": "Skin 1004 Travel Kit Poremizing (Edición Navideña)", "sku": "NAV-CMB-025", "marca": "SKIN1004", "linea": "Navidad", "categoria": "Combos Skincare", "tamano": "Kit 4 piezas", "tono": null, "fecha_vencimiento": null, "precio_costo": 586.08, "porcentaje_ganancia": 38.89, "precio_venta": 999.0, "precio_final": 814.0, "descuento": 18.52, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_25_skin1004_travel_kit_poremizing.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Kit de viaje completo de 4 pasos de la línea Poremizing de SKIN1004 con Sal Rosa del Himalaya y Centella Asiática, formulado para limpiar poros, controlar el exceso de sebo y suavizar la textura de la piel.", "beneficios": "Ahorro navideño de $5 USD (antes $27) · Rutina completa de 4 pasos en tamaño viaje · Ideal para piel mixta a grasa", "ingredientes": "SKIN1004 Madagascar Centella Poremizing Travel Kit (Espuma limpiadora, tónico, ampoule y crema gel ligera)"},
  {"id": 204, "nombre": "Combo Set de 18 Brochas + Blush e.l.f.", "sku": "NAV-CMB-026", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Makeup", "tamano": "Combo 2 piezas (19 artículos)", "tono": "Tono Blush e.l.f. Camo: Peach Perfect, Suave Mauve, Coral Crush, Comin’ in hot Pink, Berry Well", "fecha_vencimiento": null, "precio_costo": 750.48, "porcentaje_ganancia": 38.04, "precio_venta": 1369.0, "precio_final": 1036.0, "descuento": 24.32, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_26_set_18_brochas_blush.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Regalo súper completo para amantes del maquillaje: set profesional BS-MALL de 18 brochas ultrasuaves para rostro y ojos junto al rubor líquido de alta pigmentación e.l.f. Camo Liquid Blush.", "beneficios": "Ahorro navideño de $9 USD (antes $37) · 18 brochas sintéticas premium + rubor líquido · Presentación espectacular para regalar", "ingredientes": "BS-MALL Makeup Brush Set 18 Pcs Professional + e.l.f. Camo Liquid Blush", "combo_opciones": [{"label": "Tono Blush e.l.f. Camo", "options": [{"imagen": "/img/productos/tonos/p42_01_elf_camo_blush__peach_perfect.jpg", "sku": "MKP-ELF-002", "stock": 1, "value": "Peach Perfect"}, {"imagen": "/img/productos/tonos/p42_01_elf_camo_blush__suave_mauve.jpg", "sku": "MKP-ELF-002", "stock": 2, "value": "Suave Mauve"}, {"imagen": "/img/productos/tonos/p42_01_elf_camo_blush__coral_crush.jpg", "sku": "MKP-ELF-002", "stock": 2, "value": "Coral Crush"}, {"imagen": "/img/productos/tonos/p42_01_elf_camo_blush__comin_in_hot_pink.jpg", "sku": "MKP-ELF-002", "stock": 2, "value": "Comin’ in hot Pink"}, {"imagen": "/img/productos/tonos/p42_01_elf_camo_blush__berry_well.jpg", "sku": "MKP-ELF-002", "stock": 2, "value": "Berry Well"}]}]},
  {"id": 205, "nombre": "Combo Base Maybelline 30H + Sellador TIRTIR", "sku": "NAV-CMB-027", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Makeup", "tamano": "Combo 2 piezas", "tono": "Tono Base Maybelline Super Stay 30H (30 ml): 110, 120, 128, 220, 250", "fecha_vencimiento": null, "precio_costo": 669.05, "porcentaje_ganancia": 54.85, "precio_venta": 1554.0, "precio_final": 1036.0, "descuento": 33.33, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_27_base_sellador_maybelline_tirtir.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Combinación de larga duración pensada para fiestas y eventos de diciembre: base luminosa mate Maybelline Super Stay Lumi-Matte 30H más el spray fijador TIRTIR Mask Fit Make Up Fixer para un acabado intacto por horas.", "beneficios": "Ahorro navideño de $14 USD (antes $42) · Maquillaje resistente al calor y la humedad · Fijación ligera que no reseca", "ingredientes": "Maybelline Super Stay Lumi-Matte Foundation (30H) + TIRTIR Mask Fit Makeup Fixer", "combo_opciones": [{"label": "Tono Base Maybelline Super Stay 30H (30 ml)", "options": [{"imagen": "/img/productos/tonos/p64_01_maybelline_lumi_matte__110.jpg", "sku": "MKP-MAY-011", "stock": 1, "value": "110"}, {"imagen": "/img/productos/tonos/p64_01_maybelline_lumi_matte__120.jpg", "sku": "MKP-MAY-011", "stock": 2, "value": "120"}, {"imagen": "/img/productos/tonos/p64_01_maybelline_lumi_matte__128.jpg", "sku": "MKP-MAY-011", "stock": 1, "value": "128"}, {"imagen": "/img/productos/tonos/p64_01_maybelline_lumi_matte__220.jpg", "sku": "MKP-MAY-011", "stock": 1, "value": "220"}, {"imagen": "/img/productos/tonos/p64_01_maybelline_lumi_matte__250.jpg", "sku": "MKP-MAY-011", "stock": 3, "value": "250"}]}]},
  {"id": 206, "nombre": "Combo Acne Set The Ordinary + Parches para Acné", "sku": "NAV-CMB-028", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Skincare", "tamano": "Combo 4 piezas", "tono": null, "fecha_vencimiento": null, "precio_costo": 654.07, "porcentaje_ganancia": 64.05, "precio_venta": 1517.0, "precio_final": 1073.0, "descuento": 29.27, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_28_acne_set_the_ordinary_parches.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Protocolo dermatológico completo de 3 pasos para piel con tendencia acneica de The Ordinary (limpiador, solución de ácido salicílico 2% y gel hidratante) potenciado con los parches hidrocoloides de COSRX.", "beneficios": "Ahorro navideño de $12 USD (antes $41) · Rutina completa de 3 pasos + 24 parches hidrocoloides · Ayuda a destapar poros y controlar brotes", "ingredientes": "The Ordinary The Acne Set (Glucoside Foaming Cleanser, Salicylic Acid 2% Solution, Natural Moisturizing Factors + Beta Glucan) + COSRX Acne Pimple Master Patch"},
  {"id": 207, "nombre": "Combo Duo Balm + Lápiz de Ceja e.l.f.", "sku": "NAV-CMB-029", "marca": "e.l.f.", "linea": "Navidad", "categoria": "Combos Makeup", "tamano": "Combo 3 piezas", "tono": "Aroma e.l.f. Squeeze Me Duo Balm: Mango & Watermelon, Bubblegum & Cherry", "fecha_vencimiento": null, "precio_costo": 481.0, "porcentaje_ganancia": 46.15, "precio_venta": 851.0, "precio_final": 703.0, "descuento": 17.39, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_29_duo_balm_lapiz_ceja_elf.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Regalo juvenil y práctico para el día a día: estuche e.l.f. Squeeze Me More Lip Balm Duo (aromas Mango & Watermelon con manteca de karité) junto al lápiz de cejas con cepillo Instant Lift Brow Pencil.", "beneficios": "Ahorro navideño de $4 USD (antes $23) · Dos bálsamos labiales hidratantes + lápiz de cejas con spoolie · Regalo ideal por menos de $20 USD", "ingredientes": "e.l.f. Squeeze Me More Lip Balm Duo (Mango & Watermelon) + e.l.f. Instant Lift Brow Pencil", "combo_opciones": [{"label": "Aroma e.l.f. Squeeze Me Duo Balm", "options": [{"imagen": "/img/productos/tonos/p47_03_elf_squeeze_me_duo__mango_watermelon.jpg", "sku": "MKP-ELF-009", "stock": 2, "value": "Mango & Watermelon"}, {"imagen": "/img/productos/tonos/p47_03_elf_squeeze_me_duo__bubblegum_cherry.jpg", "sku": "MKP-ELF-009", "stock": 2, "value": "Bubblegum & Cherry"}]}]},
  {"id": 208, "nombre": "Combo Sol de Janeiro Cheirosa 40 + Elizavecca CER-100", "sku": "NAV-CMB-030", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Self-Care", "tamano": "Combo 2 piezas", "tono": "Aroma Sol de Janeiro Mist (90 ml): Cheirosa 40", "fecha_vencimiento": null, "precio_costo": 1024.9, "porcentaje_ganancia": 37.18, "precio_venta": 2072.0, "precio_final": 1406.0, "descuento": 32.14, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": true, "activo": true, "imagen_url": "/img/navidad/combo_30_sol_de_janeiro_elizavecca.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Nuestro mayor ahorro de Navidad ($18 USD de descuento): la fragancia corporal y capilar Sol de Janeiro Cheirosa 40 (ciruela negra, crema de vainilla y maderas cálidas) junto al tratamiento capilar reparador Elizavecca CER-100.", "beneficios": "Ahorro navideño de $18 USD (antes $56) · Regalo premium de self-care · Aroma irresistible de larga duración + reparación capilar con colágeno", "ingredientes": "Sol de Janeiro Cheirosa 40 Perfume Mist + Elizavecca CER-100 Collagen Coating Hair Protein Treatment (100 ml)", "combo_opciones": [{"label": "Aroma Sol de Janeiro Mist (90 ml)", "options": [{"imagen": "/img/productos/p70_01_sdj_cheirosa_40.jpg", "sku": "SLF-SDJ-001", "stock": 1, "value": "Cheirosa 40"}]}]},
  {"id": 209, "nombre": "Skin 1004 Travel Kit Hyalu-Cica (Edición Navideña)", "sku": "NAV-CMB-031", "marca": "SKIN1004", "linea": "Navidad", "categoria": "Combos Skincare", "tamano": "Kit 4 piezas", "tono": null, "fecha_vencimiento": null, "precio_costo": 669.44, "porcentaje_ganancia": 21.59, "precio_venta": 999.0, "precio_final": 814.0, "descuento": 18.52, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_31_skin1004_travel_kit_hyalucica.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Kit de viaje completo de 4 pasos de la línea ultra hidratante Hyalu-Cica de SKIN1004, enriquecido con 5 tipos de ácido hialurónico y Centella Asiática para hidratar y calmar todo tipo de piel.", "beneficios": "Ahorro navideño de $5 USD (antes $27) · Rutina completa de hidratación profunda en 4 pasos · Tamaño ideal para viaje o regalo", "ingredientes": "SKIN1004 Madagascar Centella Hyalu-Cica Travel Kit (4 pasos esenciales de hidratación)"},
  {"id": 210, "nombre": "Combo Cushion Full Size TIRTIR + Blush SHEGLAM", "sku": "NAV-CMB-032", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Makeup", "tamano": "Combo 2 piezas", "tono": "Tono TIRTIR Cushion Full Size (18 g): 23N Sand, 25N Mocha | Tono Blush SHEGLAM: On Point, Risky Business, Candy Apple, Devoted", "fecha_vencimiento": null, "precio_costo": 889.73, "porcentaje_ganancia": 28.92, "precio_venta": 1480.0, "precio_final": 1147.0, "descuento": 22.5, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_32_cushion_full_blush_tirtir.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Dúo estrella de maquillaje de rostro: base cushion coreana TIRTIR Mask Fit Red Cushion en presentación Full Size de alta cobertura ligera más el rubor líquido SHEGLAM Color Bloom.", "beneficios": "Ahorro navideño de $9 USD (antes $40) · TIRTIR Cushion tamaño completo (18 g) + rubor líquido · Acabado impecable de larga duración", "ingredientes": "TIRTIR Mask Fit Red Cushion (Full Size 18 g) + SHEGLAM Color Bloom Liquid Blush", "combo_opciones": [{"label": "Tono TIRTIR Cushion Full Size (18 g)", "options": [{"imagen": "/img/productos/tonos/p54_01_tirtir_red_cushion__23n_sand.jpg", "sku": "MKP-TIR-001", "stock": 1, "value": "23N Sand"}, {"imagen": "/img/productos/tonos/p54_01_tirtir_red_cushion__25n_mocha.jpg", "sku": "MKP-TIR-001", "stock": 1, "value": "25N Mocha"}]}, {"label": "Tono Blush SHEGLAM", "options": [{"imagen": "/img/productos/tonos/p51_01_sheglam_color_bloom__on_point.jpg", "sku": "MKP-SHG-002", "stock": 4, "value": "On Point"}, {"imagen": "/img/productos/tonos/p51_01_sheglam_color_bloom__risky_business.jpg", "sku": "MKP-SHG-002", "stock": 2, "value": "Risky Business"}, {"imagen": "/img/productos/tonos/p51_01_sheglam_color_bloom__candy_apple.jpg", "sku": "MKP-SHG-002", "stock": 5, "value": "Candy Apple"}, {"imagen": "/img/productos/tonos/p51_01_sheglam_color_bloom__devoted.jpg", "sku": "MKP-SHG-002", "stock": 1, "value": "Devoted"}]}]},
  {"id": 211, "nombre": "Combo Moisturising Cream CeraVe + Lip Repair Aquaphor", "sku": "NAV-CMB-033", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Skincare", "tamano": "Combo 2 piezas", "tono": null, "fecha_vencimiento": null, "precio_costo": 730.75, "porcentaje_ganancia": 51.9, "precio_venta": 1480.0, "precio_final": 1110.0, "descuento": 25.0, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_33_cerave_cream_aquaphor_lip.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "El clásico infalible de hidratación dermatológica para piel seca a muy seca: tarro de CeraVe Moisturising Cream con 3 ceramidas esenciales y ácido hialurónico junto al bálsamo reparador Aquaphor Lip Repair Stick.", "beneficios": "Ahorro navideño de $10 USD (antes $40) · Restaura la barrera cutánea de rostro y cuerpo · Alivio inmediato para labios secos y agrietados", "ingredientes": "CeraVe Moisturizing Cream (tarro) + Aquaphor Lip Repair Stick"},
  {"id": 212, "nombre": "Combo Bioderma Foaming 200ml + Hyaluronic Acid Good Molecules", "sku": "NAV-CMB-034", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Skincare", "tamano": "Combo 2 piezas", "tono": "Versión Gel Bioderma (200 ml): Sensibio (Piel Sensible), Sébium (Piel Mixta/Grasa)", "fecha_vencimiento": null, "precio_costo": 856.29, "porcentaje_ganancia": 38.27, "precio_venta": 1517.0, "precio_final": 1184.0, "descuento": 21.95, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_34_bioderma_200_hyaluronic.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Dúo dermatológico de limpieza e hidratación diaria: gel espumoso limpiador Bioderma Sensibio 200 ml que respeta la piel sensible acompañado del Hyaluronic Acid Serum de Good Molecules para una piel jugosa y suave.", "beneficios": "Ahorro navideño de $9 USD (antes $41) · Limpieza suave sin jabón ni fragancia · Hidratación profunda que retiene la humedad de la piel", "ingredientes": "Bioderma Sensibio Gel Moussant (200 ml) + Good Molecules Hyaluronic Acid Serum", "combo_opciones": [{"label": "Versión Gel Bioderma (200 ml)", "options": [{"imagen": "/img/productos/tamanos/skn_bdm_002_200ml.jpg", "sku": "SKN-BDM-002", "stock": 13, "value": "Sensibio (Piel Sensible)"}, {"imagen": "/img/productos/tamanos/skn_bdm_004_200ml.jpg", "sku": "SKN-BDM-004", "stock": 5, "value": "Sébium (Piel Mixta/Grasa)"}]}]},
  {"id": 213, "nombre": "Lip Combo 4: Maybelline Lifter Gloss + Lip Liner", "sku": "NAV-CMB-035", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Makeup", "tamano": "Combo 2 piezas", "tono": "Tono Maybelline Lifter Gloss: Pearl, Moon, Sweetheart | Tono Lip Liner e.l.f.: Dark Cocoa, Truth or Bare, Spill the tea, Baddest Beige, Mauve Aside", "fecha_vencimiento": null, "precio_costo": 417.27, "porcentaje_ganancia": 59.61, "precio_venta": 851.0, "precio_final": 666.0, "descuento": 21.74, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_35_lip_combo_4_lifter_gloss.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Dúo labial de brillo hidratante con ácido hialurónico: el icónico Maybelline Lifter Gloss que aporta volumen y brillo espejo, combinado con el delineador cremoso e.l.f. Cream Glide Lip Liner.", "beneficios": "Ahorro navideño de $5 USD (antes $23) · Brillo hidratante con ácido hialurónico · Elige tus tonos disponibles en inventario", "ingredientes": "Maybelline Lifter Gloss + e.l.f. Cream Glide Lip Liner", "combo_opciones": [{"label": "Tono Maybelline Lifter Gloss", "options": [{"imagen": "/img/productos/tonos/p60_01_maybelline_lifter_gloss__pearl.jpg", "sku": "MKP-MAY-007", "stock": 2, "value": "Pearl"}, {"imagen": "/img/productos/tonos/p60_01_maybelline_lifter_gloss__moon.jpg", "sku": "MKP-MAY-007", "stock": 1, "value": "Moon"}, {"imagen": "/img/productos/tonos/p60_01_maybelline_lifter_gloss__sweetheart.jpg", "sku": "MKP-MAY-007", "stock": 3, "value": "Sweetheart"}]}, {"label": "Tono Lip Liner e.l.f.", "options": [{"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__dark_cocoa.jpg", "sku": "MKP-ELF-004", "stock": 4, "value": "Dark Cocoa"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__truth_or_bare.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Truth or Bare"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__spill_the_tea.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Spill the tea"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__baddest_beige.jpg", "sku": "MKP-ELF-004", "stock": 2, "value": "Baddest Beige"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__mauve_aside.jpg", "sku": "MKP-ELF-004", "stock": 3, "value": "Mauve Aside"}]}]},
  {"id": 214, "nombre": "Lip Combo 5: NYX Jelly Job Lip Gloss + Lip Liner", "sku": "NAV-CMB-036", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Makeup", "tamano": "Combo 2 piezas", "tono": "Tono NYX Jelly Job Lip Gloss (7.5 ml): Jellybean, Cherry Jelly, Jelly Filled | Tono Lip Liner e.l.f.: Dark Cocoa, Truth or Bare, Spill the tea, Baddest Beige, Mauve Aside", "fecha_vencimiento": null, "precio_costo": 494.85, "porcentaje_ganancia": 42.06, "precio_venta": 925.0, "precio_final": 703.0, "descuento": 24.0, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_36_lip_combo_5_nyx_jelly_job.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Combo viral efecto vidrio no pegajoso: brillo labial NYX Jelly Job enriquecido con aceite de cereza dulce y péptidos junto al lápiz labial cremoso e.l.f. Cream Glide Lip Liner.", "beneficios": "Ahorro navideño de $6 USD (antes $25) · Textura jelly brillante con péptidos · Definición precisa y duradera", "ingredientes": "NYX Jelly Job Lip Gloss (7.5 ml) + e.l.f. Cream Glide Lip Liner", "combo_opciones": [{"label": "Tono NYX Jelly Job Lip Gloss (7.5 ml)", "options": [{"imagen": "/img/productos/tonos/nov_02_nyx_jelly_job__jellybean.jpg", "sku": "MKP-NYX-006", "stock": 3, "value": "Jellybean"}, {"imagen": "/img/productos/tonos/nov_02_nyx_jelly_job__cherry_jelly.jpg", "sku": "MKP-NYX-006", "stock": 2, "value": "Cherry Jelly"}, {"imagen": "/img/productos/tonos/nov_02_nyx_jelly_job__jelly_filled.jpg", "sku": "MKP-NYX-006", "stock": 1, "value": "Jelly Filled"}]}, {"label": "Tono Lip Liner e.l.f.", "options": [{"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__dark_cocoa.jpg", "sku": "MKP-ELF-004", "stock": 4, "value": "Dark Cocoa"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__truth_or_bare.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Truth or Bare"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__spill_the_tea.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Spill the tea"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__baddest_beige.jpg", "sku": "MKP-ELF-004", "stock": 2, "value": "Baddest Beige"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__mauve_aside.jpg", "sku": "MKP-ELF-004", "stock": 3, "value": "Mauve Aside"}]}]},
  {"id": 215, "nombre": "Lip Combo 6: Maybelline Matte Ink + Lip Liner", "sku": "NAV-CMB-037", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Makeup", "tamano": "Combo 2 piezas", "tono": "Tono Maybelline Matte Ink: Savant, Exhilarator, Charmer | Tono Lip Liner e.l.f.: Dark Cocoa, Truth or Bare, Spill the tea, Baddest Beige, Mauve Aside", "fecha_vencimiento": null, "precio_costo": 377.86, "porcentaje_ganancia": 76.26, "precio_venta": 851.0, "precio_final": 666.0, "descuento": 21.74, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_37_lip_combo_6_matte_ink.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Dúo labial a prueba de fiestas y cenas navideñas: labial líquido mate de hasta 16 horas Maybelline Super Stay Matte Ink acompañado del delineador cremoso e.l.f. Cream Glide Lip Liner.", "beneficios": "Ahorro navideño de $5 USD (antes $23) · Color mate intenso intransferible hasta 16 h · Elige tus tonos con stock disponible", "ingredientes": "Maybelline Super Stay Matte Ink Liquid Lipstick + e.l.f. Cream Glide Lip Liner", "combo_opciones": [{"label": "Tono Maybelline Matte Ink", "options": [{"imagen": "/img/productos/tonos/p59_01_maybelline_matte_ink__savant.jpg", "sku": "MKP-MAY-006", "stock": 2, "value": "Savant"}, {"imagen": "/img/productos/tonos/p59_01_maybelline_matte_ink__exhilarator.jpg", "sku": "MKP-MAY-006", "stock": 3, "value": "Exhilarator"}, {"imagen": "/img/productos/tonos/p59_01_maybelline_matte_ink__charmer.jpg", "sku": "MKP-MAY-006", "stock": 1, "value": "Charmer"}]}, {"label": "Tono Lip Liner e.l.f.", "options": [{"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__dark_cocoa.jpg", "sku": "MKP-ELF-004", "stock": 4, "value": "Dark Cocoa"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__truth_or_bare.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Truth or Bare"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__spill_the_tea.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Spill the tea"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__baddest_beige.jpg", "sku": "MKP-ELF-004", "stock": 2, "value": "Baddest Beige"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__mauve_aside.jpg", "sku": "MKP-ELF-004", "stock": 3, "value": "Mauve Aside"}]}]},
  {"id": 216, "nombre": "Lip Combo 7: Maybelline Vinyl Ink + Lip Liner", "sku": "NAV-CMB-038", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Makeup", "tamano": "Combo 2 piezas", "tono": "Tono Maybelline Vinyl Ink: Red-Hot, Fearless | Tono Lip Liner e.l.f.: Dark Cocoa, Truth or Bare, Spill the tea, Baddest Beige, Mauve Aside", "fecha_vencimiento": null, "precio_costo": 414.7, "porcentaje_ganancia": 60.6, "precio_venta": 851.0, "precio_final": 666.0, "descuento": 21.74, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_38_lip_combo_7_vinyl_ink.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Combinación de alto impacto y brillo vinilo sin transferencia: Maybelline Super Stay Vinyl Ink de hasta 16 horas de duración más el delineador cremoso e.l.f. Cream Glide Lip Liner.", "beneficios": "Ahorro navideño de $5 USD (antes $23) · Acabado vinilo brillante intransferible · Ideal para eventos y regalos", "ingredientes": "Maybelline Super Stay Vinyl Ink + e.l.f. Cream Glide Lip Liner", "combo_opciones": [{"label": "Tono Maybelline Vinyl Ink", "options": [{"imagen": "/img/productos/tonos/p61_01_maybelline_vinyl_ink__red_hot.jpg", "sku": "MKP-MAY-008", "stock": 1, "value": "Red-Hot"}, {"imagen": "/img/productos/tonos/p61_01_maybelline_vinyl_ink__fearless.jpg", "sku": "MKP-MAY-008", "stock": 1, "value": "Fearless"}]}, {"label": "Tono Lip Liner e.l.f.", "options": [{"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__dark_cocoa.jpg", "sku": "MKP-ELF-004", "stock": 4, "value": "Dark Cocoa"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__truth_or_bare.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Truth or Bare"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__spill_the_tea.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Spill the tea"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__baddest_beige.jpg", "sku": "MKP-ELF-004", "stock": 2, "value": "Baddest Beige"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__mauve_aside.jpg", "sku": "MKP-ELF-004", "stock": 3, "value": "Mauve Aside"}]}]},
  {"id": 217, "nombre": "Lip Combo 8: Maybelline Teddy Lip Tint + Lip Liner", "sku": "NAV-CMB-039", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Makeup", "tamano": "Combo 2 piezas", "tono": "Tono Maybelline Teddy Tint: Petalcore, Mascara Tear | Tono Lip Liner e.l.f.: Dark Cocoa, Truth or Bare, Spill the tea, Baddest Beige, Mauve Aside", "fecha_vencimiento": null, "precio_costo": 322.92, "porcentaje_ganancia": 106.24, "precio_venta": 851.0, "precio_final": 666.0, "descuento": 21.74, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_39_lip_combo_8_teddy_tint.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Tinta labial de textura suave y difuminada Maybelline Super Stay Teddy Lip Tint (hasta 12 horas con efecto aterciopelado ligero) combinada con el lápiz labial e.l.f. Cream Glide Lip Liner.", "beneficios": "Ahorro navideño de $5 USD (antes $23) · Efecto difuminado suave de larga duración · Personaliza tus tonos disponibles", "ingredientes": "Maybelline Super Stay Teddy Lip Tint + e.l.f. Cream Glide Lip Liner", "combo_opciones": [{"label": "Tono Maybelline Teddy Tint", "options": [{"imagen": "/img/productos/tonos/p57_03_maybelline_teddy_tint__petalcore.jpg", "sku": "MKP-MAY-001", "stock": 1, "value": "Petalcore"}, {"imagen": "/img/productos/tonos/p57_03_maybelline_teddy_tint__mascara_tear.jpg", "sku": "MKP-MAY-001", "stock": 1, "value": "Mascara Tear"}]}, {"label": "Tono Lip Liner e.l.f.", "options": [{"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__dark_cocoa.jpg", "sku": "MKP-ELF-004", "stock": 4, "value": "Dark Cocoa"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__truth_or_bare.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Truth or Bare"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__spill_the_tea.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Spill the tea"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__baddest_beige.jpg", "sku": "MKP-ELF-004", "stock": 2, "value": "Baddest Beige"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__mauve_aside.jpg", "sku": "MKP-ELF-004", "stock": 3, "value": "Mauve Aside"}]}]},
  {"id": 218, "nombre": "Lip Combo 9: e.l.f. Glow Reviver Slipstick + Lip Liner", "sku": "NAV-CMB-040", "marca": "e.l.f.", "linea": "Navidad", "categoria": "Combos Makeup", "tamano": "Combo 2 piezas", "tono": "Tono e.l.f. Glow Reviver Slipstick: Trufflemaker, Mauve Mentality | Tono Lip Liner e.l.f.: Dark Cocoa, Truth or Bare, Spill the tea, Baddest Beige, Mauve Aside", "fecha_vencimiento": null, "precio_costo": 387.67, "porcentaje_ganancia": 81.34, "precio_venta": 925.0, "precio_final": 703.0, "descuento": 24.0, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_40_lip_combo_9_elf_slipstick.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Dúo labial ultra hidratante e.l.f. que une la barra brillante tipo bálsamo Glow Reviver Slipstick con escualano y aceites nutritivos junto al delineador cremoso Cream Glide Lip Liner.", "beneficios": "Ahorro navideño de $6 USD (antes $25) · Color modulable con brillo nutritivo · Fórmulas veganas y cruelty-free", "ingredientes": "e.l.f. Glow Reviver Slipstick + e.l.f. Cream Glide Lip Liner", "combo_opciones": [{"label": "Tono e.l.f. Glow Reviver Slipstick", "options": [{"imagen": "/img/productos/tonos/p48_02_elf_glow_reviver_slipstick__trufflemaker.jpg", "sku": "MKP-ELF-011", "stock": 2, "value": "Trufflemaker"}, {"imagen": "/img/productos/tonos/p48_02_elf_glow_reviver_slipstick__mauve_mentality.jpg", "sku": "MKP-ELF-011", "stock": 1, "value": "Mauve Mentality"}]}, {"label": "Tono Lip Liner e.l.f.", "options": [{"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__dark_cocoa.jpg", "sku": "MKP-ELF-004", "stock": 4, "value": "Dark Cocoa"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__truth_or_bare.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Truth or Bare"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__spill_the_tea.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Spill the tea"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__baddest_beige.jpg", "sku": "MKP-ELF-004", "stock": 2, "value": "Baddest Beige"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__mauve_aside.jpg", "sku": "MKP-ELF-004", "stock": 3, "value": "Mauve Aside"}]}]},
  {"id": 219, "nombre": "Lip Combo 10: e.l.f. Melting Lip Balm + Lip Liner", "sku": "NAV-CMB-041", "marca": "e.l.f.", "linea": "Navidad", "categoria": "Combos Makeup", "tamano": "Combo 2 piezas", "tono": "Tono e.l.f. Melting Lip Balm: Vanilla Toffee, Yummy Gummy | Tono Lip Liner e.l.f.: Dark Cocoa, Truth or Bare, Spill the tea, Baddest Beige, Mauve Aside", "fecha_vencimiento": null, "precio_costo": 376.39, "porcentaje_ganancia": 67.11, "precio_venta": 814.0, "precio_final": 629.0, "descuento": 22.73, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_41_lip_combo_10_elf_melting_balm.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Regalo delicioso para labios suaves y luminosos: bálsamo labial fundente e.l.f. Glow Reviver Melting Lip Balm con manteca de karité acompañado del delineador Cream Glide Lip Liner.", "beneficios": "Ahorro navideño de $5 USD (antes $22) · Hidratación fundente con toque de color · Regalo práctico por menos de $20 USD", "ingredientes": "e.l.f. Glow Reviver Melting Lip Balm + e.l.f. Cream Glide Lip Liner", "combo_opciones": [{"label": "Tono e.l.f. Melting Lip Balm", "options": [{"imagen": "/img/productos/tonos/p46_01_elf_melting_lip_balm__vanilla_toffee.jpg", "sku": "MKP-ELF-006", "stock": 1, "value": "Vanilla Toffee"}, {"imagen": "/img/productos/tonos/p46_01_elf_melting_lip_balm__yummy_gummy.jpg", "sku": "MKP-ELF-006", "stock": 1, "value": "Yummy Gummy"}]}, {"label": "Tono Lip Liner e.l.f.", "options": [{"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__dark_cocoa.jpg", "sku": "MKP-ELF-004", "stock": 4, "value": "Dark Cocoa"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__truth_or_bare.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Truth or Bare"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__spill_the_tea.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Spill the tea"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__baddest_beige.jpg", "sku": "MKP-ELF-004", "stock": 2, "value": "Baddest Beige"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__mauve_aside.jpg", "sku": "MKP-ELF-004", "stock": 3, "value": "Mauve Aside"}]}]},
  {"id": 220, "nombre": "Lip Combo 11: ETUDE Water Tint + Lip Liner", "sku": "NAV-CMB-042", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Makeup", "tamano": "Combo 2 piezas", "tono": "Tono ETUDE Dear Darling Water Tint: Orange Ade, Cherry Ade, Red Grapefruit Ade | Tono Lip Liner e.l.f.: Dark Cocoa, Truth or Bare, Spill the tea, Baddest Beige, Mauve Aside", "fecha_vencimiento": null, "precio_costo": 219.27, "porcentaje_ganancia": 119.36, "precio_venta": 592.0, "precio_final": 481.0, "descuento": 18.75, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_42_lip_combo_11_etude_water_tint.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Dúo coreano + americano a un súper precio navideño: la tinta labial acuosa de larga duración ETUDE Dear Darling Water Tint combinada con el lápiz delineador e.l.f. Cream Glide Lip Liner.", "beneficios": "Ahorro navideño de $3 USD (antes $16) · Regalo accesible de $13 USD · Color natural duradero con definición cremosa", "ingredientes": "ETUDE Dear Darling Water Tint + e.l.f. Cream Glide Lip Liner", "combo_opciones": [{"label": "Tono ETUDE Dear Darling Water Tint", "options": [{"imagen": "/img/productos/tonos/p53_01_etude_water_tint__orange_ade.jpg", "sku": "MKP-ETD-001", "stock": 2, "value": "Orange Ade"}, {"imagen": "/img/productos/tonos/p53_01_etude_water_tint__cherry_ade.jpg", "sku": "MKP-ETD-001", "stock": 2, "value": "Cherry Ade"}, {"imagen": "/img/productos/tonos/p53_01_etude_water_tint__red_grapefruit_ade.jpg", "sku": "MKP-ETD-001", "stock": 2, "value": "Red Grapefruit Ade"}]}, {"label": "Tono Lip Liner e.l.f.", "options": [{"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__dark_cocoa.jpg", "sku": "MKP-ELF-004", "stock": 4, "value": "Dark Cocoa"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__truth_or_bare.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Truth or Bare"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__spill_the_tea.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Spill the tea"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__baddest_beige.jpg", "sku": "MKP-ELF-004", "stock": 2, "value": "Baddest Beige"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__mauve_aside.jpg", "sku": "MKP-ELF-004", "stock": 3, "value": "Mauve Aside"}]}]},
  {"id": 221, "nombre": "Lip Combo 12: e.l.f. Squeeze Me Balm Duo + Lip Liner", "sku": "NAV-CMB-043", "marca": "e.l.f.", "linea": "Navidad", "categoria": "Combos Makeup", "tamano": "Combo 3 piezas", "tono": "Aroma e.l.f. Squeeze Me Duo Balm: Mango & Watermelon, Bubblegum & Cherry | Tono Lip Liner e.l.f.: Dark Cocoa, Truth or Bare, Spill the tea, Baddest Beige, Mauve Aside", "fecha_vencimiento": null, "precio_costo": 412.46, "porcentaje_ganancia": 52.5, "precio_venta": 814.0, "precio_final": 629.0, "descuento": 22.73, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_43_lip_combo_12_elf_squeeze_me.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "Trío labial súper rendidor de e.l.f.: estuche Squeeze Me More Lip Balm Duo (2 bálsamos con manteca de karité y ácido hialurónico) más el delineador cremoso Cream Glide Lip Liner.", "beneficios": "Ahorro navideño de $5 USD (antes $22) · Incluye 2 bálsamos labiales + 1 lápiz labial · Regalo ideal por menos de $20 USD", "ingredientes": "e.l.f. Squeeze Me More Lip Balm Duo (2 uds) + e.l.f. Cream Glide Lip Liner", "combo_opciones": [{"label": "Aroma e.l.f. Squeeze Me Duo Balm", "options": [{"imagen": "/img/productos/tonos/p47_03_elf_squeeze_me_duo__mango_watermelon.jpg", "sku": "MKP-ELF-009", "stock": 2, "value": "Mango & Watermelon"}, {"imagen": "/img/productos/tonos/p47_03_elf_squeeze_me_duo__bubblegum_cherry.jpg", "sku": "MKP-ELF-009", "stock": 2, "value": "Bubblegum & Cherry"}]}, {"label": "Tono Lip Liner e.l.f.", "options": [{"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__dark_cocoa.jpg", "sku": "MKP-ELF-004", "stock": 4, "value": "Dark Cocoa"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__truth_or_bare.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Truth or Bare"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__spill_the_tea.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Spill the tea"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__baddest_beige.jpg", "sku": "MKP-ELF-004", "stock": 2, "value": "Baddest Beige"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__mauve_aside.jpg", "sku": "MKP-ELF-004", "stock": 3, "value": "Mauve Aside"}]}]},
  {"id": 222, "nombre": "Lip Combo 13: Aquaphor Lip Repair + Lip Liner", "sku": "NAV-CMB-044", "marca": "Shiny Skin Holiday", "linea": "Navidad", "categoria": "Combos Makeup", "tamano": "Combo 2 piezas", "tono": "Tono Lip Liner e.l.f.: Dark Cocoa, Truth or Bare, Spill the tea, Baddest Beige, Mauve Aside", "fecha_vencimiento": null, "precio_costo": 217.47, "porcentaje_ganancia": 104.17, "precio_venta": 555.0, "precio_final": 444.0, "descuento": 20.0, "stock": 6, "stock_fisico": 3, "stock_online": 3, "stock_minimo": 2, "es_nuevo": false, "es_destacado": false, "activo": true, "imagen_url": "/img/navidad/combo_44_lip_combo_13_aquaphor_lip.jpg?v=real5", "imagenes_tonos": {}, "stock_tonos": {}, "descripcion": "El detalle navideño más accesible de toda la tienda ($12 USD): combina el bálsamo dermatológico reparador Aquaphor Lip Repair Stick con el delineador cremoso e.l.f. Cream Glide Lip Liner para unos labios hidratados y definidos todo el día.", "beneficios": "Ahorro navideño de $3 USD (antes $15) · Nuestro combo más accesible a $12 USD · Hidratación dermatológica + definición de labios", "ingredientes": "Aquaphor Lip Repair Stick + e.l.f. Cream Glide Lip Liner", "combo_opciones": [{"label": "Tono Lip Liner e.l.f.", "options": [{"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__dark_cocoa.jpg", "sku": "MKP-ELF-004", "stock": 4, "value": "Dark Cocoa"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__truth_or_bare.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Truth or Bare"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__spill_the_tea.jpg", "sku": "MKP-ELF-004", "stock": 6, "value": "Spill the tea"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__baddest_beige.jpg", "sku": "MKP-ELF-004", "stock": 2, "value": "Baddest Beige"}, {"imagen": "/img/productos/tonos/p44_01_elf_lip_liner__mauve_aside.jpg", "sku": "MKP-ELF-004", "stock": 3, "value": "Mauve Aside"}]}]}
];

function getLocalDateYMD(d = new Date()) {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

function getLocalMonthYM(d = new Date()) {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  return `${y}-${m}`;
}

function enrichProductComputed(p) {
  const fis = Math.max(0, parseInt(p.stock_fisico ?? p.stock ?? 0) || 0);
  const onl = Math.max(0, parseInt(p.stock_online ?? 0) || 0);
  p.stock_fisico = fis;
  p.stock_online = onl;
  p.stock = fis + onl;
  p.stock_minimo = parseInt(p.stock_minimo ?? 5);
  if (isNaN(p.stock_minimo)) p.stock_minimo = 5;
  p.precio_costo = Math.round((parseFloat(p.precio_costo) || 0) * 100) / 100;
  p.precio_venta = Math.round((parseFloat(p.precio_venta) || 0) * 100) / 100;
  p.descuento = Math.round((parseFloat(p.descuento) || 0) * 10000) / 10000;
  p.porcentaje_ganancia = p.precio_costo > 0
    ? Math.round(((p.precio_venta - p.precio_costo) / p.precio_costo) * 1000) / 10
    : (parseFloat(p.porcentaje_ganancia) || 0);
  p.precio_final = p.descuento > 0
    ? Math.round(p.precio_venta * (1 - p.descuento / 100) * 100) / 100
    : p.precio_venta;
  p.stock_critico = p.stock <= p.stock_minimo;
  p.alerta_stock = p.stock_critico;

  if (p.fecha_vencimiento) {
    const diff = Math.ceil((new Date(p.fecha_vencimiento + 'T00:00:00') - new Date()) / (1000 * 60 * 60 * 24));
    p.dias_para_vencer = isNaN(diff) ? null : diff;
    p.vencido = p.dias_para_vencer !== null && p.dias_para_vencer < 0;
    p.por_vencer = p.dias_para_vencer !== null && p.dias_para_vencer <= 60;
  } else {
    p.dias_para_vencer = null;
    p.vencido = false;
    p.por_vencer = false;
  }
  return p;
}

function createInitialLocalDB() {
  const todayIso = new Date().toISOString();
  return {
    usuarios: [
      { id: 1, nombre: 'Geoconda Martínez', username: 'admin', email: 'admin@shinyskin.ni', rol: 'admin', telefono: '505-8888-0001', activo: true, ultimo_acceso: todayIso, created_at: '2026-01-15T08:00:00' },
      { id: 2, nombre: 'María Altamirano', username: 'ventas', email: 'ventas@shinyskin.ni', rol: 'vendedor', telefono: '505-8888-0002', activo: true, ultimo_acceso: todayIso, created_at: '2026-02-10T09:00:00' },
    ],
    categorias: [
      {"id": 1, "nombre": "Skincare", "linea": "Skincare", "parent_id": null},
      {"id": 2, "nombre": "Makeup", "linea": "Makeup", "parent_id": null},
      {"id": 3, "nombre": "Selfcare", "linea": "Selfcare", "parent_id": null},
      {"id": 4, "nombre": "Limpiadores", "linea": "Skincare", "parent_id": 1},
      {"id": 5, "nombre": "Sueros & Esencias", "linea": "Skincare", "parent_id": 1},
      {"id": 6, "nombre": "Hidratantes & Cremas", "linea": "Skincare", "parent_id": 1},
      {"id": 7, "nombre": "Protectores Solares", "linea": "Skincare", "parent_id": 1},
      {"id": 8, "nombre": "Mascarillas & Parches", "linea": "Skincare", "parent_id": 1},
      {"id": 9, "nombre": "Tónicos", "linea": "Skincare", "parent_id": 1},
      {"id": 10, "nombre": "Sets & Kits", "linea": "Skincare", "parent_id": 1},
      {"id": 11, "nombre": "Labios", "linea": "Makeup", "parent_id": 2},
      {"id": 12, "nombre": "Rostro", "linea": "Makeup", "parent_id": 2},
      {"id": 13, "nombre": "Cejas & Ojos", "linea": "Makeup", "parent_id": 2},
      {"id": 14, "nombre": "Brochas & Accesorios", "linea": "Makeup", "parent_id": 2},
      {"id": 15, "nombre": "Cuidado Capilar", "linea": "Selfcare", "parent_id": 3},
      {"id": 16, "nombre": "Fragancias & Mists", "linea": "Selfcare", "parent_id": 3},
      {"id": 17, "nombre": "Exfoliantes Corporales", "linea": "Selfcare", "parent_id": 3},
      {"id": 18, "nombre": "Cremas Corporales", "linea": "Selfcare", "parent_id": 3}
    ],
    marcas: [
      {"id": 1, "nombre": "The Ordinary", "pais_origen": "Canadá"},
      {"id": 2, "nombre": "CeraVe", "pais_origen": "Estados Unidos"},
      {"id": 3, "nombre": "Neutrogena", "pais_origen": "Estados Unidos"},
      {"id": 4, "nombre": "Cetaphil", "pais_origen": "Estados Unidos"},
      {"id": 5, "nombre": "Eucerin", "pais_origen": "Alemania"},
      {"id": 6, "nombre": "La Roche-Posay", "pais_origen": "Francia"},
      {"id": 7, "nombre": "Bioderma", "pais_origen": "Francia"},
      {"id": 8, "nombre": "Good Molecules", "pais_origen": "Estados Unidos"},
      {"id": 9, "nombre": "TOCOBO", "pais_origen": "Corea del Sur"},
      {"id": 10, "nombre": "Beauty of Joseon", "pais_origen": "Corea del Sur"},
      {"id": 11, "nombre": "COSRX", "pais_origen": "Corea del Sur"},
      {"id": 12, "nombre": "SKIN1004", "pais_origen": "Corea del Sur"},
      {"id": 13, "nombre": "K-SECRET", "pais_origen": "Corea del Sur"},
      {"id": 14, "nombre": "Elizavecca", "pais_origen": "Corea del Sur"},
      {"id": 15, "nombre": "celimax", "pais_origen": "Corea del Sur"},
      {"id": 16, "nombre": "Anua", "pais_origen": "Corea del Sur"},
      {"id": 17, "nombre": "Purito Seoul", "pais_origen": "Corea del Sur"},
      {"id": 18, "nombre": "#OOTD", "pais_origen": "Corea del Sur"},
      {"id": 19, "nombre": "Dr. Althea", "pais_origen": "Corea del Sur"},
      {"id": 20, "nombre": "medicube", "pais_origen": "Corea del Sur"},
      {"id": 21, "nombre": "Biodance", "pais_origen": "Corea del Sur"},
      {"id": 22, "nombre": "JUMISO", "pais_origen": "Corea del Sur"},
      {"id": 23, "nombre": "NYX Professional Makeup", "pais_origen": "Estados Unidos"},
      {"id": 24, "nombre": "Rare Beauty", "pais_origen": "Estados Unidos"},
      {"id": 25, "nombre": "e.l.f.", "pais_origen": "Estados Unidos"},
      {"id": 26, "nombre": "SHEGLAM", "pais_origen": "Internacional"},
      {"id": 27, "nombre": "MISSHA", "pais_origen": "Corea del Sur"},
      {"id": 28, "nombre": "ETUDE", "pais_origen": "Corea del Sur"},
      {"id": 29, "nombre": "TIRTIR", "pais_origen": "Corea del Sur"},
      {"id": 30, "nombre": "got2b", "pais_origen": "Alemania"},
      {"id": 31, "nombre": "L'ORÉAL PARIS", "pais_origen": "Francia"},
      {"id": 32, "nombre": "Aquaphor", "pais_origen": "Estados Unidos"},
      {"id": 33, "nombre": "Vaseline", "pais_origen": "Estados Unidos"},
      {"id": 34, "nombre": "BS-MALL", "pais_origen": "Internacional"},
      {"id": 35, "nombre": "ONE/SIZE", "pais_origen": "Estados Unidos"},
      {"id": 36, "nombre": "Maybelline New York", "pais_origen": "Estados Unidos"},
      {"id": 37, "nombre": "Pixi", "pais_origen": "Reino Unido"},
      {"id": 38, "nombre": "rhode", "pais_origen": "Estados Unidos"},
      {"id": 39, "nombre": "MIELLE", "pais_origen": "Estados Unidos"},
      {"id": 40, "nombre": "Sol de Janeiro", "pais_origen": "Estados Unidos"},
      {"id": 41, "nombre": "Tree Hut", "pais_origen": "Estados Unidos"},
      {"id": 42, "nombre": "eos", "pais_origen": "Estados Unidos"},
      {"id": 43, "nombre": "PATRICK TA", "pais_origen": "Estados Unidos"},
      {"id": 44, "nombre": "HUDA BEAUTY", "pais_origen": "Emiratos Árabes Unidos"},
      {"id": 45, "nombre": "Vichy", "pais_origen": "Francia"},
      {"id": 46, "nombre": "mixsoon", "pais_origen": "Corea del Sur"}
    ],
    productos: INITIAL_PRODUCTS.map(p => enrichProductComputed({ ...p })),
    movimientos: [],
    motorizados: [
      { id: 1, nombre: 'Carlos Mendoza', telefono: '505-8812-3456', empresa: 'Mandaditos Express Managua', activo: true, pedidos_asignados: 0 },
      { id: 2, nombre: 'Luis Hernández', telefono: '505-8745-9012', empresa: 'Delivery Rápido NI', activo: true, pedidos_asignados: 0 },
      { id: 3, nombre: 'Javier Rivas', telefono: '505-8633-7890', empresa: 'CargoTrans Departamental', activo: true, pedidos_asignados: 0 },
    ],
    clientes: [],
    pedidos: [],
    facturas: [],
    gastos: [],
    _updated_at: 1,
  };
}

let MEMORY_DB = null;
const WN_PREFIX = 'SISCO_WN_DB:';
const siscoSyncChannel = typeof BroadcastChannel !== 'undefined' ? new BroadcastChannel('sisco_sync_channel') : null;

function parseDBCandidate(raw) {
  if (!raw || typeof raw !== 'string') return null;
  try {
    const parsed = JSON.parse(raw);
    if (parsed && Array.isArray(parsed.productos)) return parsed;
  } catch {}
  return null;
}

function getLocalDB() {
  let lsDB = null;
  let wnDB = null;
  try { lsDB = parseDBCandidate(localStorage.getItem(LOCAL_DB_KEY)); } catch {}
  try {
    if (window.name && window.name.startsWith(WN_PREFIX)) {
      wnDB = parseDBCandidate(window.name.slice(WN_PREFIX.length));
    }
  } catch {}

  const chosen = lsDB && wnDB
    ? (Number(lsDB._updated_at || 0) >= Number(wnDB._updated_at || 0) ? lsDB : wnDB)
    : (lsDB || wnDB || MEMORY_DB);

  if (chosen && Array.isArray(chosen.productos)) {
    chosen.productos = chosen.productos.map(enrichProductComputed);
    MEMORY_DB = chosen;
    return chosen;
  }

  const fresh = createInitialLocalDB();
  MEMORY_DB = fresh;
  saveLocalDB(fresh, { preserveTimestamp: true, silent: true });
  return fresh;
}

function saveLocalDB(db, opts = {}) {
  if (!db || typeof db !== 'object') return;
  if (!opts.preserveTimestamp) db._updated_at = Date.now();
  MEMORY_DB = db;
  const serialized = JSON.stringify(db);
  try { window.name = WN_PREFIX + serialized; } catch {}
  try {
    localStorage.setItem(LOCAL_DB_KEY, serialized);
  } catch (e) {
    try {
      (db.productos || []).forEach(p => {
        if (p.imagen_url && p.imagen_url.startsWith('data:image/') && p.imagen_url.length > 180000) {
          p.imagen_url = FALLBACK_PRODUCT_IMG;
        }
      });
      const compact = JSON.stringify(db);
      localStorage.setItem(LOCAL_DB_KEY, compact);
      window.name = WN_PREFIX + compact;
    } catch {}
  }
  if (!opts.silent) {
    const detail = { updated_at: db._updated_at, newOrder: opts.newOrder || null };
    try { if (siscoSyncChannel) siscoSyncChannel.postMessage({ type: opts.newOrder ? 'new-order' : 'db-updated', ...detail }); } catch {}
    try { window.dispatchEvent(new CustomEvent('sisco:db-updated', { detail })); } catch {}
    if (opts.newOrder) {
      try { window.dispatchEvent(new CustomEvent('sisco:new-order', { detail: opts.newOrder })); } catch {}
    }
  }
}

if (siscoSyncChannel) {
  siscoSyncChannel.onmessage = (ev) => {
    if (!ev || !ev.data) return;
    if (ev.data.type === 'db-updated' || ev.data.type === 'new-order') {
      MEMORY_DB = null;
      getLocalDB();
      try { window.dispatchEvent(new CustomEvent('sisco:db-updated', { detail: ev.data })); } catch {}
      if (ev.data.type === 'new-order' && ev.data.newOrder) {
        try { window.dispatchEvent(new CustomEvent('sisco:new-order', { detail: ev.data.newOrder })); } catch {}
      }
    }
  };
}

window.addEventListener('storage', (ev) => {
  if (!ev.key || ev.key === LOCAL_DB_KEY) {
    MEMORY_DB = null;
    getLocalDB();
    try { window.dispatchEvent(new CustomEvent('sisco:db-updated', { detail: { source: 'storage' } })); } catch {}
  }
});

function fileToDataUrl(file) {
  return new Promise((resolve) => {
    if (!file || !(file instanceof Blob) || file.size === 0) return resolve('');
    const reader = new FileReader();
    reader.onload = () => {
      const rawDataUrl = typeof reader.result === 'string' ? reader.result : '';
      if (!rawDataUrl) return resolve('');
      const img = new Image();
      img.onload = () => {
        try {
          const MAX_DIM = 460;
          let w = img.width || 400;
          let h = img.height || 400;
          if (w > MAX_DIM || h > MAX_DIM) {
            if (w > h) { h = Math.round((h * MAX_DIM) / w); w = MAX_DIM; }
            else { w = Math.round((w * MAX_DIM) / h); h = MAX_DIM; }
          }
          const canvas = document.createElement('canvas');
          canvas.width = w;
          canvas.height = h;
          canvas.getContext('2d').drawImage(img, 0, 0, w, h);
          resolve(canvas.toDataURL('image/jpeg', 0.74) || rawDataUrl);
        } catch {
          resolve(rawDataUrl);
        }
      };
      img.onerror = () => resolve(rawDataUrl);
      img.src = rawDataUrl;
    };
    reader.onerror = () => resolve('');
    reader.readAsDataURL(file);
  });
}

// ---- Motor Local de Demostración (usado SOLO sin servidor backend) ----
async function handleLocalApi(method, path, body) {
  window.SISCO_MODE = 'local';
  const db = getLocalDB();
  const urlObj = new URL(path, 'http://localhost');
  const pathname = urlObj.pathname.replace(/\/+$/, '') || '/';
  const params = Object.fromEntries(urlObj.searchParams.entries());

  let data = body || {};
  if (body instanceof FormData) {
    data = {};
    for (const [k, v] of body.entries()) {
      if (v instanceof File) {
        if (v.size > 0) data.imagen_url = await fileToDataUrl(v);
      } else {
        data[k] = v;
      }
    }
  }

  const { user: activeUser } = getActiveSession();
  const currentUser = activeUser || { nombre: 'Administradora Shiny Skin', rol: 'admin' };
  const nextId = (arr) => arr.reduce((m, x) => Math.max(m, Number(x.id) || 0), 0) + 1;
  const nowIso = new Date().toISOString();
  const todayPrefix = getLocalDateYMD();

  // ==================== AUTH & USUARIOS ====================
  if (pathname === '/auth/login' && method === 'POST') {
    const idf = String(data.email || data.username || '').trim().toLowerCase();
    const pwd = String(data.password || '');
    let u = db.usuarios.find(x => (x.email || '').toLowerCase() === idf || (x.username || '').toLowerCase() === idf);
    if (!u && ['admin', 'admin@shinyskin.ni', 'admin@shinyskin.com'].includes(idf)) u = db.usuarios[0];
    if (!u && ['ventas', 'vendedora', 'vendedor', 'ventas@shinyskin.ni', 'vendedora@shinyskin.ni', 'vendedor@shinyskin.com'].includes(idf)) u = db.usuarios[1];
    const expectedPwd = u?.password || (u?.rol === 'admin' ? 'admin123' : (u?.rol === 'vendedor' ? 'ventas123' : ''));
    if (!u || (expectedPwd && expectedPwd !== pwd)) {
      const err = new Error('Credenciales inválidas. Verifica tu usuario y contraseña.');
      err.status = 401;
      throw err;
    }
    if (u.activo === false) throw new Error('Esta cuenta de usuario se encuentra desactivada.');
    u.ultimo_acceso = nowIso;
    saveLocalDB(db, { silent: true });
    return { token: `local_jwt_${u.id}_${Date.now()}`, user: u, usuario: u };
  }

  if (pathname === '/auth/register' && method === 'POST') {
    const email = String(data.email || '').trim().toLowerCase();
    if (!email || !data.nombre || String(data.password || '').length < 6) {
      throw new Error('Completa nombre, correo y contraseña (mín. 6 caracteres).');
    }
    if (db.usuarios.some(x => (x.email || '').toLowerCase() === email)) {
      throw new Error('Este correo electrónico ya está registrado.');
    }
    const u = {
      id: nextId(db.usuarios),
      nombre: data.nombre.trim(),
      username: data.username || email.split('@')[0],
      email,
      password: data.password,
      rol: 'cliente',
      telefono: data.telefono || '',
      activo: true,
      ultimo_acceso: nowIso,
      created_at: nowIso
    };
    db.usuarios.push(u);
    saveLocalDB(db, { silent: true });
    return { token: `local_jwt_${u.id}_${Date.now()}`, user: u, usuario: u };
  }

  if (pathname === '/auth/forgot-password' && method === 'POST') {
    const code = String(Math.floor(100000 + Math.random() * 900000));
    db.last_reset_code = code;
    db.last_reset_target = data.email || data.identificador || '';
    saveLocalDB(db, { silent: true });
    return { message: 'Código de recuperación generado.', codigo_demo: code, reset_token: code };
  }

  if (pathname === '/auth/reset-password' && method === 'POST') {
    const u = db.usuarios.find(x =>
      (x.email || '').toLowerCase() === String(data.email || db.last_reset_target || '').toLowerCase()
    ) || db.usuarios[0];
    const newPass = data.new_password || data.nueva_password;
    if (u && newPass) u.password = newPass;
    saveLocalDB(db, { silent: true });
    return { message: 'Contraseña actualizada exitosamente.' };
  }

  if (pathname === '/auth/me' && method === 'GET') return currentUser;
  if (pathname === '/auth/usuarios' && method === 'GET') return db.usuarios;

  if (pathname === '/auth/usuarios' && method === 'POST') {
    const u = {
      id: nextId(db.usuarios),
      nombre: (data.nombre || '').trim(),
      username: (data.username || (data.email || '').split('@')[0]).trim().toLowerCase(),
      email: (data.email || '').trim().toLowerCase(),
      rol: data.rol || 'vendedor',
      telefono: (data.telefono || '').trim(),
      activo: data.activo !== false && data.activo !== 'false',
      password: data.password || 'shiny123',
      ultimo_acceso: null,
      created_at: nowIso
    };
    db.usuarios.push(u);
    saveLocalDB(db);
    return { message: 'Usuario registrado correctamente', usuario: u };
  }

  const userMatch = pathname.match(/^\/auth\/usuarios\/(\d+)$/);
  if (userMatch) {
    const uid = Number(userMatch[1]);
    const u = db.usuarios.find(x => Number(x.id) === uid);
    if (!u) throw new Error('Usuario no encontrado');
    if (method === 'PUT') {
      if (data.nombre !== undefined) u.nombre = data.nombre.trim();
      if (data.username !== undefined && data.username.trim()) u.username = data.username.trim().toLowerCase();
      if (data.email !== undefined) u.email = data.email.trim().toLowerCase();
      if (data.rol !== undefined) u.rol = data.rol;
      if (data.telefono !== undefined) u.telefono = data.telefono.trim();
      if (data.activo !== undefined) u.activo = data.activo !== false && data.activo !== 'false';
      if (data.password) u.password = data.password;
      saveLocalDB(db);
      return { message: 'Usuario actualizado', usuario: u };
    }
    if (method === 'DELETE') {
      const permanent = params.permanent === '1' || params.permanent === 'true';
      if (permanent) {
        db.usuarios = db.usuarios.filter(x => Number(x.id) !== uid);
        saveLocalDB(db);
        return { message: `Usuario "${u.nombre}" eliminado permanentemente.`, deleted_id: uid };
      }
      u.activo = !u.activo;
      saveLocalDB(db);
      return { message: `Usuario ${u.activo ? 'activado' : 'desactivado'} correctamente.`, user: u, usuario: u };
    }
  }

  // ==================== PRODUCTOS ====================
  if (pathname === '/productos/categorias' && method === 'GET') return db.categorias;
  if (pathname === '/productos/marcas' && method === 'GET') return db.marcas;
  if (pathname === '/productos/stock-critico' && method === 'GET') {
    return db.productos.filter(p => p.activo !== false && p.stock <= (p.stock_minimo ?? 5));
  }

  if (pathname === '/productos' && method === 'GET') {
    let list = [...db.productos];
    if (params.incluir_inactivos !== 'true') list = list.filter(p => p.activo !== false);
    if (params.categoria) list = list.filter(p => matchesCategoryFilter(p, params.categoria));
    if (params.linea) list = list.filter(p => matchesCategoryFilter(p, params.linea));
    if (params.marca) {
      const mNorm = normalizeText(params.marca);
      list = list.filter(p => normalizeText(p.marca) === mNorm || String(p.brand_id) === String(params.marca));
    }
    if (params.destacado === 'true' || params.destacados === 'true') list = list.filter(p => p.es_destacado);
    if (params.nuevo === 'true' || params.nuevos === 'true') list = list.filter(p => p.es_nuevo);
    if (params.q) {
      const qn = normalizeText(params.q);
      list = list.filter(p => normalizeText(`${p.nombre} ${p.sku || ''} ${p.marca || ''} ${p.categoria || ''} ${p.descripcion || ''}`).includes(qn));
    }
    return list;
  }

  if (pathname === '/productos' && method === 'POST') {
    const nombre = String(data.nombre || '').trim();
    if (!nombre) throw new Error('El nombre del producto es obligatorio.');
    const marcaNombre = String(data.marca_nombre || data.marca || 'Shiny Skin').trim();
    const catNombre = String(data.categoria_nombre || data.categoria || 'Skincare').trim();
    const linea = String(data.linea || 'Skincare').trim();

    if (marcaNombre && !db.marcas.some(b => normalizeText(b.nombre) === normalizeText(marcaNombre))) {
      db.marcas.push({ id: nextId(db.marcas), nombre: marcaNombre, pais_origen: 'Corea del Sur' });
    }
    if (catNombre && !db.categorias.some(c => normalizeText(c.nombre) === normalizeText(catNombre))) {
      db.categorias.push({ id: nextId(db.categorias), nombre: catNombre, linea, parent_id: linea === 'Makeup' ? 2 : (linea === 'Selfcare' ? 3 : 1) });
    }

    const newId = nextId(db.productos);
    const prefix = linea.toLowerCase() === 'makeup' ? 'MKP' : (linea.toLowerCase() === 'selfcare' ? 'SLF' : 'SKN');
    const catCode = normalizeText(catNombre).slice(0, 3).toUpperCase() || 'GEN';
    const sku = String(data.sku || '').trim() || `${prefix}-${catCode}-${String(newId).padStart(3, '0')}`;
    const fis = Math.max(0, parseInt(data.stock_fisico ?? data.stock ?? 0) || 0);
    const onl = Math.max(0, parseInt(data.stock_online ?? 0) || 0);

    const newProd = enrichProductComputed({
      id: newId, nombre, sku, marca: marcaNombre, categoria: catNombre, linea,
      tamano: String(data.tamano || '').trim(),
      tono: String(data.tono || '').trim(),
      fecha_vencimiento: String(data.fecha_vencimiento || '').trim(),
      precio_costo: parseFloat(data.precio_costo) || 0,
      porcentaje_ganancia: parseFloat(data.porcentaje_ganancia) || 0,
      precio_venta: parseFloat(data.precio_venta) || 0,
      descuento: parseFloat(data.descuento) || 0,
      stock_fisico: fis, stock_online: onl,
      stock_minimo: parseInt(data.stock_minimo) || 5,
      descripcion: String(data.descripcion || '').trim(),
      beneficios: String(data.beneficios || '').trim(),
      ingredientes: String(data.ingredientes || '').trim(),
      imagen_url: String(data.imagen_url || '').trim() || FALLBACK_PRODUCT_IMG,
      es_nuevo: data.es_nuevo === true || data.es_nuevo === 'true',
      es_destacado: data.es_destacado === true || data.es_destacado === 'true',
      activo: data.activo !== false && data.activo !== 'false',
      created_at: nowIso
    });
    db.productos.unshift(newProd);
    if (newProd.stock > 0) {
      db.movimientos.unshift({
        id: nextId(db.movimientos), product_id: newProd.id, producto: newProd.nombre, sku: newProd.sku,
        tipo: 'entrada', ubicacion: fis > 0 && onl > 0 ? 'ambos' : (fis > 0 ? 'fisico' : 'online'),
        cantidad: newProd.stock, stock_anterior: 0, stock_nuevo: newProd.stock,
        motivo: 'Stock inicial al registrar producto', usuario: currentUser.nombre, fecha: nowIso
      });
    }
    saveLocalDB(db);
    return { ...newProd, mensaje: 'Producto creado exitosamente', producto: newProd };
  }

  const prodMatch = pathname.match(/^\/productos\/(\d+)$/);
  if (prodMatch) {
    const pid = Number(prodMatch[1]);
    const prod = db.productos.find(x => Number(x.id) === pid);
    if (!prod) throw new Error('Producto no encontrado');
    if (method === 'GET') return prod;
    if (method === 'PUT') {
      if (data.nombre !== undefined) prod.nombre = String(data.nombre).trim();
      if (data.sku !== undefined && String(data.sku).trim()) prod.sku = String(data.sku).trim();
      if (data.marca_nombre !== undefined || data.marca !== undefined) prod.marca = String(data.marca_nombre || data.marca || prod.marca).trim();
      if (data.categoria_nombre !== undefined || data.categoria !== undefined) prod.categoria = String(data.categoria_nombre || data.categoria || prod.categoria).trim();
      if (data.linea !== undefined) prod.linea = data.linea;
      if (data.tamano !== undefined) prod.tamano = String(data.tamano).trim();
      if (data.tono !== undefined) prod.tono = String(data.tono).trim();
      if (data.fecha_vencimiento !== undefined) prod.fecha_vencimiento = String(data.fecha_vencimiento).trim();
      if (data.precio_costo !== undefined) prod.precio_costo = parseFloat(data.precio_costo) || 0;
      if (data.porcentaje_ganancia !== undefined) prod.porcentaje_ganancia = parseFloat(data.porcentaje_ganancia) || 0;
      if (data.precio_venta !== undefined) prod.precio_venta = parseFloat(data.precio_venta) || 0;
      if (data.descuento !== undefined) prod.descuento = parseFloat(data.descuento) || 0;
      if (data.stock_tonos && typeof data.stock_tonos === 'object') {
        const cleanSt = {};
        let tFis = 0, tOnl = 0;
        Object.entries(data.stock_tonos).forEach(([k, v]) => {
          const fis = Math.max(0, parseInt(typeof v === 'object' ? (v.fisico ?? v.stock ?? 0) : v) || 0);
          const onl = Math.max(0, parseInt(typeof v === 'object' ? (v.online ?? 0) : 0) || 0);
          cleanSt[k] = { fisico: fis, online: onl, stock: fis + onl };
          tFis += fis; tOnl += onl;
        });
        prod.stock_tonos = cleanSt;
        prod.stock_fisico = tFis;
        prod.stock_online = tOnl;
      } else if (data.stock_fisico !== undefined || data.stock_online !== undefined) {
        if (data.stock_fisico !== undefined) prod.stock_fisico = parseInt(data.stock_fisico) || 0;
        if (data.stock_online !== undefined) prod.stock_online = parseInt(data.stock_online) || 0;
      } else if (data.stock !== undefined) {
        prod.stock_fisico = Math.max(0, parseInt(data.stock) || 0);
        prod.stock_online = 0;
      }
      if (data.stock_minimo !== undefined) prod.stock_minimo = parseInt(data.stock_minimo) || 5;
      if (data.descripcion !== undefined) prod.descripcion = String(data.descripcion).trim();
      if (data.beneficios !== undefined) prod.beneficios = String(data.beneficios).trim();
      if (data.ingredientes !== undefined) prod.ingredientes = String(data.ingredientes).trim();
      if (data.imagen_url) prod.imagen_url = String(data.imagen_url).trim();
      if (data.es_nuevo !== undefined) prod.es_nuevo = data.es_nuevo === true || data.es_nuevo === 'true';
      if (data.es_destacado !== undefined) prod.es_destacado = data.es_destacado === true || data.es_destacado === 'true';
      if (data.activo !== undefined) prod.activo = data.activo !== false && data.activo !== 'false';
      enrichProductComputed(prod);
      saveLocalDB(db);
      return { ...prod, mensaje: 'Producto actualizado correctamente', producto: prod };
    }
    if (method === 'DELETE') {
      prod.activo = false;
      saveLocalDB(db);
      return { ...prod, mensaje: 'Producto desactivado del catálogo', producto: prod };
    }
  }

  // ==================== INVENTARIO DUAL ====================
  if (pathname === '/inventario/movimientos' && method === 'GET') {
    let movs = [...db.movimientos];
    if (params.tipo) movs = movs.filter(m => m.tipo === params.tipo);
    if (params.ubicacion) movs = movs.filter(m => (m.ubicacion || '').includes(params.ubicacion));
    return movs;
  }

  if (pathname === '/inventario/resumen' && method === 'GET') {
    const activos = db.productos.filter(p => p.activo !== false);
    const criticos = activos.filter(p => p.stock_critico);
    const porVencer = activos.filter(p => p.por_vencer);
    const valorCosto = activos.reduce((s, p) => s + p.stock * p.precio_costo, 0);
    const valorVenta = activos.reduce((s, p) => s + p.stock * p.precio_final, 0);
    return {
      total_productos: activos.length,
      total_unidades: activos.reduce((s, p) => s + p.stock, 0),
      unidades_fisico: activos.reduce((s, p) => s + p.stock_fisico, 0),
      unidades_online: activos.reduce((s, p) => s + p.stock_online, 0),
      stock_critico: criticos.length,
      stock_critico_count: criticos.length,
      sin_stock: activos.filter(p => p.stock === 0).length,
      por_vencer_count: porVencer.length,
      valor_inventario: valorCosto,
      valor_costo_total: valorCosto,
      valor_venta_total: valorVenta,
      ganancia_potencial: valorVenta - valorCosto
    };
  }

  if (pathname === '/inventario/rotacion' && method === 'GET') {
    const vendidosMap = {};
    db.pedidos.filter(o => o.estado !== 'cancelado').forEach(o => {
      (o.items || []).forEach(it => { vendidosMap[it.product_id] = (vendidosMap[it.product_id] || 0) + (Number(it.cantidad) || 0); });
    });
    db.facturas.filter(f => f.estado !== 'anulada' && !f.order_id).forEach(f => {
      (f.items || []).forEach(it => { vendidosMap[it.product_id] = (vendidosMap[it.product_id] || 0) + (Number(it.cantidad) || 0); });
    });
    const activos = db.productos.filter(p => p.activo !== false).map(p => ({ ...p, unidades_vendidas: vendidosMap[p.id] || 0 }));
    return {
      alta_rotacion: activos.filter(p => p.unidades_vendidas > 0).sort((a, b) => b.unidades_vendidas - a.unidades_vendidas),
      baja_rotacion: activos.filter(p => p.unidades_vendidas === 0 && p.stock > 0),
      stock_estancado: activos.filter(p => p.unidades_vendidas === 0 && p.stock > 0),
      proximos_vencer: activos.filter(p => p.dias_para_vencer !== null && p.dias_para_vencer <= 90)
    };
  }

  if (pathname === '/inventario/entrada' && method === 'POST') {
    const p = db.productos.find(x => Number(x.id) === Number(data.product_id));
    if (!p) throw new Error('Producto no encontrado');
    const cant = Math.max(1, parseInt(data.cantidad) || 0);
    const rawUbi = String(data.ubicacion || 'total').toLowerCase();
    const ant = p.stock;
    const tono = String(data.tono || '').trim();
    if (tono && p.stock_tonos && p.stock_tonos[tono]) {
      if (rawUbi === 'online') p.stock_tonos[tono].online += cant;
      else p.stock_tonos[tono].fisico += cant;
      p.stock_tonos[tono].stock = p.stock_tonos[tono].fisico + p.stock_tonos[tono].online;
      p.stock_fisico = Object.values(p.stock_tonos).reduce((s, v) => s + (v.fisico || 0), 0);
      p.stock_online = Object.values(p.stock_tonos).reduce((s, v) => s + (v.online || 0), 0);
    } else if (rawUbi === 'online') {
      p.stock_online += cant;
    } else {
      p.stock_fisico += cant;
    }
    enrichProductComputed(p);
    const ubiLog = (rawUbi === 'fisico' || rawUbi === 'online') ? rawUbi : 'general';
    const mov = { id: nextId(db.movimientos), product_id: p.id, producto: p.nombre, sku: p.sku, tipo: 'entrada', ubicacion: ubiLog, cantidad: cant, stock_anterior: ant, stock_nuevo: p.stock, motivo: (data.motivo || 'Entrada de mercadería') + (tono ? ` [${tono}]` : ''), usuario: currentUser.nombre, fecha: nowIso };
    db.movimientos.unshift(mov);
    saveLocalDB(db);
    return { message: 'Entrada registrada', producto: p, movimiento: mov };
  }

  if (pathname === '/inventario/salida' && method === 'POST') {
    const p = db.productos.find(x => Number(x.id) === Number(data.product_id));
    if (!p) throw new Error('Producto no encontrado');
    const cant = Math.max(1, parseInt(data.cantidad) || 0);
    const rawUbi = String(data.ubicacion || 'total').toLowerCase();
    const ant = p.stock;
    const tono = String(data.tono || '').trim();
    if (tono && p.stock_tonos && p.stock_tonos[tono]) {
      const entry = p.stock_tonos[tono];
      const disp = rawUbi === 'fisico' ? entry.fisico : (rawUbi === 'online' ? entry.online : entry.stock);
      if (cant > disp) throw new Error(`Stock insuficiente para "${tono}" (disponible: ${disp})`);
      if (rawUbi === 'fisico') entry.fisico -= cant;
      else if (rawUbi === 'online') entry.online -= cant;
      else {
        const takeFis = Math.min(entry.fisico, cant);
        entry.fisico -= takeFis;
        entry.online = Math.max(0, entry.online - (cant - takeFis));
      }
      entry.stock = entry.fisico + entry.online;
      p.stock_fisico = Object.values(p.stock_tonos).reduce((s, v) => s + (v.fisico || 0), 0);
      p.stock_online = Object.values(p.stock_tonos).reduce((s, v) => s + (v.online || 0), 0);
    } else {
      const disp = rawUbi === 'fisico' ? p.stock_fisico : (rawUbi === 'online' ? p.stock_online : p.stock);
      if (cant > disp) throw new Error(`Stock insuficiente (disponible: ${disp})`);
      if (rawUbi === 'fisico') p.stock_fisico -= cant;
      else if (rawUbi === 'online') p.stock_online -= cant;
      else {
        const takeFis = Math.min(p.stock_fisico, cant);
        p.stock_fisico -= takeFis;
        p.stock_online = Math.max(0, p.stock_online - (cant - takeFis));
      }
    }
    enrichProductComputed(p);
    const ubiLog = (rawUbi === 'fisico' || rawUbi === 'online') ? rawUbi : 'general';
    const mov = { id: nextId(db.movimientos), product_id: p.id, producto: p.nombre, sku: p.sku, tipo: 'salida', ubicacion: ubiLog, cantidad: cant, stock_anterior: ant, stock_nuevo: p.stock, motivo: (data.motivo || 'Baja por merma/daño') + (tono ? ` [${tono}]` : ''), usuario: currentUser.nombre, fecha: nowIso };
    db.movimientos.unshift(mov);
    saveLocalDB(db);
    return { message: 'Salida registrada', producto: p, movimiento: mov };
  }

  if (pathname === '/inventario/traslado' && method === 'POST') {
    const p = db.productos.find(x => Number(x.id) === Number(data.product_id));
    if (!p) throw new Error('Producto no encontrado');
    const cant = Math.max(1, parseInt(data.cantidad) || 0);
    const orig = data.origen === 'online' ? 'online' : 'fisico';
    const dest = orig === 'fisico' ? 'online' : 'fisico';
    const disp = orig === 'fisico' ? p.stock_fisico : p.stock_online;
    if (cant > disp) throw new Error(`Stock insuficiente en ${orig} (disponible: ${disp})`);
    if (orig === 'fisico') { p.stock_fisico -= cant; p.stock_online += cant; }
    else { p.stock_online -= cant; p.stock_fisico += cant; }
    enrichProductComputed(p);
    const mov = { id: nextId(db.movimientos), product_id: p.id, producto: p.nombre, sku: p.sku, tipo: 'traslado', ubicacion: `${orig}->${dest}`, cantidad: cant, stock_anterior: p.stock, stock_nuevo: p.stock, motivo: data.motivo || `Traslado ${orig} a ${dest}`, usuario: currentUser.nombre, fecha: nowIso };
    db.movimientos.unshift(mov);
    saveLocalDB(db);
    return { message: 'Traslado realizado', producto: p, movimiento: mov };
  }

  if (pathname === '/inventario/ajuste' && method === 'POST') {
    const p = db.productos.find(x => Number(x.id) === Number(data.product_id));
    if (!p) throw new Error('Producto no encontrado');
    const nStock = Math.max(0, parseInt(data.nuevo_stock ?? data.stock_nuevo) || 0);
    const rawUbi = String(data.ubicacion || 'total').toLowerCase();
    const ant = p.stock;
    const tono = String(data.tono || '').trim();
    if (tono && p.stock_tonos && p.stock_tonos[tono]) {
      if (rawUbi === 'fisico') p.stock_tonos[tono].fisico = nStock;
      else if (rawUbi === 'online') p.stock_tonos[tono].online = nStock;
      else { p.stock_tonos[tono].fisico = nStock; p.stock_tonos[tono].online = 0; }
      p.stock_tonos[tono].stock = p.stock_tonos[tono].fisico + p.stock_tonos[tono].online;
      p.stock_fisico = Object.values(p.stock_tonos).reduce((s, v) => s + (v.fisico || 0), 0);
      p.stock_online = Object.values(p.stock_tonos).reduce((s, v) => s + (v.online || 0), 0);
    } else if (rawUbi === 'fisico') {
      p.stock_fisico = nStock;
    } else if (rawUbi === 'online') {
      p.stock_online = nStock;
    } else {
      p.stock_fisico = nStock;
      p.stock_online = 0;
    }
    enrichProductComputed(p);
    const ubiLog = (rawUbi === 'fisico' || rawUbi === 'online') ? rawUbi : 'general';
    const mov = { id: nextId(db.movimientos), product_id: p.id, producto: p.nombre, sku: p.sku, tipo: 'ajuste', ubicacion: ubiLog, cantidad: Math.abs(p.stock - ant), stock_anterior: ant, stock_nuevo: p.stock, motivo: (data.motivo || 'Ajuste por conteo físico') + (tono ? ` [${tono}]` : ''), usuario: currentUser.nombre, fecha: nowIso };
    db.movimientos.unshift(mov);
    saveLocalDB(db);
    return { message: 'Ajuste aplicado', producto: p, movimiento: mov };
  }

  // ==================== PEDIDOS & MOTORIZADOS ====================
  if (pathname === '/pedidos/motorizados' && method === 'GET') return db.motorizados;
  if (pathname === '/pedidos/motorizados' && method === 'POST') {
    const m = { id: nextId(db.motorizados), nombre: data.nombre, telefono: data.telefono, empresa: data.empresa || 'Independiente', activo: true, pedidos_asignados: 0 };
    db.motorizados.push(m);
    saveLocalDB(db);
    return { message: 'Motorizado registrado', motorizado: m };
  }

  if (pathname === '/pedidos/alertas' && method === 'GET') {
    const sinceId = params.since_id !== undefined ? Number(params.since_id) : null;
    const latestId = db.pedidos.reduce((m, o) => Math.max(m, Number(o.id) || 0), 0);
    const pendingOrders = db.pedidos.filter(o => o.estado === 'pendiente');
    const newOrders = sinceId !== null ? db.pedidos.filter(o => Number(o.id) > sinceId) : [];
    return {
      server_time: nowIso,
      latest_order_id: latestId,
      pending_count: pendingOrders.length,
      en_camino_count: db.pedidos.filter(o => o.estado === 'en_camino').length,
      new_orders: newOrders,
      pending_orders: pendingOrders.slice(0, 15)
    };
  }

  if (pathname === '/pedidos/stats' && method === 'GET') {
    const valid = db.pedidos.filter(o => ['confirmado', 'en_camino', 'entregado'].includes(o.estado));
    return {
      total: db.pedidos.length,
      total_pedidos: db.pedidos.length,
      pendientes: db.pedidos.filter(o => o.estado === 'pendiente').length,
      confirmados: db.pedidos.filter(o => o.estado === 'confirmado').length,
      en_camino: db.pedidos.filter(o => o.estado === 'en_camino').length,
      entregados: db.pedidos.filter(o => o.estado === 'entregado').length,
      cancelados: db.pedidos.filter(o => o.estado === 'cancelado').length,
      ingresos_total: valid.reduce((s, o) => s + (o.total || 0), 0)
    };
  }

  const trackMatch = pathname.match(/^\/pedidos\/seguimiento\/(.+)$/);
  if (trackMatch && method === 'GET') {
    const code = decodeURIComponent(trackMatch[1]).trim().toUpperCase();
    const o = db.pedidos.find(x => (x.numero_pedido || '').toUpperCase() === code);
    if (!o) throw new Error(`No se encontró ningún pedido con el código ${code}`);
    return o;
  }

  if (pathname === '/pedidos' && method === 'GET') {
    let list = [...db.pedidos];
    if (params.estado) list = list.filter(o => o.estado === params.estado);
    if (params.canal) list = list.filter(o => o.canal === params.canal);
    if (params.q) {
      const qn = normalizeText(params.q);
      list = list.filter(o => normalizeText(`${o.numero_pedido} ${o.nombre_cliente} ${o.telefono_cliente || ''}`).includes(qn));
    }
    return list;
  }

  if (pathname === '/pedidos' && method === 'POST') {
    const itemsReq = Array.isArray(data.items) ? data.items : [];
    if (!itemsReq.length) throw new Error('El pedido debe incluir al menos un producto.');

    const oid = nextId(db.pedidos);
    const numPedido = `SS-${String(100 + oid).padStart(6, '0')}`;
    const canalPedido = data.canal || 'web';
    const estadoInicial = ['pendiente', 'confirmado', 'en_camino', 'entregado'].includes(data.estado) ? data.estado : 'pendiente';

    let subtotal = 0;
    const builtItems = [];
    for (let idx = 0; idx < itemsReq.length; idx++) {
      const it = itemsReq[idx];
      const p = db.productos.find(x => Number(x.id) === Number(it.product_id));
      const qty = Math.max(1, parseInt(it.cantidad) || 1);
      if (p && p.stock < qty) {
        throw new Error(`Stock insuficiente para "${p.nombre}" (disponible: ${p.stock}, solicitado: ${qty}).`);
      }
      const price = p ? p.precio_final : (parseFloat(it.precio_unitario) || 0);
      if (p) {
        const ant = p.stock;
        let ubi = 'online';
        if (canalPedido === 'tienda_fisica') { p.stock_fisico = Math.max(0, p.stock_fisico - qty); ubi = 'fisico'; }
        else if (p.stock_online >= qty) { p.stock_online -= qty; ubi = 'online'; }
        else { const rem = qty - p.stock_online; p.stock_online = 0; p.stock_fisico = Math.max(0, p.stock_fisico - rem); ubi = 'online'; }
        enrichProductComputed(p);
        db.movimientos.unshift({
          id: nextId(db.movimientos), product_id: p.id, producto: p.nombre, sku: p.sku,
          tipo: 'venta', ubicacion: ubi, cantidad: qty, stock_anterior: ant, stock_nuevo: p.stock,
          motivo: `Pedido ${numPedido} (${canalPedido})`, usuario: canalPedido === 'web' ? 'E-Commerce Web' : currentUser.nombre, fecha: nowIso
        });
      }
      subtotal += price * qty;
      builtItems.push({ id: idx + 1, product_id: p ? p.id : it.product_id, nombre_producto: p ? p.nombre : (it.nombre_producto || 'Producto'), sku: p ? p.sku : '', cantidad: qty, precio_unitario: price, subtotal: price * qty });
    }

    let desc = parseFloat(data.descuento) || 0;
    if (data.cupon) {
      const promo = db.promocion || { activo: false };
      const codeReq = String(data.cupon).trim().toUpperCase();
      if (!promo.activo || !promo.codigo || Number(promo.porcentaje || 0) <= 0) {
        throw new Error('Actualmente no hay un descuento general habilitado en la tienda.');
      }
      if (codeReq !== String(promo.codigo).trim().toUpperCase()) {
        throw new Error(`El código de descuento "${codeReq}" no es válido o no está activo.`);
      }
      desc = Math.round(subtotal * Number(promo.porcentaje)) / 100;
    }
    const base = Math.max(0, subtotal - desc);
    const envio = data.metodo_entrega === 'retiro' ? 0 : (data.costo_envio !== undefined ? (parseFloat(data.costo_envio) || 0) : 0);
    const total = Math.max(0, base + envio);
    const pagoCli = parseFloat(data.monto_pago_cliente) || null;
    const cambio = pagoCli && pagoCli >= total ? pagoCli - total : 0;
    const motoObj = data.motorizado_id ? db.motorizados.find(x => Number(x.id) === Number(data.motorizado_id)) : null;

    const newOrder = {
      id: oid, numero_pedido: numPedido,
      nombre_cliente: data.nombre_cliente || 'Cliente Shiny Skin',
      telefono_cliente: data.telefono_cliente || '',
      email_cliente: data.email_cliente || '',
      metodo_entrega: data.metodo_entrega || 'domicilio',
      direccion_entrega: data.direccion_entrega || 'Managua, Nicaragua',
      estado: estadoInicial,
      motorizado_id: motoObj ? motoObj.id : null,
      motorizado_nombre: motoObj ? motoObj.nombre : null,
      motorizado_telefono: motoObj ? motoObj.telefono : null,
      subtotal, descuento: desc, costo_envio: envio, iva: 0, total,
      metodo_pago: data.metodo_pago || 'efectivo_entrega',
      monto_pago_cliente: pagoCli, cambio_entregar: cambio,
      notas: data.notas || '', canal: canalPedido,
      factura_id: null, numero_factura: null, fecha: nowIso,
      items: builtItems,
      historial: [{ id: 1, estado_anterior: null, estado_nuevo: estadoInicial, observacion: `Pedido registrado (${canalPedido})`, fecha: nowIso }]
    };
    db.pedidos.unshift(newOrder);

    if (newOrder.nombre_cliente) {
      const existingCli = db.clientes.find(c => normalizeText(c.nombre) === normalizeText(newOrder.nombre_cliente) || (newOrder.telefono_cliente && c.telefono === newOrder.telefono_cliente));
      if (!existingCli) {
        db.clientes.unshift({
          id: nextId(db.clientes), nombre: newOrder.nombre_cliente,
          telefono: newOrder.telefono_cliente, email: newOrder.email_cliente,
          direccion: newOrder.direccion_entrega, notas: `Registrado desde pedido ${numPedido}`
        });
      }
    }
    saveLocalDB(db, { newOrder });
    return { ...newOrder, mensaje: 'Pedido creado exitosamente', pedido: newOrder };
  }

  const orderStateMatch = pathname.match(/^\/pedidos\/(\d+)\/estado$/);
  if (orderStateMatch && method === 'PUT') {
    const oid = Number(orderStateMatch[1]);
    const o = db.pedidos.find(x => Number(x.id) === oid);
    if (!o) throw new Error('Pedido no encontrado');
    const ant = o.estado;
    const nuevo = data.estado;
    if (nuevo === 'cancelado' && ant !== 'cancelado') {
      (o.items || []).forEach(it => {
        const p = db.productos.find(x => Number(x.id) === Number(it.product_id));
        if (p) {
          const stockAnt = p.stock;
          if (o.canal === 'tienda_fisica') p.stock_fisico += Number(it.cantidad) || 0;
          else p.stock_online += Number(it.cantidad) || 0;
          enrichProductComputed(p);
          db.movimientos.unshift({
            id: nextId(db.movimientos), product_id: p.id, producto: p.nombre, sku: p.sku,
            tipo: 'anulacion', ubicacion: o.canal === 'tienda_fisica' ? 'fisico' : 'online',
            cantidad: Number(it.cantidad) || 0, stock_anterior: stockAnt, stock_nuevo: p.stock,
            motivo: `Cancelación de pedido ${o.numero_pedido}`, usuario: currentUser.nombre, fecha: nowIso
          });
        }
      });
    }
    o.estado = nuevo;
    let recalcOrder = false;
    if (data.descuento !== undefined && data.descuento !== null && data.descuento !== '') {
      o.descuento = Math.min(Number(o.subtotal || 0), Math.max(0, parseFloat(data.descuento) || 0));
      recalcOrder = true;
    }
    if (data.costo_envio !== undefined && data.costo_envio !== null && data.costo_envio !== '') {
      o.costo_envio = o.metodo_entrega === 'retiro' ? 0 : Math.max(0, parseFloat(data.costo_envio) || 0);
      recalcOrder = true;
    }
    if (recalcOrder) {
      o.total = Math.max(0, Number(o.subtotal || 0) - Number(o.descuento || 0) + Number(o.costo_envio || 0) + Number(o.iva || 0));
      if (o.monto_pago_cliente && Number(o.monto_pago_cliente) > 0) {
        o.cambio_entregar = Math.max(0, Number(o.monto_pago_cliente) - o.total);
      }
    }
    if (data.motorizado_id !== undefined) {
      const m = data.motorizado_id ? db.motorizados.find(x => Number(x.id) === Number(data.motorizado_id)) : null;
      o.motorizado_id = m ? m.id : null;
      o.motorizado_nombre = m ? m.nombre : null;
      o.motorizado_telefono = m ? m.telefono : null;
    }
    o.historial = o.historial || [];
    o.historial.push({ id: o.historial.length + 1, estado_anterior: ant, estado_nuevo: nuevo, observacion: data.observacion || `Cambio a ${nuevo}`, fecha: nowIso });
    saveLocalDB(db);
    return { ...o, mensaje: 'Estado actualizado', pedido: o };
  }

  const orderMotoMatch = pathname.match(/^\/pedidos\/(\d+)\/motorizado$/);
  if (orderMotoMatch && method === 'PUT') {
    const o = db.pedidos.find(x => Number(x.id) === Number(orderMotoMatch[1]));
    if (!o) throw new Error('Pedido no encontrado');
    const m = db.motorizados.find(x => Number(x.id) === Number(data.motorizado_id));
    o.motorizado_id = m ? m.id : null;
    o.motorizado_nombre = m ? m.nombre : null;
    o.motorizado_telefono = m ? m.telefono : null;
    if (data.pasar_en_camino && ['pendiente', 'confirmado'].includes(o.estado)) o.estado = 'en_camino';
    saveLocalDB(db);
    return { ...o, mensaje: 'Motorizado asignado', pedido: o };
  }

  const orderIdMatch = pathname.match(/^\/pedidos\/(\d+)$/);
  if (orderIdMatch && method === 'GET') {
    const o = db.pedidos.find(x => Number(x.id) === Number(orderIdMatch[1]));
    if (!o) throw new Error('Pedido no encontrado');
    return o;
  }

  // ==================== FACTURAS / POS ====================
  if (pathname === '/facturas/stats' && method === 'GET') {
    const pagadas = db.facturas.filter(f => f.estado === 'pagada');
    const totalIng = pagadas.reduce((s, f) => s + (Number(f.total) || 0), 0);
    const ingHoy = pagadas.filter(f => String(f.fecha || '').slice(0, 10) === todayPrefix).reduce((s, f) => s + (Number(f.total) || 0), 0);
    const emitidas = db.facturas.filter(f => f.estado === 'emitida').length;
    return {
      total_facturas: db.facturas.length,
      pagadas: pagadas.length,
      emitidas,
      pendientes_pago: emitidas,
      anuladas: db.facturas.filter(f => f.estado === 'anulada').length,
      total_facturado: totalIng,
      total_ingresos: totalIng,
      ingresos_hoy: ingHoy
    };
  }

  if (pathname === '/facturas' && method === 'GET') {
    let list = [...db.facturas];
    if (params.estado) list = list.filter(f => f.estado === params.estado);
    if (params.canal) list = list.filter(f => f.canal === params.canal);
    if (params.fecha_desde) list = list.filter(f => String(f.fecha || '').slice(0, 10) >= params.fecha_desde);
    if (params.fecha_hasta) list = list.filter(f => String(f.fecha || '').slice(0, 10) <= params.fecha_hasta);
    if (params.q) {
      const qn = normalizeText(params.q);
      list = list.filter(f => normalizeText(`${f.numero_factura} ${f.nombre_cliente} ${f.numero_pedido || ''}`).includes(qn));
    }
    return list;
  }

  if (pathname === '/facturas' && method === 'POST') {
    const fid = nextId(db.facturas);
    const numFac = `FAC-${String(fid).padStart(6, '0')}`;
    let subtotal = 0, descMonto = 0, total = 0, itemsFac = [], linkedOrder = null;

    if (data.order_id) {
      linkedOrder = db.pedidos.find(o => Number(o.id) === Number(data.order_id));
      if (!linkedOrder) throw new Error('Pedido no encontrado para facturar');
      subtotal = linkedOrder.subtotal;
      descMonto = linkedOrder.descuento || 0;
      total = linkedOrder.total;
      itemsFac = (linkedOrder.items || []).map(it => ({ ...it, descuento: 0 }));
      linkedOrder.factura_id = fid;
      linkedOrder.numero_factura = numFac;
      if (linkedOrder.estado === 'pendiente') linkedOrder.estado = 'confirmado';
    } else {
      const reqItems = Array.isArray(data.items) ? data.items : [];
      if (!reqItems.length) throw new Error('Agrega al menos un producto para emitir la factura.');
      reqItems.forEach((it, idx) => {
        const p = db.productos.find(x => Number(x.id) === Number(it.product_id));
        const qty = Math.max(1, parseInt(it.cantidad) || 1);
        const price = p ? p.precio_final : (parseFloat(it.precio_unitario) || 0);
        if (p) {
          if (data.canal === 'online') p.stock_online = Math.max(0, p.stock_online - qty);
          else p.stock_fisico = Math.max(0, p.stock_fisico - qty);
          enrichProductComputed(p);
        }
        subtotal += price * qty;
        itemsFac.push({ id: idx + 1, product_id: p ? p.id : it.product_id, nombre_producto: p ? p.nombre : 'Producto', sku: p ? p.sku : '', cantidad: qty, precio_unitario: price, descuento: 0, subtotal: price * qty });
      });
      const rawDesc = parseFloat(data.descuento) || 0;
      descMonto = data.tipo_descuento === 'porcentaje' ? Math.round(subtotal * Math.min(100, rawDesc)) / 100 : Math.min(subtotal, rawDesc);
      total = Math.max(0, subtotal - descMonto);
    }

    const recibido = parseFloat(data.monto_recibido) || null;
    const cambio = recibido && recibido > total ? recibido - total : 0;

    const newFac = {
      id: fid, numero_factura: numFac,
      order_id: linkedOrder ? linkedOrder.id : null,
      numero_pedido: linkedOrder ? linkedOrder.numero_pedido : null,
      nombre_cliente: data.nombre_cliente || (linkedOrder ? linkedOrder.nombre_cliente : 'Consumidor Final'),
      telefono_cliente: data.telefono_cliente || (linkedOrder ? linkedOrder.telefono_cliente : ''),
      email_cliente: data.email_cliente || (linkedOrder ? linkedOrder.email_cliente : ''),
      canal: data.canal || (linkedOrder && linkedOrder.canal !== 'tienda_fisica' ? 'online' : 'colectivo'),
      tipo_descuento: data.tipo_descuento || 'monto',
      subtotal, descuento: descMonto, iva: 0, total,
      metodo_pago: data.metodo_pago || 'efectivo',
      monto_recibido: recibido, cambio, estado: 'pagada',
      notas: data.notas || '', emisor: currentUser.nombre, fecha: nowIso, items: itemsFac
    };
    db.facturas.unshift(newFac);
    saveLocalDB(db);
    return { ...newFac, mensaje: 'Factura emitida exitosamente', factura: newFac };
  }

  const facStateMatch = pathname.match(/^\/facturas\/(\d+)\/estado$/);
  if (facStateMatch && method === 'PUT') {
    const f = db.facturas.find(x => Number(x.id) === Number(facStateMatch[1]));
    if (!f) throw new Error('Factura no encontrada');
    if (data.estado === 'anulada' && f.estado !== 'anulada' && !f.order_id) {
      (f.items || []).forEach(it => {
        const p = db.productos.find(x => Number(x.id) === Number(it.product_id));
        if (p) { p.stock_fisico += Number(it.cantidad) || 0; enrichProductComputed(p); }
      });
    }
    f.estado = data.estado;
    if (data.motivo_anulacion) f.motivo_anulacion = data.motivo_anulacion;
    saveLocalDB(db);
    return { ...f, mensaje: 'Estado de factura actualizado', factura: f };
  }

  const facIdMatch = pathname.match(/^\/facturas\/(\d+)$/);
  if (facIdMatch && method === 'GET') {
    const f = db.facturas.find(x => Number(x.id) === Number(facIdMatch[1]));
    if (!f) throw new Error('Factura no encontrada');
    return f;
  }
  if (facIdMatch && method === 'PUT') {
    const f = db.facturas.find(x => Number(x.id) === Number(facIdMatch[1]));
    if (!f) throw new Error('Factura no encontrada');
    if (f.estado === 'anulada') throw new Error('No se puede editar una factura anulada');
    if (data.canal === 'colectivo' || data.canal === 'online') f.canal = data.canal;
    if (data.metodo_pago) f.metodo_pago = data.metodo_pago;
    if (data.nombre_cliente) f.nombre_cliente = String(data.nombre_cliente).trim();
    if ('notas' in data) f.notas = String(data.notas || '').trim() || null;
    if (f.estado === 'emitida' && ('descuento' in data || 'tipo_descuento' in data)) {
      const td = data.tipo_descuento || f.tipo_descuento || 'monto';
      const rawD = Math.max(0, Number(data.descuento || 0));
      const sub = Number(f.subtotal || f.total || 0);
      const dm = td === 'porcentaje' ? Math.round(sub * Math.min(100, rawD)) / 100 : Math.min(sub, rawD);
      f.tipo_descuento = td;
      f.descuento = dm;
      f.total = Math.max(0, Math.round((sub - dm) * 100) / 100);
    }
    if (f.estado === 'emitida' && data.estado === 'pagada') f.estado = 'pagada';
    if (data.fecha && String(data.fecha).slice(0, 10) !== String(f.fecha || '').slice(0, 10)) {
      f.fecha = `${String(data.fecha).slice(0, 10)}T12:00:00`;
    }
    saveLocalDB(db);
    return { ...f, mensaje: 'Factura actualizada', factura: f };
  }

  // ==================== CLIENTES ====================
  if (pathname === '/clientes' && method === 'GET') {
    let list = db.clientes.map(c => {
      const peds = db.pedidos.filter(o => o.estado !== 'cancelado' && (o.client_id === c.id || normalizeText(o.nombre_cliente) === normalizeText(c.nombre)));
      return { ...c, cantidad_pedidos: peds.length, total_compras: peds.reduce((s, o) => s + (o.total || 0), 0) };
    });
    if (params.q) {
      const qn = normalizeText(params.q);
      list = list.filter(c => normalizeText(`${c.nombre} ${c.telefono || ''} ${c.email || ''}`).includes(qn));
    }
    return list;
  }

  if (pathname === '/clientes' && method === 'POST') {
    const c = { id: nextId(db.clientes), nombre: data.nombre, telefono: data.telefono || '', email: data.email || '', direccion: data.direccion || '', notas: data.notas || '', created_at: nowIso };
    db.clientes.unshift(c);
    saveLocalDB(db);
    return { ...c, mensaje: 'Cliente registrado', cliente: c };
  }

  const cliMatch = pathname.match(/^\/clientes\/(\d+)$/);
  if (cliMatch) {
    const cid = Number(cliMatch[1]);
    const c = db.clientes.find(x => Number(x.id) === cid);
    if (!c) throw new Error('Cliente no encontrado');
    if (method === 'GET') {
      const peds = db.pedidos.filter(o => o.client_id === c.id || normalizeText(o.nombre_cliente) === normalizeText(c.nombre));
      return { ...c, cantidad_pedidos: peds.length, total_compras: peds.reduce((s, o) => s + (o.total || 0), 0), pedidos: peds };
    }
    if (method === 'PUT') {
      Object.assign(c, { nombre: data.nombre ?? c.nombre, telefono: data.telefono ?? c.telefono, email: data.email ?? c.email, direccion: data.direccion ?? c.direccion, notas: data.notas ?? c.notas });
      saveLocalDB(db);
      return { ...c, mensaje: 'Cliente actualizado', cliente: c };
    }
    if (method === 'DELETE') {
      db.clientes = db.clientes.filter(x => Number(x.id) !== cid);
      saveLocalDB(db);
      return { mensaje: 'Cliente eliminado' };
    }
  }

  // ==================== GASTOS OPERATIVOS ====================
  if (pathname === '/gastos' && method === 'GET') {
    let list = [...(db.gastos || [])].map(g => {
      const tc = Number(g.tipo_cambio || 37);
      const mon = (g.moneda || 'NIO').toUpperCase();
      const mC = Number(g.monto || 0);
      const mOrig = g.monto_original !== undefined ? Number(g.monto_original) : (mon === 'USD' ? Math.round((mC / tc) * 100) / 100 : mC);
      const mUsd = g.monto_usd !== undefined ? Number(g.monto_usd) : (mon === 'USD' ? mOrig : Math.round((mC / tc) * 100) / 100);
      const est = g.estado_pago || 'pagado';
      return { ...g, moneda: mon, tipo_cambio: tc, monto_original: mOrig, monto: mC, monto_c: mC, monto_usd: mUsd, estado_pago: est, fecha_pago: est === 'pagado' ? (g.fecha_pago || g.fecha) : null, metodo_pago: g.metodo_pago || 'efectivo', proveedor: g.proveedor || '' };
    });
    if (params.mes) {
      if (params.base_fecha === 'pago') list = list.filter(g => g.estado_pago === 'pagado' && (g.fecha_pago || g.fecha || '').startsWith(params.mes));
      else list = list.filter(g => (g.fecha || '').startsWith(params.mes));
    }
    if (params.categoria) list = list.filter(g => g.categoria_gasto === params.categoria);
    if (params.moneda) list = list.filter(g => g.moneda === params.moneda);
    if (params.estado_pago) list = list.filter(g => g.estado_pago === params.estado_pago);
    return list;
  }

  if (pathname === '/gastos/resumen' && method === 'GET') {
    const tcRef = 37;
    const allG = (db.gastos || []).map(g => {
      const tc = Number(g.tipo_cambio || tcRef);
      const mon = (g.moneda || 'NIO').toUpperCase();
      const mC = Number(g.monto || 0);
      const mUsd = g.monto_usd !== undefined ? Number(g.monto_usd) : Math.round((mC / tc) * 100) / 100;
      const est = g.estado_pago || 'pagado';
      return { ...g, monto: mC, monto_usd: mUsd, estado_pago: est, fecha_pago: est === 'pagado' ? (g.fecha_pago || g.fecha) : null };
    });
    const mes = params.mes || getLocalMonthYM();
    const mesList = allG.filter(g => (g.fecha || '').startsWith(mes));
    const pagMesList = allG.filter(g => g.estado_pago === 'pagado' && (g.fecha_pago || '').startsWith(mes));
    const pendGlob = allG.filter(g => g.estado_pago !== 'pagado');
    const porCatMap = {};
    mesList.forEach(g => {
      const b = porCatMap[g.categoria_gasto] || { categoria: g.categoria_gasto, monto: 0, monto_usd: 0, cantidad: 0 };
      b.monto += g.monto; b.monto_usd += g.monto_usd; b.cantidad += 1;
      porCatMap[g.categoria_gasto] = b;
    });
    return {
      mes, tipo_cambio_ref: tcRef, cantidad_mes: mesList.length,
      total_mes: Math.round(mesList.reduce((s, g) => s + g.monto, 0) * 100) / 100,
      total_mes_usd: Math.round(mesList.reduce((s, g) => s + g.monto_usd, 0) * 100) / 100,
      total_pagado_mes: Math.round(pagMesList.reduce((s, g) => s + g.monto, 0) * 100) / 100,
      total_pagado_mes_usd: Math.round(pagMesList.reduce((s, g) => s + g.monto_usd, 0) * 100) / 100,
      total_pendiente_mes: Math.round(mesList.filter(g => g.estado_pago !== 'pagado').reduce((s, g) => s + g.monto, 0) * 100) / 100,
      total_pendiente_mes_usd: Math.round(mesList.filter(g => g.estado_pago !== 'pagado').reduce((s, g) => s + g.monto_usd, 0) * 100) / 100,
      total_pendiente_global: Math.round(pendGlob.reduce((s, g) => s + g.monto, 0) * 100) / 100,
      total_pendiente_global_usd: Math.round(pendGlob.reduce((s, g) => s + g.monto_usd, 0) * 100) / 100,
      cantidad_pendiente_global: pendGlob.length,
      total_historico: Math.round(allG.reduce((s, g) => s + g.monto, 0) * 100) / 100,
      total_historico_usd: Math.round(allG.reduce((s, g) => s + g.monto_usd, 0) * 100) / 100,
      por_categoria: Object.values(porCatMap)
    };
  }

  if (pathname === '/gastos' && method === 'POST') {
    const mon = (data.moneda || 'NIO').toUpperCase();
    const tc = parseFloat(data.tipo_cambio) || 37;
    const rawAmt = parseFloat(data.monto_original ?? data.monto) || 0;
    const mUsd = mon === 'USD' ? rawAmt : Math.round((rawAmt / tc) * 100) / 100;
    const mC = mon === 'USD' ? Math.round((rawAmt * tc) * 100) / 100 : rawAmt;
    const est = data.estado_pago || 'pagado';
    const fecha = data.fecha || todayPrefix;
    const g = {
      id: nextId(db.gastos), categoria_gasto: data.categoria_gasto || 'OTRO', concepto: data.concepto,
      proveedor: data.proveedor || '', moneda: mon, monto_original: rawAmt, tipo_cambio: tc,
      monto: mC, monto_c: mC, monto_usd: mUsd, fecha,
      estado_pago: est, fecha_pago: est === 'pagado' ? (data.fecha_pago || fecha) : null,
      metodo_pago: data.metodo_pago || 'efectivo', notas: data.notas || '', usuario: currentUser.nombre
    };
    db.gastos.unshift(g);
    saveLocalDB(db);
    return { ...g, mensaje: 'Gasto registrado', gasto: g };
  }

  const gastoPayMatch = pathname.match(/^\/gastos\/(\d+)\/pagar$/);
  if (gastoPayMatch && method === 'POST') {
    const g = (db.gastos || []).find(x => Number(x.id) === Number(gastoPayMatch[1]));
    if (!g) throw new Error('Gasto no encontrado');
    g.estado_pago = 'pagado';
    g.fecha_pago = data.fecha_pago || todayPrefix;
    if (data.metodo_pago) g.metodo_pago = data.metodo_pago;
    saveLocalDB(db);
    return { mensaje: 'Gasto marcado como pagado', gasto: g };
  }

  const gastoMatch = pathname.match(/^\/gastos\/(\d+)$/);
  if (gastoMatch) {
    const gid = Number(gastoMatch[1]);
    const g = db.gastos.find(x => Number(x.id) === gid);
    if (!g) throw new Error('Gasto no encontrado');
    if (method === 'PUT') {
      const mon = (data.moneda || g.moneda || 'NIO').toUpperCase();
      const tc = parseFloat(data.tipo_cambio ?? g.tipo_cambio) || 37;
      const rawAmt = parseFloat(data.monto_original ?? data.monto ?? g.monto_original ?? g.monto) || 0;
      const mUsd = mon === 'USD' ? rawAmt : Math.round((rawAmt / tc) * 100) / 100;
      const mC = mon === 'USD' ? Math.round((rawAmt * tc) * 100) / 100 : rawAmt;
      const est = data.estado_pago ?? g.estado_pago ?? 'pagado';
      const fecha = data.fecha ?? g.fecha;
      Object.assign(g, {
        categoria_gasto: data.categoria_gasto ?? g.categoria_gasto, concepto: data.concepto ?? g.concepto,
        proveedor: data.proveedor ?? g.proveedor ?? '', moneda: mon, monto_original: rawAmt, tipo_cambio: tc,
        monto: mC, monto_c: mC, monto_usd: mUsd, fecha,
        estado_pago: est, fecha_pago: est === 'pagado' ? (data.fecha_pago || g.fecha_pago || fecha) : null,
        metodo_pago: data.metodo_pago ?? g.metodo_pago ?? 'efectivo', notas: data.notas ?? g.notas
      });
      saveLocalDB(db);
      return { ...g, mensaje: 'Gasto actualizado', gasto: g };
    }
    if (method === 'DELETE') {
      db.gastos = db.gastos.filter(x => Number(x.id) !== gid);
      saveLocalDB(db);
      return { mensaje: 'Gasto eliminado' };
    }
  }

  // ==================== COMPRAS & PAGOS (LOCAL DEMO) ====================
  if (!Array.isArray(db.compras)) db.compras = [];
  const recalcLocalPurchase = (p) => {
    const tc = Number(p.tipo_cambio || 37);
    const mon = (p.moneda || 'USD').toUpperCase();
    p.monto_usd = mon === 'USD' ? Number(p.monto_original || 0) : Math.round((Number(p.monto_original || 0) / tc) * 100) / 100;
    p.monto_c = mon === 'USD' ? Math.round((Number(p.monto_original || 0) * tc) * 100) / 100 : Number(p.monto_original || 0);
    p.pagos = Array.isArray(p.pagos) ? p.pagos : [];
    p.monto_pagado_usd = Math.round(p.pagos.reduce((s, x) => s + Number(x.monto_usd || 0), 0) * 100) / 100;
    p.monto_pagado_c = Math.round(p.pagos.reduce((s, x) => s + Number(x.monto_c || 0), 0) * 100) / 100;
    p.saldo_pendiente_usd = Math.max(0, Math.round((p.monto_usd - p.monto_pagado_usd) * 100) / 100);
    p.saldo_pendiente_c = Math.max(0, Math.round((p.monto_c - p.monto_pagado_c) * 100) / 100);
    if (p.saldo_pendiente_usd <= 0.01) { p.saldo_pendiente_usd = 0; p.saldo_pendiente_c = 0; }
    p.estado_pago = !p.pagos.length ? 'pendiente' : (p.saldo_pendiente_usd <= 0 ? 'pagado' : 'parcial');
    p.fecha_pago = p.pagos.length ? p.pagos.map(x => x.fecha_pago).sort().slice(-1)[0] : null;
    p.cantidad_pagos = p.pagos.length;
    p.vencida = Boolean(p.fecha_vencimiento && p.estado_pago !== 'pagado' && p.fecha_vencimiento < todayPrefix);
    return p;
  };
  if (pathname === '/compras' && method === 'GET') {
    let list = db.compras.map(recalcLocalPurchase);
    if (params.mes && params.filtro_fecha !== 'todos') {
      if (params.filtro_fecha === 'pago') list = list.filter(p => (p.pagos || []).some(pay => (pay.fecha_pago || '').startsWith(params.mes)));
      else list = list.filter(p => (p.fecha_compra || '').startsWith(params.mes));
    }
    if (params.tipo_compra) list = list.filter(p => p.tipo_compra === params.tipo_compra);
    if (params.estado_pago === 'abiertas') list = list.filter(p => ['pendiente', 'parcial'].includes(p.estado_pago));
    else if (params.estado_pago === 'vencidas') list = list.filter(p => p.vencida);
    else if (params.estado_pago) list = list.filter(p => p.estado_pago === params.estado_pago);
    if (params.estado_recepcion) list = list.filter(p => p.estado_recepcion === params.estado_recepcion);
    return list;
  }
  if (pathname === '/compras/resumen' && method === 'GET') {
    const mes = params.mes || getLocalMonthYM();
    const list = db.compras.map(recalcLocalPurchase);
    const mesC = list.filter(p => (p.fecha_compra || '').startsWith(mes));
    const pend = list.filter(p => p.saldo_pendiente_usd > 0);
    const tran = list.filter(p => p.tipo_compra === 'MERCADERIA' && p.estado_recepcion === 'en_transito');
    const pagosMes = [];
    list.forEach(p => (p.pagos || []).forEach(pay => { if ((pay.fecha_pago || '').startsWith(mes)) pagosMes.push({ ...pay, compra_codigo: p.codigo, compra_proveedor: p.proveedor, compra_concepto: p.concepto, compra_fecha: p.fecha_compra }); }));
    return {
      mes, tipo_cambio_ref: 37,
      comprado_mes_usd: Math.round(mesC.reduce((s, p) => s + p.monto_usd, 0) * 100) / 100,
      comprado_mes_c: Math.round(mesC.reduce((s, p) => s + p.monto_c, 0) * 100) / 100,
      cantidad_compras_mes: mesC.length,
      pagado_mes_usd: Math.round(pagosMes.reduce((s, x) => s + x.monto_usd, 0) * 100) / 100,
      pagado_mes_c: Math.round(pagosMes.reduce((s, x) => s + x.monto_c, 0) * 100) / 100,
      cantidad_pagos_mes: pagosMes.length, pagos_mes_detalle: pagosMes,
      pendiente_total_usd: Math.round(pend.reduce((s, p) => s + p.saldo_pendiente_usd, 0) * 100) / 100,
      pendiente_total_c: Math.round(pend.reduce((s, p) => s + p.saldo_pendiente_c, 0) * 100) / 100,
      cantidad_pendientes: pend.length, pendientes_detalle: pend,
      vencidas_count: pend.filter(p => p.vencida).length,
      vencidas_usd: Math.round(pend.filter(p => p.vencida).reduce((s, p) => s + p.saldo_pendiente_usd, 0) * 100) / 100,
      en_transito_count: tran.length,
      en_transito_usd: Math.round(tran.reduce((s, p) => s + p.monto_usd, 0) * 100) / 100,
      en_transito_c: Math.round(tran.reduce((s, p) => s + p.monto_c, 0) * 100) / 100
    };
  }
  if (pathname === '/compras' && method === 'POST') {
    const id = nextId(db.compras);
    const tc = parseFloat(data.tipo_cambio) || 37;
    const mon = (data.moneda || 'USD').toUpperCase();
    const orig = parseFloat(data.monto_original ?? data.monto) || 0;
    const p = {
      id, codigo: `CMP-${String(id).padStart(5, '0')}`, tipo_compra: data.tipo_compra || 'MERCADERIA',
      categoria_gasto: data.categoria_gasto || null, proveedor: data.proveedor, concepto: data.concepto,
      referencia: data.referencia || '', moneda: mon, monto_original: orig, tipo_cambio: tc,
      fecha_compra: data.fecha_compra || todayPrefix, fecha_vencimiento: data.fecha_vencimiento || null,
      estado_recepcion: data.tipo_compra === 'MERCADERIA' ? (data.estado_recepcion || 'en_transito') : 'recibido',
      fecha_recepcion: data.fecha_recepcion || null, metodo_pago_previsto: data.metodo_pago_previsto || 'tarjeta_credito',
      notas: data.notas || '', usuario: currentUser.nombre, pagos: []
    };
    recalcLocalPurchase(p);
    if (data.modo_pago_inicial === 'pagado') {
      p.pagos.push({ id: 1, purchase_id: id, fecha_pago: data.fecha_pago || p.fecha_compra, moneda: mon, monto_original: orig, tipo_cambio: tc, monto_usd: p.monto_usd, monto_c: p.monto_c, metodo_pago: p.metodo_pago_previsto, cuenta_origen: data.cuenta_origen || '', referencia: data.referencia_pago || '' });
    } else if (data.modo_pago_inicial === 'parcial' && Number(data.monto_pago_inicial) > 0) {
      const aMon = (data.moneda_pago || mon).toUpperCase();
      const aAmt = parseFloat(data.monto_pago_inicial);
      p.pagos.push({ id: 1, purchase_id: id, fecha_pago: data.fecha_pago || p.fecha_compra, moneda: aMon, monto_original: aAmt, tipo_cambio: tc, monto_usd: aMon === 'USD' ? aAmt : Math.round((aAmt / tc) * 100) / 100, monto_c: aMon === 'USD' ? Math.round((aAmt * tc) * 100) / 100 : aAmt, metodo_pago: p.metodo_pago_previsto, cuenta_origen: data.cuenta_origen || '', referencia: data.referencia_pago || '' });
    }
    recalcLocalPurchase(p);
    db.compras.unshift(p);
    saveLocalDB(db);
    return p;
  }
  const cmpPayAdd = pathname.match(/^\/compras\/(\d+)\/pagos$/);
  if (cmpPayAdd && method === 'POST') {
    const p = db.compras.find(x => Number(x.id) === Number(cmpPayAdd[1]));
    if (!p) throw new Error('Compra no encontrada');
    const tc = parseFloat(data.tipo_cambio) || p.tipo_cambio || 37;
    const mon = (data.moneda || p.moneda || 'USD').toUpperCase();
    const amt = parseFloat(data.monto_original ?? data.monto) || 0;
    const pay = { id: nextId(p.pagos || []), purchase_id: p.id, fecha_pago: data.fecha_pago || todayPrefix, moneda: mon, monto_original: amt, tipo_cambio: tc, monto_usd: mon === 'USD' ? amt : Math.round((amt / tc) * 100) / 100, monto_c: mon === 'USD' ? Math.round((amt * tc) * 100) / 100 : amt, metodo_pago: data.metodo_pago || 'transferencia', cuenta_origen: data.cuenta_origen || '', referencia: data.referencia || '', notas: data.notas || '' };
    p.pagos = p.pagos || []; p.pagos.push(pay);
    recalcLocalPurchase(p);
    saveLocalDB(db);
    return { mensaje: 'Pago registrado', pago: pay, compra: p };
  }
  const cmpPayDel = pathname.match(/^\/compras\/(\d+)\/pagos\/(\d+)$/);
  if (cmpPayDel && method === 'DELETE') {
    const p = db.compras.find(x => Number(x.id) === Number(cmpPayDel[1]));
    if (!p) throw new Error('Compra no encontrada');
    p.pagos = (p.pagos || []).filter(x => Number(x.id) !== Number(cmpPayDel[2]));
    recalcLocalPurchase(p);
    saveLocalDB(db);
    return { mensaje: 'Pago eliminado', compra: p };
  }
  const cmpRecMatch = pathname.match(/^\/compras\/(\d+)\/recepcion$/);
  if (cmpRecMatch && method === 'PUT') {
    const p = db.compras.find(x => Number(x.id) === Number(cmpRecMatch[1]));
    if (!p) throw new Error('Compra no encontrada');
    p.estado_recepcion = data.estado_recepcion || 'recibido';
    p.fecha_recepcion = p.estado_recepcion === 'recibido' ? (data.fecha_recepcion || todayPrefix) : null;
    saveLocalDB(db);
    return { mensaje: 'Recepción actualizada', compra: recalcLocalPurchase(p) };
  }
  const cmpMatch = pathname.match(/^\/compras\/(\d+)$/);
  if (cmpMatch) {
    const cid = Number(cmpMatch[1]);
    const p = db.compras.find(x => Number(x.id) === cid);
    if (!p) throw new Error('Compra no encontrada');
    if (method === 'GET') return recalcLocalPurchase(p);
    if (method === 'PUT') { Object.assign(p, data); recalcLocalPurchase(p); saveLocalDB(db); return p; }
    if (method === 'DELETE') { db.compras = db.compras.filter(x => Number(x.id) !== cid); saveLocalDB(db); return { mensaje: 'Compra eliminada' }; }
  }

  // ==================== DASHBOARD & BACKUP LOCAL ====================
  if (pathname === '/dashboard/backup' && method === 'GET') {
    return { ...db, source: 'local_browser', exported_at: nowIso };
  }
  if (pathname === '/dashboard/restore' && method === 'POST') {
    if (!data || !Array.isArray(data.productos)) throw new Error('Archivo de respaldo inválido.');
    saveLocalDB(data);
    return { message: 'Respaldo restaurado en navegador local.' };
  }

  if (pathname === '/dashboard/kpis' && method === 'GET') {
    const validOrders = db.pedidos.filter(o => ['confirmado', 'en_camino', 'entregado'].includes(o.estado));
    const directFacs = db.facturas.filter(f => f.estado === 'pagada' && !f.order_id);
    const ventasMes = validOrders.reduce((s, o) => s + (o.total || 0), 0) + directFacs.reduce((s, f) => s + (f.total || 0), 0);
    const ventasHoy = validOrders.filter(o => String(o.fecha || '').slice(0, 10) === todayPrefix).reduce((s, o) => s + (o.total || 0), 0)
      + directFacs.filter(f => String(f.fecha || '').slice(0, 10) === todayPrefix).reduce((s, f) => s + (f.total || 0), 0);
    const gastosMes = db.gastos.reduce((s, g) => s + (Number(g.monto) || 0), 0);
    const activos = db.productos.filter(p => p.activo !== false);
    return {
      ventas_hoy: ventasHoy, ventas_mes: ventasMes, gastos_mes: gastosMes, balance_mes: ventasMes - gastosMes,
      pedidos_pendientes: db.pedidos.filter(o => o.estado === 'pendiente').length,
      pedidos_hoy: db.pedidos.filter(o => String(o.fecha || '').slice(0, 10) === todayPrefix).length,
      total_productos: activos.length,
      stock_critico: activos.filter(p => p.stock_critico).length,
      facturas_pendientes: db.facturas.filter(f => f.estado === 'emitida').length,
      total_clientes: db.clientes.length
    };
  }

  if (pathname === '/dashboard/ventas-semana' && method === 'GET') {
    const dias = ['Dom', 'Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb'];
    const result = [];
    for (let i = 6; i >= 0; i--) {
      const d = new Date();
      d.setDate(d.getDate() - i);
      const ds = getLocalDateYMD(d);
      const totalDia = db.pedidos.filter(o => ['confirmado', 'en_camino', 'entregado'].includes(o.estado) && String(o.fecha || '').slice(0, 10) === ds).reduce((s, o) => s + (o.total || 0), 0)
        + db.facturas.filter(f => f.estado === 'pagada' && !f.order_id && String(f.fecha || '').slice(0, 10) === ds).reduce((s, f) => s + (f.total || 0), 0);
      result.push({ fecha: `${dias[d.getDay()]} ${d.getDate()}`, total: totalDia });
    }
    return result;
  }

  if (pathname === '/dashboard/top-productos' && method === 'GET') {
    const map = {};
    db.pedidos.filter(o => o.estado !== 'cancelado').forEach(o => {
      (o.items || []).forEach(it => {
        const key = it.nombre_producto || 'Producto';
        if (!map[key]) map[key] = { producto: key, nombre: key, total_vendido: 0, ingresos: 0 };
        map[key].total_vendido += Number(it.cantidad) || 0;
        map[key].ingresos += Number(it.subtotal) || 0;
      });
    });
    db.facturas.filter(f => f.estado === 'pagada' && !f.order_id).forEach(f => {
      (f.items || []).forEach(it => {
        const key = it.nombre_producto || 'Producto';
        if (!map[key]) map[key] = { producto: key, nombre: key, total_vendido: 0, ingresos: 0 };
        map[key].total_vendido += Number(it.cantidad) || 0;
        map[key].ingresos += Number(it.subtotal) || 0;
      });
    });
    return Object.values(map).sort((a, b) => b.total_vendido - a.total_vendido).slice(0, 5);
  }

  if (pathname === '/dashboard/stock-critico' && method === 'GET') {
    return db.productos.filter(p => p.activo !== false && p.stock_critico);
  }

  // ---- Promoción / Descuento General de Tienda (Local Demo) ----
  if (!db.promocion) {
    db.promocion = { activo: false, codigo: 'SHINY10', porcentaje: 10, descripcion: 'Descuento especial en toda la tienda' };
  }
  if ((pathname === '/promocion' || pathname === '/promocion/') && method === 'GET') {
    if (!db.promocion.activo || !db.promocion.codigo || Number(db.promocion.porcentaje) <= 0) {
      return { activo: false, codigo: null, porcentaje: 0, descripcion: '' };
    }
    return { ...db.promocion };
  }
  if (pathname === '/promocion/admin' && method === 'GET') {
    return { ...db.promocion };
  }
  if ((pathname === '/promocion' || pathname === '/promocion/') && method === 'PUT') {
    const activo = !!data.activo;
    const codigo = String(data.codigo !== undefined ? data.codigo : db.promocion.codigo || 'SHINY10').trim().toUpperCase().replace(/\s+/g, '');
    const porcentaje = Math.round((parseFloat(data.porcentaje !== undefined ? data.porcentaje : db.promocion.porcentaje) || 0) * 100) / 100;
    if (activo && (!codigo || codigo.length < 2)) throw new Error('Ingresa un código de descuento válido.');
    if (activo && (porcentaje <= 0 || porcentaje > 90)) throw new Error('El porcentaje debe estar entre 1% y 90%.');
    db.promocion = {
      activo,
      codigo: codigo || 'SHINY10',
      porcentaje,
      descripcion: String(data.descripcion !== undefined ? data.descripcion : (db.promocion.descripcion || '')).trim() || `${porcentaje}% OFF en toda la tienda Shiny Skin`,
      updated_at: nowIso,
      updated_by: currentUser.nombre || 'Administradora'
    };
    saveLocalDB(db);
    return { ...db.promocion };
  }

  // ---- Club Shiny Points (Local Demo Fallback) ----
  if (!db.loyalty_config) {
    db.loyalty_config = { activo: true, tasa_cambio: 36.62, cordobas_por_punto: 36.62, puntos_por_canje: 250, valor_canje_usd: 10, valor_canje_cordobas: 366.2, puntos_bienvenida: 100 };
  }
  if (!Array.isArray(db.loyalty_txs)) db.loyalty_txs = [];
  if (pathname === '/puntos/config' && method === 'GET') return { ...db.loyalty_config };
  if (pathname === '/puntos/config' && method === 'PUT') {
    const tasa = Math.max(1, parseFloat(data.tasa_cambio ?? db.loyalty_config.tasa_cambio) || 36.62);
    const meta = Math.max(10, parseInt(data.puntos_por_canje ?? db.loyalty_config.puntos_por_canje) || 250);
    const valUsd = Math.max(1, parseFloat(data.valor_canje_usd ?? db.loyalty_config.valor_canje_usd) || 10);
    const bienvenida = Math.max(0, parseInt(data.puntos_bienvenida ?? db.loyalty_config.puntos_bienvenida ?? 100) || 0);
    db.loyalty_config = {
      activo: data.activo !== undefined ? !!data.activo : db.loyalty_config.activo,
      tasa_cambio: tasa,
      cordobas_por_punto: tasa,
      puntos_por_canje: meta,
      valor_canje_usd: valUsd,
      valor_canje_cordobas: Math.round(valUsd * tasa * 100) / 100,
      puntos_bienvenida: bienvenida,
      updated_at: nowIso,
      updated_by: currentUser.nombre || 'Administradora'
    };
    saveLocalDB(db);
    return { ...db.loyalty_config };
  }
  if (pathname === '/puntos/mi-cuenta' && method === 'GET') {
    const u = db.usuarios.find(x => x.id === currentUser.id) || { id: 0, nombre: currentUser.nombre, email: currentUser.email, puntos_saldo: 0, puntos_acumulados: 0 };
    const cfg = db.loyalty_config;
    const saldo = Number(u.puntos_saldo || 0);
    const bloques = Math.floor(saldo / cfg.puntos_por_canje);
    return {
      user_id: u.id, nombre: u.nombre, email: u.email, telefono: u.telefono || '',
      puntos_saldo: saldo, puntos_acumulados: Number(u.puntos_acumulados || 0), puntos_pendientes: 0,
      bloques_disponibles: bloques, descuento_disponible: Math.round(bloques * cfg.valor_canje_cordobas * 100) / 100,
      descuento_disponible_usd: Math.round(bloques * cfg.valor_canje_usd * 100) / 100,
      faltan_puntos: bloques >= 1 ? 0 : Math.max(0, cfg.puntos_por_canje - saldo),
      progreso_pct: bloques >= 1 ? 100 : Math.min(99, Math.round((saldo / cfg.puntos_por_canje) * 100)),
      config: { ...cfg },
      movimientos: db.loyalty_txs.filter(t => t.user_id === u.id).slice(0, 30)
    };
  }
  if (pathname === '/puntos/buscar' && method === 'GET') {
    const q = normalizeText(params.get('q') || '');
    const found = q ? db.usuarios.find(u => u.rol === 'cliente' && (normalizeText(u.telefono).includes(q) || normalizeText(u.email).includes(q) || normalizeText(u.nombre).includes(q))) : null;
    if (!found) return { found: false, cliente: null, config: { ...db.loyalty_config } };
    const saldo = Number(found.puntos_saldo || 0);
    const bloques = Math.floor(saldo / db.loyalty_config.puntos_por_canje);
    return {
      found: true,
      config: { ...db.loyalty_config },
      cliente: {
        user_id: found.id, nombre: found.nombre, email: found.email, telefono: found.telefono || '',
        puntos_saldo: saldo, bloques_disponibles: bloques,
        descuento_disponible: Math.round(bloques * db.loyalty_config.valor_canje_cordobas * 100) / 100,
        config: { ...db.loyalty_config }
      }
    };
  }
  if (pathname === '/puntos/clientes' && method === 'GET') {
    const miembros = db.usuarios.filter(u => u.rol === 'cliente').map(u => {
      const s = Number(u.puntos_saldo || 0);
      const b = Math.floor(s / db.loyalty_config.puntos_por_canje);
      return { id: u.id, nombre: u.nombre, email: u.email, telefono: u.telefono || '', activo: u.activo !== false, puntos_saldo: s, puntos_acumulados: Number(u.puntos_acumulados || 0), bloques_disponibles: b, valor_disponible: Math.round(b * db.loyalty_config.valor_canje_cordobas * 100) / 100 };
    });
    return { config: { ...db.loyalty_config }, total_miembros: miembros.length, total_puntos_circulacion: miembros.reduce((a, m) => a + m.puntos_saldo, 0), miembros };
  }
  if (pathname === '/puntos/ajustar' && method === 'POST') {
    const u = db.usuarios.find(x => Number(x.id) === Number(data.user_id));
    if (!u) throw new Error('Cuenta de cliente no encontrada.');
    const pts = parseInt(data.puntos) || 0;
    u.puntos_saldo = Math.max(0, Number(u.puntos_saldo || 0) + pts);
    if (pts > 0) u.puntos_acumulados = Number(u.puntos_acumulados || 0) + pts;
    const tx = { id: nextId(db.loyalty_txs), user_id: u.id, tipo: 'ajuste', puntos: pts, saldo_resultante: u.puntos_saldo, descripcion: data.motivo || 'Ajuste manual', fecha: nowIso };
    db.loyalty_txs.unshift(tx);
    saveLocalDB(db);
    return { message: `Saldo actualizado: ${u.puntos_saldo} pts`, puntos_saldo: u.puntos_saldo, movimiento: tx };
  }

  return {};
}

// ---- Cliente HTTP real con reintento para Cold Start y separación estricta Servidor vs Demo Local ----
async function request(method, path, body = null, auth = false) {
  if (SISCO_NET.isStaticWithoutBackend) {
    return await handleLocalApi(method, path, body);
  }

  const headers = {};
  if (!(body instanceof FormData)) {
    headers['Content-Type'] = 'application/json';
  }

  const { token } = getActiveSession();
  if (token && (auth || method !== 'GET')) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const opts = { method, headers };
  if (body) {
    opts.body = body instanceof FormData ? body : JSON.stringify(body);
  }

  const url = `${API_BASE}${path}`;
  let res;
  let lastNetErr = null;
  const maxAttempts = (method === 'POST' && path.startsWith('/pedidos')) ? 2 : 1;

  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    const ctrl = typeof AbortController !== 'undefined' ? new AbortController() : null;
    const timer = ctrl ? setTimeout(() => ctrl.abort(), 25000) : null;
    try {
      res = await fetch(url, ctrl ? { ...opts, signal: ctrl.signal } : opts);
      lastNetErr = null;
      break;
    } catch (netErr) {
      lastNetErr = netErr;
      if (attempt < maxAttempts) {
        await new Promise(r => setTimeout(r, 1800));
      }
    } finally {
      if (timer) clearTimeout(timer);
    }
  }

  if (lastNetErr) {
    // Si se abrió como archivo local file:// sin Python activo, permitir modo demo local
    if (SISCO_NET.isFileProtocol) {
      return await handleLocalApi(method, path, body);
    }
    // En un sitio web real (HTTP/HTTPS), NUNCA ocultar una falla al crear un pedido fingiendo éxito local
    if (method === 'POST' && path.startsWith('/pedidos')) {
      const e = new Error('No pudimos conectar con el servidor de Shiny Skin para registrar tu pedido. Revisa tu conexión e inténtalo nuevamente.');
      e.isNetworkError = true;
      e.status = 0;
      throw e;
    }
    // En endpoints de lectura o demo local si el backend de desarrollo está apagado en localhost
    if (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') {
      return await handleLocalApi(method, path, body);
    }
    const e = new Error('El servidor de Shiny Skin no responde en este momento. Intenta recargar en unos segundos.');
    e.isNetworkError = true;
    e.status = 0;
    throw e;
  }

  // Si llegamos aquí, el servidor HTTP respondió
  const contentType = res.headers.get('content-type') || '';
  if (!res.ok) {
    // Live Server sin backend corriendo devuelve 404/405 en HTML plano
    if ((res.status === 405 || res.status === 404) && !contentType.includes('application/json') && (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1' || SISCO_NET.isFileProtocol)) {
      return await handleLocalApi(method, path, body);
    }

    // Si el servidor real rechaza el token (401/422), NO mostrar datos falsos locales: pedir login real
    if ((res.status === 401 || res.status === 422) && auth) {
      window.SISCO_MODE = 'server';
      const isAdminPage = document.body && document.body.classList.contains('admin-body');
      if (isAdminPage && !window._SISCO_REDIRECTING_AUTH) {
        window._SISCO_REDIRECTING_AUTH = true;
        clearActiveSession();
        window.location.replace('../staff.html?reason=expired&next=' + encodeURIComponent(window.location.pathname));
      }
    }

    const errBody = await res.json().catch(() => ({}));
    const e = new Error(errBody.error || errBody.msg || `Error HTTP ${res.status}`);
    e.status = res.status;
    e.isNetworkError = false;
    throw e;
  }

  window.SISCO_MODE = 'server';
  return res.json();
}

function buildQuery(params = {}) {
  const clean = {};
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') clean[k] = v;
  });
  const qs = new URLSearchParams(clean).toString();
  return qs ? `?${qs}` : '';
}

const api = {
  get:    (path, auth = false)       => request('GET',    path, null, auth),
  post:   (path, body, auth = false) => request('POST',   path, body, auth),
  put:    (path, body, auth = false) => request('PUT',    path, body, auth),
  delete: (path, auth = false)       => request('DELETE', path, null, auth),

  health: async () => {
    if (SISCO_NET.isStaticWithoutBackend) {
      window.SISCO_MODE = 'local';
      return { status: 'local', mode: 'local', database: 'localStorage', realtime_sse: false };
    }
    try {
      const r = await fetch(`${API_BASE}/health`, { cache: 'no-store' });
      if (r.ok) {
        const info = await r.json();
        window.SISCO_MODE = 'server';
        window.SISCO_SERVER_INFO = info;
        return info;
      }
    } catch {}
    window.SISCO_MODE = 'local';
    return { status: 'offline', mode: 'local', database: 'localStorage', realtime_sse: false };
  },

  // ---- Auth & Usuarios ----
  auth: {
    login:          (data)     => api.post('/auth/login', data),
    register:       (data)     => api.post('/auth/register', data),
    forgotPassword: (data)     => api.post('/auth/forgot-password', data),
    resetPassword:  (data)     => api.post('/auth/reset-password', data),
    me:             ()         => api.get('/auth/me', true),
    usuarios:       ()         => api.get('/auth/usuarios', true),
    createUsuario:  (data)     => api.post('/auth/usuarios', data, true),
    updateUsuario:  (id, data) => api.put(`/auth/usuarios/${id}`, data, true),
    deleteUsuario:  (id, permanent = false) => api.delete(`/auth/usuarios/${id}${permanent ? '?permanent=1' : ''}`, true),
    recuperaciones: ()         => api.get('/auth/recuperaciones', true),
    probarCorreo:   (email)    => api.post('/auth/recuperaciones/probar-correo', email ? { email } : {}, true),
  },

  // ---- Productos ----
  productos: {
    list:         (params = {}) => api.get('/productos/' + buildQuery(params)),
    get:          (id)          => api.get(`/productos/${id}`),
    create:       (data)        => api.post('/productos/', data, true),
    update:       (id, data)    => api.put(`/productos/${id}`, data, true),
    delete:       (id)          => api.delete(`/productos/${id}`, true),
    categorias:   ()            => api.get('/productos/categorias'),
    marcas:       ()            => api.get('/productos/marcas'),
    stockCritico: ()            => api.get('/productos/stock-critico'),
  },

  // ---- Pedidos & Motorizados ----
  pedidos: {
    list:             (params = {}) => api.get('/pedidos/' + buildQuery(params), true),
    get:              (id)          => api.get(`/pedidos/${id}`, true),
    seguimiento:      (codigo)      => api.get(`/pedidos/seguimiento/${encodeURIComponent(codigo)}`),
    create:           (data)        => api.post('/pedidos/', data),
    updateEstado:     (id, estado, extra = {}) => api.put(`/pedidos/${id}/estado`, { estado, ...extra }, true),
    assignMotorizado: (id, data)    => api.put(`/pedidos/${id}/motorizado`, data, true),
    motorizados:      (activos = true) => api.get(`/pedidos/motorizados?activos=${activos}`, true),
    createMotorizado: (data)        => api.post('/pedidos/motorizados', data, true),
    updateMotorizado: (id, data)    => api.put(`/pedidos/motorizados/${id}`, data, true),
    stats:            ()            => api.get('/pedidos/stats', true),
    alertas:          (sinceId)     => api.get('/pedidos/alertas' + (sinceId !== undefined && sinceId !== null ? `?since_id=${sinceId}` : ''), true),
    streamUrl:        ()            => {
      const { token } = getActiveSession();
      if (!token || SISCO_NET.isStaticWithoutBackend) return null;
      return `${API_BASE}/pedidos/stream?token=${encodeURIComponent(token)}`;
    },
  },

  // ---- Facturas / POS ----
  facturas: {
    list:         (params = {}) => api.get('/facturas/' + buildQuery(params), true),
    get:          (id)          => api.get(`/facturas/${id}`, true),
    create:       (data)        => api.post('/facturas/', data, true),
    update:       (id, data)    => api.put(`/facturas/${id}`, data, true),
    updateEstado: (id, estado, extra = {}) => api.put(`/facturas/${id}/estado`, { estado, ...extra }, true),
    stats:        ()            => api.get('/facturas/stats', true),
    pdfUrl:       (id, download = false) => {
      const { token } = getActiveSession();
      const qs = new URLSearchParams();
      if (download) qs.set('download', '1');
      if (token) qs.set('token', token);
      const suffix = qs.toString();
      return `${API_BASE}/facturas/${id}/pdf${suffix ? '?' + suffix : ''}`;
    },
  },

  // ---- Inventario Dual ----
  inventario: {
    movimientos: (params = {}) => api.get('/inventario/movimientos' + buildQuery(params), true),
    lotes:       (params = {}) => api.get('/inventario/lotes' + buildQuery(params), true),
    updateLote:  (id, data)    => api.put(`/inventario/lotes/${id}`, data, true),
    tipoCambio:  ()            => api.get('/inventario/tipo-cambio', true),
    entrada:     (data)        => api.post('/inventario/entrada', data, true),
    salida:      (data)        => api.post('/inventario/salida', data, true),
    traslado:    (data)        => api.post('/inventario/traslado', data, true),
    ajuste:      (data)        => api.post('/inventario/ajuste', data, true),
    resumen:     ()            => api.get('/inventario/resumen', true),
    rotacion:    ()            => api.get('/inventario/rotacion', true),
    sincronizarCombos: (data = {}) => api.post('/inventario/sincronizar-combos', data, true),
  },

  // ---- Cartera de Clientes ----
  clientes: {
    list:   (params = {}) => api.get('/clientes/' + buildQuery(params), true),
    get:    (id)          => api.get(`/clientes/${id}`, true),
    create: (data)        => api.post('/clientes/', data, true),
    update: (id, data)    => api.put(`/clientes/${id}`, data, true),
    delete: (id)          => api.delete(`/clientes/${id}`, true),
  },

  // ---- Gastos Operativos ----
  gastos: {
    list:    (params = {}) => api.get('/gastos/' + buildQuery(params), true),
    resumen: (params = {}) => api.get('/gastos/resumen' + buildQuery(params), true),
    create:  (data)        => api.post('/gastos/', data, true),
    update:  (id, data)    => api.put(`/gastos/${id}`, data, true),
    pagar:   (id, data = {}) => api.post(`/gastos/${id}/pagar`, data, true),
    delete:  (id)          => api.delete(`/gastos/${id}`, true),
  },

  // ---- Compras a Proveedores & Control de Pagos (CxP) ----
  compras: {
    list:                (params = {}) => api.get('/compras/' + buildQuery(params), true),
    resumen:             (params = {}) => api.get('/compras/resumen' + buildQuery(params), true),
    get:                 (id)          => api.get(`/compras/${id}`, true),
    create:              (data)        => api.post('/compras/', data, true),
    update:              (id, data)    => api.put(`/compras/${id}`, data, true),
    delete:              (id)          => api.delete(`/compras/${id}`, true),
    registrarPago:       (id, data)    => api.post(`/compras/${id}/pagos`, data, true),
    eliminarPago:        (id, payId)   => api.delete(`/compras/${id}/pagos/${payId}`, true),
    actualizarRecepcion: (id, data)    => api.put(`/compras/${id}/recepcion`, data, true),
  },

  // ---- Dashboard & Respaldo BD ----
  dashboard: {
    kpis:         () => api.get('/dashboard/kpis', true),
    ventasSemana: () => api.get('/dashboard/ventas-semana', true),
    topProductos: () => api.get('/dashboard/top-productos', true),
    stockCritico: () => api.get('/dashboard/stock-critico', true),
    backup:       () => api.get('/dashboard/backup', true),
    restore:      (data) => api.post('/dashboard/restore', data, true),
  },

  // ---- Promoción / Descuento General de Tienda ----
  promocion: {
    get:      ()     => api.get('/promocion'),
    getAdmin: ()     => api.get('/promocion/admin', true),
    update:   (data) => api.put('/promocion', data, true),
  },

  // ---- Club Shiny Points ----
  puntos: {
    config:       ()     => api.get('/puntos/config'),
    updateConfig: (data) => api.put('/puntos/config', data, true),
    miCuenta:     ()     => api.get('/puntos/mi-cuenta', true),
    buscar:       (q)    => api.get('/puntos/buscar' + buildQuery({ q }), true),
    clientes:     ()     => api.get('/puntos/clientes', true),
    ajustar:      (data) => api.post('/puntos/ajustar', data, true),
  },

  // ---- Punto de Venta Colectivo (Control Admin + Estado) ----
  colectivo: {
    estado:            ()         => api.get('/colectivo/estado'),
    adminConfig:       ()         => api.get('/colectivo/admin/config', true),
    updateAdminConfig: (data)     => api.put('/colectivo/admin/config', data, true),
    createVendedora:   (data)     => api.post('/colectivo/admin/vendedoras', data, true),
    updateVendedora:   (id, data) => api.put(`/colectivo/admin/vendedoras/${id}`, data, true),
    deleteVendedora:   (id)       => api.delete(`/colectivo/admin/vendedoras/${id}`, true),
  },

  // ---- Notificaciones Web Push Nativo (Android / iOS PWA / Desktop) ----
  push: {
    config:               ()     => api.get('/push/config', true),
    subscribe:            (data) => api.post('/push/subscribe', data, true),
    unsubscribe:          (data) => api.post('/push/unsubscribe', data, true),
    test:                 (data) => api.post('/push/test', data || {}, true),
    updateReminderConfig: (data) => api.put('/push/reminder-config', data, true),
  },

  // ---- Cierre de Mes & Exportación Excel (.xlsx) ----
  cierre: {
    obtener:   (params = {}) => api.get('/cierre' + buildQuery(params), true),
    guardar:   (data)        => api.post('/cierre/guardar', data, true),
    historial: ()            => api.get('/cierre/historial', true),
    excelUrl:  (params = {}) => {
      const { token } = getActiveSession();
      const fullParams = { ...params };
      if (token) fullParams.token = token;
      return `${API_BASE}/cierre/excel${buildQuery(fullParams)}`;
    },
    descargarExcel: async (params = {}) => {
      if (SISCO_NET.isStaticWithoutBackend) {
        throw new Error('La exportación a Excel (.xlsx) requiere conexión con el servidor SISCO.');
      }
      const { token } = getActiveSession();
      const headers = {};
      if (token) headers['Authorization'] = `Bearer ${token}`;
      const res = await fetch(`${API_BASE}/cierre/excel${buildQuery(params)}`, { method: 'GET', headers });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.error || `No se pudo generar el Excel (HTTP ${res.status})`);
      }
      const blob = await res.blob();
      const disp = res.headers.get('content-disposition') || '';
      const match = disp.match(/filename="?([^";]+)"?/i);
      const filename = match ? match[1] : `SHINY_SKIN_CIERRE_${(params.mes || getLocalMonthYM()).replace('-', '_')}.xlsx`;
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      setTimeout(() => {
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
      }, 300);
      return filename;
    },
  },
};

async function fetchProductos(params = {}) { return await api.productos.list(params); }
async function fetchKPIs() { return await api.dashboard.kpis(); }
async function fetchPedidos(params = {}) { return await api.pedidos.list(params); }

// ---- Utilidades Globales ----
function normalizeText(str) {
  return String(str || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();
}

const SKINCARE_SUBCATS = ['limpiadores', 'sueros & esencias', 'serums', 'hidratantes & cremas', 'hidratantes', 'protectores solares', 'mascarillas', 'parches', 'tonicos', 'sets & kits', 'sets'];
const MAKEUP_SUBCATS = ['labios', 'rostro', 'cejas & ojos', 'ojos', 'brochas & accesorios', 'brochas'];
const SELFCARE_SUBCATS = ['selfcare', 'self-care', 'cuidado capilar', 'capilar', 'fragancias & mists', 'fragancias', 'exfoliantes corporales', 'exfoliantes', 'cremas corporales'];
const NAVIDAD_SUBCATS = ['combos navidenos', 'combos skincare', 'combos makeup', 'combos self-care', 'combos selfcare'];

function isHolidayProduct(product) {
  if (!product) return false;
  const linea = normalizeText(product.linea);
  const cat = normalizeText(product.categoria);
  const sku = String(product.sku || '').toUpperCase();
  return linea === 'navidad' || sku.startsWith('NAV-CMB-') || NAVIDAD_SUBCATS.some(s => cat.includes(s));
}

function parseComboOptionGroups(product) {
  if (!product) return [];
  // 1. Preferir opciones vivas filtradas por stock real que envía el backend (/api/productos)
  if (Array.isArray(product.combo_opciones) && product.combo_opciones.length > 0) {
    return product.combo_opciones.map(g => ({
      label: String(g.label || '').trim(),
      options: (Array.isArray(g.options) ? g.options : []).map(o => (
        typeof o === 'object' && o !== null
          ? { value: String(o.value || '').trim(), stock: Number(o.stock ?? 0), imagen: o.imagen || '', sku: o.sku || '' }
          : { value: String(o || '').trim(), stock: null, imagen: '', sku: '' }
      )).filter(o => o.value)
    })).filter(g => g.label);
  }
  // 2. Respaldo desde Product.tono estructurado ("Label: op1, op2 | Label2: opA, opB")
  if (!product.tono) return [];
  const raw = String(product.tono).trim();
  if (!raw.includes(':')) return [];
  const segments = raw.split('|').map(s => s.trim()).filter(Boolean);
  const groups = [];
  for (const seg of segments) {
    const colonIdx = seg.indexOf(':');
    if (colonIdx === -1) continue;
    const label = seg.slice(0, colonIdx).trim();
    const opts = seg.slice(colonIdx + 1).split(',').map(o => o.trim()).filter(Boolean);
    if (label && opts.length > 0) {
      groups.push({
        label,
        options: opts.map(v => ({ value: v, stock: null, imagen: '', sku: '' }))
      });
    }
  }
  return groups;
}

function hasSelectableOptions(product) {
  if (!product) return false;
  if (Array.isArray(product._sizeVariants) && product._sizeVariants.length > 1) {
    const inStockSizes = product._sizeVariants.filter(v => Number(v.stock || 0) > 0);
    if (inStockSizes.length > 1) return true;
  }
  const comboGrps = parseComboOptionGroups(product);
  if (comboGrps.length > 0) {
    // Requiere elegir dentro del combo si algún grupo tiene 2+ opciones disponibles
    return comboGrps.some(g => g.options.length > 1);
  }
  const shadeSum = getAvailableShadesSummary(product);
  if (shadeSum.tracked) {
    return shadeSum.available > 1;
  }
  if (product.imagenes_tonos && typeof product.imagenes_tonos === 'object' && Object.keys(product.imagenes_tonos).length > 1) return true;
  if (!product.tono) return false;
  return String(product.tono).split(',').map(s => s.trim()).filter(Boolean).length > 1;
}

function findVariantPreviewImage(groupLabel, optionValue, allProducts) {
  if (!Array.isArray(allProducts) || !optionValue) return '';
  const normOpt = normalizeText(optionValue).replace(/\([^)]*\)/g, '').trim();
  const normGrp = normalizeText(groupLabel);
  // 1. Buscar match exacto en imagenes_tonos de productos cuya marca/nombre coincida con el grupo
  for (const p of allProducts) {
    if (isHolidayProduct(p)) continue;
    const hay = normalizeText(`${p.marca || ''} ${p.nombre || ''}`);
    const grpTokens = normGrp.split(/\s+/).filter(w => w.length >= 4 && !['tono', 'aroma', 'version', 'elige', 'primer', 'producto', 'combo', 'base', 'polvo', 'blush', 'lapiz', 'ceja', 'agua', 'micelar'].includes(w));
    const grpMatches = !grpTokens.length || grpTokens.some(t => hay.includes(t));
    if (!grpMatches) continue;
    if (p.imagenes_tonos && typeof p.imagenes_tonos === 'object') {
      for (const [k, url] of Object.entries(p.imagenes_tonos)) {
        if (normalizeText(k) === normOpt || normalizeText(k).includes(normOpt) || normOpt.includes(normalizeText(k))) {
          return resolveImageUrl(url);
        }
      }
    }
    if (normOpt.length >= 4 && hay.includes(normOpt) && p.imagen_url) {
      return resolveImageUrl(p.imagen_url);
    }
  }
  return '';
}

function matchesCategoryFilter(product, filterValue) {
  if (!filterValue) return true;
  const f = normalizeText(filterValue);
  const prodCat = normalizeText(product.categoria);
  const prodLinea = normalizeText(product.linea);

  if (f === 'navidad' || f === 'combos' || f === 'combos navidenos') return isHolidayProduct(product);
  if (f === 'combos-skincare' || f === 'combos skincare') return prodCat.includes('combos skincare');
  if (f === 'combos-makeup' || f === 'combos makeup') return prodCat.includes('combos makeup');
  if (f === 'combos-selfcare' || f === 'combos self-care' || f === 'combos selfcare') return prodCat.includes('combos self');

  if (isHolidayProduct(product)) {
    if (f === 'skincare' || f === 'makeup' || f === 'maquillaje' || f === 'selfcare' || f === 'self-care' || f === 'self care') {
      return false;
    }
  }

  if (f === 'skincare') return prodLinea === 'skincare' || prodCat === 'skincare' || SKINCARE_SUBCATS.some(s => prodCat.includes(s));
  if (f === 'makeup' || f === 'maquillaje') return prodLinea === 'makeup' || prodCat === 'makeup' || MAKEUP_SUBCATS.some(s => prodCat.includes(s));
  if (f === 'selfcare' || f === 'self-care' || f === 'self care') return prodLinea === 'selfcare' || prodCat === 'selfcare' || SELFCARE_SUBCATS.some(s => prodCat.includes(s));
  if (f === 'serums' || f === 'sueros' || f.includes('sueros')) return prodCat.includes('suero') || prodCat.includes('serum') || prodCat.includes('esencia');
  if (f === 'hidratantes' || f === 'hidratantes & cremas') return prodCat.includes('hidratante') || (prodCat.includes('crema') && prodLinea !== 'selfcare');
  if (f.includes('protector')) return prodCat.includes('protector') || prodCat.includes('solar');
  if (f === 'mascarillas' || f === 'parches' || f.includes('mascarilla')) return prodCat.includes('mascarilla') || prodCat.includes('parche');
  if (f === 'sets' || f === 'kits' || f.includes('sets')) return prodCat.includes('set') || prodCat.includes('kit');
  if (f === 'ojos' || f === 'cejas' || f.includes('cejas')) return prodCat.includes('ojo') || prodCat.includes('ceja');
  if (f === 'brochas' || f.includes('brocha')) return prodCat.includes('brocha') || prodCat.includes('accesorio');
  if (f === 'capilar' || f.includes('capilar')) return prodCat.includes('capilar');
  if (f === 'fragancias' || f === 'mists' || f.includes('fragancia')) return prodCat.includes('fragancia') || prodCat.includes('mist');
  if (f === 'exfoliantes' || f.includes('exfoliante')) return prodCat.includes('exfoliante');
  if (f === 'corporales' || f.includes('corporales')) return prodCat.includes('cremas corporales');
  return prodCat === f || prodCat.includes(f) || f.includes(prodCat && prodCat.length > 3 ? prodCat : '___');
}

function resolveImageUrl(url) {
  const isAdminPath = typeof window !== 'undefined' && String(window.location.pathname || '').toLowerCase().includes('/admin/');
  const resolveStaticRel = (p) => {
    const clean = p.replace(/^\/+/, '');
    if (SISCO_NET.isFileProtocol || SISCO_NET.isStaticWithoutBackend) {
      return isAdminPath ? `../${clean}` : clean;
    }
    return `${BACKEND_ORIGIN}/${clean}`;
  };
  if (!url || typeof url !== 'string') return resolveStaticRel(FALLBACK_PRODUCT_IMG);
  const trimmed = url.trim();
  if (!trimmed || trimmed.includes('google.com/search')) return resolveStaticRel(FALLBACK_PRODUCT_IMG);
  if (trimmed.startsWith('data:image/')) return trimmed;
  if (trimmed.startsWith('/uploads/')) return `${BACKEND_ORIGIN}${trimmed}`;
  if (trimmed.startsWith('/img/')) return resolveStaticRel(trimmed);
  return trimmed;
}

function handleImgError(imgEl) {
  const fallback = resolveImageUrl(FALLBACK_PRODUCT_IMG);
  if (imgEl && !imgEl.dataset.fallbackApplied) {
    imgEl.dataset.fallbackApplied = '1';
    imgEl.src = fallback;
  }
}

function formatCurrency(amount) {
  return 'C$ ' + Number(amount || 0).toLocaleString('es-NI', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}
function formatUSD(amount) {
  const n = Number(amount || 0);
  const sign = n < 0 ? '-' : '';
  return sign + '$' + Math.abs(n).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}
function formatDate(isoStr) {
  if (!isoStr) return '—';
  const d = new Date(isoStr);
  return isNaN(d.getTime()) ? String(isoStr) : d.toLocaleDateString('es-NI', { day: '2-digit', month: 'short', year: 'numeric' });
}
function formatDateTime(isoStr) {
  if (!isoStr) return '—';
  const d = new Date(isoStr);
  return isNaN(d.getTime()) ? String(isoStr) : d.toLocaleString('es-NI', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' });
}

function showToast(msg, type = 'info') {
  let container = document.querySelector('.toast-container');
  if (!container) {
    container = document.createElement('div');
    container.className = 'toast-container';
    document.body.appendChild(container);
  }
  const icons = {
    success: uiIcon('checkCircle', 16),
    error: uiIcon('alert', 16),
    info: uiIcon('info', 16)
  };
  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;
  toast.innerHTML = `<span style="display:inline-flex;align-items:center;flex-shrink:0;">${icons[type] || uiIcon('info', 16)}</span><span>${escapeHtml(msg)}</span>`;
  container.appendChild(toast);
  setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateX(20px)';
    setTimeout(() => toast.remove(), 300);
  }, 3600);
}

// ---- Historial privado de pedidos del propio cliente (Ley 787) ----
function getMyLocalOrders() {
  try {
    const arr = JSON.parse(localStorage.getItem(MY_ORDERS_KEY) || '[]');
    return Array.isArray(arr) ? arr : [];
  } catch { return []; }
}
function saveMyLocalOrder(order) {
  if (!order || !order.numero_pedido) return;
  try {
    const list = getMyLocalOrders().filter(o => o.numero_pedido !== order.numero_pedido);
    list.unshift({
      numero_pedido: order.numero_pedido,
      total: Number(order.total || 0),
      fecha: order.fecha || new Date().toISOString()
    });
    localStorage.setItem(MY_ORDERS_KEY, JSON.stringify(list.slice(0, 10)));
  } catch {}
}

// ---- Sesión activa aislada por pestaña (permite Admin, Vendedora y Cliente simultáneos en distintas pestañas) ----
function _isAdminContextPage() {
  try {
    if (document.body && document.body.classList.contains('admin-body')) return true;
    return String(window.location.pathname || '').toLowerCase().includes('/admin/');
  } catch {
    return false;
  }
}

function setActiveSession(token, user) {
  if (!token || !user) return;
  try {
    // 1. Aislamiento por pestaña: cada pestaña conserva su propio rol/sesión sin ser sobrescrita por otras pestañas
    if (typeof sessionStorage !== 'undefined') {
      sessionStorage.setItem('sisco_tab_token', token);
      sessionStorage.setItem('sisco_tab_user', JSON.stringify(user));
    }
    // 2. Persistencia separada por tipo de sesión (Tienda Cliente vs Panel Staff)
    if (user.rol === 'cliente') {
      localStorage.setItem('sisco_client_token', token);
      localStorage.setItem('sisco_client_user', JSON.stringify(user));
    } else {
      localStorage.setItem('sisco_staff_token', token);
      localStorage.setItem('sisco_staff_user', JSON.stringify(user));
    }
  } catch {}
}

function getActiveSession() {
  let token = null;
  let user = null;
  const isAdminCtx = _isAdminContextPage();
  try {
    // Prioridad 1: sesión propia de esta pestaña (sessionStorage)
    if (typeof sessionStorage !== 'undefined') {
      const tabTok = sessionStorage.getItem('sisco_tab_token');
      const tabUsr = JSON.parse(sessionStorage.getItem('sisco_tab_user') || 'null');
      if (tabTok && tabUsr) {
        const isStaffUsr = ['admin', 'vendedor'].includes(tabUsr.rol);
        // Si esta pestaña navega entre páginas de su contexto (o el propio staff entra a ver tienda), respetar su sesión
        if (isAdminCtx ? isStaffUsr : true) {
          return { token: tabTok, user: tabUsr };
        }
      }
    }

    // Prioridad 2: pestaña recién abierta -> restaurar del slot correspondiente (Staff vs Cliente)
    if (isAdminCtx) {
      token = localStorage.getItem('sisco_staff_token');
      user = JSON.parse(localStorage.getItem('sisco_staff_user') || 'null');
      if (!token || !user) {
        const legTok = localStorage.getItem('sisco_token');
        const legUsr = JSON.parse(localStorage.getItem('sisco_user') || 'null');
        if (legTok && legUsr && ['admin', 'vendedor'].includes(legUsr.rol)) {
          token = legTok;
          user = legUsr;
        }
      }
      if (token && user && typeof sessionStorage !== 'undefined') {
        sessionStorage.setItem('sisco_tab_token', token);
        sessionStorage.setItem('sisco_tab_user', JSON.stringify(user));
      }
    } else {
      token = localStorage.getItem('sisco_client_token');
      user = JSON.parse(localStorage.getItem('sisco_client_user') || 'null');
      if (!token || !user) {
        const legTok = localStorage.getItem('sisco_token');
        const legUsr = JSON.parse(localStorage.getItem('sisco_user') || 'null');
        if (legTok && legUsr && legUsr.rol === 'cliente') {
          token = legTok;
          user = legUsr;
        }
      }
      if (token && user && typeof sessionStorage !== 'undefined') {
        sessionStorage.setItem('sisco_tab_token', token);
        sessionStorage.setItem('sisco_tab_user', JSON.stringify(user));
      }
    }
  } catch {}
  return { token, user };
}

function clearActiveSession() {
  try {
    const current = getActiveSession();
    if (typeof sessionStorage !== 'undefined') {
      sessionStorage.removeItem('sisco_tab_token');
      sessionStorage.removeItem('sisco_tab_user');
    }
    if (current.user && current.user.rol === 'cliente') {
      const savedCli = JSON.parse(localStorage.getItem('sisco_client_user') || 'null');
      if (!savedCli || savedCli.id === current.user.id) {
        localStorage.removeItem('sisco_client_token');
        localStorage.removeItem('sisco_client_user');
      }
    } else if (current.user && ['admin', 'vendedor'].includes(current.user.rol)) {
      const savedStaff = JSON.parse(localStorage.getItem('sisco_staff_user') || 'null');
      if (!savedStaff || savedStaff.id === current.user.id) {
        localStorage.removeItem('sisco_staff_token');
        localStorage.removeItem('sisco_staff_user');
      }
    }
    localStorage.removeItem('sisco_token');
    localStorage.removeItem('sisco_user');
  } catch {}
}

// ---- Carrito compartido con control de stock y Cupones Promocionales ----
function getCart() {
  try {
    const parsed = JSON.parse(localStorage.getItem('sisco_cart') || '[]');
    return Array.isArray(parsed) ? parsed : [];
  } catch { return []; }
}
function saveCart(cart) {
  try { localStorage.setItem('sisco_cart', JSON.stringify(Array.isArray(cart) ? cart : [])); } catch {}
  updateCartBadge();
}
function updateCartBadge() {
  const cart = getCart();
  const count = cart.reduce((s, i) => s + Number(i.cantidad || 0), 0);
  document.querySelectorAll('#cartBadge, .cart-badge').forEach(badge => {
    badge.textContent = count;
    badge.classList.toggle('visible', count > 0);
  });
}

function getAppliedCoupon() {
  const activePromo = getCachedStorePromo();
  if (!activePromo) return null;
  try {
    const c = JSON.parse(localStorage.getItem('sisco_coupon') || 'null');
    if (c && String(c.code || '').trim().toUpperCase() === activePromo.codigo) {
      return {
        code: activePromo.codigo,
        pct: activePromo.porcentaje,
        label: activePromo.descripcion
      };
    }
  } catch {}
  return null;
}

function applyPromoCoupon(rawCode) {
  const activePromo = getCachedStorePromo();
  if (!activePromo) {
    showToast('Actualmente no hay un descuento general habilitado en la tienda.', 'error');
    return null;
  }
  const code = String(rawCode || '').trim().toUpperCase();
  if (!code) {
    showToast('Ingresa o selecciona el código de descuento.', 'error');
    return null;
  }
  if (code !== activePromo.codigo) {
    showToast(`Código inválido. El código activo es ${activePromo.codigo}.`, 'error');
    return null;
  }
  const applied = {
    code: activePromo.codigo,
    pct: activePromo.porcentaje,
    label: activePromo.descripcion
  };
  localStorage.setItem('sisco_coupon', JSON.stringify(applied));
  showToast(`Descuento ${applied.code} (-${applied.pct}%) aplicado`, 'success');
  return applied;
}

function clearPromoCoupon(silent = false) {
  localStorage.removeItem('sisco_coupon');
  if (!silent) showToast('Descuento retirado', 'info');
}

// ---- Navegación pública, Rastreo Seguro y Test de Piel Skincare ----
function toggleMobileNav() {
  const nav = document.querySelector('.navbar-nav');
  if (nav) nav.classList.toggle('open');
}

async function openTrackingModal(prefill = '') {
  let modal = document.getElementById('globalTrackingModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'globalTrackingModal';
    modal.className = 'modal-overlay';
    modal.innerHTML = `
      <div class="modal" style="max-width:520px;">
        <div class="modal-header">
          <div class="modal-title">Rastrear mi pedido</div>
          <button class="modal-close" onclick="document.getElementById('globalTrackingModal').classList.remove('active')">✕</button>
        </div>
        <p style="font-size:0.86rem;color:var(--color-text-muted);margin-bottom:12px;">Ingresa tu código de pedido (ej: <strong>SS-000101</strong>) para ver el estado en tiempo real:</p>
        <form onsubmit="submitOrderTracking(event)" style="display:flex;gap:8px;margin-bottom:12px;">
          <input type="text" id="trackingCodeInput" class="form-control" placeholder="Ej. SS-000101" required />
          <button type="submit" class="btn btn-primary btn-sm">Consultar</button>
        </form>
        <div id="recentOrdersQuickPills" style="margin-bottom:14px;"></div>
        <div id="trackingResultBox"></div>
      </div>`;
    modal.addEventListener('click', e => { if (e.target === modal) modal.classList.remove('active'); });
    document.body.appendChild(modal);
  }
  modal.classList.add('active');

  // Mostrar SOLO pedidos hechos desde ESTE dispositivo (privacidad Ley 787)
  const myOrders = getMyLocalOrders();
  const pillsBox = document.getElementById('recentOrdersQuickPills');
  if (pillsBox) {
    if (myOrders.length) {
      pillsBox.innerHTML = `
        <div style="font-size:0.75rem;color:var(--color-text-muted);margin-bottom:6px;font-weight:600;">Tus pedidos recientes en este dispositivo:</div>
        <div style="display:flex;gap:6px;flex-wrap:wrap;">
          ${myOrders.slice(0, 5).map(o => `
            <button type="button" class="badge badge-primary" style="cursor:pointer;border:none;padding:5px 10px;" onclick="document.getElementById('trackingCodeInput').value='${escapeHtml(o.numero_pedido)}';submitOrderTracking();">
              ${escapeHtml(o.numero_pedido)} · ${formatCurrency(o.total)}
            </button>`).join('')}
        </div>`;
    } else {
      pillsBox.innerHTML = '';
    }
  }

  const inp = document.getElementById('trackingCodeInput');
  if (prefill && inp) {
    inp.value = prefill;
    submitOrderTracking();
  }
}

async function submitOrderTracking(e) {
  if (e) e.preventDefault();
  const code = (document.getElementById('trackingCodeInput')?.value || '').trim();
  const box = document.getElementById('trackingResultBox');
  if (!code || !box) return;
  box.innerHTML = `<div style="text-align:center;padding:18px;color:var(--color-text-muted);">Consultando pedido...</div>`;
  try {
    const o = await api.pedidos.seguimiento(code);
    const labels = {
      pendiente: 'Pendiente de confirmación',
      confirmado: 'Confirmado — En preparación',
      en_camino: 'En camino con motorizado',
      entregado: 'Entregado satisfactoriamente',
      cancelado: 'Pedido cancelado'
    };
    const itemsHtml = (o.items || []).map(it => `<div style="font-size:0.78rem;color:var(--color-text-muted);">• ${it.cantidad}x ${escapeHtml(it.nombre_producto)} (${formatCurrency(it.subtotal)})</div>`).join('');
    box.innerHTML = `
      <div style="background:var(--color-surface-2);border-radius:var(--radius-md);padding:16px;border:1px solid var(--color-surface-3);">
        <div class="flex-between" style="margin-bottom:8px;">
          <strong style="color:var(--color-primary-darker);font-size:1rem;">${escapeHtml(o.numero_pedido)}</strong>
          <span class="badge badge-primary">${labels[o.estado] || escapeHtml(o.estado)}</span>
        </div>
        <div style="font-size:0.84rem;color:var(--color-text-muted);line-height:1.7;">
          <div><strong>Cliente:</strong> ${escapeHtml(o.nombre_cliente)}</div>
          <div><strong>Modalidad:</strong> ${o.metodo_entrega === 'retiro' ? 'Retiro en Concept Store' : 'Envío a domicilio'}</div>
          ${o.motorizado_nombre ? `<div><strong>Motorizado:</strong> ${escapeHtml(o.motorizado_nombre)}</div>` : ''}
          <div><strong>Total:</strong> <strong style="color:var(--color-primary-darker);">${formatCurrency(o.total)}</strong></div>
          <div><strong>Fecha:</strong> ${formatDateTime(o.fecha)}</div>
          ${itemsHtml ? `<div style="margin-top:8px;padding-top:8px;border-top:1px dashed var(--color-surface-3);"><strong>Productos:</strong>${itemsHtml}</div>` : ''}
        </div>
      </div>`;
  } catch (err) {
    box.innerHTML = `<div class="alert alert-danger">${escapeHtml(err.message || 'No se encontró el pedido indicado.')}</div>`;
  }
}

// =========================================================================
// ASISTENTE INTERACTIVO "DESCUBRE TU RUTINA DE SKINCARE" (TEST DE TIPO DE PIEL)
// =========================================================================
let lastQuizRecommendations = [];

function openSkinQuizModal() {
  let modal = document.getElementById('skinQuizModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'skinQuizModal';
    modal.className = 'modal-overlay';
    modal.innerHTML = `
      <div class="modal" style="max-width:580px;max-height:90vh;overflow-y:auto;">
        <div class="modal-header">
          <div class="modal-title">Asesor Skincare: Descubre tu Rutina Ideal</div>
          <button class="modal-close" onclick="document.getElementById('skinQuizModal').classList.remove('active')">✕</button>
        </div>
        <p style="font-size:0.86rem;color:var(--color-text-muted);margin-bottom:14px;">
          Responde estas 2 preguntas y nuestro sistema SISCO seleccionará los productos coreanos ideales para tu piel:
        </p>
        <form onsubmit="runSkinQuiz(event)">
          <div class="form-group" style="margin-bottom:14px;">
            <label class="form-label">1. ¿Cómo sientes tu piel habitualmente?</label>
            <select id="quizSkinType" class="form-control">
              <option value="sensible">Sensible, con rojeces o irritación fácil</option>
              <option value="grasa">Mixta a grasa, con brillo o poros visibles</option>
              <option value="seca">Seca, tirante o falta de elasticidad</option>
              <option value="manchas">Opaca, con manchas o tono desigual</option>
            </select>
          </div>
          <div class="form-group" style="margin-bottom:16px;">
            <label class="form-label">2. ¿Qué objetivo deseas priorizar hoy?</label>
            <select id="quizGoal" class="form-control">
              <option value="rutina">Rutina Coreana Completa (Limpieza + Tratamiento + SPF)</option>
              <option value="hidratacion">Efecto Glass Skin (Hidratación & Regeneración)</option>
              <option value="makeup">Protección Solar + Makeup Coreano Luminoso</option>
            </select>
          </div>
          <button type="submit" class="btn btn-primary" style="width:100%;justify-content:center;">Obtener mi recomendación personalizada</button>
        </form>
        <div id="quizResultsContainer" style="margin-top:18px;"></div>
      </div>`;
    modal.addEventListener('click', e => { if (e.target === modal) modal.classList.remove('active'); });
    document.body.appendChild(modal);
  }
  modal.classList.add('active');
  runSkinQuiz();
}

async function runSkinQuiz(e) {
  if (e) e.preventDefault();
  const skin = document.getElementById('quizSkinType')?.value || 'sensible';
  const goal = document.getElementById('quizGoal')?.value || 'rutina';
  const box = document.getElementById('quizResultsContainer');
  if (!box) return;

  const prods = (await fetchProductos()).filter(p => p.stock > 0);
  const scoreProduct = (p) => {
    const text = normalizeText(`${p.nombre} ${p.categoria} ${p.beneficios || ''} ${p.ingredientes || ''} ${p.descripcion || ''}`);
    let s = 0;
    if (skin === 'sensible' && (text.includes('centella') || text.includes('calma') || text.includes('sensibio') || text.includes('sensible') || text.includes('pantenol') || text.includes('azelaic'))) s += 5;
    if (skin === 'grasa' && (text.includes('salicylic') || text.includes('oil control') || text.includes('pore') || text.includes('acne') || text.includes('sebium') || text.includes('niacinamide'))) s += 5;
    if (skin === 'seca' && (text.includes('ceramid') || text.includes('snail') || text.includes('collagen') || text.includes('hyaluronic') || text.includes('hidrat'))) s += 5;
    if (skin === 'manchas' && (text.includes('txa') || text.includes('glycolic') || text.includes('pigment') || text.includes('discoloration') || text.includes('vitamin c') || text.includes('niacinamide'))) s += 5;
    if (goal === 'rutina' && (text.includes('limpia') || text.includes('cleanser') || text.includes('serum') || text.includes('sun') || text.includes('fps'))) s += 3;
    if (goal === 'hidratacion' && (text.includes('snail') || text.includes('collagen') || text.includes('mask') || text.includes('hyalu') || text.includes('pdrn'))) s += 4;
    if (goal === 'makeup' && (normalizeText(p.linea) === 'makeup' || text.includes('tint') || text.includes('cushion') || text.includes('blush') || text.includes('gloss'))) s += 6;
    return s;
  };

  lastQuizRecommendations = [...prods].sort((a, b) => scoreProduct(b) - scoreProduct(a)).slice(0, 3);
  const totalPack = lastQuizRecommendations.reduce((sum, p) => sum + Number(p.precio_final || 0), 0);

  box.innerHTML = `
    <div style="background:var(--color-surface-2);border:1px solid var(--color-surface-3);border-radius:var(--radius-md);padding:14px;">
      <div class="flex-between" style="margin-bottom:10px;">
        <strong style="color:var(--color-primary-darker);font-size:0.9rem;">Tu Rutina Recomendada (${lastQuizRecommendations.length} pasos)</strong>
        <span class="badge badge-primary">Total: ${formatCurrency(totalPack)}</span>
      </div>
      <div style="display:flex;flex-direction:column;gap:10px;">
        ${lastQuizRecommendations.map((p, idx) => `
          <div style="display:flex;align-items:center;gap:10px;background:#fff;padding:10px;border-radius:10px;border:1px solid var(--color-surface-3);">
            <img src="${resolveImageUrl(p.imagen_url)}" onerror="handleImgError(this)" style="width:48px;height:48px;border-radius:8px;object-fit:cover;" alt="${escapeHtml(p.nombre)}" />
            <div style="flex:1;min-width:0;">
              <div style="font-size:0.7rem;font-weight:700;color:var(--color-primary);">PASO ${idx + 1} · ${escapeHtml(p.marca || 'Shiny Skin')}</div>
              <div style="font-size:0.84rem;font-weight:700;color:var(--color-text);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${escapeHtml(p.nombre)}</div>
              <div style="font-size:0.78rem;font-weight:700;color:var(--color-primary-darker);">${formatCurrency(p.precio_final)}</div>
            </div>
            <button type="button" class="btn btn-outline btn-sm" onclick="addQuizProdToCart(${p.id})">+ Agregar</button>
          </div>`).join('')}
      </div>
      <button type="button" class="btn btn-primary" style="width:100%;margin-top:12px;justify-content:center;" onclick="addAllQuizToCart()">
        Agregar los ${lastQuizRecommendations.length} productos al carrito (${formatCurrency(totalPack)})
      </button>
    </div>`;
}

function addQuizProdToCart(id) {
  const p = lastQuizRecommendations.find(x => Number(x.id) === Number(id));
  if (!p) return;
  const cart = getCart();
  const ex = cart.find(i => Number(i.id) === Number(p.id));
  if (ex) {
    if (ex.cantidad < p.stock) ex.cantidad += 1;
  } else {
    cart.push({ id: p.id, nombre: p.nombre, marca: p.marca, precio: p.precio_final, imagen: resolveImageUrl(p.imagen_url), cantidad: 1, stock_max: p.stock });
  }
  saveCart(cart);
  showToast(`${p.nombre} añadido a tu carrito`, 'success');
}

function addAllQuizToCart() {
  lastQuizRecommendations.forEach(p => addQuizProdToCart(p.id));
  document.getElementById('skinQuizModal')?.classList.remove('active');
  showToast('¡Rutina de Skincare completa añadida al carrito!', 'success');
}

// ---- Modal "Mis Puntos Club Shiny" para clientas con sesión iniciada ----
async function openMyPointsModal() {
  let modal = document.getElementById('globalMyPointsModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'globalMyPointsModal';
    modal.className = 'modal-overlay';
    modal.onclick = (e) => { if (e.target === modal) modal.classList.remove('active'); };
    document.body.appendChild(modal);
  }
  modal.innerHTML = `<div class="modal" style="max-width:520px;text-align:center;padding:36px;"><div class="spinner" style="margin:0 auto 12px;"></div><p>Cargando tus puntos Shiny Club...</p></div>`;
  modal.classList.add('active');

  const { config, account } = await fetchLoyaltyStatus();
  if (!account) {
    modal.innerHTML = `
      <div class="modal" style="max-width:480px;">
        <div class="modal-header">
          <div class="modal-title">Club Shiny Points</div>
          <button class="modal-close" onclick="document.getElementById('globalMyPointsModal').classList.remove('active')">✕</button>
        </div>
        <p style="font-size:0.9rem;color:var(--color-text-muted);margin-bottom:16px;">Inicia sesión o crea tu cuenta gratis para empezar a acumular puntos en cada compra web y en tienda física.</p>
        <div style="display:flex;gap:10px;flex-wrap:wrap;">
          <a href="login.html" class="btn btn-primary" style="flex:1;">Iniciar sesión</a>
          <a href="login.html#register" class="btn btn-outline" style="flex:1;">Crear cuenta</a>
        </div>
      </div>`;
    return;
  }

  const cfg = account.config || config || { cordobas_por_punto: 36.62, puntos_por_canje: 250, valor_canje_usd: 10, valor_canje_cordobas: 366.2 };
  const movs = account.movimientos || [];
  const txIcons = { ganado: uiIcon('star', 13), canjeado: uiIcon('tag', 13), reversion: uiIcon('refresh', 13), ajuste: uiIcon('sliders', 13) };

  modal.innerHTML = `
    <div class="modal" style="max-width:540px;">
      <div class="modal-header">
        <div class="modal-title">Mi Cuenta · Club Shiny Points</div>
        <button class="modal-close" onclick="document.getElementById('globalMyPointsModal').classList.remove('active')">✕</button>
      </div>

      <div style="background:linear-gradient(135deg,#103252,#256399);color:#ffffff;border-radius:18px;padding:20px;margin-bottom:16px;">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap;">
          <div>
            <div style="font-size:0.75rem;opacity:0.8;text-transform:uppercase;letter-spacing:0.8px;">Saldo Disponible</div>
            <div style="font-family:'Poppins',sans-serif;font-size:2.1rem;font-weight:800;line-height:1.1;margin-top:2px;">${account.puntos_saldo} pts</div>
            <div style="font-size:0.8rem;opacity:0.9;margin-top:4px;">${escapeHtml(account.nombre)} ${account.telefono ? `· ${escapeHtml(account.telefono)}` : ''}</div>
          </div>
          <div style="text-align:right;">
            ${account.bloques_disponibles >= 1
              ? `<span style="display:inline-block;background:#10b981;color:#fff;padding:5px 12px;border-radius:99px;font-size:0.76rem;font-weight:800;">${formatCurrency(account.descuento_disponible)} ($${account.descuento_disponible_usd}) listo para canjear</span>`
              : `<span style="display:inline-block;background:rgba(255,255,255,0.18);color:#fff;padding:5px 12px;border-radius:99px;font-size:0.74rem;font-weight:700;">Faltan ${account.faltan_puntos} pts para tu canje</span>`}
            ${account.puntos_pendientes > 0
              ? `<div style="font-size:0.74rem;color:#fde68a;margin-top:6px;">+${account.puntos_pendientes} pts por acreditar al entregar</div>`
              : ''}
          </div>
        </div>

        <div style="margin-top:14px;">
          <div style="display:flex;justify-content:space-between;font-size:0.72rem;opacity:0.85;margin-bottom:5px;">
            <span>Progreso para tu descuento de $${cfg.valor_canje_usd} (${formatCurrency(cfg.valor_canje_cordobas)})</span>
            <span>${Math.min(account.puntos_saldo, cfg.puntos_por_canje)} / ${cfg.puntos_por_canje} pts</span>
          </div>
          <div style="height:8px;border-radius:99px;background:rgba(255,255,255,0.2);overflow:hidden;">
            <div style="height:100%;width:${account.progreso_pct}%;background:linear-gradient(90deg,#fbbf24,#34d399);border-radius:99px;transition:width 0.4s ease;"></div>
          </div>
        </div>
      </div>

      <div style="background:var(--color-surface-2);border:1px solid var(--color-surface-3);border-radius:14px;padding:12px 14px;font-size:0.8rem;color:var(--color-text-muted);margin-bottom:16px;line-height:1.6;">
        <strong style="color:var(--color-primary-darker);">¿Cómo funcionan tus puntos?</strong><br>
        • Ganas <strong>1 punto por cada $1 (${formatCurrency(cfg.cordobas_por_punto)})</strong> en productos.<br>
        • Cada <strong>${cfg.puntos_por_canje} puntos = $${cfg.valor_canje_usd} (${formatCurrency(cfg.valor_canje_cordobas)}) OFF</strong> en tu próxima compra.<br>
        • Los puntos se acreditan al entregarse tu pedido web o al pagar en <strong>Tienda Física</strong> dando tu teléfono.
      </div>

      <div style="font-size:0.78rem;font-weight:700;color:var(--color-primary-darker);text-transform:uppercase;letter-spacing:0.6px;margin-bottom:8px;">Historial reciente (${movs.length})</div>
      <div style="max-height:200px;overflow-y:auto;margin-bottom:18px;border:1px solid var(--color-surface-3);border-radius:12px;padding:4px 12px;">
        ${movs.length ? movs.map(m => `
          <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;padding:8px 0;border-bottom:1px solid var(--color-surface-2);font-size:0.8rem;">
            <div style="min-width:0;">
              <div style="font-weight:600;color:var(--color-text);display:flex;align-items:center;gap:6px;">${txIcons[m.tipo] || uiIcon('star', 13)} <span>${escapeHtml(m.descripcion || m.tipo)}</span></div>
              <div style="font-size:0.71rem;color:var(--color-text-light);">${formatDateTime(m.fecha)}</div>
            </div>
            <div style="font-weight:800;white-space:nowrap;color:${m.puntos >= 0 ? 'var(--color-success)' : 'var(--color-danger)'};">
              ${m.puntos >= 0 ? `+${m.puntos}` : m.puntos} pts
            </div>
          </div>`).join('') : '<div style="text-align:center;padding:18px;color:var(--color-text-light);font-size:0.82rem;">Aún no tienes movimientos de puntos. ¡Haz tu primera compra para empezar!</div>'}
      </div>

      <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;">
        <button type="button" class="btn btn-ghost btn-sm" style="color:var(--color-danger);" onclick="clearActiveSession();showToast('Sesión cerrada correctamente','info');setTimeout(()=>window.location.reload(),450);">${uiIcon('logout', 14)} Cerrar sesión</button>
        <a href="tienda.html" class="btn btn-primary btn-sm">Seguir comprando</a>
      </div>
    </div>
  `;
}

function initPublicNavbar() {
  updateCartBadge();
  const nav = document.querySelector('.navbar-nav');
  if (nav && !nav.querySelector('[data-skin-quiz]')) {
    const a = document.createElement('a');
    a.href = '#';
    a.setAttribute('data-skin-quiz', '');
    a.className = 'nav-link';
    a.style.cssText = 'color:var(--color-primary-dark);font-weight:700;';
    a.textContent = 'Test de Piel';
    a.onclick = (ev) => { ev.preventDefault(); openSkinQuizModal(); };
    nav.appendChild(a);
  }

  const actions = document.querySelector('.navbar-actions');
  if (!actions) return;

  const { token, user } = getActiveSession();
  const adminLink = actions.querySelector('[data-nav-auth]');
  if (adminLink) {
    if (token && user && user.rol === 'admin') {
      adminLink.href = 'admin/dashboard.html';
      adminLink.innerHTML = `${uiIcon('settings', 14)} Panel SISCO`;
      adminLink.className = 'btn btn-primary btn-sm';
    } else if (token && user && user.rol === 'vendedor') {
      adminLink.href = 'admin/pedidos.html';
      adminLink.innerHTML = `${uiIcon('bag', 14)} Panel Ventas`;
      adminLink.className = 'btn btn-primary btn-sm';
    } else if (token && user) {
      const firstName = (user.nombre || 'Cuenta').split(' ')[0];
      adminLink.href = '#';
      adminLink.innerHTML = `${uiIcon('user', 14)} ${escapeHtml(firstName)}`;
      adminLink.title = 'Ver mis puntos Club Shiny y cuenta';
      adminLink.className = 'btn btn-outline btn-sm';
      adminLink.onclick = (ev) => {
        ev.preventDefault();
        openMyPointsModal();
      };
      fetchLoyaltyStatus().then(({ account }) => {
        if (account && adminLink) {
          adminLink.innerHTML = `${uiIcon('award', 14)} ${account.puntos_saldo} pts · ${escapeHtml(firstName)}`;
        }
      }).catch(() => {});
    } else {
      adminLink.href = 'login.html';
      adminLink.innerHTML = `${uiIcon('user', 14)} Ingresar`;
      adminLink.className = 'btn btn-outline btn-sm';
    }
  }

  // Mostrar aviso sutil en la barra superior solo si el admin habilitó un descuento general en la tienda
  fetchActiveStorePromo().then(promo => {
    const bar = document.querySelector('.top-notice-bar');
    if (!bar || !promo || !promo.activo || bar.querySelector('[data-promo-notice]')) return;
    const span = document.createElement('span');
    span.setAttribute('data-promo-notice', '1');
    span.innerHTML = ` · <strong>${escapeHtml(promo.porcentaje)}% OFF</strong> en toda la tienda con el código <strong>${escapeHtml(promo.codigo)}</strong>`;
    bar.appendChild(span);
  }).catch(() => {});
}

// =========================================================================
// Agrupación visual de presentaciones/tamaños (ml, oz, unidad/set, versiones)
// Mantiene SKUs y stock independientes en BD/Admin, y unifica tarjetas en tienda
// =========================================================================
function getVariantBaseName(nombre) {
  return String(nombre || '').replace(/\s*\([^)]+\)\s*$/, '').trim();
}

function getSizeVariantLabel(p) {
  if (!p) return '';
  const tam = String(p.tamano || '').trim();
  if (tam) return tam;
  const m = String(p.nombre || '').match(/\(([^)]+)\)\s*$/);
  return m ? m[1].trim() : '';
}

function getVariantGroupKey(p) {
  if (!p) return '';
  const base = getVariantBaseName(p.nombre);
  const hasParen = /\([^)]+\)\s*$/.test(String(p.nombre || ''));
  if (!hasParen && !String(p.tamano || '').trim()) return `id::${p.id}`;
  return `${normalizeText(p.marca)}::${normalizeText(p.categoria)}::${normalizeText(base)}`;
}

function getSizeVariantsForProduct(product, allProducts) {
  if (!product || !Array.isArray(allProducts)) return product ? [product] : [];
  const key = getVariantGroupKey(product);
  if (key.startsWith('id::')) return [product];
  const siblings = allProducts.filter(p => getVariantGroupKey(p) === key);
  if (siblings.length <= 1) return [product];
  const labels = new Set(siblings.map(getSizeVariantLabel).filter(Boolean));
  if (labels.size <= 1) return [product];
  return [...siblings].sort((a, b) => Number(a.precio_final || 0) - Number(b.precio_final || 0) || a.id - b.id);
}

function groupProductsForStorefront(products) {
  if (!Array.isArray(products)) return [];
  const groups = new Map();
  for (const p of products) {
    const key = getVariantGroupKey(p);
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(p);
  }
  const result = [];
  for (const [, members] of groups.entries()) {
    const labels = new Set(members.map(getSizeVariantLabel).filter(Boolean));
    if (members.length === 1 || labels.size <= 1) {
      for (const m of members) {
        result.push({
          ...m,
          _displayName: m.nombre,
          _sizeVariants: [m],
          _isSizeGroup: false,
          _minPrice: Number(m.precio_final || 0),
          _maxPrice: Number(m.precio_final || 0),
          _totalStock: Number(m.stock || 0),
          _totalSold: Number(m.unidades_vendidas || 0),
          _maxDiscount: Number(m.descuento || 0),
          _anyNew: !!m.es_nuevo,
          _anyFeatured: !!m.es_destacado,
        });
      }
      continue;
    }
    const sorted = [...members].sort((a, b) => Number(a.precio_final || 0) - Number(b.precio_final || 0) || a.id - b.id);
    const inStock = sorted.filter(x => Number(x.stock || 0) > 0);
    const rep = inStock.find(x => x.es_destacado) || inStock[0] || sorted[0];
    const prices = sorted.map(x => Number(x.precio_final || 0));
    const minP = Math.min(...prices);
    const maxP = Math.max(...prices);
    const totalStock = sorted.reduce((s, x) => s + Number(x.stock || 0), 0);
    const totalSold = sorted.reduce((s, x) => s + Number(x.unidades_vendidas || 0), 0);
    const maxDesc = Math.max(...sorted.map(x => Number(x.descuento || 0)));
    const isSizeGroup = sorted.some(x => String(x.tamano || '').trim() !== '');
    result.push({
      ...rep,
      _displayName: getVariantBaseName(rep.nombre),
      _sizeVariants: sorted,
      _isSizeGroup: isSizeGroup,
      _minPrice: minP,
      _maxPrice: maxP,
      _totalStock: totalStock,
      _totalSold: totalSold,
      _maxDiscount: maxDesc,
      _anyNew: sorted.some(x => x.es_nuevo),
      _anyFeatured: sorted.some(x => x.es_destacado),
    });
  }
  return result;
}

function getProductShadeStockInfo(p, shade) {
  if (!p) return { tracked: false, fisico: 0, online: 0, stock: 0 };
  const map = (p.stock_tonos && typeof p.stock_tonos === 'object') ? p.stock_tonos : null;
  const keys = map ? Object.keys(map) : [];
  if (keys.length > 0 && shade) {
    let entry = map[shade];
    if (!entry) {
      const target = String(shade).trim().toLowerCase().replace(/\u2019/g, "'");
      const matchedKey = keys.find(k => String(k).trim().toLowerCase().replace(/\u2019/g, "'") === target);
      if (matchedKey) entry = map[matchedKey];
    }
    if (entry && typeof entry === 'object') {
      const fis = Math.max(0, Number(entry.fisico || 0));
      const onl = Math.max(0, Number(entry.online || 0));
      const tot = entry.stock !== undefined ? Math.max(0, Number(entry.stock || 0)) : (fis + onl);
      return { tracked: true, fisico: fis, online: onl, stock: tot };
    }
  }
  const fis = Math.max(0, Number(p.stock_fisico ?? p.stock ?? 0));
  const onl = Math.max(0, Number(p.stock_online ?? 0));
  const tot = Math.max(0, Number(p.stock ?? (fis + onl)));
  return { tracked: false, fisico: fis, online: onl, stock: tot };
}

function getAvailableShadesSummary(p) {
  const shades = p && p.tono ? String(p.tono).split(',').map(s => s.trim()).filter(Boolean) : [];
  if (shades.length <= 1) return { total: shades.length, available: shades.length, tracked: false };
  const map = (p.stock_tonos && typeof p.stock_tonos === 'object') ? p.stock_tonos : null;
  if (!map || Object.keys(map).length === 0) {
    return { total: shades.length, available: Number(p.stock || 0) > 0 ? shades.length : 0, tracked: false };
  }
  let available = 0;
  for (const sh of shades) {
    if (getProductShadeStockInfo(p, sh).stock > 0) available++;
  }
  return { total: shades.length, available, tracked: true };
}

function initHolidayAtmosphere() {
  if (typeof document === 'undefined' || !document.body) return;
  const path = String(window.location.pathname || '').toLowerCase();
  if (document.body.classList.contains('admin-body') || path.includes('/admin/') || path.includes('colectivo') || path.includes('staff')) {
    return;
  }

  document.body.classList.add('holiday-theme');

  // Decorar discretamente el enlace Navidad con ícono minimalista de regalo
  document.querySelectorAll('.nav-link-holiday').forEach(link => {
    if (!link.querySelector('svg')) {
      link.innerHTML = `${uiIcon('gift', 14)} <span>${escapeHtml(link.textContent.trim())}</span>`;
    }
  });

  // Agregar sutil copo de nieve SVG al inicio del top-notice-bar
  const noticeBar = document.querySelector('.top-notice-bar');
  if (noticeBar && !noticeBar.querySelector('svg')) {
    noticeBar.insertAdjacentHTML('afterbegin', `<span style="display:inline-flex;vertical-align:-2px;margin-right:6px;color:#fde68a;">${uiIcon('snowflake', 13)}</span>`);
  }

  // Nieve sutil en canvas (respeta prefers-reduced-motion y permite pausar)
  const reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let snowEnabled = !reduced;
  try {
    const saved = localStorage.getItem('sisco_holiday_snow');
    if (saved === 'off') snowEnabled = false;
    else if (saved === 'on') snowEnabled = true;
  } catch {}

  const canvas = document.createElement('canvas');
  canvas.className = 'holiday-snow-canvas';
  canvas.setAttribute('aria-hidden', 'true');
  document.body.appendChild(canvas);

  const toggleBtn = document.createElement('button');
  toggleBtn.type = 'button';
  toggleBtn.className = 'holiday-snow-toggle';
  toggleBtn.setAttribute('aria-label', 'Alternar efecto de nieve navideña');
  document.body.appendChild(toggleBtn);

  const ctx = canvas.getContext('2d');
  let rafId = null;
  let flakes = [];

  function resizeCanvas() {
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;
  }
  resizeCanvas();
  window.addEventListener('resize', resizeCanvas);

  const count = window.innerWidth < 680 ? 18 : 34;
  for (let i = 0; i < count; i++) {
    flakes.push({
      x: Math.random() * canvas.width,
      y: Math.random() * canvas.height,
      r: 1.5 + Math.random() * 2.8,
      vy: 0.35 + Math.random() * 0.65,
      vx: (Math.random() - 0.5) * 0.35,
      phase: Math.random() * Math.PI * 2,
      alpha: 0.25 + Math.random() * 0.45,
      crystal: i % 5 === 0
    });
  }

  function drawCrystal(x, y, r, alpha) {
    ctx.save();
    ctx.translate(x, y);
    ctx.strokeStyle = `rgba(255, 255, 255, ${alpha})`;
    ctx.lineWidth = 0.9;
    const arm = r * 1.9;
    for (let a = 0; a < 3; a++) {
      ctx.beginPath();
      ctx.moveTo(-arm, 0);
      ctx.lineTo(arm, 0);
      ctx.stroke();
      ctx.rotate(Math.PI / 3);
    }
    ctx.restore();
  }

  function step() {
    if (!snowEnabled) {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      rafId = null;
      return;
    }
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    for (const f of flakes) {
      f.phase += 0.012;
      f.y += f.vy;
      f.x += f.vx + Math.sin(f.phase) * 0.32;
      if (f.y > canvas.height + 8) {
        f.y = -8;
        f.x = Math.random() * canvas.width;
      }
      if (f.x > canvas.width + 8) f.x = -8;
      if (f.x < -8) f.x = canvas.width + 8;

      if (f.crystal) {
        drawCrystal(f.x, f.y, f.r, f.alpha);
      } else {
        ctx.beginPath();
        ctx.arc(f.x, f.y, f.r, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(255, 255, 255, ${f.alpha})`;
        ctx.fill();
      }
    }
    rafId = requestAnimationFrame(step);
  }

  function updateToggleUI() {
    toggleBtn.innerHTML = `${uiIcon('snowflake', 13)} <span>${snowEnabled ? 'Nieve' : 'Nieve: Off'}</span>`;
    toggleBtn.style.opacity = snowEnabled ? '0.92' : '0.68';
    canvas.style.display = snowEnabled ? 'block' : 'none';
    if (snowEnabled && !rafId) rafId = requestAnimationFrame(step);
    if (!snowEnabled && rafId) {
      cancelAnimationFrame(rafId);
      rafId = null;
      ctx.clearRect(0, 0, canvas.width, canvas.height);
    }
  }

  toggleBtn.addEventListener('click', () => {
    snowEnabled = !snowEnabled;
    try { localStorage.setItem('sisco_holiday_snow', snowEnabled ? 'on' : 'off'); } catch {}
    updateToggleUI();
  });

  updateToggleUI();
}

document.addEventListener('DOMContentLoaded', () => {
  if (!document.body.classList.contains('admin-body')) {
    initPublicNavbar();
    initHolidayAtmosphere();
  }
});
