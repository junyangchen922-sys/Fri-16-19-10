import { useMutation, useQueryClient } from '@tanstack/react-query';
import { ShieldCheck } from 'lucide-react';
import { useState } from 'react';
import { api, profileValue, type ApiError, type PasswordChange } from '../../api';
import { useToast } from '../../components/ToastProvider';
import { relativeTime } from '../../lib/format';
import { SESSION_KEY, useSession } from '../auth/session';
import { AccountHead } from './AccountLayout';
import { PasswordDialog } from './PasswordDialog';
import { MfaSettings } from './MfaSettings';

/**
 * Sub-line for a security row. A member who has never changed their password
 * has no timestamp to show, and "never" is more honest than an invented date.
 */
export function lastUsedLine(value: string | null | undefined, never: string): string {
  const relative = relativeTime(value);
  return relative ? `Last updated ${relative}` : never;
}

/**
 * The protection half of the account: how the member signs in, when the
 * password last changed and whether two-step verification is enabled. The prototype
 * listed a phone sign-in it never implemented; this app authenticates with a
 * username and password, so the row reports that instead.
 */
export function AccountSecurityPage() {
  const queryClient = useQueryClient();
  const toast = useToast();
  const { user } = useSession();

  const [changing, setChanging] = useState(false);
  const [error, setError] = useState('');
  const [fields, setFields] = useState<Record<string, string[]>>({});
  const change = useMutation({
    mutationFn: (payload: PasswordChange) => api.changePassword(payload),
    onSuccess: () => {
      setChanging(false);
      setError('');
      setFields({});
      queryClient.invalidateQueries({ queryKey: SESSION_KEY });
      toast('Password updated');
    },
    onError: (failure: ApiError) => {
      setFields(failure.fields ?? {});
      setError(failure.message || 'Unable to change your password. Please try again.');
    }
  });

  const signIn = relativeTime(user?.last_login);

  return (
    <section className="account-main">
      <AccountHead title="Account & security" description="Review sign-in methods and account protection at a glance." />

      <div className="settings-card">
        <div className="settings-card-head">
          <div>
            <span className="card-kicker">PROTECTION</span>
            <h2>Account &amp; security</h2>
          </div>
          <ShieldCheck size={27} strokeWidth={1.8} aria-hidden="true" />
        </div>

        <div className="security-list">
          <div className="security-row">
            <div>
              <strong>Password sign-in</strong>
              <span>{user?.username ? `@${user.username}` : 'Member'}{signIn ? ` · signed in ${signIn}` : ''}</span>
            </div>
            <b className="status-chip success">Protected</b>
          </div>

          <div className="security-row">
            <div>
              <strong>Password</strong>
              <span>{lastUsedLine(profileValue(user, 'password_updated_at'), 'Never changed since sign-up')}</span>
            </div>
            <b className="status-chip neutral">Enabled</b>
            <button className="text-action" type="button" onClick={() => setChanging(true)}>
              Change
            </button>
          </div>

          <MfaSettings />
        </div>
      </div>

      {changing ? (
        <PasswordDialog
          busy={change.isPending}
          error={error}
          fields={fields}
          onSubmit={(payload) => change.mutate(payload)}
          onCancel={() => {
            setChanging(false);
            setError('');
            setFields({});
          }}
        />
      ) : null}
    </section>
  );
}
