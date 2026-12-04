import { useEffect, useState } from 'react';
import type { Address, AddressInput } from '../../api';

/** Fields the backend refuses to store blank, with the copy shown beside each. */
const REQUIRED: Array<{ key: keyof AddressInput; label: string }> = [
  { key: 'recipient_name', label: 'Recipient name' },
  { key: 'phone', label: 'Phone number' },
  { key: 'line1', label: 'Address line 1' },
  { key: 'city', label: 'City' },
  { key: 'state_region', label: 'State or region' },
  { key: 'postcode', label: 'Postcode' }
];

const EMPTY: AddressInput = {
  recipient_name: '',
  phone: '',
  line1: '',
  line2: '',
  city: '',
  state_region: '',
  postcode: '',
  country: 'Australia'
};

/**
 * Local mirror of the backend's non-blank checks, keyed the same way as a
 * serializer error so the form renders both kinds of failure identically.
 */
export function addressProblems(draft: AddressInput): Record<string, string[]> {
  const problems: Record<string, string[]> = {};
  for (const field of REQUIRED) {
    if (!String(draft[field.key] ?? '').trim()) problems[field.key] = [`${field.label} is required.`];
  }
  return problems;
}

/** Trims every value so a stray space cannot pass the backend's blank check. */
export function trimmedAddress(draft: AddressInput): AddressInput {
  return {
    recipient_name: draft.recipient_name.trim(),
    phone: draft.phone.trim(),
    line1: draft.line1.trim(),
    line2: (draft.line2 ?? '').trim(),
    city: draft.city.trim(),
    state_region: draft.state_region.trim(),
    postcode: draft.postcode.trim(),
    country: (draft.country ?? '').trim()
  };
}

/**
 * Add or edit form for a delivery address. Validation runs here first because
 * every required field is knowable without a round trip; anything the backend
 * still rejects arrives back through `fields` and lands on the same inputs.
 */
export function AddressForm({
  address,
  busy = false,
  error = '',
  fields = {},
  onSubmit,
  onCancel
}: {
  address?: Address | null;
  busy?: boolean;
  error?: string;
  fields?: Record<string, string[]>;
  onSubmit: (payload: AddressInput) => void;
  onCancel: () => void;
}) {
  const [draft, setDraft] = useState<AddressInput>(EMPTY);
  const [problems, setProblems] = useState<Record<string, string[]>>({});

  useEffect(() => {
    if (!address) return;
    setDraft({
      recipient_name: address.recipient_name || '',
      phone: address.phone || '',
      line1: address.line1 || '',
      line2: address.line2 || '',
      city: address.city || '',
      state_region: address.state_region || '',
      postcode: address.postcode || '',
      country: address.country || ''
    });
  }, [address]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onCancel();
    };
    document.addEventListener('keydown', onKeyDown);
    return () => document.removeEventListener('keydown', onKeyDown);
  }, [onCancel]);

  const set = (key: keyof AddressInput) => (event: React.ChangeEvent<HTMLInputElement>) =>
    setDraft((current) => ({ ...current, [key]: event.target.value }));

  const submit = () => {
    const payload = trimmedAddress(draft);
    const found = addressProblems(payload);
    setProblems(found);
    if (!Object.keys(found).length) onSubmit(payload);
  };

  const shown = { ...fields, ...problems };
  const message = (key: string) => (shown[key]?.length ? <span className="field-error">{shown[key][0]}</span> : null);
  const title = address ? 'Edit address' : 'Add address';

  return (
    <div className="dialog-backdrop" role="presentation" onClick={onCancel}>
      <div className="dialog-card dialog-wide" role="dialog" aria-modal="true" aria-label={title} onClick={(event) => event.stopPropagation()}>
        <h2>{title}</h2>
        <p>Deliveries use a copy of this address, so a later edit never rewrites an order already on its way.</p>

        <div className="settings-form">
          <label>
            Recipient name
            <input value={draft.recipient_name} onChange={set('recipient_name')} />
            {message('recipient_name')}
          </label>
          <label>
            Phone number
            <input value={draft.phone} onChange={set('phone')} />
            {message('phone')}
          </label>
          <label>
            City
            <input value={draft.city} onChange={set('city')} />
            {message('city')}
          </label>
          <label>
            State or region
            <input value={draft.state_region} onChange={set('state_region')} />
            {message('state_region')}
          </label>
          <label>
            Postcode
            <input value={draft.postcode} onChange={set('postcode')} />
            {message('postcode')}
          </label>
          <label>
            Country
            <input value={draft.country ?? ''} onChange={set('country')} />
            {message('country')}
          </label>
          <label>
            Address line 1
            <input value={draft.line1} onChange={set('line1')} />
            {message('line1')}
          </label>
          <label>
            Address line 2
            <input value={draft.line2 ?? ''} onChange={set('line2')} />
            {message('line2')}
          </label>
        </div>

        {error ? (
          <p className="form-alert" role="alert">
            {error}
          </p>
        ) : null}

        <div className="dialog-actions">
          <button type="button" className="btn btn-outline" onClick={onCancel}>
            Cancel
          </button>
          <button type="button" className="btn btn-primary" disabled={busy} onClick={submit}>
            {busy ? 'Working…' : 'Save address'}
          </button>
        </div>
      </div>
    </div>
  );
}
