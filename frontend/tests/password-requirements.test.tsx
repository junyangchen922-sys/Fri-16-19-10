import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { RegisterPage } from '../src/features/auth/RegisterPage';
import { renderScreen } from './renderScreen';

function rules() {
  return within(screen.getByRole('list', { name: 'Password requirements' })).getAllByRole('listitem');
}

function expectRules(expected: boolean[]) {
  rules().forEach((rule, index) => {
    expect(rule).toHaveTextContent(expected[index] ? /^Met:/ : /^Not met:/);
    expect(rule.classList.contains('is-met')).toBe(expected[index]);
  });
}

describe('registration password feedback', () => {
  it('updates each check independently and clears checks when characters are removed', async () => {
    renderScreen(<RegisterPage />);
    const input = screen.getByLabelText('Password', { exact: true });
    expect(input).toHaveAccessibleDescription(/At least 8 characters/);
    expectRules([false, false, false]);
    await userEvent.type(input, 'otter');
    expectRules([false, false, false]);
    await userEvent.type(input, '42');
    expectRules([false, true, false]);
    await userEvent.type(input, 'x');
    expectRules([true, true, false]);
    await userEvent.type(input, 'A');
    expectRules([true, true, true]);
    await userEvent.type(input, '{Backspace}');
    expectRules([true, true, false]);
    await userEvent.clear(input);
    expectRules([false, false, false]);
  });

  it('allows punctuation instead of mixed case but requires both letters and digits', async () => {
    renderScreen(<RegisterPage />);
    const input = screen.getByLabelText('Password', { exact: true });
    await userEvent.type(input, 'otter42!');
    expectRules([true, true, true]);
    await userEvent.clear(input);
    await userEvent.type(input, 'otter42 ');
    expectRules([true, true, false]);
    await userEvent.clear(input);
    await userEvent.type(input, 'otter!!!');
    expectRules([true, false, true]);
  });

  it('handles pasted Unicode passwords consistently with server character rules', async () => {
    renderScreen(<RegisterPage />);
    const input = screen.getByLabelText('Password', { exact: true });
    await userEvent.click(input);
    await userEvent.paste('河流漫步42！a');
    expectRules([true, true, true]);
    await userEvent.clear(input);
    await userEvent.paste('otter42😊');
    expectRules([true, true, false]);
  });
});
