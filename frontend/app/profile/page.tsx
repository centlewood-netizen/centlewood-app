'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useEffect, useState, type FormEvent } from 'react';
import { useI18n } from '../../components/I18nProvider';
import { apiRequest } from '../../lib/api';
import { localePath } from '../../lib/i18n';

type UserProfile = {
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  date_joined: string;
  profile_picture_url: string | null;
};

type ProfileDraft = Pick<UserProfile, 'email' | 'first_name' | 'last_name'>;
type Member = { id: number; name: string; avatar: string; is_main_profile: boolean; is_locked: boolean };
type SubscriptionData = { plan_type: string; status: string; end_date: string; max_quality: string; max_screens: number; max_profiles: number };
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
        method: 'POST', body: JSON.stringify({ name: memberName, pin_code: memberPin }),
      });
      setMembership(await apiRequest<SubscriptionState>('profile/subscription/'));
      setMemberName(''); setMemberPin(''); setFeedback('Profil ajouté.');
    } catch (error: unknown) { setFeedback(error instanceof Error ? error.message : t('requestError')); }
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
              <dl className="profile-details">
                <ProfileDetail label={t('usernameLabel')} value={profile.username || notProvided} />
                <ProfileDetail label={t('emailLabel')} value={profile.email || notProvided} />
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
                <ul className="member-list">{membership.profiles.map((member) => <li key={member.id}>
                  {member.name}{member.is_main_profile ? ' (titulaire)' : ''}{member.is_locked ? ' · verrouillé par la limite du forfait' : ''}
                </li>)}</ul>
                <details className="profile-plan-change"><summary>Changer de formule</summary>
                  <PlanCards onChoose={(plan) => choosePlan(plan)} />
                </details>
                {membership.usable_profile_count < membership.subscription.max_profiles ? <form className="profile-form" onSubmit={addMember}>
                  <label>Nom du profil<input required maxLength={60} value={memberName} onChange={(event) => setMemberName(event.target.value)} /></label>
                  <label>Code PIN (facultatif, 4 chiffres)<input inputMode="numeric" pattern="[0-9]{4}" maxLength={4} value={memberPin} onChange={(event) => setMemberPin(event.target.value)} /></label>
                  <button className="episode-play" type="submit">Ajouter un profil</button>
                </form> : <p>Limite atteinte. Choisissez une formule supérieure pour ajouter des profils.</p>}
              </> : <>
                <p>Aucun abonnement actif. Sélectionnez une formule pour activer les avantages du compte.</p>
                <PlanCards onChoose={(plan) => choosePlan(plan)} />
              </>}
            </section>

            <div className="profile-actions">
              <button
                type="button"
                className="episode-play"
                aria-expanded={editing}
                onClick={() => {
                  setEditing((current) => !current);
                  setFeedback('');
                }}
              >
                {t('editProfile')}
              </button>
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

            {editing && (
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
