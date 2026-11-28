'use client';

import { useState, type FormEvent } from 'react';
import { useI18n } from '../../components/I18nProvider';
import { apiRequest } from '../../lib/api';

export default function ContactForm() {
  const { t } = useI18n();
  const [values, setValues] = useState({
    name: '',
    email: '',
    subject: '',
    message: '',
  });
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState('');
  const [sent, setSent] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setFeedback('');
    setSent(false);
    try {
      await apiRequest<{ sent: boolean }>('contact/', {
        method: 'POST',
        body: JSON.stringify(values),
      });
      setSent(true);
      setValues({ name: '', email: '', subject: '', message: '' });
    } catch (error: unknown) {
      setFeedback(error instanceof Error ? error.message : t('contactSendError'));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form className="profile-form" onSubmit={submit}>
      <label>
        {t('contactName')}
        <input
          required
          maxLength={100}
          autoComplete="name"
          value={values.name}
          onChange={(event) => setValues({ ...values, name: event.target.value })}
        />
      </label>
      <label>
        {t('contactEmail')}
        <input
          required
          type="email"
          autoComplete="email"
          value={values.email}
          onChange={(event) => setValues({ ...values, email: event.target.value })}
        />
      </label>
      <label>
        {t('contactSubject')}
        <input
          required
          maxLength={150}
          value={values.subject}
          onChange={(event) => setValues({ ...values, subject: event.target.value })}
        />
      </label>
      <label>
        {t('contactMessage')}
        <textarea
          required
          maxLength={5000}
          rows={7}
          value={values.message}
          onChange={(event) => setValues({ ...values, message: event.target.value })}
        />
      </label>
      <button className="episode-play" type="submit" disabled={submitting}>
        {submitting ? t('publishing') : t('sendMessage')}
      </button>
      {sent && <p className="profile-feedback" role="status">{t('contactSent')}</p>}
      {feedback && <p className="profile-feedback" role="alert">{feedback}</p>}
    </form>
  );
}
