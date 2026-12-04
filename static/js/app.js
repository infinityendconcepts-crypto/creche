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

  // Message composer modal + email-style recipient tokens
  const compose = document.getElementById('compose-message-form');
  const composeModal = document.getElementById('compose-modal');
  if (compose && composeModal) {
    const openers = [document.getElementById('open-compose'), document.getElementById('open-compose-empty')].filter(Boolean);
    const closers = Array.from(composeModal.querySelectorAll('[data-compose-close]'));
    const search = document.getElementById('recipient-search');
    const chips = document.getElementById('token-chips');
    const placeholder = document.getElementById('token-placeholder');
    const suggestions = document.getElementById('token-suggestions');
    const hiddenWrap = document.getElementById('recipient-hidden-inputs');
    const count = document.getElementById('recipient-count');
    const empty = document.getElementById('recipient-empty');
    const note = document.getElementById('recipient-note');
    const audienceNote = document.getElementById('audience-note');
    const audienceSelect = document.getElementById('audience');
    const tokenField = document.getElementById('token-field');
    const options = Array.from(compose.querySelectorAll('.suggestion[data-id]'));
    const selected = new Map(); // id -> {id,name,role}

    function audience() {
      return audienceSelect ? (audienceSelect.value || '') : '';
    }

    function openModal() {
      composeModal.hidden = false;
      document.body.classList.add('modal-open');
      window.setTimeout(() => { if (search && !search.disabled) search.focus(); }, 40);
    }
    function closeModal() {
      composeModal.hidden = true;
      document.body.classList.remove('modal-open');
    }

    function renderChips() {
      if (!chips) return;
      chips.querySelectorAll('.token-chip').forEach((n) => n.remove());
      selected.forEach((p) => {
        const chip = document.createElement('span');
        chip.className = 'token-chip';
        chip.innerHTML = '<span class="token-chip-name"></span><button type="button" class="token-chip-remove" aria-label="Remove recipient">×</button>';
        chip.querySelector('.token-chip-name').textContent = p.name;
        chip.querySelector('.token-chip-remove').addEventListener('click', () => {
          selected.delete(p.id);
          sync();
          if (search) search.focus();
        });
        chips.appendChild(chip);
      });
      if (placeholder) placeholder.hidden = selected.size > 0 || !!audience();
      if (hiddenWrap) {
        hiddenWrap.innerHTML = '';
        selected.forEach((p) => {
          const input = document.createElement('input');
          input.type = 'hidden';
          input.name = 'recipient_ids';
          input.value = p.id;
          hiddenWrap.appendChild(input);
        });
      }
    }

    function sync() {
      const mode = audience();
      const q = ((search && search.value) || '').trim().toLowerCase();
      let visible = 0;

      options.forEach((opt) => {
        const id = opt.getAttribute('data-id');
        const text = (opt.getAttribute('data-search') || '').toLowerCase();
        const isPicked = selected.has(id);
        const show = !mode && !isPicked && (!q || text.indexOf(q) !== -1);
        opt.hidden = !show;
        opt.classList.toggle('is-picked', isPicked);
        if (show) visible += 1;
      });

      compose.querySelectorAll('.suggestion-group').forEach((group) => {
        const any = Array.from(group.querySelectorAll('.suggestion')).some((opt) => !opt.hidden);
        group.hidden = !any;
      });

      if (empty) empty.hidden = !!mode || visible !== 0;
      if (count) {
        if (mode === 'staff') count.textContent = 'All staff';
        else if (mode === 'parents') count.textContent = 'All parents';
        else if (mode === 'all') count.textContent = 'Everyone';
        else count.textContent = selected.size + ' selected';
      }
      if (search) {
        search.disabled = !!mode;
        search.placeholder = mode ? 'Group selected' : (selected.size ? 'Add another person…' : 'Type a name or role…');
        if (mode) search.value = '';
      }
      if (tokenField) tokenField.classList.toggle('is-disabled', !!mode);
      if (suggestions) suggestions.classList.toggle('is-disabled', !!mode);
      if (note) {
        if (mode === 'staff') note.textContent = 'This message will be sent to all active staff members.';
        else if (mode === 'parents') note.textContent = 'This message will be sent to all active parents/guardians.';
        else if (mode === 'all') note.textContent = 'This message will be sent to all active staff and parents.';
        else note.textContent = selected.size ? 'Click a chip’s × to remove someone, or keep typing to add more.' : 'Type to search, then click a person to add them.';
      }
      if (audienceNote) {
        audienceNote.textContent = mode ? 'A group is selected. Choose “Selected people” to pick individuals.' : 'Pick specific people, or choose a group.';
      }

      renderChips();
    }

    function addRecipient(opt) {
      if (audience()) return;
      const id = opt.getAttribute('data-id');
      if (!id || selected.has(id)) return;
      selected.set(id, {
        id: id,
        name: opt.getAttribute('data-name') || 'Recipient',
        role: opt.getAttribute('data-role') || ''
      });
      if (search) search.value = '';
      sync();
      if (search) search.focus();
    }

    openers.forEach((btn) => btn.addEventListener('click', openModal));
    closers.forEach((btn) => btn.addEventListener('click', closeModal));
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && !composeModal.hidden) closeModal();
    });

    options.forEach((opt) => opt.addEventListener('click', () => addRecipient(opt)));
    if (search) {
      search.addEventListener('input', sync);
      search.addEventListener('focus', () => { if (tokenField) tokenField.classList.add('is-focused'); sync(); });
      search.addEventListener('keydown', (e) => {
        if (e.key === 'Backspace' && !search.value && selected.size && !audience()) {
          const last = Array.from(selected.keys()).pop();
          selected.delete(last);
          sync();
        }
        if (e.key === 'Enter') {
          const first = options.find((opt) => !opt.hidden);
          if (first) { e.preventDefault(); addRecipient(first); }
        }
      });
    }
    if (tokenField) {
      tokenField.addEventListener('click', (e) => {
        if (e.target.closest('.token-chip-remove') || e.target.closest('.suggestion')) return;
        if (search && !search.disabled) search.focus();
      });
    }
    document.addEventListener('click', (e) => {
      if (tokenField && !tokenField.contains(e.target)) tokenField.classList.remove('is-focused');
    });
    if (audienceSelect) audienceSelect.addEventListener('change', () => {
      if (audience()) {
        selected.clear();
        if (search) search.value = '';
      }
      sync();
    });

    compose.addEventListener('submit', (e) => {
      const mode = audience();
      if (!mode && selected.size === 0) {
        e.preventDefault();
        const btn = compose.querySelector('button[type="submit"]');
        if (btn) btn.disabled = false;
        if (note) note.textContent = 'Select at least one person, or choose a group.';
        if (search) search.focus();
        if (tokenField) tokenField.classList.add('is-focused');
      }
    });

    sync();
  }
})();
