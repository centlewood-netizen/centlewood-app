'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useEffect, useState, type FormEvent } from 'react';
import { useI18n } from '../../components/I18nProvider';
import { apiRequest } from '../../lib/api';
import { getCountryName } from '../../lib/countries';
import { localePath } from '../../lib/i18n';

type UserProfile = {
  username: string;
  email: string;
  country_of_origin: string;
  date_of_birth: string | null;
  first_name: string;
  last_name: string;
  date_joined: string;
  profile_picture_url: string | null;
  account_type: 'owner' | 'member';
};

type ProfileDraft = Pick<UserProfile, 'email' | 'first_name' | 'last_name'>;
type Member = { id: number; name: string; avatar: string; avatar_url: string | null; is_main_profile: boolean; is_locked: boolean; is_suspended: boolean; has_pin: boolean; has_account_password: boolean };
type SubscriptionData = { plan_type: string; status: string; end_date: string; max_quality: string; max_screens: number; max_profiles: number; selection_required: boolean };
type SubscriptionState = { subscription: SubscriptionData | null; profiles: Member[]; profile_count: number; usable_profile_count: number };
const planOptions = [
  { id: 'daily', label: 'Journalier', amount: '$1.49', period: '/ jour', bif: '≈ 4,125 BIF', quality: 'Qualité HD', screens: '1 écran à la fois', profiles: '1 profil' },
  { id: 'weekly', label: 'Hebdomadaire', amount: '$3.99', period: '/ semaine', bif: '≈ 11,040 BIF', quality: 'Qualité HD', screens: '1 écran à la fois', profiles: '1 profil' },
  { id: 'monthly', label: 'Mensuel', amount: '$8.99', period: '/ mois', bif: '≈ 24,875 BIF', quality: 'Qualité Full HD', screens: '2 écrans à la fois', profiles: '2 profils', featured: true },
  { id: 'yearly', label: 'Annuel', amount: '$89.99', period: '/ an', bif: '≈ 248,750 BIF', quality: 'Qualité Ultra HD (4K)', screens: '4 écrans à la fois', profiles: '4 profils' },
];

function PlanCards({ onChoose, busyPlan }: { onChoose: (plan: string) => void; busyPlan?: string | null }) {
  return <div className="subscription-plans">{planOptions.map((plan) => <article className={`subscription-plan${plan.featured ? ' subscription-plan-featured' : ''}`} key={plan.id}>
    {plan.featured && <div className="subscription-plan-badge">LE PLUS POPULAIRE</div>}
    <h3>Abonnement {plan.label}</h3>
    <p className="subscription-plan-price"><strong>{plan.amount}</strong><span>{plan.period}</span></p>
    <p className="subscription-plan-bif">{plan.bif}</p>
    <ul className="subscription-plan-features">
      <li>Accès illimité à tout le catalogue</li><li>{plan.quality}</li><li>{plan.screens}</li><li>{plan.profiles}</li><li>Annulable à tout moment</li>
    </ul>
    <button className="subscription-plan-choose" type="button" disabled={busyPlan != null} onClick={() => onChoose(plan.id)}>
      {busyPlan === plan.id ? 'Traitement…' : 'Choisir ce plan'}
    </button>
  </article>)}</div>;
}

export default function ProfilePage({
  startEditing = false,
  startPasswordChange = false,
}: {
  startEditing?: boolean;
  startPasswordChange?: boolean;
} = {}) {
  const { locale, t } = useI18n();
  const router = useRouter();
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [draft, setDraft] = useState<ProfileDraft | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [changingPassword, setChangingPassword] = useState(startPasswordChange);
  const [passwordSaving, setPasswordSaving] = useState(false);
  const [editing, setEditing] = useState(startEditing);
  const [passwordForm, setPasswordForm] = useState({ current_password: '', new_password: '' });
  const [feedback, setFeedback] = useState('');
  const [loadError, setLoadError] = useState(false);
  const [membership, setMembership] = useState<SubscriptionState | null>(null);
  const [memberName, setMemberName] = useState('');
  const [memberPin, setMemberPin] = useState('');
  const [memberPassword, setMemberPassword] = useState('');
  const [editingMemberId, setEditingMemberId] = useState<number | null>(null);
  const [memberDraft, setMemberDraft] = useState({ name: '', pin_code: '', account_password: '' });
  const [savingMember, setSavingMember] = useState(false);
  const [viewingMemberId, setViewingMemberId] = useState<number | null>(null);
  const [showMemberPin, setShowMemberPin] = useState(false);
  const [showMemberPassword, setShowMemberPassword] = useState(false);
  const [showNewPin, setShowNewPin] = useState(false);
  const [showNewAccountPassword, setShowNewAccountPassword] = useState(false);
  const [selectedMemberIds, setSelectedMemberIds] = useState<number[]>([]);
  const [savingMemberSelection, setSavingMemberSelection] = useState(false);
  const [savingPhoto, setSavingPhoto] = useState(false);

  useEffect(() => {
    let cancelled = false;
    apiRequest<UserProfile>('auth/profile/')
      .then((user) => {
        if (cancelled) return;
        setProfile(user);
        setDraft({
          email: user.email,
          first_name: user.first_name,
          last_name: user.last_name,
        });
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        setLoadError(true);
        if (error instanceof Error) {
          console.error('Could not load the current user profile.', error);
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    apiRequest<SubscriptionState>('profile/subscription/')
      .then((data) => { if (!cancelled) setMembership(data); })
      .catch(() => { /* The profile page remains usable if membership data is unavailable. */ });
    return () => {
      cancelled = true;
    };
  }, []);

  function choosePlan(planType: string) {
    router.push(localePath(`/subscriptions?plan=${encodeURIComponent(planType)}`, locale));
  }

  async function addMember(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    try {
      await apiRequest<Member>('profile/members/', {
        method: 'POST', body: JSON.stringify({ name: memberName, pin_code: memberPin, account_password: memberPassword }),
      });
      setMembership(await apiRequest<SubscriptionState>('profile/subscription/'));
      setMemberPassword('');
      setShowMemberPin(false);
      setShowMemberPassword(false);
      setMemberName(''); setMemberPin(''); setFeedback('Sous-compte ajouté. Connectez-vous avec le Gmail du titulaire et le mot de passe propre à ce profil.');
    } catch (error: unknown) { setFeedback(error instanceof Error ? error.message : t('requestError')); }
  }

  async function saveMemberSelection(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSavingMemberSelection(true);
    setFeedback('');
    try {
      await apiRequest('profile/subscription/members/', { method: 'POST', body: JSON.stringify({ profile_ids: selectedMemberIds }) });
      setMembership(await apiRequest<SubscriptionState>('profile/subscription/'));
      setFeedback('Les sous-comptes autorisés par cette formule ont été enregistrés.');
    } catch (error) {
      setFeedback(error instanceof Error ? error.message : t('requestError'));
    } finally {
      setSavingMemberSelection(false);
    }
  }

  async function updateMember(member: Member, values: { name?: string; pin_code?: string; account_password?: string; is_suspended?: boolean }) {
    setSavingMember(true);
    setFeedback('');
    try {
      const updated = await apiRequest<Member>(`profile/members/${member.id}/`, {
        method: 'PATCH', body: JSON.stringify(values),
      });
      setMembership((current) => current ? {
        ...current,
        profiles: current.profiles.map((item) => item.id === updated.id ? updated : item),
        usable_profile_count: current.profiles.filter((item) => item.id !== updated.id && !item.is_locked && !item.is_suspended).length
          + Number(!updated.is_locked && !updated.is_suspended),
      } : current);
      setEditingMemberId(null);
      setMemberDraft({ name: '', pin_code: '', account_password: '' });
      setFeedback(values.is_suspended === true ? 'Profil suspendu.' : values.is_suspended === false ? 'Profil réactivé.' : 'Profil mis à jour.');
    } catch (error) {
      setFeedback(error instanceof Error ? error.message : t('requestError'));
    } finally {
      setSavingMember(false);
    }
  }

  async function saveMember(event: FormEvent<HTMLFormElement>, member: Member) {
    event.preventDefault();
    const values: { name: string; pin_code?: string; account_password?: string } = { name: memberDraft.name };
    if (memberDraft.pin_code) values.pin_code = memberDraft.pin_code;
    if (memberDraft.account_password) values.account_password = memberDraft.account_password;
    await updateMember(member, values);
  }

  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!draft) return;
    setSaving(true);
    setFeedback('');
    try {
      const updated = await apiRequest<UserProfile>('auth/profile/', {
        method: 'PATCH',
        body: JSON.stringify(draft),
      });
      setProfile(updated);
      setDraft({
        email: updated.email,
        first_name: updated.first_name,
        last_name: updated.last_name,
      });
      setEditing(false);
      setFeedback(t('profileUpdated'));
    } catch (error: unknown) {
      setFeedback(error instanceof Error ? error.message : t('requestError'));
    } finally {
      setSaving(false);
    }
  }

  async function uploadProfilePhoto(file?: File) {
    if (!file) return;
    const form = new FormData();
    form.append('profile_picture', file);
    setSavingPhoto(true);
    try {
      const updated = await apiRequest<UserProfile>('auth/profile/', { method: 'PATCH', body: form });
      setProfile(updated);
      setFeedback('Photo de profil mise à jour.');
    } catch (error) {
      setFeedback(error instanceof Error ? error.message : t('requestError'));
    } finally {
      setSavingPhoto(false);
    }
  }

  async function uploadMemberPhoto(memberId: number, file?: File) {
    if (!file) return;
    const form = new FormData();
    form.append('avatar_image', file);
    setSavingPhoto(true);
    try {
      const updated = await apiRequest<Member>(`profile/members/${memberId}/photo/`, { method: 'PATCH', body: form });
      setMembership((current) => current ? { ...current, profiles: current.profiles.map((item) => item.id === memberId ? updated : item) } : current);
      setFeedback('Photo du profil mise à jour.');
    } catch (error) {
      setFeedback(error instanceof Error ? error.message : t('requestError'));
    } finally {
      setSavingPhoto(false);
    }
  }

  async function changePassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPasswordSaving(true);
    setFeedback('');
    try {
      await apiRequest<void>('auth/password/change/', {
        method: 'POST',
        body: JSON.stringify(passwordForm),
      });
      setPasswordForm({ current_password: '', new_password: '' });
      setFeedback(t('passwordChanged'));
    } catch (error: unknown) {
      setFeedback(error instanceof Error ? error.message : t('requestError'));
    } finally {
      setPasswordSaving(false);
    }
  }

  const notProvided = t('notProvided');

  return (
    <main className="screen">
      <section className="catalog-layout profile-page">
        <div className="intro profile-page-heading">
          <p className="eyebrow">{t('profileSpace')}</p>
          <h1>{t('profile')}</h1>
          <p className="lede">{t('profileDescription')}</p>
        </div>

        {loading ? (
          <p className="catalog-empty" role="status">{t('loading')}</p>
        ) : loadError || !profile || !draft ? (
          <div className="catalog-empty" role="alert">
            <p>{loadError ? t('profileAuthRequired') : t('backendUnavailable')}</p>
            {loadError && (
              <Link className="episode-play" href={localePath('/login', locale)}>
                {t('signIn')}
              </Link>
            )}
          </div>
        ) : (
          <>
            <section className="profile-card" aria-labelledby="profile-details-title">
              <h2 id="profile-details-title">{t('personalInformation')}</h2>
              {profile.account_type === 'owner' && <div className="profile-photo-editor">
                {profile.profile_picture_url && <img className="profile-photo-preview" src={profile.profile_picture_url} alt="Photo de profil" />}
                <label className="filter-chip">{savingPhoto ? 'Téléversement…' : 'Ajouter ou changer ma photo'}<input type="file" accept="image/*" disabled={savingPhoto} onChange={(event) => void uploadProfilePhoto(event.target.files?.[0])} /></label>
              </div>}
              <dl className="profile-details">
                <ProfileDetail label={t('usernameLabel')} value={profile.username || notProvided} />
                <ProfileDetail label={t('emailLabel')} value={profile.email || notProvided} />
                <ProfileDetail
                  label={t('countryOfOrigin')}
                  value={profile.country_of_origin
                    ? getCountryName(profile.country_of_origin, locale)
                    : notProvided}
                />
                <ProfileDetail
                  label={t('dateOfBirth')}
                  value={profile.date_of_birth
                    ? new Intl.DateTimeFormat(locale).format(
                      new Date(`${profile.date_of_birth}T00:00:00`),
                    )
                    : notProvided}
                />
                <ProfileDetail label={t('firstName')} value={profile.first_name || notProvided} />
                <ProfileDetail label={t('lastName')} value={profile.last_name || notProvided} />
                <ProfileDetail
                  label={t('memberSince')}
                  value={new Intl.DateTimeFormat(locale).format(new Date(profile.date_joined))}
                />
              </dl>
            </section>

            <section className="profile-card membership-card" aria-labelledby="membership-title">
              <h2 id="membership-title">Abonnement et membres</h2>
              {membership?.subscription ? <>
                <p><strong>{membership.subscription.plan_type.toUpperCase()}</strong> · {membership.subscription.status} · expire le {new Intl.DateTimeFormat(locale).format(new Date(membership.subscription.end_date))}</p>
                <p>Qualité maximale : {membership.subscription.max_quality} · {membership.subscription.max_screens} écran(s) simultané(s)</p>
                <p>{membership.usable_profile_count} / {membership.subscription.max_profiles} profils utilisés</p>
                {profile.account_type === 'owner' && membership.subscription.selection_required && <form className="profile-form" onSubmit={(event) => void saveMemberSelection(event)}>
                  <h3>Choisissez les sous-comptes à conserver</h3>
                  <p>Cette formule autorise {Math.max(0, membership.subscription.max_profiles - 1)} sous-compte(s), en plus du titulaire. Les sous-comptes non cochés resteront verrouillés.</p>
                  {membership.subscription.max_profiles <= 1 && <p>Cette formule ne comprend aucune place pour les sous-comptes. Ils n’auront pas accès aux médias.</p>}
                  {membership.profiles.filter((member) => !member.is_main_profile && !member.is_suspended).map((member) => {
                    const limit = Math.max(0, membership.subscription!.max_profiles - 1);
                    const checked = selectedMemberIds.includes(member.id);
                    const disabled = !member.has_account_password || (!checked && selectedMemberIds.length >= limit);
                    return <label className="profile-check" key={member.id}>
                      <input type="checkbox" checked={checked} disabled={disabled} onChange={(event) => setSelectedMemberIds((current) => event.target.checked ? [...current, member.id] : current.filter((id) => id !== member.id))} />
                      {member.name}{!member.has_account_password ? ' — définissez son mot de passe avant de le choisir' : ''}
                    </label>;
                  })}
                  <button className="episode-play" type="submit" disabled={savingMemberSelection}>{savingMemberSelection ? 'Enregistrement…' : 'Confirmer les sous-comptes'}</button>
                </form>}
                <ul className="member-list">{membership.profiles.map((member) => <li key={member.id}>
                  <div className="member-row">
                    <span className="member-identity">{member.avatar_url && <img className="member-avatar-preview" src={member.avatar_url} alt="" />}<strong>{member.name}</strong>{member.is_main_profile ? ' (titulaire)' : ''}{member.is_locked ? ' · verrouillé par la limite du forfait' : ''}{member.is_suspended ? ' · suspendu' : ''}</span>
                    {!member.is_main_profile && <label className="filter-chip">{savingPhoto ? 'Photo…' : 'Photo de profil'}<input type="file" accept="image/*" disabled={savingPhoto} onChange={(event) => void uploadMemberPhoto(member.id, event.target.files?.[0])} /></label>}
                    {!member.is_main_profile && profile.account_type === 'owner' && <span className="member-actions">
                      <button type="button" className="filter-chip" aria-expanded={viewingMemberId === member.id} onClick={() => setViewingMemberId(viewingMemberId === member.id ? null : member.id)}>Voir</button>
                      <button type="button" className="filter-chip" onClick={() => {
                        setEditingMemberId(editingMemberId === member.id ? null : member.id);
                        setMemberDraft({ name: member.name, pin_code: '', account_password: '' });
                        setShowNewPin(false);
                        setShowNewAccountPassword(false);
                        setFeedback('');
                      }}>Modifier</button>
                      <button type="button" className="filter-chip" disabled={savingMember} onClick={() => void updateMember(member, { is_suspended: !member.is_suspended })}>
                        {member.is_suspended ? 'Réactiver' : 'Suspendre'}
                      </button>
                    </span>}
                  </div>
                  {viewingMemberId === member.id && <div className="member-details" aria-live="polite">
                    <p><strong>Profil :</strong> {member.name}</p>
                    <p><strong>Gmail de connexion :</strong> {profile.email || 'adresse e-mail du titulaire non renseignée'}</p>
                    <p><strong>Sous-compte :</strong> {member.has_account_password ? 'mot de passe défini' : 'mot de passe à définir dans Modifier'}</p>
                    <p><strong>Code PIN :</strong> {member.has_pin ? 'défini (valeur masquée)' : 'aucun PIN défini'}</p>
                    <p>Connexion avec le Gmail du titulaire et le mot de passe propre à ce sous-compte. Le mot de passe enregistré n’est jamais réaffiché.</p>
                  </div>}
                  {editingMemberId === member.id && profile.account_type === 'owner' && <form className="profile-form member-edit-form" onSubmit={(event) => void saveMember(event, member)}>
                    <label>Nom du profil<input required maxLength={60} value={memberDraft.name} onChange={(event) => setMemberDraft({ ...memberDraft, name: event.target.value })} /></label>
                    <label>Nouveau mot de passe du sous-compte (facultatif)<span className="pin-input-row"><input type={showNewAccountPassword ? 'text' : 'password'} minLength={8} autoComplete="new-password" placeholder="8 caractères minimum" value={memberDraft.account_password} onChange={(event) => setMemberDraft({ ...memberDraft, account_password: event.target.value })} /><button type="button" className="filter-chip" onClick={() => setShowNewAccountPassword((visible) => !visible)}>{showNewAccountPassword ? 'Masquer' : 'Voir'}</button></span></label>
                    <label>Nouveau code PIN (facultatif)<span className="pin-input-row"><input type={showNewPin ? 'text' : 'password'} inputMode="numeric" pattern="[0-9]{4}" maxLength={4} placeholder="Saisissez 4 chiffres pour le remplacer" value={memberDraft.pin_code} onChange={(event) => setMemberDraft({ ...memberDraft, pin_code: event.target.value.replace(/\D/g, '').slice(0, 4) })} /><button type="button" className="filter-chip" aria-label={showNewPin ? 'Masquer le nouveau PIN' : 'Voir le nouveau PIN'} onClick={() => setShowNewPin((visible) => !visible)}>{showNewPin ? 'Masquer' : 'Voir'}</button></span></label>
                    <p>Le PIN enregistré est haché et ne peut pas être relu. Laissez ce champ vide pour le conserver.</p>
                    <button className="episode-play" type="submit" disabled={savingMember || (memberDraft.pin_code.length > 0 && memberDraft.pin_code.length < 4)}>{savingMember ? 'Enregistrement…' : 'Enregistrer'}</button>
                  </form>}
                </li>)}</ul>
                {profile.account_type === 'owner' && <details className="profile-plan-change"><summary>Changer de formule</summary>
                  <PlanCards onChoose={(plan) => choosePlan(plan)} />
                </details>}
                {profile.account_type === 'owner' && !membership.subscription.selection_required && membership.usable_profile_count < membership.subscription.max_profiles ? <form className="profile-form" onSubmit={addMember}>
                  <label>Nom du profil<input required maxLength={60} value={memberName} onChange={(event) => setMemberName(event.target.value)} /></label>
                  <label>Mot de passe du sous-compte (8 caractères minimum)<span className="pin-input-row"><input type={showMemberPassword ? 'text' : 'password'} minLength={8} autoComplete="new-password" required value={memberPassword} onChange={(event) => setMemberPassword(event.target.value)} /><button type="button" className="filter-chip" onClick={() => setShowMemberPassword((visible) => !visible)}>{showMemberPassword ? 'Masquer' : 'Voir'}</button></span></label>
                  <label>Code PIN (facultatif, 4 chiffres)<span className="pin-input-row"><input type={showMemberPin ? 'text' : 'password'} inputMode="numeric" pattern="[0-9]{4}" maxLength={4} value={memberPin} onChange={(event) => setMemberPin(event.target.value.replace(/\D/g, '').slice(0, 4))} /><button type="button" className="filter-chip" aria-label={showMemberPin ? 'Masquer le PIN' : 'Voir le PIN'} onClick={() => setShowMemberPin((visible) => !visible)}>{showMemberPin ? 'Masquer' : 'Voir'}</button></span></label>
                  <button className="episode-play" type="submit">Ajouter un profil</button>
                </form> : profile.account_type === 'owner' ? <p>Limite atteinte. Choisissez une formule supérieure pour ajouter des profils.</p> : null}
              </> : <>
                <p>Aucun abonnement actif. Sélectionnez une formule pour activer les avantages du compte.</p>
                <PlanCards onChoose={(plan) => choosePlan(plan)} />
              </>}
            </section>

            <div className="profile-actions">
              {profile.account_type === 'owner' && <button
                type="button"
                className="episode-play"
                aria-expanded={editing}
                onClick={() => {
                  setEditing((current) => !current);
                  setFeedback('');
                }}
              >
                {t('editProfile')}
              </button>}
              <button
                type="button"
                className="filter-chip"
                aria-expanded={changingPassword}
                onClick={() => {
                  setChangingPassword((current) => !current);
                  setFeedback('');
                }}
              >
                {t('changePassword')}
              </button>
            </div>

            {profile.account_type === 'owner' && editing && (
              <form className="profile-form" onSubmit={saveProfile}>
                <label>
                  {t('emailLabel')}
                  <input
                    type="email"
                    required
                    value={draft.email}
                    onChange={(event) => setDraft({ ...draft, email: event.target.value })}
                  />
                </label>
                <label>
                  {t('firstName')}
                  <input
                    value={draft.first_name}
                    onChange={(event) => setDraft({ ...draft, first_name: event.target.value })}
                  />
                </label>
                <label>
                  {t('lastName')}
                  <input
                    value={draft.last_name}
                    onChange={(event) => setDraft({ ...draft, last_name: event.target.value })}
                  />
                </label>
                <button className="episode-play" type="submit" disabled={saving}>
                  {saving ? t('publishing') : t('saveChanges')}
                </button>
              </form>
            )}

            {changingPassword && (
              <form className="profile-form" onSubmit={changePassword}>
                <p>{profile.account_type === 'member' ? 'Changez le mot de passe de connexion de ce sous-compte. Le Gmail reste celui du titulaire.' : 'Changez le mot de passe principal du compte.'}</p>
                <label>
                  {t('currentPassword')}
                  <input
                    type="password"
                    required
                    autoComplete="current-password"
                    value={passwordForm.current_password}
                    onChange={(event) => setPasswordForm({
                      ...passwordForm,
                      current_password: event.target.value,
                    })}
                  />
                </label>
                <label>
                  {t('newPassword')}
                  <input
                    type="password"
                    required
                    minLength={8}
                    autoComplete="new-password"
                    value={passwordForm.new_password}
                    onChange={(event) => setPasswordForm({
                      ...passwordForm,
                      new_password: event.target.value,
                    })}
                  />
                </label>
                <button className="episode-play" type="submit" disabled={passwordSaving}>
                  {passwordSaving ? t('publishing') : t('changePassword')}
                </button>
              </form>
            )}
            {feedback && <p className="profile-feedback" role="status">{feedback}</p>}
          </>
        )}
      </section>
    </main>
  );
}

function ProfileDetail({ label, value }: { label: string; value: string }) {
  return (
    <div className="profile-detail">
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  );
}
