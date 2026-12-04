import { Check, Circle } from 'lucide-react';
import { passwordRules } from '../lib/passwordRules';

export function PasswordRequirements({ password, id }: { password: string; id: string }) {
  return (
    <ul id={id} className="password-requirements" aria-label="Password requirements" aria-live="polite">
      {passwordRules(password).map(({ id: ruleId, label, met }) => (
        <li key={ruleId} className={met ? 'is-met' : ''}>
          {met ? <Check size={14} strokeWidth={2.5} aria-hidden="true" /> : <Circle size={14} strokeWidth={1.6} aria-hidden="true" />}
          <span className="sr-only">{met ? 'Met: ' : 'Not met: '}</span>
          <span>{label}</span>
        </li>
      ))}
    </ul>
  );
}
