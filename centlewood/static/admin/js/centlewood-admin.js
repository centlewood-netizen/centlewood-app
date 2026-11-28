document.addEventListener('DOMContentLoaded', function () {
  var themeKey = 'centlewood-admin-theme';

  function applyTheme(theme) {
    document.documentElement.dataset.adminTheme = theme;
    document.body.dataset.adminTheme = theme;
  }

  applyTheme(localStorage.getItem(themeKey) === 'dark' ? 'dark' : 'light');

  window.addEventListener('storage', function (event) {
    if (event.key === themeKey) {
      applyTheme(event.newValue === 'dark' ? 'dark' : 'light');
    }
  });

  var search = document.getElementById('cw-admin-menu-search');
  if (!search) return;

  var links = Array.from(document.querySelectorAll('.cw-admin-nav-link, .cw-dashboard-link'));
  var groups = Array.from(document.querySelectorAll('.cw-admin-nav-group'));
  var emptyState = document.getElementById('cw-admin-search-empty');

  search.addEventListener('input', function () {
    var query = search.value.trim().toLocaleLowerCase();

    links.forEach(function (link) {
      link.hidden = !link.textContent.toLocaleLowerCase().includes(query);
    });

    groups.forEach(function (group) {
      group.hidden = !group.querySelector('.cw-admin-nav-link:not([hidden])');
    });

    if (emptyState) {
      emptyState.hidden = !query || links.some(function (link) {
        return !link.hidden;
      });
    }
  });

  search.addEventListener('keydown', function (event) {
    if (event.key === 'Escape') {
      search.value = '';
      search.dispatchEvent(new Event('input', { bubbles: true }));
    }
  });
});
