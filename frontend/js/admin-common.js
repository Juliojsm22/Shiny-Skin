/**
 * SISCO – Shiny Skin | admin-common.js (v2.1)
 * - Guardián de seguridad (NFR-0012)
 * - Sidebar unificado de 8 módulos
 * - Sistema de Notificaciones Llamativas en Tiempo Real (SSE + Polling + Audio + Escritorio + Título parpadeante)
 * - Exportador Excel/CSV, Reporte Ejecutivo PDF y Respaldo Real BD (NFR-0016)
 */

(function () {
  const sess = typeof getActiveSession === 'function'
    ? getActiveSession()
    : { token: localStorage.getItem('sisco_token'), user: (() => { try { return JSON.parse(localStorage.getItem('sisco_user') || 'null'); } catch { return null; } })() };

  const { token, user } = sess;

  // Redirección obligatoria si no es personal autorizado (admin o vendedor)
  if (!token || !user || !['admin', 'vendedor'].includes(user.rol)) {
    window.location.replace('../staff.html?next=' + encodeURIComponent(window.location.pathname));
    return;
  }

  // Aislamiento estricto: una sesión de PIN del Colectivo SOLO puede usar el POS /colectivo
  if (user.pos_scope === 'colectivo' && user.rol !== 'admin') {
    window.location.replace('../colectivo.html');
    return;
  }

  window.SISCO_USER = user;
  window.IS_ADMIN = user.rol === 'admin';

  // Bloqueo inmediato de módulos exclusivos de Administración para perfil Vendedora
  const pageName = (window.location.pathname.split('/').pop() || '').toLowerCase();
  const adminOnlyPages = ['dashboard.html', 'productos.html', 'inventario.html', 'compras.html', 'gastos.html', 'cierre-mes.html', 'usuarios.html'];
  if (!window.IS_ADMIN && adminOnlyPages.includes(pageName)) {
    window.location.replace('pedidos.html');
    return;
  }
})();

function logout() {
  stopOrderLiveWatcher();
  if (typeof clearActiveSession === 'function') {
    clearActiveSession();
  } else {
    localStorage.removeItem('sisco_token');
    localStorage.removeItem('sisco_user');
  }
  window.location.href = '../staff.html';
}

function toggleAdminSidebar() {
  const sidebar = document.getElementById('sidebar');
  const backdrop = document.getElementById('sidebarBackdrop');
  if (sidebar) sidebar.classList.toggle('open');
  if (backdrop) backdrop.classList.toggle('active');
}

function renderAdminSidebar(activePage) {
  const sidebar = document.getElementById('sidebar');
  if (!sidebar) return;

  const user = window.SISCO_USER || { nombre: 'Admin Shiny Skin', rol: 'admin' };
  const isAdmin = user.rol === 'admin';
  const roleLabel = isAdmin ? 'Administradora' : 'Vendedora';
  const initial = (user.nombre || 'A')[0].toUpperCase();

  const itemsPrincipal = isAdmin
    ? [
        { id: 'dashboard',   href: 'dashboard.html',   icon: uiIcon('barChart', 16), label: 'Dashboard' },
        { id: 'facturacion', href: 'facturacion.html', icon: uiIcon('receipt', 16),  label: 'POS / Facturación' },
        { id: 'pedidos',     href: 'pedidos.html',     icon: uiIcon('bag', 16),      label: 'Pedidos & Envíos', badgeId: 'pendingBadge' },
      ]
    : [
        { id: 'pedidos',     href: 'pedidos.html',     icon: uiIcon('bag', 16),      label: 'Pedidos & Envíos', badgeId: 'pendingBadge' },
        { id: 'facturacion', href: 'facturacion.html', icon: uiIcon('receipt', 16),  label: 'POS / Caja Ventas' },
        { id: 'clientes',    href: 'clientes.html',    icon: uiIcon('users', 16),    label: 'Clientes' },
      ];

  const itemsCatalogo = isAdmin
    ? [
        { id: 'productos',   href: 'productos.html',   icon: uiIcon('layers', 16),   label: 'Productos' },
        { id: 'inventario',  href: 'inventario.html',  icon: uiIcon('package', 16),  label: 'Inventario (Tienda/Casa)' },
        { id: 'clientes',    href: 'clientes.html',    icon: uiIcon('users', 16),    label: 'Cartera Clientes' },
      ]
    : [];

  const itemsGestion = isAdmin
    ? [
        { id: 'compras',     href: 'compras.html',     icon: uiIcon('creditCard', 16), label: 'Compras & Pagos' },
        { id: 'gastos',      href: 'gastos.html',      icon: uiIcon('wallet', 16),     label: 'Gastos Operativos' },
        { id: 'cierre',      href: 'cierre-mes.html',  icon: uiIcon('fileText', 16),   label: 'Cierre de Mes' },
        { id: 'usuarios',    href: 'usuarios.html',    icon: uiIcon('lock', 16),       label: 'Usuarios & Roles' },
      ]
    : [];

  const renderGroup = (list) => list.map(it => `
    <a href="${it.href}" class="sidebar-item ${activePage === it.id ? 'active' : ''}">
      <span class="sidebar-icon">${it.icon}</span> ${it.label}
      ${it.badgeId ? `<span class="sidebar-badge" id="${it.badgeId}" style="display:none;">0</span>` : ''}
    </a>
  `).join('');

  sidebar.innerHTML = `
    <div class="sidebar-logo">
      <img src="../img/SHINY LOGO 1.jpg" alt="Shiny Skin" />
      <div>
        <div class="logo-text">Shiny <span>Skin</span></div>
        <div class="logo-sub">${isAdmin ? 'SISCO · Administración' : 'SISCO · Punto de Venta'}</div>
      </div>
    </div>
    <nav class="sidebar-nav">
      <div class="sidebar-section">${isAdmin ? 'Operación Diaria' : 'Operación de Ventas'}</div>
      ${renderGroup(itemsPrincipal)}
      ${isAdmin ? `
      <div class="sidebar-section">Catálogo &amp; CRM</div>
      ${renderGroup(itemsCatalogo)}
      <div class="sidebar-section">Finanzas &amp; Acceso</div>
      ${renderGroup(itemsGestion)}
      <button type="button" class="sidebar-item" onclick="openStorePromoModal()" style="width:100%;text-align:left;">
        <span class="sidebar-icon">${uiIcon('tag', 16)}</span> Descuento Tienda
        <span class="sidebar-badge" id="promoSidebarBadge" style="display:none;background:#10b981;">ON</span>
      </button>
      <button type="button" class="sidebar-item" onclick="openLoyaltyAdminModal()" style="width:100%;text-align:left;">
        <span class="sidebar-icon">${uiIcon('award', 16)}</span> Club de Puntos
        <span class="sidebar-badge" id="loyaltySidebarBadge" style="display:none;background:#f59e0b;color:#0f172a;">ON</span>
      </button>
      <button type="button" class="sidebar-item" onclick="openExecutiveReportModal()" style="width:100%;text-align:left;">
        <span class="sidebar-icon">${uiIcon('printer', 16)}</span> Reporte Rápido PDF
      </button>
      <button type="button" class="sidebar-item" onclick="openBackupModal()" style="width:100%;text-align:left;">
        <span class="sidebar-icon">${uiIcon('shield', 16)}</span> Respaldo BD (NFR-0016)
      </button>` : ''}
      ${!isAdmin ? `
      <div class="sidebar-section">Tienda Pública</div>
      <a href="../index.html" class="sidebar-item"><span class="sidebar-icon">${uiIcon('home', 16)}</span> Inicio Web</a>
      <a href="../tienda.html" class="sidebar-item"><span class="sidebar-icon">${uiIcon('store', 16)}</span> Ver E-Commerce</a>` : `<div class="sidebar-section">Cuenta</div>`}
      <button type="button" class="sidebar-item" onclick="openRealtimeConfigModal()" style="width:100%;text-align:left;">
        <span class="sidebar-icon">${uiIcon('bell', 16)}</span> Alertas al Celular
        <span class="sidebar-badge" id="pushSidebarBadge" style="display:none;background:#10b981;">ON</span>
      </button>
      <button type="button" class="sidebar-item" onclick="logout()" style="width:100%;text-align:left;color:#f87171;">
        <span class="sidebar-icon">${uiIcon('logout', 16)}</span> Cerrar sesión
      </button>
    </nav>
    <div class="sidebar-footer">
      <div class="sidebar-user">
        <div class="sidebar-avatar" id="userAvatar">${escapeHtml(initial)}</div>
        <div style="min-width:0;">
          <div class="sidebar-user-name" id="userName" style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${escapeHtml(user.nombre)}</div>
          <div class="sidebar-user-role" id="userRole">${roleLabel}</div>
        </div>
      </div>
    </div>
  `;

  // Barra inferior móvil tipo app (solo visible en pantallas <= 768px)
  let bottomNav = document.getElementById('adminBottomNav');
  if (!bottomNav) {
    bottomNav = document.createElement('nav');
    bottomNav.id = 'adminBottomNav';
    bottomNav.className = 'admin-bottom-nav no-print';
    bottomNav.setAttribute('aria-label', 'Navegación móvil');
    document.body.appendChild(bottomNav);
  }
  const bottomItems = isAdmin
    ? [
        { id: 'dashboard',   href: 'dashboard.html',   icon: uiIcon('barChart', 18), label: 'Inicio' },
        { id: 'pedidos',     href: 'pedidos.html',     icon: uiIcon('bag', 18),      label: 'Pedidos', badge: true },
        { id: 'facturacion', href: 'facturacion.html', icon: uiIcon('receipt', 18),  label: 'POS' },
        { id: 'productos',   href: 'productos.html',   icon: uiIcon('layers', 18),   label: 'Catálogo' },
      ]
    : [
        { id: 'pedidos',     href: 'pedidos.html',     icon: uiIcon('bag', 18),      label: 'Pedidos', badge: true },
        { id: 'facturacion', href: 'facturacion.html', icon: uiIcon('receipt', 18),  label: 'Vender POS' },
        { id: 'clientes',    href: 'clientes.html',    icon: uiIcon('users', 18),    label: 'Clientes' },
      ];
  bottomNav.innerHTML = bottomItems.map(it => `
    <a href="${it.href}" class="bottom-nav-item ${activePage === it.id ? 'active' : ''}">
      <span class="bottom-nav-ico">${it.icon}${it.badge ? `<span class="bottom-nav-badge" id="mobilePendingBadge" style="display:none;">0</span>` : ''}</span>
      <span class="bottom-nav-lbl">${it.label}</span>
    </a>
  `).join('') + `
    <button type="button" class="bottom-nav-item" onclick="toggleAdminSidebar()">
      <span class="bottom-nav-ico">☰</span>
      <span class="bottom-nav-lbl">Menú</span>
    </button>
  `;

  if (!document.getElementById('sidebarBackdrop')) {
    const bd = document.createElement('div');
    bd.id = 'sidebarBackdrop';
    bd.className = 'sidebar-backdrop';
    bd.onclick = toggleAdminSidebar;
    document.body.appendChild(bd);
  }

  const topbar = document.querySelector('.admin-topbar');
  if (topbar && !topbar.querySelector('.admin-menu-toggle')) {
    const titleEl = topbar.querySelector('.topbar-title');
    if (titleEl) {
      const wrap = document.createElement('div');
      wrap.className = 'topbar-left';
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'admin-menu-toggle';
      btn.innerHTML = '☰';
      btn.title = 'Abrir menú';
      btn.onclick = toggleAdminSidebar;
      topbar.insertBefore(wrap, titleEl);
      wrap.appendChild(btn);
      wrap.appendChild(titleEl);
    }
  }

  if (!isAdmin) {
    document.querySelectorAll('[data-admin-only]').forEach(el => { el.style.display = 'none'; });
  } else {
    refreshAdminPromoBadge();
  }

  // Inyectar controles de tiempo real (Estado conexión + Sonido + Campana) en la barra superior
  if (topbar && !document.getElementById('adminNotifBtn')) {
    let actionsEl = topbar.querySelector('.topbar-actions');
    if (!actionsEl) {
      actionsEl = document.createElement('div');
      actionsEl.className = 'topbar-actions';
      topbar.appendChild(actionsEl);
    }

    const connPill = document.createElement('button');
    connPill.type = 'button';
    connPill.id = 'adminConnPill';
    connPill.className = 'conn-pill';
    connPill.title = 'Estado de conexión multi-dispositivo y configuración de alertas';
    connPill.onclick = openRealtimeConfigModal;
    connPill.innerHTML = `<span class="conn-dot"></span><span id="adminConnLabel">Conectando...</span>`;

    const soundBtn = document.createElement('button');
    soundBtn.type = 'button';
    soundBtn.id = 'adminSoundBtn';
    soundBtn.className = 'btn-admin-secondary';
    soundBtn.style.cssText = 'padding:7px 10px;border-radius:10px;font-size:0.86rem;';
    soundBtn.onclick = toggleAdminSound;

    const notifBtn = document.createElement('button');
    notifBtn.type = 'button';
    notifBtn.id = 'adminNotifBtn';
    notifBtn.className = 'btn-admin-secondary';
    notifBtn.style.cssText = 'position:relative;padding:7px 12px;border-radius:10px;display:inline-flex;align-items:center;gap:6px;font-size:0.88rem;';
    notifBtn.title = 'Centro de Alertas y Notificaciones SISCO';
    notifBtn.onclick = openNotificationsModal;
    notifBtn.innerHTML = `${uiIcon('bell', 16)} <span id="adminNotifBadge" style="display:none;background:#ef4444;color:#fff;font-size:0.7rem;font-weight:800;padding:1px 6px;border-radius:99px;line-height:1.3;">0</span>`;

    actionsEl.insertBefore(notifBtn, actionsEl.firstChild);
    actionsEl.insertBefore(soundBtn, notifBtn);
    actionsEl.insertBefore(connPill, soundBtn);
    updateSoundButtonUI();
  }

  // Inyectar Franja Persistente de Pedidos Pendientes justo debajo de la topbar
  if (topbar && !document.getElementById('siscoPendingBanner')) {
    const banner = document.createElement('div');
    banner.id = 'siscoPendingBanner';
    banner.className = 'sisco-pending-banner';
    topbar.insertAdjacentElement('afterend', banner);
  }

  // Inyectar Franja discreta para activar Push móvil / instalar PWA cuando aún no está activo
  if (topbar && !document.getElementById('siscoPushPromptBar')) {
    const pushBar = document.createElement('div');
    pushBar.id = 'siscoPushPromptBar';
    pushBar.className = 'no-print';
    pushBar.style.display = 'none';
    const anchor = document.getElementById('siscoPendingBanner') || topbar;
    anchor.insertAdjacentElement('afterend', pushBar);
  }

  // Inyectar Stack Flotante para Tarjetas de Nuevo Pedido
  if (!document.getElementById('siscoOrderAlertStack')) {
    const stack = document.createElement('div');
    stack.id = 'siscoOrderAlertStack';
    stack.className = 'sisco-order-alert-stack';
    document.body.appendChild(stack);
  }

  initOrderLiveWatcher();
  initSiscoWebPush();
}

// =========================================================================
// MOTOR DE SONIDO (WEB AUDIO API — SIN ARCHIVOS EXTERNOS, FUNCIONA OFFLINE)
// =========================================================================
let _siscoAudioCtx = null;
let _siscoAudioBlocked = false;

function isSoundEnabled() {
  try {
    const v = localStorage.getItem('sisco_sound_enabled');
    return v === null ? true : v === 'true';
  } catch { return true; }
}

function updateSoundButtonUI() {
  const btn = document.getElementById('adminSoundBtn');
  if (!btn) return;
  const on = isSoundEnabled();
  btn.innerHTML = on ? uiIcon('volume', 16) : uiIcon('volumeOff', 16);
  btn.title = on ? 'Sonido de nuevos pedidos ACTIVADO (clic para silenciar)' : 'Sonido SILENCIADO (clic para activar)';
  btn.style.opacity = on ? '1' : '0.6';
}

function unlockSiscoAudio() {
  try {
    const AudioContextCls = window.AudioContext || window.webkitAudioContext;
    if (!AudioContextCls) return null;
    if (!_siscoAudioCtx) _siscoAudioCtx = new AudioContextCls();
    if (_siscoAudioCtx.state === 'suspended') {
      _siscoAudioCtx.resume().then(() => { _siscoAudioBlocked = false; }).catch(() => {});
    }
    return _siscoAudioCtx;
  } catch { return null; }
}

// Desbloquear audio en el primer clic/tecla del personal
['click', 'keydown', 'touchstart'].forEach(evt => {
  window.addEventListener(evt, () => unlockSiscoAudio(), { once: true, passive: true });
});

function toggleAdminSound() {
  const next = !isSoundEnabled();
  try { localStorage.setItem('sisco_sound_enabled', String(next)); } catch {}
  updateSoundButtonUI();
  if (next) {
    unlockSiscoAudio();
    playNewOrderChime(true);
    showToast('Sonido de alerta de pedidos activado', 'success');
  } else {
    showToast('Sonido de alertas silenciado', 'info');
  }
}

function playNewOrderChime(shortPreview = false) {
  if (!isSoundEnabled() && !shortPreview) return false;
  try {
    const ctx = unlockSiscoAudio();
    if (!ctx) return false;
    if (ctx.state === 'suspended') {
      _siscoAudioBlocked = true;
      return false;
    }
    _siscoAudioBlocked = false;

    const now = ctx.currentTime;
    // Melodía clara tipo timbre comercial (Do5 -> Mi5 -> Sol5 -> Do6) + repetición breve
    const notes = shortPreview
      ? [{ f: 523.25, t: 0.00, d: 0.16 }, { f: 659.25, t: 0.13, d: 0.18 }, { f: 1046.5, t: 0.27, d: 0.32 }]
      : [
          { f: 587.33, t: 0.00, d: 0.16 },
          { f: 783.99, t: 0.14, d: 0.16 },
          { f: 1046.5, t: 0.28, d: 0.26 },
          { f: 1174.6, t: 0.56, d: 0.16 },
          { f: 1567.9, t: 0.70, d: 0.36 },
        ];

    notes.forEach(n => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = 'triangle';
      osc.frequency.setValueAtTime(n.f, now + n.t);
      gain.gain.setValueAtTime(0.0001, now + n.t);
      gain.gain.exponentialRampToValueAtTime(0.28, now + n.t + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + n.t + n.d);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now + n.t);
      osc.stop(now + n.t + n.d + 0.03);
    });
    return true;
  } catch {
    return false;
  }
}

// =========================================================================
// MOTOR DE VIGILANCIA EN TIEMPO REAL (SSE + POLLING RESILIENTE + ALERTAS)
// =========================================================================
let _liveWatcherStarted = false;
let _sseSource = null;
let _sseConnected = false;
let _sseReconnectTimer = null;
let _pollInterval = null;
let _chimeReminderInterval = null;
let _titleFlashInterval = null;
let _originalDocTitle = document.title;
let _lastSeenOrderId = null;
const _activeAlertOrders = new Map(); // id -> order object

function _getSessionSet(key) {
  try { return new Set(JSON.parse(sessionStorage.getItem(key) || '[]')); }
  catch { return new Set(); }
}
function _addToSessionSet(key, val) {
  try {
    const s = _getSessionSet(key);
    s.add(String(val));
    sessionStorage.setItem(key, JSON.stringify([...s].slice(-120)));
  } catch {}
}

function updateConnectionPill(state, extraText = '') {
  const pill = document.getElementById('adminConnPill');
  const lbl = document.getElementById('adminConnLabel');
  if (!pill || !lbl) return;
  pill.classList.remove('live', 'local');
  if (state === 'sse') {
    pill.classList.add('live');
    lbl.textContent = 'En Vivo (Tiempo Real)';
  } else if (state === 'server') {
    pill.classList.add('live');
    lbl.textContent = extraText || 'Servidor Activo';
  } else {
    pill.classList.add('local');
    lbl.textContent = 'Modo Local (1 PC)';
  }
}

function stopOrderLiveWatcher() {
  if (_sseSource) { try { _sseSource.close(); } catch {} _sseSource = null; }
  _sseConnected = false;
  if (_sseReconnectTimer) { clearTimeout(_sseReconnectTimer); _sseReconnectTimer = null; }
  if (_pollInterval) { clearInterval(_pollInterval); _pollInterval = null; }
  if (_chimeReminderInterval) { clearInterval(_chimeReminderInterval); _chimeReminderInterval = null; }
  if (_titleFlashInterval) { clearInterval(_titleFlashInterval); _titleFlashInterval = null; document.title = _originalDocTitle; }
  _liveWatcherStarted = false;
}

async function initOrderLiveWatcher() {
  if (_liveWatcherStarted) {
    refreshAdminNotifications();
    return;
  }
  _liveWatcherStarted = true;
  _originalDocTitle = document.title;

  // 1. Verificar salud real del servidor
  const health = await api.health();
  const isServerOnline = health && health.mode === 'server';
  updateConnectionPill(isServerOnline ? 'server' : 'local');

  // 2. Carga inicial de alertas y estado pendiente
  await pollOrderAlerts({ initial: true });
  await refreshAdminNotifications();

  // 3. Conectar SSE en tiempo real si el servidor backend está activo
  if (isServerOnline && typeof EventSource !== 'undefined') {
    connectOrderSSE();
  }

  // 4. Polling de respaldo infalible (5s si SSE no está abierto, 15s como red de seguridad si SSE está activo)
  let tick = 0;
  _pollInterval = setInterval(() => {
    tick++;
    if (_sseConnected && tick % 3 !== 0) return;
    pollOrderAlerts({ initial: false });
  }, 5000);

  // Sincronización instantánea al volver a la pestaña
  window.addEventListener('focus', () => pollOrderAlerts({ initial: false }));
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') pollOrderAlerts({ initial: false });
  });

  // Escuchar eventos locales en modo demostración multi-pestaña
  window.addEventListener('sisco:new-order', (ev) => {
    if (ev && ev.detail && ev.detail.id) {
      handleIncomingOrder(ev.detail);
      pollOrderAlerts({ initial: false });
    }
  });
  window.addEventListener('sisco:db-updated', () => {
    refreshAdminNotifications();
  });
}

function connectOrderSSE() {
  const url = api.pedidos.streamUrl();
  if (!url) return;
  if (_sseSource) { try { _sseSource.close(); } catch {} }

  try {
    const es = new EventSource(url);
    _sseSource = es;

    es.addEventListener('connected', () => {
      _sseConnected = true;
      updateConnectionPill('sse');
    });

    es.addEventListener('new_order', (ev) => {
      try {
        const parsed = JSON.parse(ev.data);
        const order = parsed.data || parsed;
        if (order && order.id) {
          _lastSeenOrderId = Math.max(Number(_lastSeenOrderId || 0), Number(order.id));
          handleIncomingOrder(order);
          pollOrderAlerts({ initial: false, skipNewTrigger: true });
          window.dispatchEvent(new CustomEvent('sisco:orders-changed', { detail: { type: 'new_order', order } }));
        }
      } catch {}
    });

    es.addEventListener('order_updated', (ev) => {
      try {
        const parsed = JSON.parse(ev.data);
        const order = parsed.data || parsed;
        if (order && order.id && order.estado !== 'pendiente') {
          dismissOrderAlertCard(order.id, true);
        }
        pollOrderAlerts({ initial: false, skipNewTrigger: true });
        refreshAdminNotifications();
        window.dispatchEvent(new CustomEvent('sisco:orders-changed', { detail: { type: 'order_updated', order } }));
      } catch {}
    });

    es.onerror = () => {
      _sseConnected = false;
      try { es.close(); } catch {}
      _sseSource = null;
      if (window.SISCO_MODE === 'server') {
        updateConnectionPill('server', 'Servidor (Sync 5s)');
        if (!_sseReconnectTimer) {
          _sseReconnectTimer = setTimeout(() => {
            _sseReconnectTimer = null;
            connectOrderSSE();
          }, 8000);
        }
      }
    };
  } catch {
    _sseConnected = false;
  }
}

async function pollOrderAlerts({ initial = false, skipNewTrigger = false } = {}) {
  try {
    const res = await api.pedidos.alertas(initial ? null : _lastSeenOrderId);
    if (!res) return;

    const latestId = Number(res.latest_order_id || 0);
    const pendingOrders = Array.isArray(res.pending_orders) ? res.pending_orders : [];
    const pendingCount = Number(res.pending_count ?? pendingOrders.length);

    if (initial) {
      _lastSeenOrderId = latestId;
      // Si hay pedidos pendientes recientes (últimos 20 min) no vistos en esta sesión, mostrar alerta de inmediato al abrir el panel
      const acked = _getSessionSet('sisco_acked_order_ids');
      const nowMs = Date.now();
      pendingOrders.forEach(o => {
        const createdMs = o.fecha ? new Date(o.fecha).getTime() : 0;
        const isRecent = !isNaN(createdMs) && (nowMs - createdMs) <= 20 * 60 * 1000;
        if (isRecent && !acked.has(String(o.id))) {
          handleIncomingOrder(o, { isInitialCatchup: true });
        }
      });
    } else {
      if (latestId > Number(_lastSeenOrderId || 0)) {
        _lastSeenOrderId = latestId;
      }
      if (!skipNewTrigger && Array.isArray(res.new_orders) && res.new_orders.length) {
        let triggeredAny = false;
        res.new_orders.forEach(o => {
          if (o && o.id) {
            handleIncomingOrder(o);
            triggeredAny = true;
          }
        });
        if (triggeredAny) {
          window.dispatchEvent(new CustomEvent('sisco:orders-changed', { detail: { type: 'new_order', orders: res.new_orders } }));
        }
      }
    }

    // Limpiar tarjetas activas de pedidos que ya fueron atendidos por otro miembro del personal
    const pendingIds = new Set(pendingOrders.map(o => String(o.id)));
    for (const [idStr] of _activeAlertOrders.entries()) {
      if (!pendingIds.has(String(idStr)) && !String(idStr).startsWith('test_')) {
        dismissOrderAlertCard(idStr, true);
      }
    }

    updatePendingVisuals(pendingCount, pendingOrders, Number(res.en_camino_count || 0));
  } catch {}
}

function updatePendingVisuals(pendingCount, pendingOrders = [], enCaminoCount = 0) {
  // 1. Badge lateral y barra inferior móvil en "Pedidos"
  ['pendingBadge', 'mobilePendingBadge'].forEach(bid => {
    const badge = document.getElementById(bid);
    if (!badge) return;
    if (pendingCount > 0) {
      badge.textContent = pendingCount;
      badge.style.display = 'inline-flex';
      badge.classList.add('urgent');
    } else {
      badge.style.display = 'none';
      badge.classList.remove('urgent');
    }
  });

  // 2. Campana urgente en topbar
  const bellBtn = document.getElementById('adminNotifBtn');
  if (bellBtn) {
    bellBtn.classList.toggle('has-urgent', pendingCount > 0);
  }

  // 3. Franja persistente de atención bajo la barra superior
  const banner = document.getElementById('siscoPendingBanner');
  if (banner) {
    if (pendingCount > 0) {
      const latest = pendingOrders[0];
      const latestTxt = latest
        ? ` · Último: <strong>${escapeHtml(latest.numero_pedido)}</strong> (${escapeHtml(latest.nombre_cliente)} — <strong>${formatCurrency(latest.total)}</strong>)`
        : '';
      banner.innerHTML = `
        <div class="sisco-pending-banner-left">
          <span class="sisco-alert-bell-shake" style="display:inline-flex;align-items:center;">${uiIcon('bell', 17)}</span>
          <span>
            <strong>ATENCIÓN:</strong> Tienes <strong>${pendingCount}</strong> pedido${pendingCount !== 1 ? 's' : ''} <u>PENDIENTE${pendingCount !== 1 ? 'S' : ''}</u> de confirmar${latestTxt}
          </span>
        </div>
        <div class="sisco-pending-banner-actions">
          ${latest ? `<button type="button" class="sisco-pending-cta" style="background:#10b981;color:#fff;" onclick="confirmOrderFromAlert(${latest.id})">Confirmar ${escapeHtml(latest.numero_pedido)}</button>` : ''}
          <a href="pedidos.html${latest ? `?highlight=${latest.id}` : ''}" class="sisco-pending-cta">Atender Pedidos →</a>
        </div>`;
      banner.classList.add('active');
    } else {
      banner.classList.remove('active');
      banner.innerHTML = '';
    }
  }

  // Actualizar cache global para el modal de campana
  if (window._SISCO_NOTIFS) {
    window._SISCO_NOTIFS.pendingCount = pendingCount;
    window._SISCO_NOTIFS.enCaminoCount = enCaminoCount;
    window._SISCO_NOTIFS.pendingOrders = pendingOrders;
  }
}

function handleIncomingOrder(order, opts = {}) {
  if (!order || !order.id) return;
  const key = String(order.id);
  const seen = _getSessionSet('sisco_seen_order_ids');
  const acked = _getSessionSet('sisco_acked_order_ids');

  if (!opts.isTest && (acked.has(key) || _activeAlertOrders.has(key))) return;
  if (!opts.isTest && !opts.isInitialCatchup && seen.has(key)) return;

  if (!opts.isTest) _addToSessionSet('sisco_seen_order_ids', key);
  _activeAlertOrders.set(key, order);

  // 1. Sonido inmediato + recordatorio periódico hasta que atiendan
  playNewOrderChime(false);
  ensureChimeReminderRunning();

  // 2. Renderizar tarjeta flotante de alto impacto visual
  renderOrderAlertStack();

  // 3. Parpadeo del título de la pestaña del navegador
  startTitleFlash();

  // 4. Notificación nativa de escritorio (Windows/Mac/Android)
  sendDesktopOrderNotification(order);

  // 5. Refrescar contadores globales
  if (!opts.isTest) refreshAdminNotifications();
}

function renderOrderAlertStack() {
  const stack = document.getElementById('siscoOrderAlertStack');
  if (!stack) return;

  if (_activeAlertOrders.size === 0) {
    stack.innerHTML = '';
    stopTitleFlash();
    stopChimeReminder();
    return;
  }

  const canalLabels = {
    web: 'WEB E-COMMERCE',
    whatsapp: 'WHATSAPP',
    instagram: 'INSTAGRAM',
    tienda_fisica: 'TIENDA FÍSICA'
  };

  const cardsHtml = [..._activeAlertOrders.values()].slice(0, 4).map(o => {
    const isTest = String(o.id).startsWith('test_');
    const itemsPreview = (o.items || []).slice(0, 4).map(it =>
      `<div>• <strong>${it.cantidad}×</strong> ${escapeHtml(it.nombre_producto)} (${formatCurrency(it.subtotal)})</div>`
    ).join('');
    const waPhone = typeof formatWhatsAppPhone === 'function'
      ? formatWhatsAppPhone(o.telefono_cliente)
      : String(o.telefono_cliente || '').replace(/\D/g, '');
    const waMsg = typeof buildOrderWhatsAppMessage === 'function'
      ? buildOrderWhatsAppMessage(o)
      : `Hola *${o.nombre_cliente}*, recibimos tu pedido *${o.numero_pedido}* en *Shiny Skin* por *${formatCurrency(o.total)}*. ¡En breve te confirmamos el despacho!`;
    const waHref = waPhone
      ? (typeof buildWhatsAppUrl === 'function' ? buildWhatsAppUrl(waPhone, waMsg) : `https://api.whatsapp.com/send?phone=${waPhone}&text=${encodeURIComponent(waMsg)}`)
      : '';

    return `
      <div class="sisco-order-alert-card" data-alert-id="${escapeHtml(o.id)}">
        <div class="sisco-alert-top">
          <div>
            <div class="sisco-alert-badge">
              <span class="sisco-alert-bell-shake" style="display:inline-flex;align-items:center;">${uiIcon('bell', 14)}</span>
              ${isTest ? 'PRUEBA DE ALERTA' : 'NUEVO PEDIDO RECIBIDO'}
            </div>
            <div class="sisco-alert-code">
              <span>${escapeHtml(o.numero_pedido)}</span>
              <span class="badge" style="background:rgba(56,189,248,0.22);color:#7dd3fc;font-size:0.66rem;">${canalLabels[o.canal] || 'WEB'}</span>
            </div>
          </div>
          <div style="text-align:right;">
            <div class="sisco-alert-total">${formatCurrency(o.total)}</div>
            <div style="font-size:0.7rem;color:rgba(188,210,233,0.75);">${formatDateTime(o.fecha)}</div>
          </div>
        </div>

        <div class="sisco-alert-body">
          <div><strong>${escapeHtml(o.nombre_cliente)}</strong> ${o.telefono_cliente ? `· Tel: <strong>${escapeHtml(o.telefono_cliente)}</strong>` : ''}</div>
          <div>${o.metodo_entrega === 'retiro' ? '<strong>Retiro en Concept Store</strong>' : `<strong>Domicilio:</strong> ${escapeHtml(o.direccion_entrega || 'Por confirmar')}`}</div>
          <div>Pago: <strong>${escapeHtml(o.metodo_pago || 'efectivo')}</strong>${o.monto_pago_cliente ? ` · Paga con ${formatCurrency(o.monto_pago_cliente)} (Vuelto: <strong style="color:#fbbf24;">${formatCurrency(o.cambio_entregar)}</strong>)` : ''}</div>
          ${itemsPreview ? `<div class="sisco-alert-items">${itemsPreview}</div>` : ''}
        </div>

        ${_siscoAudioBlocked ? `
          <button type="button" onclick="unlockSiscoAudio();playNewOrderChime(true);renderOrderAlertStack();" style="width:100%;margin-bottom:8px;padding:6px 10px;border-radius:8px;background:rgba(251,191,36,0.22);color:#fde68a;border:1px solid rgba(251,191,36,0.45);font-size:0.76rem;font-weight:700;cursor:pointer;">
            ${uiIcon('volume', 14)} Haz clic aquí para activar el sonido de alertas
          </button>` : ''}

        <div class="sisco-alert-actions">
          ${!isTest && o.estado === 'pendiente'
            ? `<button type="button" class="sisco-alert-btn-confirm" onclick="confirmOrderFromAlert(${o.id})">Confirmar Pedido Ahora</button>`
            : ''}
          ${!isTest
            ? `<a href="pedidos.html?highlight=${o.id}" class="sisco-alert-btn-sec" onclick="dismissOrderAlertCard('${escapeHtml(o.id)}')">${uiIcon('eye', 14)} Ver / Gestionar</a>`
            : `<button type="button" class="sisco-alert-btn-sec" onclick="playNewOrderChime(false)">${uiIcon('volume', 14)} Repetir Sonido</button>`}
          ${waHref
            ? `<a href="${waHref}" target="_blank" rel="noopener" class="sisco-alert-btn-sec" style="color:#6ee7b7;border-color:rgba(52,211,153,0.4);">WhatsApp</a>`
            : `<button type="button" class="sisco-alert-btn-sec" onclick="dismissOrderAlertCard('${escapeHtml(o.id)}')">✓ Entendido</button>`}
          ${waHref
            ? `<button type="button" class="sisco-alert-btn-sec" style="grid-column:1/-1;opacity:0.85;" onclick="dismissOrderAlertCard('${escapeHtml(o.id)}')">✓ Entendido / Silenciar esta alerta</button>`
            : ''}
        </div>
      </div>`;
  }).join('');

  stack.innerHTML = cardsHtml;
}

async function confirmOrderFromAlert(orderId) {
  try {
    await api.pedidos.updateEstado(orderId, 'confirmado', {
      observacion: 'Pedido confirmado de inmediato desde alerta en vivo SISCO'
    });
    dismissOrderAlertCard(orderId, true);
    showToast('Pedido confirmado. El inventario y el panel ya están actualizados.', 'success');
    await pollOrderAlerts({ initial: false, skipNewTrigger: true });
    await refreshAdminNotifications();
    window.dispatchEvent(new CustomEvent('sisco:orders-changed', { detail: { type: 'order_confirmed', orderId } }));
  } catch (err) {
    showToast(err.message || 'No se pudo confirmar el pedido.', 'error');
  }
}

function dismissOrderAlertCard(orderId, silent = false) {
  const key = String(orderId);
  _activeAlertOrders.delete(key);
  if (!key.startsWith('test_')) {
    _addToSessionSet('sisco_acked_order_ids', key);
  }
  renderOrderAlertStack();
  if (!silent && _activeAlertOrders.size === 0) {
    stopChimeReminder();
    stopTitleFlash();
  }
}

function ensureChimeReminderRunning() {
  if (_chimeReminderInterval) return;
  _chimeReminderInterval = setInterval(() => {
    if (_activeAlertOrders.size > 0 && isSoundEnabled()) {
      playNewOrderChime(true);
    } else if (_activeAlertOrders.size === 0) {
      stopChimeReminder();
    }
  }, 15000);
}

function stopChimeReminder() {
  if (_chimeReminderInterval) {
    clearInterval(_chimeReminderInterval);
    _chimeReminderInterval = null;
  }
}

function startTitleFlash() {
  if (_titleFlashInterval) return;
  let toggle = false;
  _titleFlashInterval = setInterval(() => {
    if (_activeAlertOrders.size === 0) {
      stopTitleFlash();
      return;
    }
    const first = [..._activeAlertOrders.values()][0];
    toggle = !toggle;
    document.title = toggle
      ? `(${_activeAlertOrders.size}) NUEVO PEDIDO — Shiny Skin`
      : `${first.numero_pedido} · ${formatCurrency(first.total)}`;
  }, 1100);
}

function stopTitleFlash() {
  if (_titleFlashInterval) {
    clearInterval(_titleFlashInterval);
    _titleFlashInterval = null;
  }
  document.title = _originalDocTitle;
}

// =========================================================================
// MOTOR PWA + WEB PUSH NATIVO (ANDROID / IPHONE / ESCRITORIO + RECORDATORIOS)
// =========================================================================
let _siscoSwReg = null;
let _siscoDeferredInstallPrompt = null;
let _siscoPushInitDone = false;
let _siscoPushState = {
  loaded: false,
  browserSupported: false,
  secureContext: false,
  serverSupported: false,
  vapidPublicKey: null,
  subscribed: false,
  endpoint: '',
  totalDevices: 0,
  myDevices: [],
  lastErrorHelp: '',
  reminderConfig: { enabled: true, interval_minutes: 10, max_reminders: 12 },
};

window.addEventListener('beforeinstallprompt', (ev) => {
  ev.preventDefault();
  _siscoDeferredInstallPrompt = ev;
  renderMobilePushPromptBar();
});

window.addEventListener('appinstalled', () => {
  _siscoDeferredInstallPrompt = null;
  renderMobilePushPromptBar();
  showToast('¡App SISCO instalada en tu dispositivo!', 'success');
});

function _urlBase64ToUint8Array(base64String) {
  const padding = '='.repeat((4 - (base64String.length % 4)) % 4);
  const base64 = (base64String + padding).replace(/-/g, '+').replace(/_/g, '/');
  const raw = atob(base64);
  const out = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i);
  return out;
}

function _isRunningStandalonePwa() {
  return (window.matchMedia && window.matchMedia('(display-mode: standalone)').matches)
    || window.navigator.standalone === true;
}

async function initSiscoWebPush() {
  if (_siscoPushInitDone) {
    renderMobilePushPromptBar();
    return;
  }
  _siscoPushInitDone = true;

  _siscoPushState.secureContext = Boolean(window.isSecureContext);
  _siscoPushState.browserSupported = Boolean(
    window.isSecureContext
    && 'serviceWorker' in navigator
    && 'PushManager' in window
    && typeof Notification !== 'undefined'
  );

  if (_siscoPushState.browserSupported) {
    try {
      _siscoSwReg = await navigator.serviceWorker.register('/sw.js', { scope: '/' });
      navigator.serviceWorker.addEventListener('message', (ev) => {
        if (ev.data && ev.data.type === 'SISCO_PUSH_RECEIVED') {
          pollOrderAlerts({ initial: false });
          refreshAdminNotifications();
        }
      });
    } catch {
      _siscoSwReg = null;
    }
  }

  await refreshSiscoPushState(true);
  renderMobilePushPromptBar();
}

async function refreshSiscoPushState(autoResync = false) {
  try {
    const cfg = await api.push.config();
    _siscoPushState.serverSupported = Boolean(cfg && cfg.supported && cfg.vapid_public_key);
    _siscoPushState.vapidPublicKey = cfg?.vapid_public_key || null;
    _siscoPushState.totalDevices = Number(cfg?.total_active_devices || 0);
    _siscoPushState.myDevices = Array.isArray(cfg?.my_devices) ? cfg.my_devices : [];
    if (cfg && cfg.reminder_config) {
      _siscoPushState.reminderConfig = cfg.reminder_config;
    }
  } catch {
    _siscoPushState.serverSupported = false;
  }

  _siscoPushState.subscribed = false;
  _siscoPushState.endpoint = '';
  if (_siscoPushState.browserSupported) {
    try {
      const reg = _siscoSwReg || await navigator.serviceWorker.ready;
      _siscoSwReg = reg;
      const sub = await reg.pushManager.getSubscription();
      if (sub && sub.endpoint) {
        _siscoPushState.endpoint = sub.endpoint;
        const knownOnServer = _siscoPushState.myDevices.some(d => d.endpoint === sub.endpoint && d.activo !== false);
        if (knownOnServer) {
          _siscoPushState.subscribed = true;
        } else if (autoResync && _siscoPushState.serverSupported && Notification.permission === 'granted') {
          // Resincronizar silenciosamente si el navegador ya tenía suscripción pero el servidor no
          try {
            await api.push.subscribe({ subscription: sub.toJSON() });
            _siscoPushState.subscribed = true;
            _siscoPushState.totalDevices = Math.max(1, _siscoPushState.totalDevices);
          } catch {}
        }
      }
    } catch {}
  }
  _siscoPushState.loaded = true;
  const sideBadge = document.getElementById('pushSidebarBadge');
  if (sideBadge) {
    sideBadge.style.display = _siscoPushState.subscribed ? 'inline-flex' : 'none';
  }
  renderMobilePushPromptBar();
  return _siscoPushState;
}

function dismissMobilePushPromptBar() {
  try { sessionStorage.setItem('sisco_push_bar_dismissed', '1'); } catch {}
  const bar = document.getElementById('siscoPushPromptBar');
  if (bar) bar.style.display = 'none';
}

function renderMobilePushPromptBar() {
  const bar = document.getElementById('siscoPushPromptBar');
  if (!bar) return;
  let dismissed = false;
  try { dismissed = sessionStorage.getItem('sisco_push_bar_dismissed') === '1'; } catch {}

  const needsPush = _siscoPushState.loaded
    && _siscoPushState.browserSupported
    && _siscoPushState.serverSupported
    && !_siscoPushState.subscribed
    && Notification.permission !== 'denied';
  const canInstall = Boolean(_siscoDeferredInstallPrompt) && !_isRunningStandalonePwa();

  if (dismissed || (!needsPush && !canInstall)) {
    bar.style.display = 'none';
    bar.innerHTML = '';
    return;
  }

  bar.style.display = 'flex';
  bar.style.cssText = 'display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;padding:10px 18px;background:linear-gradient(90deg,rgba(37,99,153,0.28),rgba(16,185,129,0.2));border-bottom:1px solid rgba(125,211,252,0.28);font-size:0.82rem;color:#e2f1ff;';
  bar.innerHTML = `
    <div style="display:flex;align-items:center;gap:9px;min-width:0;">
      <span style="display:inline-flex;color:#7dd3fc;">${uiIcon('bell', 16)}</span>
      <span>
        ${needsPush
          ? '<strong>Alertas al celular:</strong> Activa las notificaciones push para que te avise con pantalla bloqueada cuando entre un pedido pendiente.'
          : '<strong>Instala SISCO como App</strong> en tu celular para abrir tus pedidos en 1 toque.'}
      </span>
    </div>
    <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
      ${needsPush ? `<button type="button" class="btn-admin-primary" style="padding:6px 13px;font-size:0.78rem;" onclick="enableMobilePushNotifications()">Activar en este celular</button>` : ''}
      ${canInstall ? `<button type="button" class="btn-admin-secondary" style="padding:6px 12px;font-size:0.78rem;" onclick="promptInstallSiscoApp()">Instalar App</button>` : ''}
      <button type="button" onclick="dismissMobilePushPromptBar()" title="Ocultar por ahora" style="border:none;background:transparent;color:rgba(255,255,255,0.65);cursor:pointer;font-size:0.95rem;padding:2px 6px;">✕</button>
    </div>
  `;
}

async function _diagnosePushServiceError(err) {
  const raw = String(err?.message || err || '');
  const ua = navigator.userAgent || '';
  let isBrave = false;
  try { isBrave = Boolean(navigator.brave && await navigator.brave.isBrave()); } catch {}
  const isInApp = /FBAN|FBAV|Instagram|WhatsApp|Line\/|MicroMessenger/i.test(ua);

  if (isBrave) {
    return 'Estás usando Brave, que bloquea el servicio Push de Google por defecto. Ábrelo en Google Chrome o activa en Brave: Configuración → Privacidad → "Usar servicios de Google para mensajería push".';
  }
  if (isInApp) {
    return 'Abriste el enlace dentro del navegador de WhatsApp/Instagram. Toca el menú (⋮) → "Abrir en Chrome" y vuelve a activar las alertas ahí.';
  }
  if (/push service error|registration failed/i.test(raw)) {
    return 'El navegador no pudo conectarse al servicio Push de Android (FCM). Verifica: 1) No estar en modo Incógnito, 2) Usar Google Chrome (no Brave/Opera/navegador interno), 3) Desactivar VPN o bloqueadores de DNS (AdGuard/NextDNS) y verificar que Servicios de Google Play esté actualizado.';
  }
  return raw || 'No se pudieron activar las notificaciones push en este dispositivo.';
}

async function enableMobilePushNotifications() {
  _siscoPushState.lastErrorHelp = '';
  if (!window.isSecureContext) {
    showToast('Las notificaciones push requieren abrir la web en HTTPS (ej. tu link de Render).', 'error');
    return;
  }
  if (!('serviceWorker' in navigator) || !('PushManager' in window) || typeof Notification === 'undefined') {
    showToast('Este navegador no soporta Web Push. Abre el panel en Google Chrome en Android.', 'error');
    return;
  }

  try {
    const perm = await Notification.requestPermission();
    if (perm !== 'granted') {
      showToast('Permiso de notificaciones bloqueado. Actívalo en los ajustes del navegador para este sitio.', 'error');
      await refreshSiscoPushState(false);
      if (document.getElementById('siscoConnModal')?.classList.contains('active')) openRealtimeConfigModal();
      return;
    }

    await refreshSiscoPushState(false);
    if (!_siscoPushState.serverSupported || !_siscoPushState.vapidPublicKey) {
      showToast('El servidor aún no tiene Web Push habilitado (verifica que pywebpush esté instalado).', 'error');
      return;
    }

    // Asegurar registro y esperar a que el Service Worker esté 100% ACTIVO antes de suscribir
    await navigator.serviceWorker.register('/sw.js', { scope: '/' });
    const reg = await navigator.serviceWorker.ready;
    _siscoSwReg = reg;

    const appServerKey = _urlBase64ToUint8Array(_siscoPushState.vapidPublicKey);
    if (appServerKey.length !== 65 || appServerKey[0] !== 4) {
      throw new Error('La llave pública VAPID del servidor tiene formato inválido.');
    }

    let sub = await reg.pushManager.getSubscription();
    if (sub) {
      const existingKeyBuf = sub.options && sub.options.applicationServerKey;
      let keysMatch = true;
      if (existingKeyBuf) {
        const curBytes = new Uint8Array(existingKeyBuf);
        keysMatch = curBytes.length === appServerKey.length && curBytes.every((b, idx) => b === appServerKey[idx]);
      }
      if (!keysMatch) {
        try { await sub.unsubscribe(); } catch {}
        sub = null;
      } else {
        try {
          await api.push.subscribe({ subscription: sub.toJSON() });
        } catch {
          try { await sub.unsubscribe(); } catch {}
          sub = null;
        }
      }
    }

    if (!sub) {
      try {
        sub = await reg.pushManager.subscribe({
          userVisibleOnly: true,
          applicationServerKey: appServerKey,
        });
      } catch (firstErr) {
        // Reintento único automático si el servicio FCM tuvo un fallo transitorio o registro previo corrupto
        if (/push service error|registration failed/i.test(String(firstErr?.message || ''))) {
          try {
            const stale = await reg.pushManager.getSubscription();
            if (stale) await stale.unsubscribe();
          } catch {}
          await new Promise(r => setTimeout(r, 700));
          sub = await reg.pushManager.subscribe({
            userVisibleOnly: true,
            applicationServerKey: appServerKey,
          });
        } else {
          throw firstErr;
        }
      }
      await api.push.subscribe({ subscription: sub.toJSON() });
    }

    _siscoPushState.lastErrorHelp = '';
    await refreshSiscoPushState(false);
    showToast('¡Listo! Este celular recibirá alertas de pedidos pendientes incluso con pantalla bloqueada.', 'success');
    if (document.getElementById('siscoConnModal')?.classList.contains('active')) {
      openRealtimeConfigModal();
    }
  } catch (err) {
    const helpMsg = await _diagnosePushServiceError(err);
    _siscoPushState.lastErrorHelp = helpMsg;
    showToast(helpMsg, 'error');
    if (document.getElementById('siscoConnModal')?.classList.contains('active')) {
      openRealtimeConfigModal();
    }
  }
}

async function disableMobilePushNotifications() {
  try {
    const reg = _siscoSwReg || (await navigator.serviceWorker.getRegistration('/'));
    const sub = reg ? await reg.pushManager.getSubscription() : null;
    const ep = sub?.endpoint || _siscoPushState.endpoint;
    if (sub) {
      try { await sub.unsubscribe(); } catch {}
    }
    if (ep) {
      await api.push.unsubscribe({ endpoint: ep });
    }
    await refreshSiscoPushState(false);
    showToast('Notificaciones push desactivadas en este dispositivo.', 'info');
    if (document.getElementById('siscoConnModal')?.classList.contains('active')) {
      openRealtimeConfigModal();
    }
  } catch (err) {
    showToast(err?.message || 'No se pudo desactivar el push en este dispositivo.', 'error');
  }
}

async function sendTestMobilePush() {
  try {
    const res = await api.push.test(_siscoPushState.endpoint ? { endpoint: _siscoPushState.endpoint } : {});
    showToast(res.message || 'Notificación push de prueba enviada. Revisa tu celular.', 'success');
  } catch (err) {
    showToast(err?.message || 'No se pudo enviar el push de prueba.', 'error');
  }
}

async function savePushReminderSettings() {
  const enabled = Boolean(document.getElementById('chkPushRemEnabled')?.checked);
  const interval_minutes = parseInt(document.getElementById('selPushRemInterval')?.value || '10', 10) || 10;
  const max_reminders = parseInt(document.getElementById('selPushRemMax')?.value || '12', 10) || 12;
  try {
    const res = await api.push.updateReminderConfig({ enabled, interval_minutes, max_reminders });
    if (res && res.reminder_config) _siscoPushState.reminderConfig = res.reminder_config;
    showToast(
      enabled
        ? `Recordatorios activos cada ${interval_minutes} min mientras haya pedidos pendientes.`
        : 'Recordatorios periódicos pausados (seguirás recibiendo el aviso inicial al instante).',
      'success'
    );
  } catch (err) {
    showToast(err?.message || 'No se pudo guardar la configuración de recordatorios.', 'error');
  }
}

async function promptInstallSiscoApp() {
  if (_siscoDeferredInstallPrompt) {
    _siscoDeferredInstallPrompt.prompt();
    try { await _siscoDeferredInstallPrompt.userChoice; } catch {}
    _siscoDeferredInstallPrompt = null;
    renderMobilePushPromptBar();
    return;
  }
  showToast('En Android Chrome: toca el menú ⋮ arriba a la derecha → "Agregar a pantalla de inicio" / "Instalar app".', 'info');
}

function sendDesktopOrderNotification(order) {
  if (typeof Notification === 'undefined' || Notification.permission !== 'granted') return;
  const itemsTxt = (order.items || []).map(i => `${i.cantidad}x ${i.nombre_producto}`).join(', ');
  const title = `Nuevo Pedido ${order.numero_pedido} (${formatCurrency(order.total)})`;
  const opts = {
    body: `${order.nombre_cliente} · ${order.metodo_entrega === 'retiro' ? 'Retiro en tienda' : 'Domicilio'}\n${itemsTxt}`,
    icon: '/img/icon-192.png',
    badge: '/img/badge-96.png',
    tag: `sisco-order-${order.id}`,
    renotify: true,
    requireInteraction: true,
    vibrate: [240, 100, 240],
    data: { url: `/admin/pedidos.html?highlight=${order.id}`, order_id: order.id },
  };
  if (_siscoSwReg && typeof _siscoSwReg.showNotification === 'function') {
    _siscoSwReg.showNotification(title, opts).catch(() => {});
    return;
  }
  try {
    const n = new Notification(title, opts);
    n.onclick = () => {
      window.focus();
      if (!String(order.id).startsWith('test_')) {
        window.location.href = `pedidos.html?highlight=${order.id}`;
      }
      n.close();
    };
  } catch {}
}

async function requestDesktopNotifPermission() {
  if (_siscoPushState.browserSupported && _siscoPushState.serverSupported) {
    await enableMobilePushNotifications();
    return;
  }
  if (typeof Notification === 'undefined') {
    showToast('Este navegador no soporta notificaciones de escritorio.', 'error');
    return;
  }
  const perm = await Notification.requestPermission();
  if (perm === 'granted') {
    showToast('Notificaciones de escritorio activadas. Recibirás avisos incluso en otras pestañas.', 'success');
  } else {
    showToast('Permiso de notificaciones denegado en el navegador.', 'error');
  }
  openRealtimeConfigModal();
}

function triggerTestOrderAlert() {
  unlockSiscoAudio();
  const fakeOrder = {
    id: `test_${Date.now()}`,
    numero_pedido: 'SS-PRUEBA',
    nombre_cliente: 'Clienta de Prueba (Celular)',
    telefono_cliente: '8888-0000',
    canal: 'web',
    metodo_entrega: 'domicilio',
    direccion_entrega: 'Altamira, Managua (Prueba de alerta en vivo)',
    metodo_pago: 'efectivo_entrega',
    monto_pago_cliente: 1500,
    cambio_entregar: 180,
    estado: 'pendiente',
    total: 1320,
    fecha: new Date().toISOString(),
    items: [
      { cantidad: 1, nombre_producto: 'ANUA Heartleaf 77% Soothing Serum', subtotal: 720 },
      { cantidad: 1, nombre_producto: 'Purito Daily Go-To Sunscreen SPF50+', subtotal: 600 }
    ]
  };
  handleIncomingOrder(fakeOrder, { isTest: true });
}

// ---- Modal de Estado del Servidor y Configuración Multi-Dispositivo ----
async function openRealtimeConfigModal() {
  let modal = document.getElementById('siscoConnModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'siscoConnModal';
    modal.className = 'modal-overlay';
    modal.onclick = (e) => { if (e.target === modal) modal.classList.remove('active'); };
    document.body.appendChild(modal);
  }

  if (window.SISCO_MODE === 'server') {
    await refreshSiscoPushState(false);
  }

  const isLive = window.SISCO_MODE === 'server';
  const dbEngine = window.SISCO_SERVER_INFO?.database || (isLive ? 'sqlite' : 'localStorage');
  const savedRemoteUrl = localStorage.getItem('sisco_api_server_url') || '';
  const notifPerm = typeof Notification !== 'undefined' ? Notification.permission : 'unsupported';
  const ps = _siscoPushState;
  const remCfg = ps.reminderConfig || { enabled: true, interval_minutes: 10, max_reminders: 12 };
  const isStandalone = _isRunningStandalonePwa();

  let pushStatusHtml = '';
  if (!window.isSecureContext) {
    pushStatusHtml = `<div style="font-size:0.78rem;color:#fcd34d;">Las notificaciones push con pantalla bloqueada solo funcionan cuando abres la web en <strong>HTTPS</strong> (tu enlace de Render) o <code>localhost</code>.</div>`;
  } else if (!ps.browserSupported) {
    pushStatusHtml = `<div style="font-size:0.78rem;color:#fcd34d;">Este navegador no soporta Web Push. Ábrelo en <strong>Chrome (Android)</strong> para activarlas.</div>`;
  } else if (!ps.serverSupported) {
    pushStatusHtml = `<div style="font-size:0.78rem;color:#fcd34d;">Web Push se habilitará automáticamente al desplegar la actualización en Render (requiere <code>pywebpush</code>).</div>`;
  } else if (ps.subscribed) {
    pushStatusHtml = `
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;margin-bottom:10px;">
        <span class="badge badge-success" style="padding:6px 11px;">PUSH ACTIVO EN ESTE DISPOSITIVO</span>
        <span style="font-size:0.76rem;color:rgba(188,210,233,0.8);">${ps.totalDevices} dispositivo${ps.totalDevices !== 1 ? 's' : ''} conectado${ps.totalDevices !== 1 ? 's' : ''}</span>
      </div>
      <div style="font-size:0.78rem;color:rgba(255,255,255,0.82);margin-bottom:10px;line-height:1.5;">
        Recibirás notificación en la barra del celular apenas entre un pedido pendiente y recordatorios mientras siga sin confirmar, <strong>incluso con el navegador cerrado</strong>.
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button type="button" class="btn-admin-primary" onclick="sendTestMobilePush()">${uiIcon('bell', 14)} Enviar Push de Prueba al Celular</button>
        ${!isStandalone ? `<button type="button" class="btn-admin-secondary" onclick="promptInstallSiscoApp()">Instalar como App</button>` : ''}
        <button type="button" class="btn-admin-secondary" style="color:#fca5a5;" onclick="disableMobilePushNotifications()">Desactivar aquí</button>
      </div>`;
  } else {
    pushStatusHtml = `
      <div style="font-size:0.78rem;color:rgba(255,255,255,0.82);margin-bottom:10px;line-height:1.5;">
        Actívalo en tu celular Android para recibir notificaciones como una app normal (sonido + vibración en pantalla bloqueada) cada vez que haya un pedido pendiente.${notifPerm === 'denied' ? '<br><strong style="color:#fca5a5;">El permiso está bloqueado en Chrome:</strong> toca el candado junto a la URL → Permisos → Notificaciones → Permitir.' : ''}
      </div>
      ${ps.lastErrorHelp ? `<div style="margin-bottom:10px;padding:9px 11px;border-radius:9px;background:rgba(239,68,68,0.14);border:1px solid rgba(248,113,113,0.4);font-size:0.76rem;color:#fecaca;line-height:1.45;">${escapeHtml(ps.lastErrorHelp)}</div>` : ''}
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button type="button" class="btn-admin-primary" onclick="enableMobilePushNotifications()">${uiIcon('bell', 14)} Activar Notificaciones Push en este Celular</button>
        ${!isStandalone ? `<button type="button" class="btn-admin-secondary" onclick="promptInstallSiscoApp()">Instalar App en Android</button>` : ''}
      </div>`;
  }

  modal.innerHTML = `
    <div class="admin-modal" style="max-width:600px;">
      <div class="modal-header">
        <div class="modal-title">Notificaciones al Celular y Estado en Vivo</div>
        <button class="modal-close" onclick="document.getElementById('siscoConnModal').classList.remove('active')">✕</button>
      </div>

      <div style="padding:14px 16px;border-radius:12px;margin-bottom:14px;background:${isLive ? 'rgba(16,185,129,0.12)' : 'rgba(245,158,11,0.12)'};border:1px solid ${isLive ? 'rgba(52,211,153,0.4)' : 'rgba(251,191,36,0.45)'};">
        <div style="font-weight:800;font-size:0.93rem;color:${isLive ? '#6ee7b7' : '#fcd34d'};margin-bottom:4px;">
          ${isLive ? 'Conectado al Servidor Real SISCO (Multi-Dispositivo Activo)' : 'Modo Demo Local (Solo este navegador)'}
        </div>
        <div style="font-size:0.79rem;color:rgba(255,255,255,0.78);line-height:1.5;">
          ${isLive
            ? `Base de datos: <strong>${escapeHtml(dbEngine.toUpperCase())}</strong> · Canal en vivo: <strong>${_sseConnected ? 'SSE Tiempo Real' : 'Sync automático cada 5s'}</strong>`
            : `Actualmente estás en modo local sin backend conectado. Despliega en Render o ejecuta <code>iniciar_servidor.bat</code>.`}
        </div>
      </div>

      ${isLive ? `
      <div style="padding:14px 16px;border-radius:12px;margin-bottom:14px;background:rgba(56,189,248,0.08);border:1px solid rgba(125,211,252,0.3);">
        <div style="font-weight:800;font-size:0.9rem;color:#7dd3fc;margin-bottom:8px;display:flex;align-items:center;gap:7px;">
          ${uiIcon('bell', 15)} Notificaciones Push al Celular (como App)
        </div>
        ${pushStatusHtml}
      </div>` : ''}

      ${isLive && window.IS_ADMIN ? `
      <div style="padding:14px 16px;border-radius:12px;margin-bottom:14px;background:rgba(255,255,255,0.04);border:1px solid var(--admin-border);">
        <div style="font-weight:800;font-size:0.86rem;color:#e2f1ff;margin-bottom:8px;">Recordatorios Automáticos de Pedidos Pendientes</div>
        <label style="display:flex;align-items:center;gap:8px;font-size:0.8rem;color:rgba(255,255,255,0.88);cursor:pointer;margin-bottom:10px;">
          <input type="checkbox" id="chkPushRemEnabled" ${remCfg.enabled ? 'checked' : ''} />
          Seguir enviando recordatorio push mientras un pedido siga en estado <strong>Pendiente</strong>
        </label>
        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
          <select id="selPushRemInterval" class="admin-form-control" style="width:auto;padding:7px 10px;font-size:0.8rem;">
            ${[5, 10, 15, 20, 30].map(m => `<option value="${m}" ${Number(remCfg.interval_minutes) === m ? 'selected' : ''}>Cada ${m} minutos</option>`).join('')}
          </select>
          <select id="selPushRemMax" class="admin-form-control" style="width:auto;padding:7px 10px;font-size:0.8rem;">
            ${[6, 12, 18, 24].map(n => `<option value="${n}" ${Number(remCfg.max_reminders) === n ? 'selected' : ''}>Máx. ${n} recordatorios</option>`).join('')}
          </select>
          <button type="button" class="btn-admin-secondary" onclick="savePushReminderSettings()" style="padding:7px 13px;font-size:0.8rem;">Guardar</button>
        </div>
      </div>` : ''}

      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:16px;">
        <button type="button" class="btn-admin-secondary" onclick="triggerTestOrderAlert()">${uiIcon('volume', 14)} Probar Alerta + Sonido en Pantalla</button>
      </div>

      ${window.IS_ADMIN ? `
      <div style="padding:14px;background:rgba(255,255,255,0.04);border:1px solid var(--admin-border);border-radius:12px;margin-bottom:16px;">
        <div class="admin-form-label" style="margin-bottom:6px;">Conectar URL de Servidor Backend (opcional, útil para GitHub Pages)</div>
        <div style="font-size:0.75rem;color:rgba(188,210,233,0.68);margin-bottom:8px;">
          Si abres el panel desde GitHub Pages pero tu servidor Python está en Render o en tu red local, ingresa la URL del servidor (ej: <code>https://sisco-shinyskin.onrender.com</code>):
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <input type="url" id="remoteApiUrlInput" class="admin-form-control" style="flex:1;" placeholder="https://sisco-shinyskin.onrender.com" value="${escapeHtml(savedRemoteUrl)}" />
          <button type="button" class="btn-admin-primary" onclick="saveRemoteApiUrl()">Guardar</button>
          ${savedRemoteUrl ? `<button type="button" class="btn-admin-secondary" onclick="clearRemoteApiUrl()">Restablecer</button>` : ''}
        </div>
      </div>` : ''}

      <div style="display:flex;justify-content:flex-end;">
        <button type="button" class="btn-admin-secondary" onclick="document.getElementById('siscoConnModal').classList.remove('active')">Cerrar</button>
      </div>
    </div>`;
  modal.classList.add('active');
}

function saveRemoteApiUrl() {
  const val = (document.getElementById('remoteApiUrlInput')?.value || '').trim().replace(/\/+$/, '').replace(/\/api$/i, '');
  if (!val || !/^https?:\/\//i.test(val)) {
    showToast('Ingresa una URL válida que comience con https:// o http://', 'error');
    return;
  }
  localStorage.setItem('sisco_api_server_url', val);
  showToast('Servidor guardado. Recargando conexión...', 'success');
  setTimeout(() => window.location.reload(), 600);
}

function clearRemoteApiUrl() {
  localStorage.removeItem('sisco_api_server_url');
  showToast('Conexión automática restablecida. Recargando...', 'info');
  setTimeout(() => window.location.reload(), 600);
}

// =========================================================================
// CENTRO DE ALERTAS Y NOTIFICACIONES (CAMPANA TOPBAR)
// =========================================================================
async function refreshAdminNotifications() {
  try {
    const [st, prods] = await Promise.all([
      api.pedidos.stats().catch(() => ({ pendientes: 0, en_camino: 0 })),
      fetchProductos().catch(() => [])
    ]);

    const pendingCount = Number(st?.pendientes || 0);
    ['pendingBadge', 'mobilePendingBadge'].forEach(bid => {
      const badge = document.getElementById(bid);
      if (!badge) return;
      if (pendingCount > 0) {
        badge.textContent = pendingCount;
        badge.style.display = 'inline-flex';
        badge.classList.add('urgent');
      } else {
        badge.style.display = 'none';
        badge.classList.remove('urgent');
      }
    });

    const lowStock = (prods || []).filter(p =>
      p.activo !== false && (p.stock_critico || p.alerta_stock || Number(p.stock || 0) <= Number(p.stock_minimo ?? 5))
    );
    const expiring = (prods || []).filter(p =>
      p.activo !== false && (p.por_vencer || p.vencido || (p.dias_para_vencer !== null && p.dias_para_vencer !== undefined && p.dias_para_vencer <= 60))
    );
    const totalAlerts = pendingCount + lowStock.length + expiring.length;

    window._SISCO_NOTIFS = {
      ...(window._SISCO_NOTIFS || {}),
      pendingCount,
      enCaminoCount: Number(st?.en_camino || 0),
      lowStock,
      expiring,
      totalAlerts
    };

    const notifBadge = document.getElementById('adminNotifBadge');
    if (notifBadge) {
      if (totalAlerts > 0) {
        notifBadge.textContent = totalAlerts;
        notifBadge.style.display = 'inline-block';
      } else {
        notifBadge.style.display = 'none';
      }
    }
    const bellBtn = document.getElementById('adminNotifBtn');
    if (bellBtn) bellBtn.classList.toggle('has-urgent', pendingCount > 0);
  } catch {}
}

async function openNotificationsModal() {
  await refreshAdminNotifications();
  const data = window._SISCO_NOTIFS || { pendingCount: 0, enCaminoCount: 0, lowStock: [], expiring: [], totalAlerts: 0 };

  let modal = document.getElementById('siscoNotifModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'siscoNotifModal';
    modal.className = 'modal-overlay';
    modal.onclick = (e) => { if (e.target === modal) modal.classList.remove('active'); };
    document.body.appendChild(modal);
  }

  const lowStockHtml = data.lowStock.length
    ? data.lowStock.map(p => `
      <div class="flex-between" style="padding:10px 12px;background:rgba(248,113,113,0.08);border:1px solid rgba(248,113,113,0.22);border-radius:10px;margin-bottom:8px;gap:8px;flex-wrap:wrap;">
        <div>
          <div style="font-weight:700;font-size:0.84rem;color:#fca5a5;">${escapeHtml(p.nombre)}</div>
          <div style="font-size:0.75rem;color:rgba(188,210,233,0.7);">Stock disponible: <strong>${p.stock ?? 0} uds.</strong> (Tienda: ${p.stock_fisico ?? p.stock} / Casa: ${p.stock_online ?? 0})</div>
        </div>
        ${window.IS_ADMIN ? `<a href="inventario.html" class="btn-table btn-table-edit" style="text-decoration:none;">Reabastecer</a>` : `<span class="badge badge-danger">Avisar a Admin</span>`}
      </div>`).join('')
    : `<div style="font-size:0.82rem;color:#34d399;padding:8px 0;">Ningún producto en stock crítico.</div>`;

  const expiringHtml = data.expiring.length
    ? data.expiring.map(p => `
      <div class="flex-between" style="padding:10px 12px;background:rgba(251,191,36,0.08);border:1px solid rgba(251,191,36,0.24);border-radius:10px;margin-bottom:8px;gap:8px;flex-wrap:wrap;">
        <div>
          <div style="font-weight:700;font-size:0.84rem;color:#fcd34d;">${escapeHtml(p.nombre)}</div>
          <div style="font-size:0.75rem;color:rgba(188,210,233,0.7);">Vencimiento: <strong>${escapeHtml(p.fecha_vencimiento || '—')}</strong> (${p.vencido ? 'VENCIDO' : `Faltan ${p.dias_para_vencer}d`})</div>
        </div>
        ${window.IS_ADMIN ? `<a href="productos.html" class="btn-table btn-table-view" style="text-decoration:none;">Ver Lote</a>` : ''}
      </div>`).join('')
    : `<div style="font-size:0.82rem;color:#34d399;padding:8px 0;">Sin lotes próximos a vencer (≤ 60 días).</div>`;

  modal.innerHTML = `
    <div class="admin-modal" style="max-width:560px;">
      <div class="modal-header">
        <div class="modal-title">Centro de Alertas Operativas SISCO (${data.totalAlerts})</div>
        <button class="modal-close" onclick="document.getElementById('siscoNotifModal').classList.remove('active')">✕</button>
      </div>

      <div style="margin-bottom:16px;">
        <div style="font-size:0.76rem;text-transform:uppercase;letter-spacing:0.06em;color:rgba(188,210,233,0.6);font-weight:700;margin-bottom:8px;">Pedidos Omnicanal</div>
        <div class="flex-between" style="padding:12px 14px;background:${data.pendingCount > 0 ? 'rgba(245,158,11,0.14)' : 'rgba(56,189,248,0.08)'};border:1px solid ${data.pendingCount > 0 ? 'rgba(251,191,36,0.45)' : 'rgba(56,189,248,0.22)'};border-radius:10px;gap:10px;">
          <div>
            <div style="font-weight:700;font-size:0.88rem;color:#e2f1ff;">
              ${data.pendingCount > 0 ? `Tienes ${data.pendingCount} pedido(s) pendiente(s) de atención` : 'Todos los pedidos están atendidos'}
            </div>
            <div style="font-size:0.76rem;color:rgba(188,210,233,0.7);margin-top:2px;">
              Pedidos en ruta con motorizado: <strong>${data.enCaminoCount}</strong>
            </div>
          </div>
          <a href="pedidos.html" class="btn-admin-primary" style="text-decoration:none;padding:7px 14px;font-size:0.8rem;white-space:nowrap;">Ir a Pedidos</a>
        </div>
      </div>

      <div style="margin-bottom:16px;">
        <div style="font-size:0.76rem;text-transform:uppercase;letter-spacing:0.06em;color:rgba(188,210,233,0.6);font-weight:700;margin-bottom:8px;">Alertas de Stock Crítico (${data.lowStock.length})</div>
        ${lowStockHtml}
      </div>

      <div style="margin-bottom:18px;">
        <div style="font-size:0.76rem;text-transform:uppercase;letter-spacing:0.06em;color:rgba(188,210,233,0.6);font-weight:700;margin-bottom:8px;">Control de Vencimientos Cosméticos (${data.expiring.length})</div>
        ${expiringHtml}
      </div>

      <div class="flex-between" style="flex-wrap:wrap;gap:8px;">
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button type="button" class="btn-admin-primary" onclick="document.getElementById('siscoNotifModal').classList.remove('active');openRealtimeConfigModal();">${uiIcon('bell', 14)} Alertas al Celular</button>
          <button type="button" class="btn-admin-secondary" onclick="document.getElementById('siscoNotifModal').classList.remove('active');triggerTestOrderAlert();">${uiIcon('volume', 14)} Probar Sonido</button>
        </div>
        <button type="button" class="btn-admin-secondary" onclick="document.getElementById('siscoNotifModal').classList.remove('active')">Cerrar</button>
      </div>
    </div>
  `;
  modal.classList.add('active');
}

// =========================================================================
// EXPORTADOR UNIVERSAL EXCEL / CSV (con soporte UTF-8 BOM para tildes y C$)
// =========================================================================
function downloadCSVFile(filename, headers, rows) {
  const escapeCSV = (val) => {
    const str = String(val ?? '').replace(/\r?\n/g, ' ').trim();
    if (str.includes(',') || str.includes('"') || str.includes(';')) {
      return `"${str.replace(/"/g, '""')}"`;
    }
    return str;
  };
  const csvContent = '\uFEFF' + [
    headers.map(escapeCSV).join(','),
    ...rows.map(r => r.map(escapeCSV).join(','))
  ].join('\r\n');

  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
  const link = document.createElement('a');
  link.href = URL.createObjectURL(blob);
  link.download = filename.endsWith('.csv') ? filename : `${filename}.csv`;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  showToast(`Archivo ${link.download} descargado para Excel`, 'success');
}

// =========================================================================
// MODAL DE RESPALDO Y RESTAURACIÓN DE BASE DE DATOS REAL (NFR-0016)
// =========================================================================
async function openBackupModal() {
  if (!window.IS_ADMIN) {
    showToast('Esta función es exclusiva de Administración.', 'error');
    return;
  }
  let modal = document.getElementById('siscoBackupModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'siscoBackupModal';
    modal.className = 'modal-overlay';
    modal.onclick = (e) => { if (e.target === modal) modal.classList.remove('active'); };
    document.body.appendChild(modal);
  }

  modal.innerHTML = `<div class="admin-modal" style="max-width:560px;text-align:center;padding:36px;">Consultando estadísticas reales de la base de datos...</div>`;
  modal.classList.add('active');

  let stats = { productos: 0, pedidos: 0, facturas: 0, clientes: 0, source: 'servidor' };
  try {
    const snap = await api.dashboard.backup();
    stats = {
      productos: (snap.productos || []).length,
      pedidos: (snap.pedidos || []).length,
      facturas: (snap.facturas || []).length,
      clientes: (snap.clientes || []).length,
      source: snap.source === 'server_database' ? 'Base de Datos del Servidor' : 'Almacenamiento Local'
    };
  } catch {
    const db = typeof getLocalDB === 'function' ? getLocalDB() : {};
    stats = {
      productos: (db.productos || []).length,
      pedidos: (db.pedidos || []).length,
      facturas: (db.facturas || []).length,
      clientes: (db.clientes || []).length,
      source: 'Almacenamiento Local'
    };
  }

  const isLocal = window.SISCO_MODE !== 'server';

  modal.innerHTML = `
    <div class="admin-modal" style="max-width:560px;">
      <div class="modal-header">
        <div class="modal-title">Respaldo y Restauración de Base de Datos (NFR-0016)</div>
        <button class="modal-close" onclick="document.getElementById('siscoBackupModal').classList.remove('active')">✕</button>
      </div>
      <p style="font-size:0.84rem;color:rgba(188,210,233,0.75);line-height:1.6;margin-bottom:14px;">
        Origen activo: <strong style="color:#34d399;">${escapeHtml(stats.source)}</strong>. Exporta una copia íntegra de catálogo, inventario dual, pedidos, facturas, clientes y gastos, o restaura un respaldo previo.
      </p>

      <div style="background:rgba(188,210,233,0.06);border:1px solid var(--admin-border);border-radius:12px;padding:14px;margin-bottom:18px;display:grid;grid-template-columns:repeat(auto-fit,minmax(100px,1fr));gap:10px;text-align:center;">
        <div><div style="font-size:1.2rem;font-weight:800;color:#fff;">${stats.productos}</div><div style="font-size:0.72rem;color:var(--color-brand-pastel);">Productos</div></div>
        <div><div style="font-size:1.2rem;font-weight:800;color:#34d399;">${stats.pedidos}</div><div style="font-size:0.72rem;color:var(--color-brand-pastel);">Pedidos</div></div>
        <div><div style="font-size:1.2rem;font-weight:800;color:#60a5fa;">${stats.facturas}</div><div style="font-size:0.72rem;color:var(--color-brand-pastel);">Facturas</div></div>
        <div><div style="font-size:1.2rem;font-weight:800;color:#fbbf24;">${stats.clientes}</div><div style="font-size:0.72rem;color:var(--color-brand-pastel);">Clientes</div></div>
      </div>

      <div style="display:flex;flex-direction:column;gap:12px;">
        <div style="background:rgba(255,255,255,0.03);border:1px solid var(--admin-border);border-radius:12px;padding:14px;display:flex;align-items:center;justify-content:space-between;gap:12px;">
          <div>
            <div style="font-weight:700;font-size:0.9rem;color:#fff;">1. Exportar Copia de Seguridad (JSON)</div>
            <div style="font-size:0.76rem;color:rgba(255,255,255,0.5);">Descarga todos los registros reales actuales en un archivo portable.</div>
          </div>
          <button type="button" class="btn-admin-primary" onclick="exportFullBackupJSON()" style="white-space:nowrap;">${uiIcon('download', 14)} Descargar Respaldo</button>
        </div>

        <div style="background:rgba(255,255,255,0.03);border:1px solid var(--admin-border);border-radius:12px;padding:14px;display:flex;align-items:center;justify-content:space-between;gap:12px;">
          <div>
            <div style="font-weight:700;font-size:0.9rem;color:#fff;">2. Restaurar desde Archivo de Respaldo</div>
            <div style="font-size:0.76rem;color:rgba(255,255,255,0.5);">Carga un archivo .json previamente exportado.</div>
          </div>
          <label class="btn-admin-secondary" style="cursor:pointer;white-space:nowrap;margin:0;">
            Subir JSON
            <input type="file" accept=".json" style="display:none;" onchange="handleRestoreBackupFile(event)" />
          </label>
        </div>

        ${isLocal ? `
        <div style="background:rgba(248,113,113,0.06);border:1px solid rgba(248,113,113,0.25);border-radius:12px;padding:14px;display:flex;align-items:center;justify-content:space-between;gap:12px;">
          <div>
            <div style="font-weight:700;font-size:0.9rem;color:#fca5a5;">3. Restaurar Datos Limpios de Demostración Local</div>
            <div style="font-size:0.76rem;color:rgba(255,255,255,0.55);">Reinicia los datos de demostración en este navegador.</div>
          </div>
          <button type="button" class="btn-table btn-table-delete" onclick="resetFactoryDemoDB()" style="white-space:nowrap;padding:8px 14px;">Restablecer Demo</button>
        </div>` : ''}
      </div>
    </div>
  `;
}

async function exportFullBackupJSON() {
  try {
    const dbData = await api.dashboard.backup();
    const dateStr = getLocalDateYMD();
    const blob = new Blob([JSON.stringify(dbData, null, 2)], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `SISCO_ShinySkin_Backup_${dateStr}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    showToast('Copia de seguridad descargada exitosamente', 'success');
  } catch (err) {
    showToast(err.message || 'No se pudo generar el respaldo.', 'error');
  }
}

function handleRestoreBackupFile(event) {
  const file = event.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = async () => {
    try {
      const parsed = JSON.parse(reader.result);
      if (!parsed || !Array.isArray(parsed.productos)) {
        showToast('El archivo seleccionado no es un respaldo válido de SISCO.', 'error');
        return;
      }
      const res = await api.dashboard.restore(parsed);
      showToast(res.message || 'Base de datos restaurada con éxito. Recargando...', 'success');
      setTimeout(() => window.location.reload(), 800);
    } catch (err) {
      showToast(err.message || 'Error al restaurar el archivo JSON de respaldo.', 'error');
    }
  };
  reader.readAsText(file);
}

function resetFactoryDemoDB() {
  if (!confirm('¿Restablecer los datos locales de demostración en este navegador?')) return;
  localStorage.removeItem('sisco_local_db_v2');
  try { window.name = ''; } catch {}
  try { MEMORY_DB = null; } catch {}
  if (typeof createInitialLocalDB === 'function' && typeof saveLocalDB === 'function') {
    saveLocalDB(createInitialLocalDB());
  }
  showToast('Datos de demostración restablecidos correctamente', 'success');
  setTimeout(() => window.location.reload(), 600);
}

// =========================================================================
// REPORTE EJECUTIVO DE CIERRE DE CAJA Y ESTADO DE RESULTADOS (PDF IMPRIMIBLE)
// =========================================================================
async function openExecutiveReportModal() {
  if (!window.IS_ADMIN) {
    showToast('El reporte ejecutivo es exclusivo de Administración.', 'error');
    return;
  }
  let modal = document.getElementById('siscoExecReportModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'siscoExecReportModal';
    modal.className = 'modal-overlay';
    modal.onclick = (e) => { if (e.target === modal) modal.classList.remove('active'); };
    document.body.appendChild(modal);
  }

  modal.innerHTML = `<div class="admin-modal" style="max-width:780px;text-align:center;padding:40px;">Generando Estado de Resultados y Cierre Omnicanal...</div>`;
  modal.classList.add('active');

  const [kpis, prods, orders, facs, gastos, topProds] = await Promise.all([
    fetchKPIs(),
    fetchProductos(),
    fetchPedidos(),
    api.facturas.list().catch(() => []),
    api.gastos.list().catch(() => []),
    api.dashboard.topProductos().catch(() => [])
  ]);

  const validOrders = (orders || []).filter(o => ['confirmado', 'en_camino', 'entregado'].includes(o.estado));
  const directFacs = (facs || []).filter(f => f.estado === 'pagada' && !f.order_id);

  const ventasWeb = validOrders.filter(o => (o.canal || 'web') === 'web').reduce((s, o) => s + (o.total || 0), 0);
  const ventasWA = validOrders.filter(o => o.canal === 'whatsapp').reduce((s, o) => s + (o.total || 0), 0);
  const ventasIG = validOrders.filter(o => o.canal === 'instagram').reduce((s, o) => s + (o.total || 0), 0);
  const ventasPOS = validOrders.filter(o => o.canal === 'tienda_fisica').reduce((s, o) => s + (o.total || 0), 0)
    + directFacs.reduce((s, f) => s + (f.total || 0), 0);

  const totalUnidades = (prods || []).reduce((s, p) => s + (p.stock || 0), 0);
  const totalFisico = (prods || []).reduce((s, p) => s + (p.stock_fisico ?? p.stock ?? 0), 0);
  const totalOnline = (prods || []).reduce((s, p) => s + (p.stock_online ?? 0), 0);
  const costoInv = (prods || []).reduce((s, p) => s + (p.stock || 0) * (p.precio_costo || 0), 0);
  const ventaInv = (prods || []).reduce((s, p) => s + (p.stock || 0) * (p.precio_final || 0), 0);

  const totalGastos = kpis.gastos_mes ?? (gastos || []).reduce((s, g) => s + (g.monto || 0), 0);
  const totalIngresosMes = kpis.ventas_mes ?? (ventasWeb + ventasWA + ventasIG + ventasPOS);
  const utilidadNeta = totalIngresosMes - totalGastos;
  const user = window.SISCO_USER || { nombre: 'Administradora Shiny Skin' };
  const fechaEmision = new Date().toLocaleString('es-NI', { dateStyle: 'long', timeStyle: 'short' });

  modal.innerHTML = `
    <div class="admin-modal" style="max-width:800px;max-height:92vh;overflow-y:auto;">
      <div class="modal-header no-print">
        <div class="modal-title">Reporte Ejecutivo de Cierre y Estado de Resultados</div>
        <button class="modal-close" onclick="document.getElementById('siscoExecReportModal').classList.remove('active')">✕</button>
      </div>

      <div id="printableExecutiveReport" style="background:#ffffff;color:#0f172a;padding:28px;border-radius:16px;font-size:0.84rem;line-height:1.55;">
        <div style="display:flex;justify-content:space-between;align-items:center;border-bottom:2px solid #1a4973;padding-bottom:14px;margin-bottom:18px;">
          <div>
            <div style="font-size:1.45rem;font-weight:800;color:#1a4973;letter-spacing:-0.5px;">SHINY SKIN · NICARAGUA</div>
            <div style="font-size:0.8rem;color:#475569;">Sistema Web de Gestión Comercial e Inventario Omnicanal (SISCO)</div>
            <div style="font-size:0.76rem;color:#64748b;">Concept Store Camino de Oriente · Managua, Nicaragua</div>
          </div>
          <div style="text-align:right;font-size:0.76rem;color:#475569;">
            <div><strong>REPORTE EJECUTIVO GERENCIAL</strong></div>
            <div>Fecha: ${escapeHtml(fechaEmision)}</div>
            <div>Emitido por: ${escapeHtml(user.nombre)}</div>
          </div>
        </div>

        <div style="font-weight:800;color:#1a4973;text-transform:uppercase;font-size:0.78rem;letter-spacing:0.6px;margin-bottom:8px;">
          1. Estado de Resultados, Flujo de Caja y Cuentas por Pagar del Mes (C$ / $)
        </div>
        <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin-bottom:12px;">
          <div style="background:#f1f6fb;border:1px solid #cbd5e1;border-radius:10px;padding:12px;">
            <div style="font-size:0.74rem;color:#475569;">Ingresos Brutos del Mes</div>
            <div style="font-size:1.25rem;font-weight:800;color:#1a4973;">${formatCurrency(totalIngresosMes)}</div>
            <div style="font-size:0.72rem;color:#64748b;">Ventas hoy: ${formatCurrency(kpis.ventas_hoy || 0)}</div>
          </div>
          <div style="background:#fef2f2;border:1px solid #fecaca;border-radius:10px;padding:12px;">
            <div style="font-size:0.74rem;color:#991b1b;">Gastos Operativos del Mes</div>
            <div style="font-size:1.25rem;font-weight:800;color:#dc2626;">-${formatCurrency(totalGastos)}</div>
            <div style="font-size:0.72rem;color:#7f1d1d;">${kpis.gastos_mes_usd !== undefined ? formatUSD(kpis.gastos_mes_usd) + ' · ' : ''}${(gastos || []).length} partidas</div>
          </div>
          <div style="background:#ecfdf5;border:1px solid #a7f3d0;border-radius:10px;padding:12px;">
            <div style="font-size:0.74rem;color:#065f46;">Balance Operativo (Ingresos − Gastos)</div>
            <div style="font-size:1.25rem;font-weight:800;color:${utilidadNeta >= 0 ? '#059669' : '#dc2626'};">${formatCurrency(utilidadNeta)}</div>
            <div style="font-size:0.72rem;color:#047857;">Margen: ${totalIngresosMes > 0 ? ((utilidadNeta / totalIngresosMes) * 100).toFixed(1) : 0}%</div>
          </div>
        </div>
        <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin-bottom:18px;">
          <div style="background:#f8fafc;border:1px solid #cbd5e1;border-radius:10px;padding:10px 12px;">
            <div style="font-size:0.72rem;color:#475569;">Pagos a Proveedores del Mes (Caja)</div>
            <div style="font-size:1.05rem;font-weight:800;color:#0f172a;">${formatUSD(kpis.pagos_compras_mes_usd || 0)}</div>
            <div style="font-size:0.71rem;color:#64748b;">${formatCurrency(kpis.pagos_compras_mes || 0)}</div>
          </div>
          <div style="background:#fffbeb;border:1px solid #fde68a;border-radius:10px;padding:10px 12px;">
            <div style="font-size:0.72rem;color:#92400e;">Cuentas por Pagar Pendientes (Pasivo)</div>
            <div style="font-size:1.05rem;font-weight:800;color:#b45309;">${formatUSD(kpis.cxp_total_usd || 0)}</div>
            <div style="font-size:0.71rem;color:#92400e;">${formatCurrency(kpis.cxp_total_c || 0)} · ${kpis.cxp_cantidad || 0} abiertas</div>
          </div>
          <div style="background:#f0f9ff;border:1px solid #bae6fd;border-radius:10px;padding:10px 12px;">
            <div style="font-size:0.72rem;color:#0369a1;">Flujo de Caja Neto del Mes</div>
            <div style="font-size:1.05rem;font-weight:800;color:${(kpis.flujo_caja_mes ?? utilidadNeta) >= 0 ? '#0369a1' : '#dc2626'};">${formatCurrency(kpis.flujo_caja_mes ?? utilidadNeta)}</div>
            <div style="font-size:0.71rem;color:#0284c7;">Tránsito activo: ${formatUSD(kpis.en_transito_usd || 0)}</div>
          </div>
        </div>

        <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:18px;">
          <div style="border:1px solid #e2e8f0;border-radius:10px;padding:12px;">
            <div style="font-weight:700;color:#1a4973;margin-bottom:8px;font-size:0.8rem;">2. Ventas por Canal de Atención</div>
            <table style="width:100%;border-collapse:collapse;font-size:0.8rem;">
              <tr style="border-bottom:1px solid #f1f5f9;"><td style="padding:4px 0;">Tienda Web E-Commerce</td><td style="text-align:right;font-weight:700;">${formatCurrency(ventasWeb)}</td></tr>
              <tr style="border-bottom:1px solid #f1f5f9;"><td style="padding:4px 0;">WhatsApp Business</td><td style="text-align:right;font-weight:700;">${formatCurrency(ventasWA)}</td></tr>
              <tr style="border-bottom:1px solid #f1f5f9;"><td style="padding:4px 0;">Instagram Direct</td><td style="text-align:right;font-weight:700;">${formatCurrency(ventasIG)}</td></tr>
              <tr><td style="padding:4px 0;">Concept Store (Caja POS)</td><td style="text-align:right;font-weight:700;">${formatCurrency(ventasPOS)}</td></tr>
            </table>
          </div>

          <div style="border:1px solid #e2e8f0;border-radius:10px;padding:12px;">
            <div style="font-weight:700;color:#1a4973;margin-bottom:8px;font-size:0.8rem;">3. Valorización de Inventario (${(prods || []).length} SKUs)</div>
            <table style="width:100%;border-collapse:collapse;font-size:0.8rem;">
              <tr style="border-bottom:1px solid #f1f5f9;"><td style="padding:4px 0;">Existencias Tienda / Casa</td><td style="text-align:right;font-weight:700;">${totalFisico} tienda + ${totalOnline} casa (${totalUnidades} uds.)</td></tr>
              <tr style="border-bottom:1px solid #f1f5f9;"><td style="padding:4px 0;">Costo Total en Bodega</td><td style="text-align:right;font-weight:700;">${formatCurrency(costoInv)}</td></tr>
              <tr style="border-bottom:1px solid #f1f5f9;"><td style="padding:4px 0;">Valor Comercial de Venta</td><td style="text-align:right;font-weight:700;">${formatCurrency(ventaInv)}</td></tr>
              <tr><td style="padding:4px 0;color:#059669;">Ganancia Bruta Proyectada</td><td style="text-align:right;font-weight:800;color:#059669;">+${formatCurrency(ventaInv - costoInv)}</td></tr>
            </table>
          </div>
        </div>

        <div style="font-weight:700;color:#1a4973;margin-bottom:6px;font-size:0.8rem;">4. Top 5 Productos de Mayor Rotación</div>
        <table style="width:100%;border-collapse:collapse;font-size:0.78rem;margin-bottom:16px;">
          <thead>
            <tr style="background:#f1f6fb;color:#1a4973;text-align:left;">
              <th style="padding:6px 8px;">Producto</th>
              <th style="padding:6px 8px;text-align:center;">Unidades Vendidas</th>
              <th style="padding:6px 8px;text-align:right;">Ingresos Generados (C$)</th>
            </tr>
          </thead>
          <tbody>
            ${(topProds || []).map(t => `
              <tr style="border-bottom:1px solid #e2e8f0;">
                <td style="padding:6px 8px;font-weight:600;">${escapeHtml(t.producto || t.nombre)}</td>
                <td style="padding:6px 8px;text-align:center;">${t.total_vendido} uds.</td>
                <td style="padding:6px 8px;text-align:right;font-weight:700;">${formatCurrency(t.ingresos)}</td>
              </tr>`).join('')}
          </tbody>
        </table>

        <div style="display:flex;justify-content:space-between;margin-top:26px;padding-top:14px;border-top:1px dashed #cbd5e1;font-size:0.75rem;color:#64748b;">
          <div>Firma Responsable de Caja / Administración: ___________________________</div>
          <div>Documento generado por SISCO v2.1</div>
        </div>
      </div>

      <div class="no-print" style="display:flex;justify-content:flex-end;gap:10px;margin-top:16px;">
        <button type="button" class="btn-admin-secondary" onclick="document.getElementById('siscoExecReportModal').classList.remove('active')">Cerrar</button>
        <button type="button" class="btn-admin-primary" onclick="window.print()">${uiIcon('printer', 15)} Imprimir / Guardar en PDF</button>
      </div>
    </div>
  `;
}

// =====================================================================
// DESCUENTO GENERAL DE TIENDA (SOLO ADMINISTRADORA)
// =====================================================================
function updateAdminPromoIndicators(promo) {
  const isOn = !!(promo && promo.activo && promo.codigo && Number(promo.porcentaje) > 0);
  const sideBadge = document.getElementById('promoSidebarBadge');
  if (sideBadge) {
    sideBadge.style.display = isOn ? 'inline-block' : 'none';
    sideBadge.textContent = isOn ? `-${promo.porcentaje}%` : 'ON';
  }
  const dashStatus = document.getElementById('dashPromoStatus');
  if (dashStatus) {
    if (isOn) {
      dashStatus.textContent = `(${promo.codigo} · -${promo.porcentaje}%)`;
      dashStatus.style.color = '#34d399';
      dashStatus.style.opacity = '1';
    } else {
      dashStatus.textContent = '(Inactivo)';
      dashStatus.style.color = 'rgba(255,255,255,0.6)';
      dashStatus.style.opacity = '0.8';
    }
  }
}

async function refreshAdminPromoBadge() {
  if (!window.IS_ADMIN) return;
  if (api.promocion) {
    try {
      const promo = await api.promocion.getAdmin();
      updateAdminPromoIndicators(promo);
    } catch {}
  }
  if (api.puntos) {
    try {
      const cfg = await api.puntos.config();
      updateAdminLoyaltyIndicators(cfg);
    } catch {}
  }
}

async function openStorePromoModal() {
  if (!window.IS_ADMIN) {
    showToast('Solo la Administradora puede configurar descuentos generales de la tienda.', 'error');
    return;
  }

  let modal = document.getElementById('siscoStorePromoModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'siscoStorePromoModal';
    modal.className = 'modal-overlay';
    modal.onclick = (e) => { if (e.target === modal) modal.classList.remove('active'); };
    document.body.appendChild(modal);
  }

  modal.innerHTML = `<div class="admin-modal" style="max-width:540px;"><p style="text-align:center;padding:30px;">Cargando configuración de descuento...</p></div>`;
  modal.classList.add('active');

  let promo = { activo: false, codigo: 'SHINY10', porcentaje: 10, descripcion: 'Descuento especial en toda la tienda' };
  try {
    promo = await api.promocion.getAdmin();
    updateAdminPromoIndicators(promo);
  } catch (err) {
    showToast(err.message || 'No se pudo cargar la configuración actual', 'error');
  }

  const isOn = !!promo.activo;
  const codeVal = escapeHtml(promo.codigo || 'SHINY10');
  const pctVal = Number(promo.porcentaje || 10);
  const descVal = escapeHtml(promo.descripcion || '');

  modal.innerHTML = `
    <div class="admin-modal" style="max-width:560px;">
      <div class="modal-header">
        <div class="modal-title">Descuento General de la Tienda</div>
        <button class="modal-close" onclick="document.getElementById('siscoStorePromoModal').classList.remove('active')">✕</button>
      </div>

      <div id="promoStatusBanner" style="padding:12px 14px;border-radius:12px;margin-bottom:16px;font-size:0.84rem;display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;background:${isOn ? 'rgba(16,185,129,0.16)' : 'rgba(148,163,184,0.12)'};border:1px solid ${isOn ? 'rgba(52,211,153,0.45)' : 'rgba(148,163,184,0.3)'};">
        <div>
          <strong style="color:${isOn ? '#34d399' : '#cbd5e1'};">${isOn ? 'DESCUENTO ACTIVO EN TODA LA TIENDA' : 'DESCUENTO DESACTIVADO'}</strong>
          <div style="font-size:0.76rem;color:rgba(255,255,255,0.72);margin-top:2px;">
            ${isOn ? `Los clientes ven y pueden seleccionar el código <strong>${codeVal} (-${pctVal}%)</strong> en el carrito y checkout.` : 'Actualmente ningún cliente ve la opción de código de descuento en la tienda.'}
          </div>
        </div>
      </div>

      <form onsubmit="saveStorePromo(event)">
        <label style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:12px 14px;background:rgba(255,255,255,0.05);border:1px solid var(--admin-border);border-radius:12px;margin-bottom:16px;cursor:pointer;">
          <div>
            <div style="font-weight:700;font-size:0.9rem;color:#ffffff;">Habilitar descuento para toda la tienda</div>
            <div style="font-size:0.75rem;color:rgba(188,210,233,0.7);">Solo cuando esté activado aparecerá el código seleccionable al cliente.</div>
          </div>
          <input type="checkbox" id="promoActivoChk" ${isOn ? 'checked' : ''} onchange="updatePromoLivePreview()" style="width:22px;height:22px;accent-color:#10b981;flex-shrink:0;cursor:pointer;" />
        </label>

        <div class="admin-form-grid" style="margin-bottom:14px;">
          <div class="admin-form-group">
            <label class="admin-form-label" for="promoCodigoInp">Código de descuento *</label>
            <input class="admin-form-control" id="promoCodigoInp" value="${codeVal}" maxlength="30" required placeholder="Ej. SHINY10, VERANO15" style="text-transform:uppercase;font-weight:700;letter-spacing:0.6px;" oninput="this.value=this.value.toUpperCase().replace(/[^A-Z0-9_-]/g,'');updatePromoLivePreview();" />
          </div>
          <div class="admin-form-group">
            <label class="admin-form-label" for="promoPctInp">Porcentaje (% OFF) *</label>
            <input class="admin-form-control" type="number" id="promoPctInp" min="1" max="90" step="0.5" value="${pctVal}" required oninput="updatePromoLivePreview()" />
          </div>
        </div>

        <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-bottom:14px;">
          <span style="font-size:0.74rem;color:rgba(188,210,233,0.65);">Atajos rápidos:</span>
          ${[5, 10, 15, 20, 25].map(p => `<button type="button" class="btn-table btn-table-view" onclick="setPromoPresetPct(${p})">-${p}%</button>`).join('')}
        </div>

        <div class="admin-form-group" style="margin-bottom:16px;">
          <label class="admin-form-label" for="promoDescInp">Mensaje corto para el cliente (opcional)</label>
          <input class="admin-form-control" id="promoDescInp" value="${descVal}" maxlength="180" placeholder="Ej. Descuento especial en toda la tienda Shiny Skin" oninput="updatePromoLivePreview()" />
        </div>

        <div id="promoClientPreview" style="padding:12px 14px;background:rgba(188,210,233,0.08);border:1px dashed rgba(188,210,233,0.35);border-radius:12px;margin-bottom:18px;font-size:0.8rem;"></div>

        <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;">
          ${isOn ? `<button type="button" class="btn-table btn-table-delete" style="padding:9px 14px;" onclick="disableStorePromoQuick()">Desactivar ahora</button>` : '<span></span>'}
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <button type="button" class="btn-admin-secondary" onclick="document.getElementById('siscoStorePromoModal').classList.remove('active')">Cancelar</button>
            <button type="submit" class="btn-admin-primary" id="btnSaveStorePromo">Guardar Configuración</button>
          </div>
        </div>
      </form>
    </div>
  `;
  updatePromoLivePreview();
}

function setPromoPresetPct(pct) {
  const inp = document.getElementById('promoPctInp');
  if (inp) {
    inp.value = pct;
    updatePromoLivePreview();
  }
}

function updatePromoLivePreview() {
  const box = document.getElementById('promoClientPreview');
  if (!box) return;
  const activo = !!document.getElementById('promoActivoChk')?.checked;
  const code = (document.getElementById('promoCodigoInp')?.value || 'SHINY10').trim().toUpperCase();
  const pct = parseFloat(document.getElementById('promoPctInp')?.value) || 0;
  const desc = (document.getElementById('promoDescInp')?.value || '').trim();

  if (!activo) {
    box.innerHTML = `<div style="color:rgba(255,255,255,0.65);"><strong>Vista del cliente:</strong> El apartado de código de descuento permanecerá <strong>oculto</strong> en el carrito y en el checkout.</div>`;
  } else {
    box.innerHTML = `
      <div style="color:var(--color-brand-pastel);font-weight:700;margin-bottom:6px;">Vista previa en Carrito y Checkout del cliente:</div>
      <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
        <span style="color:rgba(255,255,255,0.8);">Seleccionar código:</span>
        <span style="display:inline-flex;align-items:center;gap:4px;padding:4px 10px;border-radius:99px;background:#256399;color:#ffffff;font-weight:700;font-size:0.76rem;">${escapeHtml(code)} (-${pct}%)</span>
      </div>
      ${desc ? `<div style="font-size:0.74rem;color:rgba(255,255,255,0.65);margin-top:6px;">${escapeHtml(desc)}</div>` : ''}`;
  }
}

async function saveStorePromo(e) {
  e.preventDefault();
  if (!window.IS_ADMIN) return;
  const activo = !!document.getElementById('promoActivoChk').checked;
  const codigo = (document.getElementById('promoCodigoInp').value || '').trim().toUpperCase();
  const porcentaje = parseFloat(document.getElementById('promoPctInp').value) || 0;
  const descripcion = (document.getElementById('promoDescInp').value || '').trim();

  const btn = document.getElementById('btnSaveStorePromo');
  if (btn) btn.disabled = true;
  try {
    const saved = await api.promocion.update({ activo, codigo, porcentaje, descripcion });
    updateAdminPromoIndicators(saved);
    showToast(
      saved.activo
        ? `Descuento general activado: ${saved.codigo} (-${saved.porcentaje}%)`
        : 'Descuento general desactivado en toda la tienda',
      saved.activo ? 'success' : 'info'
    );
    document.getElementById('siscoStorePromoModal').classList.remove('active');
  } catch (err) {
    showToast(err.message || 'No se pudo guardar el descuento general', 'error');
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function disableStorePromoQuick() {
  if (!window.IS_ADMIN) return;
  try {
    const saved = await api.promocion.update({ activo: false });
    updateAdminPromoIndicators(saved);
    showToast('Descuento general desactivado. Ya no aparece a los clientes.', 'info');
    document.getElementById('siscoStorePromoModal').classList.remove('active');
  } catch (err) {
    showToast(err.message || 'No se pudo desactivar el descuento', 'error');
  }
}

// =====================================================================
// CLUB SHINY POINTS — CONFIGURACIÓN Y GESTIÓN (SOLO ADMINISTRADORA)
// =====================================================================
function updateAdminLoyaltyIndicators(cfg) {
  const isOn = !!(cfg && cfg.activo);
  const badge = document.getElementById('loyaltySidebarBadge');
  if (badge) {
    badge.style.display = isOn ? 'inline-block' : 'none';
    badge.textContent = isOn ? 'ON' : '';
  }
  const dashEl = document.getElementById('dashLoyaltyStatus');
  if (dashEl) {
    dashEl.textContent = isOn ? `(${cfg.puntos_por_canje || 250} pts = $${cfg.valor_canje_usd || 10})` : '(Inactivo)';
    dashEl.style.color = isOn ? '#fbbf24' : 'rgba(255,255,255,0.6)';
  }
}

async function openLoyaltyAdminModal() {
  if (!window.IS_ADMIN) {
    showToast('Solo la Administradora puede configurar el Club de Puntos.', 'error');
    return;
  }

  let modal = document.getElementById('siscoLoyaltyAdminModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'siscoLoyaltyAdminModal';
    modal.className = 'modal-overlay';
    modal.onclick = (e) => { if (e.target === modal) modal.classList.remove('active'); };
    document.body.appendChild(modal);
  }

  modal.innerHTML = `<div class="admin-modal" style="max-width:640px;"><p style="text-align:center;padding:30px;">Cargando Club Shiny Points...</p></div>`;
  modal.classList.add('active');

  let data = {
    config: { activo: true, tasa_cambio: 36.62, cordobas_por_punto: 36.62, puntos_por_canje: 250, valor_canje_usd: 10, valor_canje_cordobas: 366.2 },
    total_miembros: 0,
    total_puntos_circulacion: 0,
    miembros: []
  };
  try {
    data = await api.puntos.clientes();
    updateAdminLoyaltyIndicators(data.config);
  } catch (err) {
    showToast(err.message || 'No se pudo cargar el programa de puntos', 'error');
  }

  const cfg = data.config || {};
  const members = data.miembros || [];

  modal.innerHTML = `
    <div class="admin-modal" style="max-width:660px;">
      <div class="modal-header">
        <div class="modal-title">Club Shiny Points (Programa de Fidelidad)</div>
        <button class="modal-close" onclick="document.getElementById('siscoLoyaltyAdminModal').classList.remove('active')">✕</button>
      </div>

      <div class="admin-tabs" style="margin-bottom:16px;">
        <div class="admin-tab active" id="tabLoyCfg" onclick="switchLoyaltyAdminTab('cfg')">Reglas del Programa</div>
        <div class="admin-tab" id="tabLoyMem" onclick="switchLoyaltyAdminTab('mem')">Miembros (${data.total_miembros || 0}) · ${data.total_puntos_circulacion || 0} pts</div>
      </div>

      <!-- TAB 1: REGLAS -->
      <div id="loyPaneCfg">
        <form onsubmit="saveLoyaltyAdminConfig(event)">
          <label style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:12px 14px;background:rgba(255,255,255,0.05);border:1px solid var(--admin-border);border-radius:12px;margin-bottom:14px;cursor:pointer;">
            <div>
              <div style="font-weight:700;font-size:0.9rem;color:#ffffff;">Programa Club Shiny Points activo</div>
              <div style="font-size:0.75rem;color:rgba(188,210,233,0.7);">Acredita puntos al entregar pedidos web y al cobrar ventas en Caja POS.</div>
            </div>
            <input type="checkbox" id="loyActivoChk" ${cfg.activo ? 'checked' : ''} onchange="updateLoyaltyAdminPreview()" style="width:22px;height:22px;accent-color:#f59e0b;flex-shrink:0;cursor:pointer;" />
          </label>

          <div class="admin-form-grid" style="margin-bottom:14px;">
            <div class="admin-form-group">
              <label class="admin-form-label" for="loyTasaInp">Tasa de cambio (C$ por $1 USD = 1 pt) *</label>
              <input class="admin-form-control" type="number" step="0.01" min="1" max="500" id="loyTasaInp" value="${Number(cfg.tasa_cambio || 36.62)}" required oninput="updateLoyaltyAdminPreview()" />
            </div>
            <div class="admin-form-group">
              <label class="admin-form-label" for="loyMetaInp">Puntos requeridos por canje *</label>
              <input class="admin-form-control" type="number" step="1" min="10" max="100000" id="loyMetaInp" value="${Number(cfg.puntos_por_canje || 250)}" required oninput="updateLoyaltyAdminPreview()" />
            </div>
            <div class="admin-form-group">
              <label class="admin-form-label" for="loyValUsdInp">Valor del descuento por canje ($ USD) *</label>
              <input class="admin-form-control" type="number" step="0.5" min="1" max="1000" id="loyValUsdInp" value="${Number(cfg.valor_canje_usd || 10)}" required oninput="updateLoyaltyAdminPreview()" />
            </div>
            <div class="admin-form-group">
              <label class="admin-form-label" for="loyBienvenidaInp">Regalo por registro de cuenta (pts)</label>
              <input class="admin-form-control" type="number" step="1" min="0" max="10000" id="loyBienvenidaInp" value="${Number(cfg.puntos_bienvenida ?? 100)}" required oninput="updateLoyaltyAdminPreview()" />
            </div>
          </div>

          <div id="loyPreviewBox" style="padding:12px 14px;background:rgba(245,158,11,0.12);border:1px solid rgba(251,191,36,0.35);border-radius:12px;margin-bottom:16px;font-size:0.82rem;line-height:1.6;"></div>

          <div style="display:flex;justify-content:flex-end;gap:10px;">
            <button type="button" class="btn-admin-secondary" onclick="document.getElementById('siscoLoyaltyAdminModal').classList.remove('active')">Cerrar</button>
            <button type="submit" class="btn-admin-primary" id="btnSaveLoyCfg">Guardar Reglas</button>
          </div>
        </form>
      </div>

      <!-- TAB 2: MIEMBROS Y AJUSTE MANUAL -->
      <div id="loyPaneMem" style="display:none;">
        ${members.length ? `
        <form onsubmit="submitManualPointsAdjust(event)" style="padding:12px;background:rgba(255,255,255,0.04);border:1px solid var(--admin-border);border-radius:12px;margin-bottom:14px;">
          <div style="font-size:0.74rem;font-weight:700;color:var(--color-brand-pastel);margin-bottom:8px;text-transform:uppercase;">Ajuste / Bono Manual de Puntos</div>
          <div class="admin-form-grid" style="gap:10px;margin-bottom:10px;">
            <select class="admin-form-control" id="loyAdjUser" required>
              ${members.map(m => `<option value="${m.id}">${escapeHtml(m.nombre)} (${m.telefono || m.email}) — ${m.puntos_saldo} pts</option>`).join('')}
            </select>
            <input class="admin-form-control" type="number" id="loyAdjPts" placeholder="Ej. 50 o -50" required />
            <input class="admin-form-control admin-form-full" id="loyAdjMotivo" placeholder="Motivo (ej. Bono de cumpleaños Shiny Skin)" />
          </div>
          <button type="submit" class="btn-admin-primary" style="width:100%;justify-content:center;">Aplicar Ajuste de Puntos</button>
        </form>
        <div style="max-height:240px;overflow-y:auto;">
          <table class="admin-table" style="font-size:0.8rem;">
            <thead><tr><th>Cliente</th><th>Teléfono</th><th>Saldo</th><th>Canjes</th></tr></thead>
            <tbody>
              ${members.map(m => `
                <tr>
                  <td><strong>${escapeHtml(m.nombre)}</strong><div style="font-size:0.7rem;color:rgba(188,210,233,0.6);">${escapeHtml(m.email)}</div></td>
                  <td>${escapeHtml(m.telefono || '—')}</td>
                  <td><strong style="color:#fbbf24;">${m.puntos_saldo} pts</strong><div style="font-size:0.68rem;color:rgba(255,255,255,0.5);">Hist: ${m.puntos_acumulados}</div></td>
                  <td>${m.bloques_disponibles >= 1 ? `<span class="badge badge-success">${m.bloques_disponibles} (${formatCurrency(m.valor_disponible)})</span>` : '<span style="opacity:0.5;">En progreso</span>'}</td>
                </tr>`).join('')}
            </tbody>
          </table>
        </div>` : '<p style="text-align:center;padding:24px;color:rgba(255,255,255,0.55);font-size:0.86rem;">Aún no hay clientas con cuenta registrada. En cuanto creen su cuenta aparecerán aquí.</p>'}
      </div>
    </div>
  `;
  updateLoyaltyAdminPreview();
}

function switchLoyaltyAdminTab(tab) {
  document.getElementById('tabLoyCfg')?.classList.toggle('active', tab === 'cfg');
  document.getElementById('tabLoyMem')?.classList.toggle('active', tab === 'mem');
  const pCfg = document.getElementById('loyPaneCfg');
  const pMem = document.getElementById('loyPaneMem');
  if (pCfg) pCfg.style.display = tab === 'cfg' ? 'block' : 'none';
  if (pMem) pMem.style.display = tab === 'mem' ? 'block' : 'none';
}

function updateLoyaltyAdminPreview() {
  const box = document.getElementById('loyPreviewBox');
  if (!box) return;
  const on = !!document.getElementById('loyActivoChk')?.checked;
  const tasa = parseFloat(document.getElementById('loyTasaInp')?.value) || 36.62;
  const meta = parseInt(document.getElementById('loyMetaInp')?.value) || 250;
  const valUsd = parseFloat(document.getElementById('loyValUsdInp')?.value) || 10;
  const bienvenida = parseInt(document.getElementById('loyBienvenidaInp')?.value) || 0;
  const valC = Math.round(valUsd * tasa * 100) / 100;
  const cashbackPct = meta > 0 ? ((valUsd / meta) * 100).toFixed(1) : '0';

  if (!on) {
    box.innerHTML = '<strong>Programa pausado:</strong> No se mostrarán ni acumularán puntos nuevos en la tienda hasta volver a activarlo.';
  } else {
    box.innerHTML = `
      <strong style="color:#fde68a;">Resumen de la regla vigente:</strong><br>
      • Al crear cuenta nueva: <strong>+${bienvenida} puntos gratis de bienvenida</strong>.<br>
      • Cliente gana <strong>1 punto por cada $1 (${formatCurrency(tasa)})</strong> en productos.<br>
      • Al llegar a <strong>${meta} puntos</strong>, desbloquea <strong>$${valUsd} (${formatCurrency(valC)}) OFF</strong> en web o tienda física.<br>
      • Retorno real sobre ventas: <strong>${cashbackPct}%</strong> · Acreditación segura al entregar pedido / pagar en POS.
    `;
  }
}

async function saveLoyaltyAdminConfig(e) {
  e.preventDefault();
  if (!window.IS_ADMIN) return;
  const btn = document.getElementById('btnSaveLoyCfg');
  if (btn) btn.disabled = true;
  try {
    const saved = await api.puntos.updateConfig({
      activo: !!document.getElementById('loyActivoChk').checked,
      tasa_cambio: parseFloat(document.getElementById('loyTasaInp').value) || 36.62,
      puntos_por_canje: parseInt(document.getElementById('loyMetaInp').value) || 250,
      valor_canje_usd: parseFloat(document.getElementById('loyValUsdInp').value) || 10,
      puntos_bienvenida: parseInt(document.getElementById('loyBienvenidaInp').value) || 0,
    });
    updateAdminLoyaltyIndicators(saved);
    showToast(saved.activo ? 'Reglas de Club Shiny Points guardadas' : 'Programa de puntos pausado', 'success');
    document.getElementById('siscoLoyaltyAdminModal').classList.remove('active');
  } catch (err) {
    showToast(err.message || 'No se pudo guardar la configuración', 'error');
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function submitManualPointsAdjust(e) {
  e.preventDefault();
  if (!window.IS_ADMIN) return;
  const user_id = parseInt(document.getElementById('loyAdjUser').value);
  const puntos = parseInt(document.getElementById('loyAdjPts').value);
  const motivo = document.getElementById('loyAdjMotivo').value.trim();
  try {
    const res = await api.puntos.ajustar({ user_id, puntos, motivo });
    showToast(res.message || 'Puntos ajustados correctamente', 'success');
    await openLoyaltyAdminModal();
    switchLoyaltyAdminTab('mem');
  } catch (err) {
    showToast(err.message || 'No se pudo aplicar el ajuste de puntos', 'error');
  }
}
