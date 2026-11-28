(function () {
    const dashboard = document.querySelector('.centle-admin-dashboard');
    if (!dashboard) return;

    const search = document.querySelector('#cw-dashboard-search');
    const cards = Array.from(dashboard.querySelectorAll('[data-search-card]'));
    const noResults = dashboard.querySelector('.cw-no-results');

    if (search) {
        search.addEventListener('input', () => {
            const query = search.value.trim().toLocaleLowerCase();
            let visibleCards = 0;

            cards.forEach((card) => {
                let visibleModels = 0;
                card.querySelectorAll('[data-search-model]').forEach((row) => {
                    const matches = row.textContent.toLocaleLowerCase().includes(query);
                    row.hidden = !matches;
                    if (matches) visibleModels += 1;
                });

                const matchesApp = card.querySelector('h3').textContent.toLocaleLowerCase().includes(query);
                const visible = !query || matchesApp || visibleModels > 0;
                card.hidden = !visible;
                if (visible) visibleCards += 1;
                if (matchesApp && query) {
                    card.querySelectorAll('[data-search-model]').forEach((row) => {
                        row.hidden = false;
                    });
                }
            });

            if (noResults) noResults.hidden = !query || visibleCards > 0;
        });

        if (search.value) search.dispatchEvent(new Event('input', { bubbles: true }));

        document.addEventListener('keydown', (event) => {
            if (event.key === '/' && !['INPUT', 'TEXTAREA'].includes(document.activeElement.tagName)) {
                event.preventDefault();
                search.focus();
            }
        });
    }
})();