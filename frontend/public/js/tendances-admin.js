(function () {
    function addTendanceEpisodeFields(button) {
        const fieldset = button.closest('fieldset');
        if (!fieldset) {
            return;
        }

        const existingFieldsets = document.querySelectorAll(
            'fieldset.tendance-episode-fields'
        );
        const episodeIndex = existingFieldsets.length - 1;
        const nextEpisodeNumber = Number(button.dataset.nextEpisodeNumber);
        const nextFieldset = fieldset.cloneNode(true);
        const buttonRow = nextFieldset.querySelector('.tendance-episode-submit');
        if (buttonRow) {
            buttonRow.closest('.form-row').remove();
        }

        nextFieldset.querySelectorAll('input, textarea, select').forEach(function (field) {
            if (!field.name.startsWith('episode_')) {
                return;
            }

            const fieldName = field.name.replace(/^episode_(?:\d+_)?/, '');
            const newName = 'episode_' + episodeIndex + '_' + fieldName;
            const newId = 'id_' + newName;
            const label = nextFieldset.querySelector('label[for="' + field.id + '"]');
            field.name = newName;
            field.id = newId;
            field.value = '';

            if (label) {
                label.htmlFor = newId;
            }
        });

        const heading = nextFieldset.querySelector('h2');
        if (heading) {
            heading.textContent = '\u00c9pisode ' + nextEpisodeNumber;
        }

        button.dataset.nextEpisodeNumber = String(nextEpisodeNumber + 1);
        button.textContent = 'Ajouter l\u2019\u00e9pisode ' + (nextEpisodeNumber + 1);
        existingFieldsets[existingFieldsets.length - 1].insertAdjacentElement(
            'afterend',
            nextFieldset
        );
    }

    document.addEventListener('click', function (event) {
        const button = event.target.closest('.tendance-episode-submit');
        if (button) {
            addTendanceEpisodeFields(button);
        }
    });
})();