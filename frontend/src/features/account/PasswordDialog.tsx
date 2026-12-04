import { useEffect, useState } from 'react';
import type { PasswordChange } from '../../api';
import { PasswordRequirements } from '../../components/PasswordRequirements';

/** Shortest password the backend accepts, checked here so a typo costs no request. */
export const MIN_PASSWORD = 8;

/**
 * Reasons the dialog refuses to submit, returned as copy rather than a code so
 * the caller has nothing to translate. `null` means the payload may be sent.
 */
export function passwordProblem(draft: PasswordChange): string | null {
  if (!draft.current_password) return 'Enter your current password.';
  if (draft.new_password.length < MIN_PASSWORD) return `Your new password needs at least ${MIN_PASSWORD} characters.`;
  if (draft.new_password !== draft.new_password_confirmation) return 'The two new passwords do not match.';
  if (draft.new_password === draft.current_password) return 'Your new password must differ from the current one.';
  return null;
}

const EMPTY: PasswordChange = { current_password: '', new_password: '', new_password_confirmation: '' };

/**
 * Password change step opened from the security screen. The confirmation is
 * compared locally first, so the obvious mistake is reported instantly and the
 * backend only ever sees a payload worth checking.
 */
export function PasswordDialog({
  busy = false,
  error = '',
  fields = {},
  onSubmit,
  onCancel
}: {
  busy?: boolean;
  error?: string;
  fields?: Record<string, string[]>;
  onSubmit: (payload: PasswordChange) => void;
  onCancel: () => void;
}) {
  const [draft, setDraft] = useState<PasswordChange>(EMPTY);
  const [problem, setProblem] = useState('');

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onCancel();
    };
    document.addEventListener('keydown', onKeyDown);
    return () => document.removeEventListener('keydown', onKeyDown);
  }, [onCancel]);

  const set = (key: keyof PasswordChange) => (event: React.ChangeEvent<HTMLInputElement>) =>
    setDraft((current) => ({ ...current, [key]: event.target.value }));

  const submit = () => {
    const found = passwordProblem(draft);
    setProblem(found ?? '');
    if (!found) onSubmit(draft);
  };

  const fieldError = (key: string) => (fields[key]?.length ? <span className="field-error">{fields[key][0]}</span> : null);
  const alert = problem || error;

  return (
    <div className="dialog-backdrop" role="presentation" onClick={onCancel}>
      <div className="dialog-card" role="dialog" aria-modal="true" aria-label="Change password" onClick={(event) => event.stopPropagation()}>
        <h2>Change password</h2>
        <p className="form-hint">Avoid common passwords and your username or email.</p>
        <p>Choose something you have not used elsewhere. You stay signed in on this device.</p>

        <div className="dialog-form">
          <label>
            Current password
            <input type="password" value={draft.current_password} onChange={set('current_password')} />
            {fieldError('current_password')}
          </label>
          <label>
            New password
            <input type="password" value={draft.new_password} aria-describedby="change-password-rules" onChange={set('new_password')} />
            {fieldError('new_password')}
          </label>
          <PasswordRequirements id="change-password-rules" password={draft.new_password} />
          <label>
            Confirm new password
            <input type="password" value={draft.new_password_confirmation} onChange={set('new_password_confirmation')} />
            {fieldError('new_password_confirmation')}
          </label>
        </div>

        {alert ? (
          <p className="form-alert" role="alert">
            {alert}
          </p>
        ) : null}

        <div className="dialog-actions">
          <button type="button" className="btn btn-outline" onClick={onCancel}>
            Cancel
          </button>
          <button type="button" className="btn btn-primary" disabled={busy} onClick={submit}>
            {busy ? 'Working…' : 'Update password'}
          </button>
        </div>
      </div>
    </div>
  );
}
