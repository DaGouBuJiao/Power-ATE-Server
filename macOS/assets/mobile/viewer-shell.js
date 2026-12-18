(() => {
  'use strict';
  const icons = {
    drawings:'<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M7 9h3l2 3h5M7 15h4l2-2"/><circle cx="7" cy="9" r="1.2"/><circle cx="17" cy="12" r="1.2"/><circle cx="11" cy="15" r="1.2"/>',
    refresh:'<path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/>',
    close:'<path d="m6 6 12 12M18 6 6 18"/>',
    search:'<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/>',
    plus:'<path d="M12 5v14M5 12h14"/>',
    chevron:'<path d="m9 6 6 6-6 6"/>',
    fit:'<path d="M8 3H3v5M16 3h5v5M8 21H3v-5M16 21h5v-5"/>',
    fullscreen:'<path d="M8 3H3v5M16 3h5v5M8 21H3v-5M16 21h5v-5"/>',
    compress:'<path d="M3 8h5V3M21 8h-5V3M3 16h5v5M21 16h-5v5"/>',
    all:'<rect x="3" y="3" width="18" height="18" rx="2.5" stroke-dasharray="2.5 2.5"/><circle cx="7.5" cy="7.5" r="1.1"/><circle cx="16.5" cy="16.5" r="1.1"/><circle cx="12" cy="12" r="1.1"/>',
    back:'<path d="m14 5-7 7 7 7"/>',
    layers:'<path d="m12 3 9 5-9 5-9-5 9-5ZM3 12l9 5 9-5M3 16l9 5 9-5"/>'
  };

  const cad = window.CadUI;
  const toastNode = document.getElementById('toast');
  const pending = new Map();
  let sequence = 0;
  let toastTimer;

  function toast(message) {
    if (!message) return;
    toastNode.textContent = message;
    toastNode.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { toastNode.hidden = true; }, 4200);
  }

  function request(action, payload = {}) {
    return new Promise((resolve, reject) => {
      const bridge = window.PowerTestNative;
      if (typeof bridge?.send !== 'function') {
        reject(new Error('应用连接暂不可用'));
        return;
      }
      const id = String(++sequence);
      const timeout = /^cad\.(archive\.|pdf\.)/.test(action) ? 120000 : 30000;
      const timer = setTimeout(() => {
        pending.delete(id);
        reject(new Error('应用响应超时，请重试'));
      }, timeout);
      pending.set(id, {resolve, reject, timer});
      try {
        bridge.send(JSON.stringify({id, action, payload}));
      } catch (_) {
        clearTimeout(timer);
        pending.delete(id);
        reject(new Error('应用连接暂不可用'));
      }
    });
  }

  function send(action, payload) {
    request(action, payload).catch(error => toast(error.message));
  }

  function receive(reply) {
    if (typeof reply === 'string') {
      try { reply = JSON.parse(reply); } catch (_) { return; }
    }
    if (!reply) return;
    const id = String(reply.id);
    const entry = pending.get(id);
    if (!entry) return;
    pending.delete(id);
    clearTimeout(entry.timer);
    if (reply.ok === false) {
      const message = typeof reply.error === 'string' ? reply.error : reply.error?.message;
      entry.reject(new Error(message || '操作未完成'));
    } else {
      entry.resolve(reply.data || {});
    }
  }

  function back() {
    const dialog = document.querySelector('dialog[open]');
    if (dialog) {
      dialog.close();
      return;
    }
    const cancelEditPrompt = document.querySelector('.cad-editor-dialog-backdrop:not([hidden]) .cad-editor-cancel');
    if (cancelEditPrompt) {
      cancelEditPrompt.click();
      return;
    }
    if (!cad.back()) send('app.back');
  }

  document.querySelectorAll('[data-icon]').forEach(node => {
    const path = icons[node.dataset.icon] || icons.drawings;
    node.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true">' + path + '</svg>';
  });
  document.addEventListener('click', event => {
    const close = event.target.closest('[data-close-dialog]');
    if (close) close.closest('dialog')?.close();
  });

  const root = document.documentElement;
  const theme = document.getElementById('viewer-theme');
  const systemTheme = matchMedia('(prefers-color-scheme: dark)');
  const themeKey = 'powertest.drawings.theme';

  try {
    const savedTheme = localStorage.getItem(themeKey);
    if (['system', 'light', 'dark'].includes(savedTheme)) theme.value = savedTheme;
  } catch (_) { /* Theme selection still applies for this session. */ }

  let nativeDark, reportedDark;
  function applyTheme() {
    const dark = theme.value === 'dark' || (theme.value === 'system' && (nativeDark ?? systemTheme.matches));
    root.classList.toggle('dark-theme', dark);
    if (nativeDark !== undefined && reportedDark !== dark) {
      reportedDark = dark;
      send('app.theme', {dark});
    }
    document.querySelector('meta[name="theme-color"]').content = dark ? '#10151e' : '#F2F2F7';
  }

  theme.addEventListener('change', () => {
    try { localStorage.setItem(themeKey, theme.value); } catch (_) { /* Session only. */ }
    applyTheme();
  });
  systemTheme.addEventListener('change', applyTheme);
  applyTheme();

  const search = document.getElementById('cad-search-input');
  const viewport = window.visualViewport;
  let unoccludedHeight = window.innerHeight;

  function updateKeyboardLayout() {
    const focused = document.activeElement === search;
    const height = Math.min(window.innerHeight, viewport?.height ?? window.innerHeight);
    const keyboardOpen = focused && unoccludedHeight - height > 100;
    root.classList.toggle('keyboard-open', keyboardOpen);
    if (!focused) unoccludedHeight = Math.max(window.innerHeight, unoccludedHeight);
    if (keyboardOpen) root.style.setProperty('--viewer-height', height + 'px');
    else root.style.removeProperty('--viewer-height');
  }

  let viewportWidth = window.innerWidth;
  window.addEventListener('resize', () => {
    if (viewportWidth !== window.innerWidth) {
      viewportWidth = window.innerWidth;
      unoccludedHeight = window.innerHeight;
    }
    updateKeyboardLayout();
  });
  viewport?.addEventListener('resize', updateKeyboardLayout);
  search.addEventListener('focus', () => { unoccludedHeight = window.innerHeight; });
  search.addEventListener('blur', updateKeyboardLayout);

  // cad.enter requests a file list immediately. Wait until onPageFinished has
  // armed the native bridge, otherwise the first request can time out.
  let entered = false;
  cad.init({send, request, toast});
  window.PowerTest = {
    receive,
    back,
    render(snapshot) {
      if (typeof snapshot?.systemDark === 'boolean') {
        nativeDark = snapshot.systemDark;
        applyTheme();
      }
      if (!snapshot?.cad) return;
      cad.setState(snapshot.cad);
      if (!entered) {
        entered = true;
        cad.enter();
      }
    }
  };
})();
