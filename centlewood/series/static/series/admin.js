(function () {
    function updatePublicationField(field, visibleStatus, statusSelector) {
        const inline = field.closest('.inline-related');
        const form = field.closest('form');
        const scope = inline || form;

        if (!scope) {
            return;
        }

        const status = scope.querySelector(
            statusSelector || 'select[name="statut"], select[name$="-statut"]'
        );
        if (!status) {
            return;
        }

        const isVisible = status.value === visibleStatus;
        field.hidden = !isVisible;
        field.setAttribute('aria-hidden', String(!isVisible));
    }

    function refreshPublicationFields(root) {
        root.querySelectorAll('.form-row.field-date_programmation')
            .forEach(function (field) {
                updatePublicationField(field, 'programme');
            });
        root.querySelectorAll('.form-row.field-date_publication')
            .forEach(function (field) {
                updatePublicationField(field, 'publie');
            });
        root.querySelectorAll('.form-row.field-date_sortie')
            .forEach(function (field) {
                updatePublicationField(field, 'publie');
            });
        root.querySelectorAll('.form-row[class*="field-episode"][class*="date_programmation"]')
            .forEach(function (field) {
                const fieldName = field.className.match(
                    /field-(episode(?:_\d+)?)_date_programmation/
                );
                if (fieldName) {
                    updatePublicationField(
                        field,
                        'programme',
                        '#id_' + fieldName[1] + '_statut'
                    );
                }
            });
        root.querySelectorAll('.form-row[class*="field-episode"][class*="date_sortie"]')
            .forEach(function (field) {
                const fieldName = field.className.match(
                    /field-(episode(?:_\d+)?)_date_sortie/
                );
                if (fieldName) {
                    updatePublicationField(
                        field,
                        'publie',
                        '#id_' + fieldName[1] + '_statut'
                    );
                }
            });
    }

    function refreshMiniSeriesEpisodeFields() {
        const typeField = document.querySelector('#id_type_serie');
        const episodeFields = document.querySelectorAll('.mini-series-episode-fields');
        const addEpisodeButton = document.querySelector('.mini-series-episode-submit');

        if (!typeField) {
            return;
        }

        const isMiniSeries = typeField.value === 'mini_serie';
        episodeFields.forEach(function (fieldset) {
            fieldset.hidden = !isMiniSeries;
        });
        const submitRow = addEpisodeButton && addEpisodeButton.closest('.form-row');
        if (submitRow) {
            submitRow.hidden = !isMiniSeries;
        }
    }

    function addMiniSeriesEpisodeFields(button) {
        const fieldset = button.closest('fieldset');
        if (!fieldset) {
            return;
        }

        const existingFieldsets = document.querySelectorAll(
            'fieldset.mini-series-episode-fields'
        );
        const episodeIndex = existingFieldsets.length;
        const nextEpisodeNumber = Number(button.dataset.nextEpisodeNumber);
        const nextFieldset = fieldset.cloneNode(true);
        const buttonRow = nextFieldset.querySelector(
            '.mini-series-episode-submit'
        );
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
            if (field.type === 'checkbox' || field.type === 'radio') {
                field.checked = false;
            } else {
                field.value = '';
            }

            if (label) {
                label.htmlFor = newId;
            }
        });

        const heading = nextFieldset.querySelector('h2');
        if (heading) {
            heading.textContent = 'Épisode ' + nextEpisodeNumber;
        }
        button.dataset.nextEpisodeNumber = String(nextEpisodeNumber + 1);
        button.textContent = 'Ajouter l’épisode ' + (nextEpisodeNumber + 1);
        fieldset.insertAdjacentElement('afterend', nextFieldset);
        refreshMiniSeriesEpisodeFields();
        refreshPublicationFields(nextFieldset);
    }

    document.addEventListener('DOMContentLoaded', function () {
        refreshPublicationFields(document);
        refreshMiniSeriesEpisodeFields();

        document.addEventListener('click', function (event) {
            const button = event.target.closest('.mini-series-episode-submit');
            if (button) {
                addMiniSeriesEpisodeFields(button);
            }
        });

        document.addEventListener('change', function (event) {
            if (event.target.matches('select[name="statut"], select[name$="-statut"]')) {
                const inline = event.target.closest('.inline-related');
                refreshPublicationFields(inline || document);
            }
            if (event.target.matches('select[name^="episode_"][name$="_statut"]')) {
                refreshPublicationFields(event.target.closest('fieldset') || document);
            }
            if (event.target.matches('#id_type_serie')) {
                refreshMiniSeriesEpisodeFields();
            }
        });

        const content = document.querySelector('#content-main');
        if (content) {
            new MutationObserver(function (mutations) {
                mutations.forEach(function (mutation) {
                    mutation.addedNodes.forEach(function (node) {
                        if (node.nodeType === Node.ELEMENT_NODE) {
                            refreshPublicationFields(node);
                        }
                    });
                });
            }).observe(content, { childList: true, subtree: true });
        }
    });
})();
