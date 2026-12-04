import { useMutation } from '@tanstack/react-query';
import { AtSign, KeyRound, Repeat2, UserRound } from 'lucide-react';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, type ApiError } from '../../api';
import { PasswordRequirements } from '../../components/PasswordRequirements';

type Fields = Record<string, string[]>;

/** First error recorded for a field, or an empty string. */
function fieldError(fields: Fields, name: string): string {
  return fields[name]?.[0] || '';
}

/**
 * Registration screen. It reuses the login card layout and reports validation
 * problems beside the field the backend rejected.
 */
export function RegisterPage() {
  const navigate = useNavigate();
  const [username, setUsername] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const [fields, setFields] = useState<Fields>({});
  const [error, setError] = useState('');

  const register = useMutation({
    mutationFn: () => api.register(username.trim(), email.trim(), password, confirmation),
    onSuccess: () => navigate('/login', { replace: true, state: { notice: 'Account created. Please sign in.' } }),
    onError: (failure: ApiError) => {
      setFields(failure.fields || {});
      setError(Object.keys(failure.fields || {}).length ? '' : failure.message);
    }
  });

  const submit = () => {
    const problems: Fields = {};
    if (!username.trim()) problems.username = ['Username is required'];
    if (!email.trim()) problems.email = ['Email is required'];
    if (!password) problems.password = ['Password is required'];
    if (password !== confirmation) problems.password_confirmation = ['Passwords do not match'];
    setFields(problems);
    setError('');
    if (Object.keys(problems).length === 0) register.mutate();
  };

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
            Join a marketplace
            <br />
            built on second chances
          </h1>
          <p>Create an account to publish listings, save the finds you love and ask sellers anything.</p>
        </div>

        <form
          className="login-form"
          noValidate
          onSubmit={(event) => {
            event.preventDefault();
            submit();
          }}
        >
          <h2>Create your account</h2>
          <p>It takes less than a minute.</p>

          <label className="form-label" htmlFor="username">
            Username
          </label>
          <div className={`input-shell ${fieldError(fields, 'username') ? 'invalid' : ''}`}>
            <UserRound size={15} strokeWidth={1.8} aria-hidden="true" />
            <input
              id="username"
              name="username"
              autoComplete="username"
              placeholder="Choose a username"
              value={username}
              onChange={(event) => setUsername(event.target.value)}
            />
          </div>
          {fieldError(fields, 'username') ? <span className="field-error">{fieldError(fields, 'username')}</span> : null}

          <label className="form-label" htmlFor="email">
            Email address
          </label>
          <div className={`input-shell ${fieldError(fields, 'email') ? 'invalid' : ''}`}>
            <AtSign size={15} strokeWidth={1.8} aria-hidden="true" />
            <input
              id="email"
              name="email"
              type="email"
              autoComplete="email"
              placeholder="you@example.com"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          </div>
          {fieldError(fields, 'email') ? <span className="field-error">{fieldError(fields, 'email')}</span> : null}

          <label className="form-label" htmlFor="new-password">
            Password
          </label>
          <div className={`input-shell ${fieldError(fields, 'password') ? 'invalid' : ''}`}>
            <KeyRound size={15} strokeWidth={1.8} aria-hidden="true" />
            <input
              id="new-password"
              aria-describedby="registration-password-rules"
              name="password"
              type="password"
              autoComplete="new-password"
              placeholder="Create a password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </div>
          <PasswordRequirements id="registration-password-rules" password={password} />
          <p className="form-hint">Avoid common passwords and your username or email.</p>
          {fieldError(fields, 'password') ? <span className="field-error">{fieldError(fields, 'password')}</span> : null}

          <label className="form-label" htmlFor="password-confirmation">
            Confirm password
          </label>
          <div className={`input-shell ${fieldError(fields, 'password_confirmation') ? 'invalid' : ''}`}>
            <KeyRound size={15} strokeWidth={1.8} aria-hidden="true" />
            <input
              id="password-confirmation"
              name="password_confirmation"
              type="password"
              autoComplete="new-password"
              placeholder="Repeat your password"
              value={confirmation}
              onChange={(event) => setConfirmation(event.target.value)}
            />
          </div>
          {fieldError(fields, 'password_confirmation') ? (
            <span className="field-error">{fieldError(fields, 'password_confirmation')}</span>
          ) : null}

          {error ? (
            <p className="form-alert" role="alert">
              {error}
            </p>
          ) : null}

          <button className="login-submit register-submit" type="submit" disabled={register.isPending}>
            {register.isPending ? 'Creating account…' : 'Create account'}
          </button>

          <p className="login-switch">
            Already have an account?{' '}
            <button type="button" onClick={() => navigate('/login')}>
              Sign in
            </button>
          </p>
        </form>
      </section>
    </main>
  );
}
