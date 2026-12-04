import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { api, type ApiError, type MFASetup } from '../../api';
import { SESSION_KEY } from '../auth/session';

/** A complete enrollment flow: password, app setup, proof, then recovery codes. */
export function MfaSettings() {
  const client = useQueryClient();
  const status = useQuery({ queryKey: ['mfa-status'], queryFn: api.mfaStatus });
  const [editing, setEditing] = useState(false);
  const [password, setPassword] = useState('');
  const [code, setCode] = useState('');
  const [setup, setSetup] = useState<MFASetup | null>(null);
  const [codes, setCodes] = useState<string[]>([]);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const fail = (failure: ApiError) => setError(failure.message);
  const refresh = () => {
    client.invalidateQueries({ queryKey: ['mfa-status'] });
    client.invalidateQueries({ queryKey: SESSION_KEY });
    setEditing(false);
    setPassword('');
    setCode('');
    setSetup(null);
    setError('');
  };
  const start = useMutation({
    mutationFn: () => api.setupMfa(password),
    onSuccess: (value) => { setSetup(value); setPassword(''); setError(''); }, onError: fail
  });
  const confirm = useMutation({
    mutationFn: () => api.confirmMfa(code.trim()),
    onSuccess: (value) => { setCodes(value.recovery_codes); refresh(); setNotice('Two-step verification is enabled. Other sessions have been signed out.'); }, onError: fail
  });
  const disable = useMutation({
    mutationFn: () => api.disableMfa(password, code.trim()),
    onSuccess: () => { setCodes([]); refresh(); setNotice('Two-step verification is disabled. Other sessions have been signed out.'); }, onError: fail
  });
  const enabled = status.data?.enabled === true;
  const busy = start.isPending || confirm.isPending || disable.isPending;

  return (
    <div className="mfa-settings">
      <div className="security-row">
        <div>
          <strong>Two-step verification (MFA)</strong>
          <span>{enabled ? `Enabled · ${status.data?.recovery_codes_remaining ?? 0} recovery codes remaining` : 'Add a code from your authenticator app after your password'}</span>
        </div>
        <button className="text-action" type="button" disabled={status.isPending || status.isError || busy || codes.length > 0} onClick={() => { setEditing(!editing); setSetup(null); setPassword(''); setCode(''); setError(''); setNotice(''); }}>
          {editing ? 'Cancel' : enabled ? 'Disable MFA' : 'Set up MFA'}
        </button>
      </div>
      {status.isError ? <p role="alert">Unable to load two-step verification. <button type="button" className="text-action" onClick={() => status.refetch()}>Retry</button></p> : null}
      {notice ? <p className="form-notice" role="status">{notice}</p> : null}
      {editing ? <form className="mfa-form" onSubmit={(event) => {
        event.preventDefault(); setError('');
        if (enabled) disable.mutate();
        else if (setup) confirm.mutate();
        else start.mutate();
      }}>
        {!setup ? <>
          <label className="form-label" htmlFor="mfa-password">Current password</label>
          <div className="input-shell"><input id="mfa-password" type="password" autoComplete="current-password" value={password} required onChange={(event) => setPassword(event.target.value)} /></div>
        </> : <>
          <ol className="mfa-instructions">
            <li>In your authenticator app, add an account with a setup key.</li>
            <li>Choose a time-based code and enter this key for Second Story: <code className="mfa-secret">{setup.secret}</code></li>
            <li>Enter the 6-digit code to finish setup within 5 minutes.</li>
          </ol>
          <p className="form-hint">Keep this key private. MFA becomes active only after you confirm a code.</p>
        </>}
        {enabled || setup ? <>
          <label className="form-label" htmlFor="mfa-settings-code">{enabled ? 'Authenticator or recovery code' : 'Authenticator code'}</label>
          <div className="input-shell"><input id="mfa-settings-code" autoComplete="one-time-code" value={code} required onChange={(event) => setCode(event.target.value)} /></div>
        </> : null}
        {enabled ? <p className="form-hint">Disabling requires your current password and a fresh authenticator code or unused recovery code.</p> : null}
        {error ? <p className="form-alert" role="alert">{error}</p> : null}
        <button className="login-submit" type="submit" disabled={busy}>{busy ? 'Please wait…' : enabled ? 'Confirm disable MFA' : setup ? 'Confirm and enable MFA' : 'Continue to authenticator setup'}</button>
      </form> : null}
      {codes.length ? <div className="mfa-recovery">
        <h3>Save your recovery codes now</h3>
        <p>Each code can be used once if you lose your authenticator. These codes will not be shown again. Store them somewhere safe before leaving.</p>
        <pre>{codes.join('\n')}</pre>
        <button className="text-action" type="button" onClick={() => {
          const url = URL.createObjectURL(new Blob([`Second Story recovery codes\nEach code works once. Keep private.\n\n${codes.join('\n')}\n`], { type: 'text/plain' }));
          const link = document.createElement('a'); link.href = url; link.download = 'second-story-recovery-codes.txt'; link.click(); URL.revokeObjectURL(url);
        }}>Download recovery codes</button>{' '}
        <button className="text-action" type="button" onClick={() => setCodes([])}>I saved my recovery codes</button>
      </div> : null}
    </div>
  );
}
