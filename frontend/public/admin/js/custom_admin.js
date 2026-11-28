(function () {
  function $(sel) {
    return document.querySelector(sel);
  }

  function $$ (sel) {
    return Array.prototype.slice.call(document.querySelectorAll(sel));
  }

  function normalize(s) {
    return String(s || '').toLowerCase().trim();
  }

  document.addEventListener('DOMContentLoaded', function () {
    // Theme buttons (UI-only stub; no backend/theme persistence in this project)
    const themeButtons = $$('.theme-buttons button');
    themeButtons.forEach(function (btn) {
      btn.addEventListener('click', function () {
        themeButtons.forEach(function (b) {
          b.style.boxShadow = 'none';
        });
        btn.style.boxShadow = '0 6px 18px rgba(0,0,0,.12)';
      });
    });

    // Sidebar active item
    const menuLinks = $$('.lux-sidebar .sidebar-menu a');
    menuLinks.forEach(function (a) {
      a.addEventListener('click', function (e) {
        // Keep navigation behavior for real links; only prevent when href is '#'
        if (a.getAttribute('href') === '#') {
          e.preventDefault();
        }
        menuLinks.forEach(function (x) {
          x.classList.remove('active');
        });
        a.classList.add('active');
      });
    });

    // Admin search: best-effort frontend filtering for cards/tables.
    // - If the admin index contains `.app-list` cards, we filter by caption/title.
    // - Otherwise, we filter `table` rows containing text.
    const searchInput = $('#admin-search');
    if (!searchInput) return;

    searchInput.addEventListener('input', function () {
      const q = normalize(searchInput.value);

      // Cards grid (dashboard-style)
      const cards = $$('.app-list .module, .dashboard-card');
      if (cards.length) {
        cards.forEach(function (card) {
          const text = normalize(card.innerText);
          card.style.display = q === '' || text.includes(q) ? '' : 'none';
        });
        return;
      }

      // Generic tables
      const rows = $$('table tbody tr');
      if (!rows.length) return;
      rows.forEach(function (tr) {
        const text = normalize(tr.innerText);
        tr.style.display = q === '' || text.includes(q) ? '' : 'none';
      });
    });

    // Cmd/Ctrl + K to focus search
    document.addEventListener('keydown', function (e) {
      const isMac = navigator.platform && navigator.platform.toUpperCase().indexOf('MAC') >= 0;
      const cmdOrCtrl = isMac ? e.metaKey : e.ctrlKey;
      if (cmdOrCtrl && (e.key === 'k' || e.key === 'K')) {
        e.preventDefault();
        if (searchInput) searchInput.focus();
      }
    });
  });
})();

