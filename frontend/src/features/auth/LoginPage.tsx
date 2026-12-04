import { useMutation, useQueryClient } from '@tanstack/react-query';
import { KeyRound, Repeat2, UserRound } from 'lucide-react';
import { useState } from 'react';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';
import { api, type ApiError, type User } from '../../api';
import { SESSION_KEY, useSession } from './session';

type LoginState = { from?: string; notice?: string };

/**
 * Password sign-in followed by an authenticator or recovery code when enabled.
 * No session user is cached until the backend completes both factors.
 */
export function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const queryClient = useQueryClient();
  const { user, isLoading } = useSession();
  const state = (location.state || {}) as LoginState;

  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [mfa, setMfa] = useState(false);
  const [code, setCode] = useState('');

  const finish = (member: User) => {
    queryClient.clear();
    queryClient.setQueryData(SESSION_KEY, member);
    navigate(state.from || '/marketplace', { replace: true });
  };

  const verify = useMutation({
    mutationFn: () => api.verifyMfa(code.trim()),
    onSuccess: finish,
    onError: (failure: ApiError) => {
      setError(failure.message);
      if (failure.status === 401) { setMfa(false); setCode(''); }
    }
  });

  const signIn = useMutation({
    mutationFn: () => api.login(identifier.trim(), password),
    onSuccess: (member) => {
      if ('mfa_required' in member) {
        setMfa(true);
        setPassword('');
        setError('');
        return;
      }
      finish(member);
    },
    onError: (failure: ApiError) => setError(failure.status === 400 || failure.status === 401 ? 'Invalid login credentials' : failure.message)
  });

  if (!isLoading && user) return <Navigate to={state.from || '/marketplace'} replace />;

  return (
    <main className="login-page">
      <section className="login-card">
        <div className="login-story">
          <div className="story-mark">
            <span className="brand-mark">
              <Repeat2 size={16} strokeWidth={1.8} aria-hidden="true" />
            </span>
            Second Story
          </div>
          <h1>
            Make every handoff
            <br />
            worth remembering
          </h1>
          <p>List what you no longer need and meet someone ready to give it a thoughtful next chapter.</p>
        </div>

        <form
          className="login-form"
          noValidate
          onSubmit={(event) => {
            event.preventDefault();
            setError('');
            if (mfa) {
              if (!code.trim()) { setError('Enter an authenticator code or recovery code'); return; }
              verify.mutate();
              return;
            }
            if (!identifier.trim() || !password) {
              setError('Enter your username or email and your password');
              return;
            }
            signIn.mutate();
          }}
        >
          <h2>{mfa ? 'Two-step verification' : 'Sign in to Second Story'}</h2>
          <p>{mfa ? 'Enter the 6-digit code from your authenticator, or one unused recovery code. This sign-in step expires in 5 minutes.' : 'Your saved items and listings are waiting.'}</p>

          {!mfa ? (
            <>
              <label className="form-label" htmlFor="identifier">
                Username or email
              </label>
              <div className={`input-shell ${error ? 'invalid' : ''}`}>
                <UserRound size={15} strokeWidth={1.8} aria-hidden="true" />
                <input
                  id="identifier"
                  name="identifier"
                  autoComplete="username"
                  placeholder="Enter your username or email"
                  value={identifier}
                  onChange={(event) => setIdentifier(event.target.value)}
                />
              </div>

              <label className="form-label" htmlFor="password">
                Password
              </label>
              <div className={`input-shell ${error ? 'invalid' : ''}`}>
                <KeyRound size={15} strokeWidth={1.8} aria-hidden="true" />
                <input
                  id="password"
                  name="password"
                  type="password"
                  autoComplete="current-password"
                  placeholder="Enter your password"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                />
              </div>

              <p className="form-hint">After 5 failed attempts within 15 minutes, your account is locked for 15 minutes.</p>
            </>
          ) : (
            <>
              <label className="form-label" htmlFor="mfa-code">Authenticator or recovery code</label>
              <div className="input-shell">
                <input id="mfa-code" autoComplete="one-time-code" value={code} onChange={(event) => setCode(event.target.value)} />
              </div>
              <button className="text-action" type="button" disabled={verify.isPending} onClick={() => { setMfa(false); setCode(''); setError(''); }}>Back to password sign-in</button>
            </>
          )}

          {state.notice && !error ? <p className="form-notice">{state.notice}</p> : null}
          {error ? (
            <p className="form-alert" role="alert">
              {error}
            </p>
          ) : null}

          <button className="login-submit" type="submit" disabled={signIn.isPending || verify.isPending}>
            {signIn.isPending || verify.isPending ? 'Signing in…' : mfa ? 'Verify and sign in' : 'Sign in'}
          </button>

          <p className="login-switch">
            New to Second Story?{' '}
            <button type="button" onClick={() => navigate('/register')}>
              Create an account
            </button>
          </p>
        </form>
      </section>
    </main>
  );
}
