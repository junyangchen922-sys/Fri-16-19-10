import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { Route, Routes } from 'react-router-dom';
import { API_BASE, api } from '../src/api';
import { LoginPage } from '../src/features/auth/LoginPage';
import { MfaSettings } from '../src/features/account/MfaSettings';
import { useSession, useSignOut } from '../src/features/auth/session';
import { apiFailure, renderScreen, renderTree } from './renderScreen';
import { clearCookies, mockFetch, setCsrfCookie } from './testUtils';

function loginScreen() {
  vi.spyOn(api, 'me').mockRejectedValue(apiFailure(401));
  return renderTree(<Routes><Route path="/login" element={<LoginPage />} /><Route path="/marketplace" element={<p>Private marketplace</p>} /></Routes>, { route: '/login' });
}

async function enterPassword() {
  await userEvent.type(screen.getByLabelText('Username or email'), 'alice');
  await userEvent.type(screen.getByLabelText('Password'), 'Password123!');
  await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));
}

describe('MFA sign-in', () => {
  it('waits for the second factor before accessing protected screens', async () => {
    vi.spyOn(api, 'login').mockResolvedValue({ mfa_required: true, expires_in: 300 });
    const verify = vi.spyOn(api, 'verifyMfa').mockResolvedValue({ username: 'alice' });
    const view = loginScreen();
    await enterPassword();
    expect(await screen.findByText('Two-step verification')).toBeInTheDocument();
    expect(screen.queryByText('Private marketplace')).not.toBeInTheDocument();
    expect(view.queryClient.getQueryData(['session'])).toBeUndefined();
    await userEvent.type(screen.getByLabelText('Authenticator or recovery code'), '123456');
    await userEvent.click(screen.getByRole('button', { name: 'Verify and sign in' }));
    expect(verify).toHaveBeenCalledWith('123456');
    expect(await screen.findByText('Private marketplace')).toBeInTheDocument();
  });

  it('shows lockout feedback from the backend', async () => {
    vi.spyOn(api, 'login').mockRejectedValue(apiFailure(429, 'Too many failed attempts. Try again in 900 seconds.'));
    loginScreen();
    await enterPassword();
    expect(await screen.findByRole('alert')).toHaveTextContent('Try again in 900 seconds');
  });

  it('returns to password entry when the MFA challenge expires', async () => {
    vi.spyOn(api, 'login').mockResolvedValue({ mfa_required: true, expires_in: 300 });
    vi.spyOn(api, 'verifyMfa').mockRejectedValue(apiFailure(401, 'Verification expired. Sign in with your password again.'));
    loginScreen();
    await enterPassword();
    await userEvent.type(await screen.findByLabelText('Authenticator or recovery code'), 'recovery-code');
    await userEvent.click(screen.getByRole('button', { name: 'Verify and sign in' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Verification expired');
    expect(screen.getByLabelText('Password')).toHaveValue('');
    expect(screen.queryByText('Private marketplace')).not.toBeInTheDocument();
  });
});

describe('MFA settings', () => {
  beforeEach(() => vi.spyOn(api, 'mfaStatus').mockResolvedValue({ enabled: false, recovery_codes_remaining: 0 }));

  it('requires password setup and confirmation, then shows recovery codes once', async () => {
    const setup = vi.spyOn(api, 'setupMfa').mockResolvedValue({ secret: 'PRIVATEBASE32KEY', provisioning_uri: 'otpauth://totp/test', expires_in: 300 });
    const confirm = vi.spyOn(api, 'confirmMfa').mockResolvedValue({ enabled: true, recovery_codes: ['abc123', 'def456'] });
    renderScreen(<MfaSettings />);
    await waitFor(() => expect(screen.getByRole('button', { name: 'Set up MFA' })).toBeEnabled());
    await userEvent.click(screen.getByRole('button', { name: 'Set up MFA' }));
    await userEvent.type(screen.getByLabelText('Current password'), 'Password123!');
    await userEvent.click(screen.getByRole('button', { name: 'Continue to authenticator setup' }));
    expect(setup).toHaveBeenCalledWith('Password123!');
    expect(await screen.findByText('PRIVATEBASE32KEY')).toBeInTheDocument();
    expect(screen.queryByLabelText('Current password')).not.toBeInTheDocument();
    await userEvent.type(screen.getByLabelText('Authenticator code'), '123456');
    await userEvent.click(screen.getByRole('button', { name: 'Confirm and enable MFA' }));
    expect(confirm).toHaveBeenCalledWith('123456');
    expect(await screen.findByText('Save your recovery codes now')).toBeInTheDocument();
    expect(screen.getByText(/abc123/)).toHaveTextContent('def456');
    await userEvent.click(screen.getByRole('button', { name: 'I saved my recovery codes' }));
    expect(screen.queryByText(/abc123/)).not.toBeInTheDocument();
  });

  it('preserves disabled state and shows an invalid confirmation error', async () => {
    vi.spyOn(api, 'setupMfa').mockResolvedValue({ secret: 'KEY', provisioning_uri: '', expires_in: 300 });
    vi.spyOn(api, 'confirmMfa').mockRejectedValue(apiFailure(400, 'Invalid or already used code.'));
    renderScreen(<MfaSettings />);
    await waitFor(() => expect(screen.getByRole('button', { name: 'Set up MFA' })).toBeEnabled());
    await userEvent.click(screen.getByRole('button', { name: 'Set up MFA' }));
    await userEvent.type(screen.getByLabelText('Current password'), 'Password123!');
    await userEvent.click(screen.getByRole('button', { name: 'Continue to authenticator setup' }));
    await userEvent.type(await screen.findByLabelText('Authenticator code'), '123456');
    await userEvent.click(screen.getByRole('button', { name: 'Confirm and enable MFA' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid or already used code');
    expect(screen.queryByText('Save your recovery codes now')).not.toBeInTheDocument();
  });

  it('requires both password and a code to disable MFA', async () => {
    vi.spyOn(api, 'mfaStatus').mockResolvedValue({ enabled: true, recovery_codes_remaining: 7 });
    const disable = vi.spyOn(api, 'disableMfa').mockResolvedValue({ enabled: false });
    renderScreen(<MfaSettings />);
    await userEvent.click(await screen.findByRole('button', { name: 'Disable MFA' }));
    await userEvent.type(screen.getByLabelText('Current password'), 'Password123!');
    await userEvent.type(screen.getByLabelText('Authenticator or recovery code'), 'unused-recovery-code');
    await userEvent.click(screen.getByRole('button', { name: 'Confirm disable MFA' }));
    expect(disable).toHaveBeenCalledWith('Password123!', 'unused-recovery-code');
    expect(await screen.findByText('Two-step verification is disabled. Other sessions have been signed out.')).toBeInTheDocument();
  });
});

describe('authentication HTTP boundaries', () => {
  it('uses the CSRF bootstrap body when a cross-host API cookie is unreadable', async () => {
    clearCookies();
    const { calls } = mockFetch([{ body: { csrfToken: 'masked-api-token' } }, { body: { mfa_required: true, expires_in: 300 } }]);
    await expect(api.login('alice', 'Password123!')).resolves.toEqual({ mfa_required: true, expires_in: 300 });
    expect(calls[1].init.headers?.get('X-CSRFToken')).toBe('masked-api-token');
  });

  it('stops before sending credentials when the CSRF bootstrap fails', async () => {
    clearCookies();
    const { calls } = mockFetch([{ status: 503, body: { detail: 'Try later' } }]);
    await expect(api.login('alice', 'Password123!')).rejects.toMatchObject({ status: 503 });
    expect(calls.map(c => c.url)).toEqual([`${API_BASE}/auth/csrf`]);
  });

  it('submits the MFA code with cookies and a CSRF header', async () => {
    setCsrfCookie('csrf');
    const { calls } = mockFetch([{ body: { user: { username: 'alice' } } }]);
    await expect(api.verifyMfa('code')).resolves.toMatchObject({ username: 'alice' });
    expect(calls[0].url).toBe(`${API_BASE}/auth/login/mfa`);
    expect(calls[0].init.credentials).toBe('include');
    expect(calls[0].init.headers?.get('X-CSRFToken')).toBe('csrf');
    clearCookies();
  });
});

function LogoutButton() {
  useSession();
  const logout = useSignOut();
  return <button onClick={() => logout.mutate()}>Sign out</button>;
}

it('reports a failed logout while retaining the current session and screen', async () => {
  vi.spyOn(api, 'me').mockResolvedValue({ username: 'alice' });
  vi.spyOn(api, 'logout').mockRejectedValue(apiFailure(503, 'Service unavailable'));
  const { queryClient } = renderTree(<Routes><Route path="/private" element={<LogoutButton />} /><Route path="/login" element={<p>Signed out</p>} /></Routes>, { route: '/private' });
  queryClient.setQueryData(['session'], { username: 'alice' });
  await userEvent.click(screen.getByRole('button', { name: 'Sign out' }));
  expect(await screen.findByText('Unable to sign out. Service unavailable')).toBeInTheDocument();
  expect(screen.queryByText('Signed out')).not.toBeInTheDocument();
  expect(queryClient.getQueryData(['session'])).toEqual({ username: 'alice' });
});

it('hides a cached user when the backend later revokes the session', async () => {
  const me = vi.spyOn(api, 'me').mockResolvedValue({ username: 'alice' });
  function SessionView() {
    const { user } = useSession();
    return <p>{user ? `Signed in as ${user.username}` : 'Sign in required'}</p>;
  }
  const { queryClient } = renderScreen(<SessionView />);
  expect(await screen.findByText('Signed in as alice')).toBeInTheDocument();
  me.mockRejectedValue(apiFailure(401));
  await queryClient.invalidateQueries({ queryKey: ['session'] });
  expect(await screen.findByText('Sign in required')).toBeInTheDocument();
});
