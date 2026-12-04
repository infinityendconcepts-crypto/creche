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

  // Message composer: searchable recipient picker + audience modes
  const compose = document.getElementById('compose-message-form');
  if (compose) {
    const search = document.getElementById('recipient-search');
    const list = document.getElementById('recipient-list');
    const count = document.getElementById('recipient-count');
    const empty = document.getElementById('recipient-empty');
    const clearBtn = document.getElementById('recipient-clear');
    const note = document.getElementById('recipient-note');
    const audienceNote = document.getElementById('audience-note');
    const picker = compose.querySelector('.recipient-picker');
    const options = Array.from(compose.querySelectorAll('.recipient-option'));
    const checks = Array.from(compose.querySelectorAll('input[name="recipient_ids"]'));
    const audienceInputs = Array.from(compose.querySelectorAll('input[name="audience"]'));

    function audience() {
      const checked = audienceInputs.find((i) => i.checked);
      return checked ? checked.value : '';
    }

    function sync() {
      const mode = audience();
      const selected = checks.filter((i) => i.checked).length;
      const q = ((search && search.value) || '').trim().toLowerCase();
      let visible = 0;

      options.forEach((opt) => {
        const text = (opt.getAttribute('data-search') || opt.textContent || '').toLowerCase();
        const show = !q || text.indexOf(q) !== -1;
        opt.hidden = !show;
        if (show) visible += 1;
        const cb = opt.querySelector('input[type="checkbox"]');
        opt.classList.toggle('is-selected', !!(cb && cb.checked));
      });

      compose.querySelectorAll('.recipient-group').forEach((group) => {
        const any = Array.from(group.querySelectorAll('.recipient-option')).some((opt) => !opt.hidden);
        group.hidden = !any;
      });

      if (empty) empty.hidden = visible !== 0;
      if (count) {
        if (mode === 'staff') count.textContent = 'All staff';
        else if (mode === 'parents') count.textContent = 'All parents';
        else if (mode === 'all') count.textContent = 'Everyone';
        else count.textContent = selected + ' selected';
      }
      if (picker) picker.classList.toggle('is-disabled', !!mode);
      if (search) search.disabled = !!mode;
      if (clearBtn) clearBtn.disabled = !!mode || selected === 0;
      checks.forEach((cb) => { cb.required = false; });

      if (note) {
        if (mode === 'staff') note.textContent = 'This message will be sent to all active staff members.';
        else if (mode === 'parents') note.textContent = 'This message will be sent to all active parents/guardians.';
        else if (mode === 'all') note.textContent = 'This message will be sent to all active staff and parents.';
        else note.textContent = 'Search and select one or more people.';
      }
      if (audienceNote) {
        audienceNote.textContent = mode ? 'A quick audience is selected. Switch back to "Selected people" to pick individuals.' : 'Pick specific people below, or choose a group.';
      }
    }

    if (search) search.addEventListener('input', sync);
    checks.forEach((cb) => cb.addEventListener('change', sync));
    audienceInputs.forEach((i) => i.addEventListener('change', sync));
    if (clearBtn) {
      clearBtn.addEventListener('click', () => {
        checks.forEach((cb) => { cb.checked = false; });
        if (search) search.value = '';
        sync();
      });
    }

    compose.addEventListener('submit', (e) => {
      const mode = audience();
      const selected = checks.filter((i) => i.checked).length;
      if (!mode && selected === 0) {
        e.preventDefault();
        const btn = compose.querySelector('button[type="submit"]');
        if (btn) btn.disabled = false;
        if (note) note.textContent = 'Select at least one person, or choose a quick audience.';
        if (search) search.focus();
      }
    });

    sync();
  }
})();
