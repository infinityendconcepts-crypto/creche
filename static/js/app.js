// Live Kidz — shell interactions
(function () {
  const sidebar = document.getElementById('sidebar');
  const scrim = document.querySelector('[data-scrim]');
  const menuBtn = document.querySelector('[data-menu-toggle]');

  function closeMenu() {
    if (!sidebar) return;
    sidebar.classList.remove('open');
    if (scrim) scrim.hidden = true;
    if (menuBtn) menuBtn.setAttribute('aria-expanded', 'false');
  }

  if (menuBtn && sidebar) {
    menuBtn.addEventListener('click', () => {
      const open = sidebar.classList.toggle('open');
      if (scrim) scrim.hidden = !open;
      menuBtn.setAttribute('aria-expanded', String(open));
    });
  }
  if (scrim) scrim.addEventListener('click', closeMenu);
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') closeMenu();
  });

  document.querySelectorAll('[data-dismiss]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const flash = btn.closest('.flash');
      if (flash) flash.remove();
    });
  });

  document.querySelectorAll('form[data-confirm]').forEach((form) => {
    form.addEventListener('submit', (e) => {
      if (!window.confirm(form.getAttribute('data-confirm'))) e.preventDefault();
    });
  });

  // Keep the register buttons from double-submitting
  document.querySelectorAll('form').forEach((form) => {
    form.addEventListener('submit', () => {
      const btn = form.querySelector('button[type="submit"]');
      if (btn && !btn.hasAttribute('data-no-busy')) {
        setTimeout(() => { btn.disabled = true; }, 30);
      }
    });
  });

  // Simple tab support: buttons with data-tab toggle panels with data-panel
  document.querySelectorAll('[data-tab]').forEach((tab) => {
    tab.addEventListener('click', (e) => {
      e.preventDefault();
      const group = tab.closest('[data-tabs]');
      if (!group) return;
      group.querySelectorAll('[data-tab]').forEach((t) => t.classList.remove('active'));
      group.querySelectorAll('[data-panel]').forEach((p) => { p.hidden = true; });
      tab.classList.add('active');
      const target = group.querySelector('[data-panel="' + tab.getAttribute('data-tab') + '"]');
      if (target) target.hidden = false;
    });
  });
})();
