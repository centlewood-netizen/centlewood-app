'use client';

import Image from 'next/image';
import Link from 'next/link';
import { useParams, useRouter, useSearchParams } from 'next/navigation';
import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react';
import { useI18n } from '../../../../../components/I18nProvider';
import { ApiError, apiRequest, getApiErrorMessage } from '../../../../../lib/api';
import { localePath } from '../../../../../lib/i18n';
import AdminThemeToggle, { useAdminTheme } from '../../../AdminThemeToggle';
import dashboardStyles from '../../../AdminDashboard.module.css';
import GroupAssignmentPanel from './GroupAssignmentPanel';
import styles from './ModelAdmin.module.css';

type AdminField = {
  name: string;
  input_name: string;
  label: string;
  type: string;
  required: boolean;
  help_text: string;
  initial: string | number | boolean | string[] | null;
  choices: { value: string; label: string }[];
  sensitive: boolean;
  hidden: boolean;
  disabled: boolean;
  related_model: {
    app_label: string;
    model_name: string;
    can_add: boolean;
    can_change: boolean;
    can_view: boolean;
  } | null;
};

type AdminFieldset = {
  name: string;
  description: string;
  fields: string[];
};

type AdminInlineForm = { index: number; fields: AdminField[] };

type AdminInline = {
  prefix: string;
  label: string;
  can_add: boolean;
  can_change: boolean;
  can_delete: boolean;
  initial_forms: number;
  total_forms: number;
  min_num: number;
  max_num: number;
  fieldsets: AdminFieldset[];
  forms: AdminInlineForm[];
  prototype: AdminField[];
};

type InlineValidationErrors = {
  forms: Record<string, string[]>[];
  non_form_errors: string[];
};

type FormSchema = {
  app_label: string;
  model_name: string;
  label: string;
  label_plural: string;
  id: string | null;
  representation: string;
  can_add: boolean;
  can_change: boolean;
  can_delete: boolean;
  fieldsets: AdminFieldset[];
  fields: AdminField[];
  readonly_fields: { name: string; label: string; value: unknown }[];
  inlines: AdminInline[];
};

type ListData = {
  label: string;
  label_plural: string;
  can_add: boolean;
  can_change: boolean;
  columns: { name: string; label: string }[];
  rows: {
    id: string;
    representation: string;
    values: Record<string, unknown>;
  }[];
  count: number;
  page: number;
  pages: number;
};

type AdminApp = {
  name: string;
  app_label: string;
  models: { name: string; app_label: string; model_name: string }[];
};
type AdminDashboardData = {
  is_superuser: boolean;
  apps: AdminApp[];
  team_management: boolean;
  can_create_group: boolean;
};
type CurrentUser = { username: string; email: string };

const words = {
  fr: {
    back: 'Tableau de bord', add: 'Ajouter', edit: 'Modifier', save: 'Enregistrer',
    saveAndAdd: 'Enregistrer et ajouter un autre', saveAndContinue: 'Enregistrer et continuer',
    addEpisode: 'Ajouter un épisode', addInline: 'Ajouter',
    today: 'Aujourd’hui', now: 'Maintenant',
    cancel: 'Annuler', delete: 'Supprimer', search: 'Rechercher', loading: 'Chargement…',
    empty: 'Aucun élément trouvé.', error: 'Impossible de charger cette page.',
    confirmDelete: 'Voulez-vous vraiment supprimer cet élément ?', previous: 'Précédent',
    next: 'Suivant', page: 'Page', of: 'sur', home: 'Accueil',
    analytics: 'Analytiques', logs: 'Journal d’activité', users: 'Utilisateurs',
    team: 'Gestion des équipes', teamAssignment: 'Affecter un utilisateur',
    createGroup: 'Créer un groupe',
    site: 'Voir le site', logout: 'Déconnexion', manage: 'Administration',
  },
  en: {
    back: 'Dashboard', add: 'Add', edit: 'Edit', save: 'Save',
    saveAndAdd: 'Save and add another', saveAndContinue: 'Save and continue editing',
    addEpisode: 'Add an episode', addInline: 'Add',
    today: 'Today', now: 'Now',
    cancel: 'Cancel', delete: 'Delete', search: 'Search', loading: 'Loading…',
    empty: 'No entries found.', error: 'This page could not be loaded.',
    confirmDelete: 'Are you sure you want to delete this entry?', previous: 'Previous',
    next: 'Next', page: 'Page', of: 'of', home: 'Home',
    analytics: 'Analytics', logs: 'Activity log', users: 'Users',
    team: 'Team management', teamAssignment: 'Assign a user', createGroup: 'Create a group',
    site: 'View site', logout: 'Log out', manage: 'Administration',
  },
  sw: {
    back: 'Dashibodi', add: 'Ongeza', edit: 'Hariri', save: 'Hifadhi',
    saveAndAdd: 'Hifadhi na uongeze nyingine', saveAndContinue: 'Hifadhi na uendelee kuhariri',
    addEpisode: 'Ongeza kipindi', addInline: 'Ongeza',
    today: 'Leo', now: 'Sasa hivi',
    cancel: 'Ghairi', delete: 'Futa', search: 'Tafuta', loading: 'Inapakia…',
    empty: 'Hakuna matokeo.', error: 'Ukurasa hauwezi kupakiwa.',
    confirmDelete: 'Una uhakika unataka kufuta kipengee hiki?', previous: 'Iliyotangulia',
    next: 'Inayofuata', page: 'Ukurasa', of: 'ya', home: 'Nyumbani',
    analytics: 'Takwimu', logs: 'Kumbukumbu za shughuli', users: 'Watumiaji',
    team: 'Usimamizi wa kikundi', teamAssignment: 'Ongeza mtumiaji',
    createGroup: 'Unda kikundi',
    site: 'Tazama tovuti', logout: 'Ondoka', manage: 'Usimamizi',
  },
  rn: {
    back: 'Ibiro vy’ubuyobozi', add: 'Ongerako', edit: 'Hindura', save: 'Bika',
    saveAndAdd: 'Bika wongereko ikindi', saveAndContinue: 'Bika ubandanye guhindura',
    addEpisode: 'Ongerako igice', addInline: 'Ongerako',
    today: 'Uyu munsi', now: 'Ubu',
    cancel: 'Kureka', delete: 'Siba', search: 'Rondera', loading: 'Biriko birafunguka…',
    empty: 'Nta vyabonetse.', error: 'Uru rupapuro ntirushobora gufunguka.',
    confirmDelete: 'Urashaka vy’ukuri gusiba iki kintu?', previous: 'Inyuma',
    next: 'Imbere', page: 'Urupapuro', of: 'kuri', home: 'Ahabanza',
    analytics: 'Ivyegeranyo', logs: 'Ibikorwa', users: 'Abakoresha',
    team: 'Gucungera umugwi', teamAssignment: 'Ongerako uwukoresha',
    createGroup: 'Rema umugwi',
    site: 'Raba urubuga', logout: 'Sohoka', manage: 'Ubuyobozi',
  },
} as const;

const appIcons: Record<string, string> = {
  actualite: '▤',
  auth: '◈',
  contenttypes: '▱',
  films: '▦',
  maliste: '▮',
  sites: '◎',
  socialaccount: '◉',
  series: '▣',
  tendances: '↗',
};

const appOrder = [
  'actualite', 'auth', 'contenttypes', 'socialaccount', 'films',
  'maliste', 'series', 'sites', 'tendances',
];

function displayValue(value: unknown): string {
  if (value === null || value === undefined) return '';
  if (typeof value === 'string') return value;
  if (typeof value === 'object') return JSON.stringify(value);
  return String(value);
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function errorMap(value: unknown): Record<string, string[]> {
  if (!isRecord(value)) return {};
  return Object.fromEntries(Object.entries(value).map(([name, errors]) => [
    name,
    Array.isArray(errors) ? errors.map(String) : [String(errors)],
  ]));
}

function inlineErrorMap(value: unknown): Record<string, InlineValidationErrors> {
  if (!isRecord(value)) return {};
  return Object.fromEntries(Object.entries(value).map(([prefix, errors]) => {
    const data = isRecord(errors) ? errors : {};
    return [prefix, {
      forms: Array.isArray(data.forms) ? data.forms.map(errorMap) : [],
      non_form_errors: Array.isArray(data.non_form_errors)
        ? data.non_form_errors.map(String)
        : [],
    }];
  }));
}

export default function ModelAdminPage() {
  const params = useParams<{ appLabel: string; modelName: string; action?: string[] }>();
  const router = useRouter();
  const searchParams = useSearchParams();
  const routeQuery = searchParams.toString();
  const { locale } = useI18n();
  const { isDark, toggleTheme } = useAdminTheme();
  const t = words[locale];
  const appLabel = params.appLabel;
  const modelName = params.modelName;
  const action = params.action || [];
  const isAdd = action[0] === 'add';
  const isFilmAddForm = appLabel.toLowerCase() === 'films'
    && modelName.toLowerCase() === 'film'
    && isAdd;
  const isEdit = action.length === 2 && action[1] === 'change';
  const isGroupAssignment = appLabel === 'auth'
    && modelName === 'group'
    && isAdd
    && searchParams.get('mode') !== 'create';
  const objectId = isEdit ? action[0] : '';
  const basePath = `/admin/${appLabel}/${modelName}/`;
  const apiPath = `admin/models/${encodeURIComponent(appLabel)}/${encodeURIComponent(modelName)}/`;
  const [formSchema, setFormSchema] = useState<FormSchema | null>(null);
  const [listData, setListData] = useState<ListData | null>(null);
  const [apps, setApps] = useState<AdminApp[]>([]);
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [teamManagement, setTeamManagement] = useState(false);
  const [isSuperuser, setIsSuperuser] = useState(false);
  const [canCreateGroup, setCanCreateGroup] = useState(false);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [inlineCounts, setInlineCounts] = useState<Record<string, number>>({});
  const [additionalEpisodeCount, setAdditionalEpisodeCount] = useState(0);
  const [fieldValues, setFieldValues] = useState<Record<string, string>>({});
  const [serieType, setSerieType] = useState('');
  const [fieldErrors, setFieldErrors] = useState<Record<string, string[]>>({});
  const [filmTitleSuggestions, setFilmTitleSuggestions] = useState<string[]>([]);
  const [inlineErrors, setInlineErrors] = useState<Record<string, InlineValidationErrors>>({});
  const [relationChoices, setRelationChoices] = useState<
    Record<string, { value: string; label: string }[]>
  >({});
  const [selectedMultiselects, setSelectedMultiselects] = useState<Record<string, string[]>>({});

  const editMode = isAdd || isEdit;
  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [dashboard, currentUser] = await Promise.all([
        apiRequest<AdminDashboardData>('admin/dashboard/'),
        apiRequest<CurrentUser>('auth/profile/'),
      ]);
      setApps([...dashboard.apps].sort((a, b) => {
        const indexA = appOrder.indexOf(a.app_label.toLowerCase());
        const indexB = appOrder.indexOf(b.app_label.toLowerCase());
        return (indexA < 0 ? appOrder.length : indexA) - (indexB < 0 ? appOrder.length : indexB);
      }));
      setIsSuperuser(dashboard.is_superuser);
      setTeamManagement(dashboard.team_management);
      setCanCreateGroup(dashboard.can_create_group);
      setUser(currentUser);
      if (isGroupAssignment) {
        setFormSchema(null);
        setListData(null);
      } else if (isAdd) {
        const formQuery = new URLSearchParams(routeQuery);
        formQuery.set('form', 'add');
        const result = await apiRequest<FormSchema>(`${apiPath}?${formQuery}`);
        setFormSchema(result);
      } else if (isEdit && objectId) {
        const result = await apiRequest<FormSchema>(
          `${apiPath}${encodeURIComponent(objectId)}/${routeQuery ? `?${routeQuery}` : ''}`,
        );
        setFormSchema(result);
      } else {
        const searchParams = new URLSearchParams({ page: String(page) });
        if (query) searchParams.set('q', query);
        const result = await apiRequest<ListData>(`${apiPath}?${searchParams}`);
        setListData(result);
      }
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, t.error, t.error));
    } finally {
      setLoading(false);
    }
  }, [apiPath, isAdd, isEdit, isGroupAssignment, objectId, page, query, routeQuery, t.error]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (!isFilmAddForm) {
      setFilmTitleSuggestions([]);
      return;
    }

    let active = true;
    apiRequest<{ titles: string[] }>('admin/film-title-suggestions/')
      .then((result) => {
        if (active) setFilmTitleSuggestions(result.titles);
      })
      .catch((requestError: unknown) => {
        if (active) setError(getApiErrorMessage(requestError, t.error, t.error));
      });

    return () => {
      active = false;
    };
  }, [isFilmAddForm, t.error]);

  useEffect(() => {
    if (!formSchema) return;
    setInlineCounts(Object.fromEntries(
      formSchema.inlines.map((inline) => [inline.prefix, inline.total_forms]),
    ));
    setAdditionalEpisodeCount(0);
    setRelationChoices({});
    setSelectedMultiselects({});
    setFieldValues(Object.fromEntries(
      formSchema.fields
        .filter((field) => field.type === 'select')
        .map((field) => [field.input_name || field.name, displayValue(field.initial)]),
    ));
    setSerieType(displayValue(
      formSchema.fields.find((field) => field.name === 'type_serie')?.initial,
    ));
  }, [formSchema]);

  useEffect(() => {
    function handleRelatedObject(event: MessageEvent<unknown>) {
      if (event.origin !== window.location.origin || !isRecord(event.data)) return;
      const { type, field, id, label } = event.data;
      if (
        (type !== 'centlewood-admin-related-saved'
          && type !== 'centlewood-admin-related-deleted')
        || typeof field !== 'string'
        || typeof id !== 'string'
      ) {
        return;
      }

      const fields = [
        ...(formSchema?.fields ?? []),
        ...(formSchema?.inlines.flatMap((inline) => [
          ...inline.forms.flatMap((form) => form.fields),
          ...inline.prototype,
        ]) ?? []),
      ];
      const relationField = fields.find((item) => item.input_name === field);
      if (type === 'centlewood-admin-related-deleted') {
        setRelationChoices((current) => ({
          ...current,
          [field]: (current[field] || relationField?.choices || [])
            .filter((choice) => choice.value !== id),
        }));
        if (relationField?.type === 'multiselect') {
          setSelectedMultiselects((current) => ({
            ...current,
            [field]: (
              current[field]
              || (Array.isArray(relationField.initial) ? relationField.initial : [])
            ).filter((value) => value !== id),
          }));
        } else {
          setFieldValues((current) => current[field] === id
            ? { ...current, [field]: '' }
            : current);
        }
        return;
      }
      if (typeof label !== 'string') return;

      setRelationChoices((current) => {
        const choices = current[field] || relationField?.choices || [];
        return {
          ...current,
          [field]: choices.some((choice) => choice.value === id)
            ? choices
            : [...choices, { value: id, label }],
        };
      });
      if (relationField?.type === 'multiselect') {
        setSelectedMultiselects((current) => ({
          ...current,
          [field]: [...new Set([
            ...(current[field] || (
              Array.isArray(relationField.initial) ? relationField.initial : []
            )),
            id,
          ])],
        }));
      } else {
        setFieldValues((current) => ({ ...current, [field]: id }));
      }
    }

    window.addEventListener('message', handleRelatedObject);
    return () => window.removeEventListener('message', handleRelatedObject);
  }, [formSchema]);

  const title = useMemo(
    () => (isGroupAssignment ? t.teamAssignment : null)
      || formSchema?.label
      || listData?.label_plural
      || modelName,
    [formSchema?.label, isGroupAssignment, listData?.label_plural, modelName, t.teamAssignment],
  );

  async function submitForm(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!formSchema) return;
    const submitter = (event.nativeEvent as SubmitEvent).submitter;
    const submitAction = submitter instanceof HTMLButtonElement ? submitter.value : 'save';
    setSaving(true);
    setError('');
    const formData = new FormData(event.currentTarget);
    setFieldErrors({});
    setInlineErrors({});
    for (const field of formSchema.fields) {
      const inputName = field.input_name || field.name;
      if (field.type === 'checkbox' && !formData.has(inputName)) {
        formData.append(inputName, 'false');
      }
    }
    if (submitAction === 'addanother') formData.set('_addanother', '1');
    if (submitAction === 'continue') formData.set('_continue', '1');
    try {
      const method = isAdd ? 'POST' : 'PATCH';
      const path = isAdd
        ? `${apiPath}${routeQuery ? `?${routeQuery}` : ''}`
        : `${apiPath}${encodeURIComponent(objectId)}/${routeQuery ? `?${routeQuery}` : ''}`;
      const result = await apiRequest<{
        id: string;
        representation: string;
        redirect_url?: string | null;
      }>(
        path,
        { method, body: formData },
      );
      const relatedField = searchParams.get('related_field');
      if (searchParams.get('_popup') === '1' && relatedField && window.opener) {
        window.opener.postMessage({
          type: 'centlewood-admin-related-saved',
          field: relatedField,
          id: result.id,
          label: result.representation,
        }, window.location.origin);
        window.close();
        return;
      }
      if (result.redirect_url) {
        router.push(localePath(result.redirect_url, locale));
      } else if (submitAction === 'addanother') {
        router.push(localePath(`${basePath}add/`, locale));
      } else if (submitAction === 'continue') {
        const savedId = formSchema.id || result.id;
        router.push(localePath(`${basePath}${encodeURIComponent(savedId)}/change/`, locale));
      } else {
        router.push(localePath(basePath, locale));
      }
    } catch (requestError) {
      if (requestError instanceof ApiError) {
        const payload = isRecord(requestError.payload) ? requestError.payload : {};
        setFieldErrors(errorMap(payload.fields));
        setInlineErrors(inlineErrorMap(payload.inlines));
      }
      setError(getApiErrorMessage(requestError, t.error, t.error));
    } finally {
      setSaving(false);
    }
  }

  async function deleteEntry() {
    if (!formSchema?.id || !window.confirm(t.confirmDelete)) return;
    setSaving(true);
    setError('');
    try {
      await apiRequest(
        `${apiPath}${encodeURIComponent(formSchema.id)}/${routeQuery ? `?${routeQuery}` : ''}`,
        {
        method: 'DELETE',
        },
      );
      const relatedField = searchParams.get('related_field');
      if (searchParams.get('_popup') === '1' && relatedField && window.opener) {
        window.opener.postMessage({
          type: 'centlewood-admin-related-deleted',
          field: relatedField,
          id: formSchema.id,
        }, window.location.origin);
        window.close();
        return;
      }
      router.push(localePath(basePath, locale));
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, t.error, t.error));
      setSaving(false);
    }
  }

  function isVisibleField(field: AdminField, inputName: string, scope: AdminField[]) {
    if (appLabel === 'series' && inputName.startsWith('episode_') && serieType !== 'mini_serie') {
      return false;
    }
    if (appLabel !== 'series' && appLabel !== 'tendances') return true;

    const dateSuffix = inputName.endsWith('date_programmation')
      ? 'date_programmation'
      : inputName.endsWith('date_sortie')
        ? 'date_sortie'
        : '';
    if (!dateSuffix) return true;
    const statusName = inputName.slice(0, -dateSuffix.length) + 'statut';
    const statusField = scope.find((item) => (item.input_name || item.name) === statusName);
    const status = fieldValues[statusName] ?? displayValue(statusField?.initial);
    return dateSuffix === 'date_programmation' ? status === 'programme' : status === 'publie';
  }

  function renderField(
    field: AdminField,
    key: string,
    inputName = field.input_name || field.name,
    initial = field.initial,
    scope: AdminField[] = formSchema?.fields || [],
    requiredOverride = field.required,
  ) {
    if (!isVisibleField(field, inputName, scope)) return null;
    const disabled = field.disabled || (!isAdd && !formSchema?.can_change);
    const related = field.related_model;
    const relatedPath = related
      ? `/admin/${related.app_label}/${related.model_name}/`
      : '';
    const relatedQuery = `?_popup=1&related_field=${encodeURIComponent(inputName)}`;
    const selectedId = fieldValues[inputName]
      ?? (Array.isArray(initial) ? initial[0] : displayValue(initial));
    const commonProps = { name: inputName, disabled };
    const isGroupRelationCheckboxes = (
      field.type === 'multiselect'
      && appLabel.toLowerCase() === 'auth'
      && modelName.toLowerCase() === 'group'
      && (field.name === 'members' || field.name === 'permissions')
    );

    if (field.hidden) {
      return (
        <input
          key={key}
          type="hidden"
          name={inputName}
          value={displayValue(initial)}
        />
      );
    }

    if (isGroupRelationCheckboxes) {
      const choices = relationChoices[inputName] || field.choices;
      const selectedValues = selectedMultiselects[inputName]
        ?? (Array.isArray(initial) ? initial : []);

      return (
        <fieldset className={`${styles.field} ${styles.checkboxField}`} key={key} disabled={disabled}>
          <legend>{field.label}{field.required ? ' *' : ''}</legend>
          <div className={styles.checkboxOptionList}>
            {choices.map((choice) => (
              <label className={styles.checkboxOption} key={`${inputName}-${choice.value}`}>
                <input
                  type="checkbox"
                  name={inputName}
                  value={choice.value}
                  checked={selectedValues.includes(choice.value)}
                  disabled={disabled}
                  onChange={(event) => {
                    const checked = event.currentTarget.checked;
                    setSelectedMultiselects((current) => {
                      const values = current[inputName]
                        ?? (Array.isArray(initial) ? initial : []);
                      return {
                        ...current,
                        [inputName]: checked
                          ? [...new Set([...values, choice.value])]
                          : values.filter((value) => value !== choice.value),
                      };
                    });
                  }}
                />
                <span>{choice.label}</span>
              </label>
            ))}
          </div>
          {field.help_text && <small>{field.help_text}</small>}
          {(fieldErrors[inputName] || fieldErrors[field.name])?.map((message, index) => (
            <small className={styles.validationError} key={`${inputName}-error-${index}`} role="alert">
              {message}
            </small>
          ))}
          {related && (
            <span className={styles.relatedActions}>
              {related.can_add && (() => {
                const addUrl = `${localePath(`${relatedPath}add/`, locale)}${relatedQuery}`;
                return (
                  <Link
                    href={addUrl}
                    onClick={(event) => {
                      event.preventDefault();
                      window.open(addUrl, 'centlewood-admin-related', 'popup,width=1000,height=800');
                    }}
                  >
                    + {t.add}
                  </Link>
                );
              })()}
            </span>
          )}
        </fieldset>
      );
    }

    return (
      <label className={styles.field} key={key}>
        <span>{field.label}{field.required ? ' *' : ''}</span>
        {field.type === 'textarea' ? (
          <textarea
            {...commonProps}
            defaultValue={displayValue(initial)}
            required={requiredOverride}
          />
        ) : field.type === 'select' || field.type === 'multiselect' ? (
          <select
            {...commonProps}
            {...(field.type === 'multiselect'
              ? { value: selectedMultiselects[inputName] || (Array.isArray(initial) ? initial : []) }
              : { value: fieldValues[inputName] ?? displayValue(initial) })}
            multiple={field.type === 'multiselect'}
            required={requiredOverride}
            onChange={(event) => {
              if (field.type === 'multiselect') {
                const values = Array.from(
                  event.currentTarget.selectedOptions,
                  (option) => option.value,
                );
                setSelectedMultiselects((current) => ({ ...current, [inputName]: values }));
              } else {
                const nextValue = event.currentTarget.value;
                setFieldValues((values) => ({ ...values, [inputName]: nextValue }));
                if (field.name === 'type_serie') setSerieType(nextValue);
              }
            }}
          >
            {!field.required && field.type === 'select' && <option value="" />}
            {(relationChoices[inputName] || field.choices).map((choice) => (
              <option key={`${inputName}-${choice.value}`} value={choice.value}>{choice.label}</option>
            ))}
          </select>
        ) : field.type === 'checkbox' ? (
          <input
            type="checkbox"
            name={inputName}
            value="true"
            defaultChecked={initial === true}
            disabled={disabled}
          />
        ) : field.type === 'split-datetime' ? (
          <span className={styles.splitDateTime}>
            <input
              type="date"
              name={`${inputName}_0`}
              defaultValue={displayValue(initial).split('T')[0]}
              required={requiredOverride}
              disabled={disabled}
              aria-label={`${field.label} date`}
            />
            <button
              className={styles.dateShortcut}
              type="button"
              disabled={disabled}
              onClick={(event) => {
                const now = new Date(Date.now() - new Date().getTimezoneOffset() * 60000)
                  .toISOString();
                const dateInput = event.currentTarget.parentElement?.querySelector('input[type="date"]');
                if (dateInput instanceof HTMLInputElement) dateInput.value = now.slice(0, 10);
              }}
            >
              {t.today}
            </button>
            <input
              type="time"
              name={`${inputName}_1`}
              defaultValue={displayValue(initial).split('T')[1]?.slice(0, 5) || ''}
              required={requiredOverride}
              disabled={disabled}
              aria-label={`${field.label} heure`}
            />
            <button
              className={styles.dateShortcut}
              type="button"
              disabled={disabled}
              onClick={(event) => {
                const now = new Date(Date.now() - new Date().getTimezoneOffset() * 60000)
                  .toISOString();
                const timeInput = event.currentTarget.parentElement?.querySelector('input[type="time"]');
                if (timeInput instanceof HTMLInputElement) timeInput.value = now.slice(11, 16);
              }}
            >
              {t.now}
            </button>
          </span>
        ) : (
          <input
            type={field.type === 'password' ? 'password' : field.type}
            name={inputName}
            defaultValue={field.type === 'file' ? undefined : displayValue(initial)}
            required={requiredOverride && (isAdd || field.type !== 'file')}
            autoComplete={
              field.sensitive
                ? 'new-password'
                : field.name === 'titre'
                  ? 'off'
                  : undefined
            }
            list={isFilmAddForm && inputName === 'titre' ? 'film-title-suggestions' : undefined}
            disabled={disabled}
          />
        )}
        {field.help_text && <small>{field.help_text}</small>}
        {(fieldErrors[inputName] || fieldErrors[field.name])?.map((message, index) => (
          <small className={styles.validationError} key={`${inputName}-error-${index}`} role="alert">
            {message}
          </small>
        ))}
        {related && (
          <span className={styles.relatedActions}>
            {related.can_add && (() => {
              const addUrl = `${localePath(`${relatedPath}add/`, locale)}${relatedQuery}`;
              return (
                <Link
                  href={addUrl}
                  onClick={(event) => {
                    event.preventDefault();
                    window.open(addUrl, 'centlewood-admin-related', 'popup,width=1000,height=800');
                  }}
                >
                  + {t.add}
                </Link>
              );
            })()}
            {selectedId && (related.can_change || related.can_view) && (
              (() => {
                const changeUrl = `${localePath(`${relatedPath}${encodeURIComponent(selectedId)}/change/`, locale)}${related.can_change ? relatedQuery : ''}`;
                return (
                  <Link
                    href={changeUrl}
                    target={related.can_change ? undefined : '_blank'}
                    rel={related.can_change ? undefined : 'noreferrer'}
                    onClick={related.can_change ? (event) => {
                      event.preventDefault();
                      window.open(changeUrl, 'centlewood-admin-related', 'popup,width=1000,height=800');
                    } : undefined}
                  >
                    {related.can_change ? t.edit : t.manage}
                  </Link>
                );
              })()
            )}
          </span>
        )}
      </label>
    );
  }

  function inlineFormFields(inline: AdminInline, index: number) {
    const existing = inline.forms[index]?.fields;
    if (existing) return existing;
    return inline.prototype.map((field) => ({
      ...field,
      input_name: field.input_name.replace('__prefix__', String(index)),
      initial: field.type === 'checkbox' ? false : '',
    }));
  }

  function renderInline(inline: AdminInline) {
    const count = inlineCounts[inline.prefix] ?? inline.total_forms;
    return (
      <section className={styles.inlineGroup} key={inline.prefix}>
        <h2>{inline.label}</h2>
        <input type="hidden" name={`${inline.prefix}-TOTAL_FORMS`} value={count} />
        <input type="hidden" name={`${inline.prefix}-INITIAL_FORMS`} value={inline.initial_forms} />
        <input type="hidden" name={`${inline.prefix}-MIN_NUM_FORMS`} value={inline.min_num} />
        <input type="hidden" name={`${inline.prefix}-MAX_NUM_FORMS`} value={inline.max_num} />
        {Array.from({ length: count }, (_, index) => {
          const fields = inlineFormFields(inline, index);
          const errors = inlineErrors[inline.prefix]?.forms[index] || {};
          return (
            <fieldset className={styles.inlineForm} key={`${inline.prefix}-${index}`}>
              <legend>{inline.label} {index + 1}</legend>
              <div className={styles.inlineFields}>
                {fields.map((field) => renderField(
                  field,
                  `${inline.prefix}-${index}-${field.name}`,
                  field.input_name,
                  field.initial,
                  fields,
                  index < inline.initial_forms,
                ))}
              </div>
              {Object.values(errors).flat().map((message, errorIndex) => (
                <small className={styles.validationError} key={`${inline.prefix}-${index}-error-${errorIndex}`} role="alert">
                  {message}
                </small>
              ))}
            </fieldset>
          );
        })}
        {inlineErrors[inline.prefix]?.non_form_errors.map((message, index) => (
          <small className={styles.validationError} key={`${inline.prefix}-formset-error-${index}`} role="alert">
            {message}
          </small>
        ))}
        {inline.can_add && count < inline.max_num && (
          <button
            className="filter-chip"
            type="button"
            onClick={() => setInlineCounts((counts) => ({
              ...counts,
              [inline.prefix]: (counts[inline.prefix] ?? inline.total_forms) + 1,
            }))}
          >
            + {t.addInline}
          </button>
        )}
      </section>
    );
  }

  const pagePath = localePath(basePath, locale);
  const dashboardPath = localePath('/admin', locale);
  const activeApp = appLabel.toLowerCase();

  return (
    <main
      className={`${dashboardStyles.adminDashboard} ${styles.modelAdmin}`}
      data-admin-theme={isDark ? 'dark' : 'light'}
    >
      <aside className="admin-sidebar">
        <Link className="admin-brand" href={localePath('/', locale)}>
          <Image
            className="admin-brand-logo"
            src="/images/centlewood.png"
            alt=""
            width={48}
            height={48}
          />
          <span>CENTLEWOOD</span>
        </Link>
        <nav className="admin-sidebar-nav" aria-label={t.manage}>
          <Link className="admin-sidebar-link" href={dashboardPath}>
            <span aria-hidden="true">⌂</span>{t.home}
          </Link>
          {apps.map((app) => {
            const firstModel = app.models[0];
            if (!firstModel) return null;
            return (
              <Link
                className={`admin-sidebar-link${activeApp === app.app_label.toLowerCase() ? ' active' : ''}`}
                href={localePath(`/admin/${firstModel.app_label}/${firstModel.model_name}/`, locale)}
                key={app.app_label}
              >
                <span aria-hidden="true">{appIcons[app.app_label.toLowerCase()] || '◈'}</span>
                {app.name}
              </Link>
            );
          })}
          {teamManagement && (
            <Link
              className={`admin-sidebar-link${isGroupAssignment ? ' active' : ''}`}
              href={localePath('/admin/auth/group/add/', locale)}
            >
              <span aria-hidden="true">♟</span>{t.team}
            </Link>
          )}
          {isSuperuser && (
            <>
              <Link className="admin-sidebar-link" href={localePath('/dashboard/admin/analytics', locale)}>
                <span aria-hidden="true">▥</span>{t.analytics}
              </Link>
              <Link className="admin-sidebar-link" href={localePath('/dashboard/admin/logs', locale)}>
                <span aria-hidden="true">☷</span>{t.logs}
              </Link>
              <Link className="admin-sidebar-link" href={localePath('/dashboard/admin/users', locale)}>
                <span aria-hidden="true">♟</span>{t.users}
              </Link>
            </>
          )}
        </nav>
        <Link className="admin-sidebar-logout" href={localePath('/logout-confirm', locale)}>
          <span aria-hidden="true">⇥</span>{t.logout}
        </Link>
      </aside>

      <section className="admin-main">
        <header className="admin-topbar">
          {!editMode ? (
            <form
              className="admin-search"
              role="search"
              onSubmit={(event) => {
                event.preventDefault();
                setPage(1);
                setQuery(search.trim());
              }}
            >
              <label className="visually-hidden" htmlFor="admin-model-search">{t.search}</label>
              <span aria-hidden="true">⌕</span>
              <input
                id="admin-model-search"
                type="search"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder={t.search}
              />
              <kbd aria-hidden="true">↵</kbd>
            </form>
          ) : (
            <div className="admin-panel-context">{t.manage}</div>
          )}
          <div className="admin-topbar-actions">
            <AdminThemeToggle isDark={isDark} onToggle={toggleTheme} />
            <span className="admin-user-avatar" aria-hidden="true">
              {(user?.username || 'C').slice(0, 1).toUpperCase()}
            </span>
            <span className="admin-user-email" title={user?.email}>
              {user?.email || user?.username || 'CENTLEWOOD'}
            </span>
            <Link className="admin-topbar-link" href={localePath('/', locale)}>
              ↗ <span>{t.site}</span>
            </Link>
            <Link className="admin-topbar-link" href={localePath('/logout-confirm', locale)}>
              ⇥ <span>{t.logout}</span>
            </Link>
          </div>
        </header>

        <div className="admin-dashboard-content">
          <section className={`admin-panel-content ${styles.modelContent}`}>
            <div className="admin-panel-heading">
              <div>
                <p className="admin-panel-eyebrow">{appLabel}</p>
                <h1>
                  {isGroupAssignment
                    ? title
                    : editMode
                      ? `${isAdd ? t.add : t.edit} : ${title}`
                      : title}
                </h1>
              </div>
              <div className={styles.headingActions}>
                {isGroupAssignment && canCreateGroup && (
                  <Link
                    className="filter-chip"
                    href={localePath(`${basePath}add/?mode=create`, locale)}
                  >
                    + {t.createGroup}
                  </Link>
                )}
                {!editMode && listData?.can_add && (
                  <Link className="filter-chip" href={localePath(`${basePath}add/`, locale)}>
                    + {t.add}
                  </Link>
                )}
                <Link className="admin-panel-back" href={dashboardPath}>← {t.back}</Link>
              </div>
            </div>

            {error && <p className="admin-error" role="alert">{error}</p>}
            {loading && <p className="status">{t.loading}</p>}

            {!loading && isGroupAssignment && <GroupAssignmentPanel />}

            {!loading && !editMode && listData && (
              <>
                <div className="admin-table-wrap">
                  <table className="admin-table">
                    <thead>
                      <tr>
                        {listData.columns.map((column) => <th key={column.name}>{column.label}</th>)}
                        <th aria-label={t.edit} />
                      </tr>
                    </thead>
                    <tbody>
                      {listData.rows.map((row) => (
                        <tr key={row.id}>
                          {listData.columns.map((column) => (
                            <td key={column.name}>{displayValue(row.values[column.name])}</td>
                          ))}
                          <td>
                            {listData.can_change ? (
                              <Link href={localePath(`${basePath}${encodeURIComponent(row.id)}/change/`, locale)}>
                                {t.edit}
                              </Link>
                            ) : row.representation}
                          </td>
                        </tr>
                      ))}
                      {listData.rows.length === 0 && (
                        <tr><td colSpan={listData.columns.length + 1}>{t.empty}</td></tr>
                      )}
                    </tbody>
                  </table>
                </div>
                <div className={`${styles.pagination} admin-pagination`}>
                  <button className="filter-chip" disabled={listData.page <= 1} onClick={() => setPage((value) => value - 1)}>
                    {t.previous}
                  </button>
                  <span>{t.page} {listData.page} {t.of} {listData.pages}</span>
                  <button className="filter-chip" disabled={listData.page >= listData.pages} onClick={() => setPage((value) => value + 1)}>
                    {t.next}
                  </button>
                </div>
              </>
            )}

            {!loading && editMode && formSchema && (
              <form className={`admin-user-form ${styles.form}`} onSubmit={submitForm}>
                {isFilmAddForm && (
                  <datalist id="film-title-suggestions">
                    {filmTitleSuggestions.map((title) => (
                      <option key={title} value={title} />
                    ))}
                  </datalist>
                )}
                {(() => {
                  const episodeField = (name: string) =>
                    /^episode_(titre|video_file|statut|date_programmation|date_sortie)$/.test(name);
                  const fieldMap = new Map(formSchema.fields.map((field) => [field.name, field]));
                  const readonlyMap = new Map(formSchema.readonly_fields.map((field) => [field.name, field]));
                  const groupedNames = new Set(formSchema.fieldsets.flatMap((fieldset) => fieldset.fields));
                  return (
                    <>
                      {formSchema.fieldsets.map((fieldset, index) => {
                        const content = fieldset.fields.filter((name) =>
                          !episodeField(name) && name !== 'episode_submit_button',
                        );
                        if (!content.some((name) => fieldMap.has(name) || readonlyMap.has(name))) return null;
                        return (
                          <fieldset className={styles.formGroup} key={`${fieldset.name}-${index}`}>
                            {fieldset.name && <legend>{fieldset.name}</legend>}
                            {fieldset.description && <p className={styles.groupDescription}>{fieldset.description}</p>}
                            <div className={styles.fieldGrid}>
                              {content.map((name) => {
                                const field = fieldMap.get(name);
                                if (field) return renderField(field, name);
                                const readonly = readonlyMap.get(name);
                                return readonly ? (
                                  <div className={styles.field} key={name}>
                                    <span>{readonly.label}</span>
                                    <output>{displayValue(readonly.value)}</output>
                                  </div>
                                ) : null;
                              })}
                            </div>
                          </fieldset>
                        );
                      })}
                      {formSchema.fields
                        .filter((field) => !groupedNames.has(field.name) && !episodeField(field.name))
                        .map((field) => renderField(field, field.name))}
                      {formSchema.readonly_fields
                        .filter((field) => !groupedNames.has(field.name) && field.name !== 'episode_submit_button')
                        .map((field) => (
                          <div className={styles.field} key={field.name}>
                            <span>{field.label}</span>
                            <output>{displayValue(field.value)}</output>
                          </div>
                        ))}
                    </>
                  );
                })()}
                {(() => {
                  const episodeFields = formSchema.fields.filter((field) =>
                    /^episode_(titre|video_file|statut|date_programmation|date_sortie)$/.test(field.name),
                  );
                  if (!episodeFields.length || (appLabel === 'series' && serieType !== 'mini_serie')) {
                    return null;
                  }
                  return (
                    <section className={styles.formGroup}>
                      <h2>{t.addEpisode}</h2>
                      <div className={styles.fieldGrid}>
                        {episodeFields.map((field) => renderField(field, field.name))}
                      </div>
                      {Array.from({ length: additionalEpisodeCount }, (_, index) => {
                        const clonedFields = episodeFields.map((field) => ({
                          ...field,
                          input_name: (field.input_name || field.name).replace(
                            /^episode_/,
                            `episode_${index}_`,
                          ),
                          initial: field.type === 'checkbox' ? false : field.initial,
                        }));
                        return (
                          <fieldset className={styles.episodeFields} key={`episode-${index}`}>
                            <legend>{t.addEpisode} {index + 2}</legend>
                            <div className={styles.fieldGrid}>
                              {clonedFields.map((field) => renderField(
                                field,
                                field.input_name,
                                field.input_name,
                                field.initial,
                                clonedFields,
                              ))}
                            </div>
                          </fieldset>
                        );
                      })}
                      <button
                        className="filter-chip"
                        type="button"
                        onClick={() => setAdditionalEpisodeCount((count) => count + 1)}
                      >
                        + {t.addEpisode}
                      </button>
                    </section>
                  );
                })()}
                {formSchema.inlines.map(renderInline)}
                <div className={styles.actions}>
                  {(isAdd || formSchema.can_change) && (
                    <button
                      className="filter-chip"
                      disabled={saving}
                      type="submit"
                      name="save_action"
                      value="save"
                    >
                      {saving ? t.loading : t.save}
                    </button>
                  )}
                  {(isAdd || formSchema.can_change) && (
                    <>
                      <button
                        className="filter-chip"
                        disabled={saving}
                        type="submit"
                        name="save_action"
                        value="addanother"
                      >
                        {t.saveAndAdd}
                      </button>
                      <button
                        className="filter-chip"
                        disabled={saving}
                        type="submit"
                        name="save_action"
                        value="continue"
                      >
                        {t.saveAndContinue}
                      </button>
                    </>
                  )}
                  <Link className="admin-panel-back" href={pagePath}>{t.cancel}</Link>
                  {isEdit && formSchema.can_delete && (
                    <button
                      className={styles.deleteButton}
                      disabled={saving}
                      type="button"
                      onClick={() => void deleteEntry()}
                    >
                      {t.delete}
                    </button>
                  )}
                </div>
              </form>
            )}
          </section>
        </div>
      </section>
    </main>
  );
}
