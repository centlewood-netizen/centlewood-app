'use client';

import { useEffect, useRef, useState, type FormEvent } from 'react';
import { useI18n } from '../../../../../components/I18nProvider';
import { apiRequest, getApiErrorMessage } from '../../../../../lib/api';
import styles from './ModelAdmin.module.css';

type TeamOption = { id: string; name: string };
type TeamMember = {
  id: string;
  name: string;
  username: string;
  email: string;
  is_manager: boolean;
  can_remove: boolean;
};
type UserOption = { id: string; name: string; username: string; email: string };
type GroupPermission = { id: string; label: string };
type TeamData = {
  groups: TeamOption[];
  group_id: string;
  permissions: GroupPermission[];
  permission_options: GroupPermission[];
  members: TeamMember[];
  users: UserOption[];
  can_delegate: boolean;
  can_edit_permissions: boolean;
};

const words = {
  fr: {
    user: 'Name — rechercher un utilisateur',
    search: 'Nom d’utilisateur ou e-mail',
    chooseUser: 'Choisir le compte',
    chooseGroup: 'Groupe existant',
    searchHint: 'Saisissez au moins 1 caractère.',
    noUsers: 'Aucun compte correspondant disponible.',
    members: 'Membres du groupe',
    noMembers: 'Aucun membre dans ce groupe.',
    permissions: 'Fonctionnalités autorisées par ce groupe',
    noPermissions: 'Aucune permission définie pour ce groupe.',
    savePermissions: 'Enregistrer les fonctionnalités du groupe',
    savingPermissions: 'Enregistrement…',
    permissionsSaved: 'Les fonctionnalités du groupe ont été mises à jour.',
    removeSelectedFeatures: 'Retirer les fonctionnalités sélectionnées',
    removingFeatures: 'Retrait des fonctionnalités…',
    featuresRemoved: 'Les fonctionnalités sélectionnées ont été retirées du groupe.',
    confirmRemoveFeatures: 'Retirer les fonctionnalités sélectionnées de ce groupe ?',
    restoreAllFeatures: 'Rétablir toutes les fonctionnalités',
    restoringAllFeatures: 'Rétablissement…',
    allFeaturesRestored: 'Toutes les fonctionnalités disponibles ont été rétablies.',
    confirmRestoreAll: 'Rétablir toutes les fonctionnalités disponibles pour ce groupe ?',
    add: 'Ajouter au groupe',
    manage: 'Autoriser ce membre à gérer les membres de ce groupe',
    manager: 'Gestionnaire',
    success: 'Le compte a été ajouté au groupe.',
    removed: 'Le membre a été retiré du groupe.',
    error: 'Impossible de charger ou modifier les membres.',
    loading: 'Chargement…',
    cancel: 'Annuler',
    remove: 'Retirer',
    confirmRemove: 'Retirer ce compte du groupe ?',
    noGroups: 'Aucun groupe existant. Créez d’abord un groupe avec ses permissions.',
  },
  en: {
    user: 'Name — search for a user',
    search: 'Username or email',
    chooseUser: 'Choose account',
    chooseGroup: 'Existing group',
    searchHint: 'Enter at least 1 character.',
    noUsers: 'No matching account is available.',
    members: 'Group members',
    noMembers: 'This group has no members.',
    permissions: 'Features allowed by this group',
    noPermissions: 'No permissions are defined for this group.',
    savePermissions: 'Save group features',
    savingPermissions: 'Saving…',
    permissionsSaved: 'Group features have been updated.',
    removeSelectedFeatures: 'Remove selected features',
    removingFeatures: 'Removing features…',
    featuresRemoved: 'The selected features were removed from the group.',
    confirmRemoveFeatures: 'Remove the selected features from this group?',
    restoreAllFeatures: 'Restore all features',
    restoringAllFeatures: 'Restoring…',
    allFeaturesRestored: 'All available features have been restored.',
    confirmRestoreAll: 'Restore all available features for this group?',
    add: 'Add to group',
    manage: 'Allow this member to manage this group’s members',
    manager: 'Manager',
    success: 'The account was added to the group.',
    removed: 'The member was removed from the group.',
    error: 'Could not load or update group members.',
    loading: 'Loading…',
    cancel: 'Cancel',
    remove: 'Remove',
    confirmRemove: 'Remove this account from the group?',
    noGroups: 'There are no groups yet. Create a group and assign its permissions first.',
  },
  sw: {
    user: 'Name — tafuta mtumiaji',
    search: 'Jina la mtumiaji au barua pepe',
    chooseUser: 'Chagua akaunti',
    chooseGroup: 'Kikundi kilichopo',
    searchHint: 'Andika angalau herufi 1.',
    noUsers: 'Hakuna akaunti inayolingana.',
    members: 'Wanachama wa kikundi',
    noMembers: 'Hakuna wanachama katika kikundi hiki.',
    permissions: 'Vipengele vinavyoruhusiwa na kikundi hiki',
    noPermissions: 'Hakuna ruhusa zilizowekwa kwa kikundi hiki.',
    savePermissions: 'Hifadhi vipengele vya kikundi',
    savingPermissions: 'Inahifadhi…',
    permissionsSaved: 'Vipengele vya kikundi vimesasishwa.',
    removeSelectedFeatures: 'Ondoa vipengele vilivyochaguliwa',
    removingFeatures: 'Inaondoa vipengele…',
    featuresRemoved: 'Vipengele vilivyochaguliwa vimeondolewa kwenye kikundi.',
    confirmRemoveFeatures: 'Ondoa vipengele vilivyochaguliwa kwenye kikundi hiki?',
    restoreAllFeatures: 'Rejesha vipengele vyote',
    restoringAllFeatures: 'Inarejesha…',
    allFeaturesRestored: 'Vipengele vyote vinavyopatikana vimerejeshwa.',
    confirmRestoreAll: 'Rejesha vipengele vyote vinavyopatikana kwa kikundi hiki?',
    add: 'Ongeza kwenye kikundi',
    manage: 'Ruhusu mwanachama huyu kusimamia wanachama wa kikundi',
    manager: 'Msimamizi',
    success: 'Akaunti imeongezwa kwenye kikundi.',
    removed: 'Mwanachama ameondolewa kwenye kikundi.',
    error: 'Imeshindikana kupakia au kubadilisha wanachama.',
    loading: 'Inapakia…',
    cancel: 'Ghairi',
    remove: 'Ondoa',
    confirmRemove: 'Ondoa akaunti hii kwenye kikundi?',
    noGroups: 'Hakuna vikundi. Unda kikundi na uweke ruhusa zake kwanza.',
  },
  rn: {
    user: 'Name — rondera uwukoresha',
    search: 'Izina ry’uwukoresha canke imeyili',
    chooseUser: 'Hitamwo konti',
    chooseGroup: 'Umugwi usanzweho',
    searchHint: 'Andika nibura inyuguti 1.',
    noUsers: 'Nta konti ijanye n’ivyo urondera.',
    members: 'Abari mu mugwi',
    noMembers: 'Nta muntu ari muri uyu mugwi.',
    permissions: 'Ibikorwa vyemewe n’uyu mugwi',
    noPermissions: 'Nta burenganzira bwashizweho kuri uyu mugwi.',
    savePermissions: 'Bika ibikorwa vy’umugwi',
    savingPermissions: 'Biriko birabikwa…',
    permissionsSaved: 'Ibikorwa vy’umugwi vyarahinduwe.',
    removeSelectedFeatures: 'Kuramwo ibikorwa vyatoranijwe',
    removingFeatures: 'Biriko birakuramwo ibikorwa…',
    featuresRemoved: 'Ibikorwa vyatoranijwe vyakuwe mu mugwi.',
    confirmRemoveFeatures: 'Kuramwo ibikorwa vyatoranijwe muri uyu mugwi?',
    restoreAllFeatures: 'Subizaho ibikorwa vyose',
    restoringAllFeatures: 'Biriko birasubizwaho…',
    allFeaturesRestored: 'Ibikorwa vyose biriho vyarasubijweho.',
    confirmRestoreAll: 'Subizaho ibikorwa vyose biriho muri uyu mugwi?',
    add: 'Ongerera mu mugwi',
    manage: 'Emera uyu muntu gucungera abagize uyu mugwi',
    manager: 'Umucungera',
    success: 'Konti yongewe mu mugwi.',
    removed: 'Uwo muntu yakuwe mu mugwi.',
    error: 'Ntivyashobotse gufungura canke guhindura abagize umugwi.',
    loading: 'Biriko birafunguka…',
    cancel: 'Kureka',
    remove: 'Kuramwo',
    confirmRemove: 'Kuramwo iyi konti muri uyu mugwi?',
    noGroups: 'Nta migwi iriho. Banza ureme umugwi n’uburenganzira bwawo.',
  },
} as const;

export default function GroupAssignmentPanel() {
  const { locale } = useI18n();
  const t = words[locale];
  const [data, setData] = useState<TeamData | null>(null);
  const [selectedGroup, setSelectedGroup] = useState('');
  const [search, setSearch] = useState('');
  const [selectedUser, setSelectedUser] = useState('');
  const [selectedPermissionIds, setSelectedPermissionIds] = useState<string[]>([]);
  const [manageMembers, setManageMembers] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [savingPermissions, setSavingPermissions] = useState(false);
  const [restoringAllPermissions, setRestoringAllPermissions] = useState(false);
  const [removing, setRemoving] = useState('');
  const [removingPermissions, setRemovingPermissions] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const permissionSelectionGroup = useRef('');

  useEffect(() => {
    let active = true;
    const timer = window.setTimeout(async () => {
      setLoading(true);
      setError('');
      const query = new URLSearchParams();
      if (selectedGroup) query.set('group_id', selectedGroup);
      if (search.trim().length >= 1) query.set('q', search.trim());
      try {
        const result = await apiRequest<TeamData>(
          `admin/group-management/?${query.toString()}`,
        );
        if (!active) return;
        setData(result);
        if (permissionSelectionGroup.current !== result.group_id) {
          permissionSelectionGroup.current = result.group_id;
          const editablePermissionIds = new Set(
            result.permission_options.map((permission) => permission.id),
          );
          setSelectedPermissionIds(
            result.permissions
              .filter((permission) => editablePermissionIds.has(permission.id))
              .map((permission) => permission.id),
          );
        }
        if (!selectedGroup && result.group_id) setSelectedGroup(result.group_id);
      } catch (requestError) {
        if (active) setError(getApiErrorMessage(requestError, t.error, t.error));
      } finally {
        if (active) setLoading(false);
      }
    }, search.trim().length >= 1 ? 250 : 0);

    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [search, selectedGroup, t.error]);

  async function addMember(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedGroup || !selectedUser) return;
    setSaving(true);
    setError('');
    setNotice('');
    try {
      await apiRequest('admin/group-management/', {
        method: 'POST',
        body: JSON.stringify({
          group_id: selectedGroup,
          user_id: selectedUser,
          ...(data?.can_delegate ? { manage_members: manageMembers } : {}),
        }),
      });
      setSelectedUser('');
      setSearch('');
      setManageMembers(false);
      setNotice(t.success);
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, t.error, t.error));
    } finally {
      setSaving(false);
    }
  }

  async function removeMember(member: TeamMember) {
    if (!member.can_remove || !selectedGroup || !window.confirm(t.confirmRemove)) return;
    setRemoving(member.id);
    setError('');
    setNotice('');
    const query = new URLSearchParams({
      group_id: selectedGroup,
      user_id: member.id,
    });
    try {
      await apiRequest(`admin/group-management/?${query.toString()}`, { method: 'DELETE' });
      setData((current) => current
        ? { ...current, members: current.members.filter((item) => item.id !== member.id) }
        : current);
      setNotice(t.removed);
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, t.error, t.error));
    } finally {
      setRemoving('');
    }
  }

  async function applyPermissions(permissionIds: string[], successMessage: string) {
    if (
      !selectedGroup
      || !data?.can_edit_permissions
      || savingPermissions
      || removingPermissions
    ) return;
    setSavingPermissions(true);
    setError('');
    setNotice('');
    try {
      const result = await apiRequest<{ permissions: GroupPermission[] }>(
        'admin/group-management/',
        {
          method: 'PATCH',
          body: JSON.stringify({
            group_id: selectedGroup,
            permission_ids: permissionIds,
          }),
        },
      );
      setData((current) => current
        ? { ...current, permissions: result.permissions }
        : current);
      const editablePermissionIds = new Set(
        data.permission_options.map((permission) => permission.id),
      );
      setSelectedPermissionIds(
        result.permissions
          .filter((permission) => editablePermissionIds.has(permission.id))
          .map((permission) => permission.id),
      );
      setNotice(successMessage);
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, t.error, t.error));
    } finally {
      setSavingPermissions(false);
    }
  }

  async function savePermissions(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await applyPermissions(selectedPermissionIds, t.permissionsSaved);
  }

  async function restoreAllPermissions() {
    const allPermissionIds = data?.permission_options.map((permission) => permission.id) || [];
    if (
      !data?.can_edit_permissions
      || !selectedGroup
      || allPermissionIds.length === 0
      || savingPermissions
      || removingPermissions
      || !window.confirm(t.confirmRestoreAll)
    ) return;
    setSelectedPermissionIds(allPermissionIds);
    setRestoringAllPermissions(true);
    try {
      await applyPermissions(allPermissionIds, t.allFeaturesRestored);
    } finally {
      setRestoringAllPermissions(false);
    }
  }

  async function removeSelectedPermissions() {
    if (
      !selectedGroup
      || !data?.can_edit_permissions
      || savingPermissions
      || removingPermissions
      || selectedPermissionIds.length === 0
      || !window.confirm(t.confirmRemoveFeatures)
    ) return;
    const permissionIds = [...selectedPermissionIds];
    setRemovingPermissions(true);
    setError('');
    setNotice('');
    try {
      const result = await apiRequest<{ permissions: GroupPermission[] }>(
        'admin/group-management/',
        {
          method: 'PATCH',
          body: JSON.stringify({
            group_id: selectedGroup,
            remove_permission_ids: permissionIds,
          }),
        },
      );
      setData((current) => current
        ? { ...current, permissions: result.permissions }
        : current);
      setSelectedPermissionIds((current) => (
        current.filter((id) => !permissionIds.includes(id))
      ));
      setNotice(t.featuresRemoved);
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, t.error, t.error));
    } finally {
      setRemovingPermissions(false);
    }
  }

  return (
    <div className={`admin-user-form ${styles.form}`}>
      {error && <p className="admin-error" role="alert">{error}</p>}
      {notice && <p className={styles.teamNotice} role="status">{notice}</p>}
      {loading && <p className="status">{t.loading}</p>}
      {!loading && data && (
        <>
          {data.groups.length === 0 ? (
            <p className={styles.groupDescription}>{t.noGroups}</p>
          ) : (
            <>
              <form className={styles.formGroup} onSubmit={addMember}>
                <div className={styles.fieldGrid}>
                  <label className={styles.field}>
                    <span>{t.user}</span>
                    <input
                      type="search"
                      autoComplete="off"
                      value={search}
                      placeholder={t.search}
                      onChange={(event) => {
                        setSearch(event.target.value);
                        setSelectedUser('');
                      }}
                    />
                    <small>{t.searchHint}</small>
                  </label>
                  <label className={styles.field}>
                    <span>{t.chooseUser}</span>
                    <select
                      value={selectedUser}
                      onChange={(event) => setSelectedUser(event.target.value)}
                      required
                      disabled={search.trim().length < 1}
                    >
                      <option value="" />
                      {(data.users || []).map((user) => (
                        <option value={user.id} key={user.id}>
                          {user.name} — {user.email}
                        </option>
                      ))}
                    </select>
                    {search.trim().length >= 1 && data.users.length === 0 && (
                      <small>{t.noUsers}</small>
                    )}
                  </label>
                  <label className={styles.field}>
                    <span>{t.chooseGroup}</span>
                    <select
                      value={selectedGroup}
                      onChange={(event) => {
                        setSelectedGroup(event.target.value);
                        setSearch('');
                        setSelectedUser('');
                        setManageMembers(false);
                      }}
                      disabled={savingPermissions || removingPermissions}
                    >
                      {data.groups.map((group) => (
                        <option value={group.id} key={group.id}>{group.name}</option>
                      ))}
                    </select>
                  </label>
                </div>
                {data.can_delegate && (
                  <label className={styles.field}>
                    <span>
                      <input
                        type="checkbox"
                        checked={manageMembers}
                        onChange={(event) => setManageMembers(event.target.checked)}
                      />
                      {' '}{t.manage}
                    </span>
                  </label>
                )}
                <div className={styles.actions}>
                  <button className="filter-chip" type="submit" disabled={saving || !selectedUser}>
                    {saving ? t.loading : t.add}
                  </button>
                </div>
              </form>

              <section className={styles.formGroup}>
                <h2>{t.permissions}</h2>
                {data.can_edit_permissions ? (
                  data.permission_options.length === 0 ? (
                    <p className={styles.groupDescription}>{t.noPermissions}</p>
                  ) : (
                    <form onSubmit={savePermissions}>
                      <ul className={styles.teamPermissionEditor}>
                        {data.permission_options.map((permission) => (
                          <li key={permission.id}>
                            <label className={styles.teamPermissionOption}>
                              <input
                                type="checkbox"
                                disabled={savingPermissions || removingPermissions}
                                checked={selectedPermissionIds.includes(permission.id)}
                                onChange={(event) => {
                                  setSelectedPermissionIds((current) => (
                                    event.target.checked
                                      ? [...current, permission.id]
                                      : current.filter((id) => id !== permission.id)
                                  ));
                                }}
                              />
                              {permission.label}
                            </label>
                          </li>
                        ))}
                      </ul>
                      <div className={styles.actions}>
                        <button
                          className="filter-chip"
                          type="submit"
                          disabled={savingPermissions || removingPermissions}
                        >
                          {savingPermissions ? t.savingPermissions : t.savePermissions}
                        </button>
                        <button
                          className="filter-chip"
                          type="button"
                          disabled={savingPermissions || removingPermissions || selectedPermissionIds.length === 0}
                          onClick={() => void removeSelectedPermissions()}
                        >
                          {removingPermissions ? t.removingFeatures : t.removeSelectedFeatures}
                        </button>
                        <button
                          className="filter-chip"
                          type="button"
                          disabled={savingPermissions || removingPermissions || data.permission_options.length === 0}
                          onClick={() => void restoreAllPermissions()}
                        >
                          {restoringAllPermissions ? t.restoringAllFeatures : t.restoreAllFeatures}
                        </button>
                      </div>
                    </form>
                  )
                ) : data.permissions.length === 0 ? (
                  <p className={styles.groupDescription}>{t.noPermissions}</p>
                ) : (
                  <ul className={styles.teamPermissionList}>
                    {data.permissions.map((permission) => (
                      <li key={permission.id}>{permission.label}</li>
                    ))}
                  </ul>
                )}
              </section>

              <section className={styles.formGroup}>
                <h2>{t.members}</h2>
                {data.members.length === 0 ? (
                  <p className={styles.groupDescription}>{t.noMembers}</p>
                ) : (
                  <ul className={styles.teamMemberList}>
                    {data.members.map((member) => (
                      <li key={member.id}>
                        <span>
                          <strong>{member.name}</strong>
                          <small>{member.email}</small>
                          {member.is_manager && (
                            <span className={styles.teamManager}>{t.manager}</span>
                          )}
                        </span>
                        {member.can_remove && (
                          <button
                            className={styles.teamRemove}
                            type="button"
                            disabled={Boolean(removing)}
                            onClick={() => void removeMember(member)}
                          >
                            {removing === member.id ? t.loading : t.remove}
                          </button>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </section>
            </>
          )}
        </>
      )}
    </div>
  );
}
