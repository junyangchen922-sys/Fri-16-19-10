import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Plus } from 'lucide-react';
import { useState } from 'react';
import { addressId, api, type Address, type AddressInput, type ApiError } from '../../api';
import { ConfirmDialog } from '../../components/ConfirmDialog';
import { EmptyState, ErrorBlock, LoadingBlock } from '../../components/StateBlock';
import { useToast } from '../../components/ToastProvider';
import { formatAddress } from '../../lib/format';
import { AccountHead } from './AccountLayout';
import { AddressForm } from './AddressForm';

/** Cache key for the saved address book, shared with the checkout dialog. */
export const ADDRESSES_KEY = ['addresses'] as const;

/**
 * Delivery addresses. The backend owns which one is default — the first saved
 * address becomes it, and deleting the default promotes the newest of the rest
 * — so every mutation here simply refetches instead of guessing the new order.
 */
export function AddressesPage() {
  const queryClient = useQueryClient();
  const toast = useToast();

  const [editing, setEditing] = useState<Address | null>(null);
  const [adding, setAdding] = useState(false);
  const [removing, setRemoving] = useState<Address | null>(null);
  const [error, setError] = useState('');
  const [fields, setFields] = useState<Record<string, string[]>>({});

  const addresses = useQuery({ queryKey: ADDRESSES_KEY, queryFn: api.addresses });

  const refresh = () => queryClient.invalidateQueries({ queryKey: ADDRESSES_KEY });

  const closeForm = () => {
    setAdding(false);
    setEditing(null);
    setError('');
    setFields({});
  };

  const onSaveError = (failure: ApiError) => {
    setFields(failure.fields ?? {});
    setError(failure.message || 'Unable to save this address. Please try again.');
  };

  const create = useMutation({
    mutationFn: (payload: AddressInput) => api.createAddress(payload),
    onSuccess: () => {
      closeForm();
      refresh();
      toast('Address saved');
    },
    onError: onSaveError
  });

  const update = useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: AddressInput }) => api.updateAddress(id, payload),
    onSuccess: () => {
      closeForm();
      refresh();
      toast('Address updated');
    },
    onError: onSaveError
  });

  const remove = useMutation({
    mutationFn: (id: string) => api.deleteAddress(id),
    onSuccess: () => {
      setRemoving(null);
      refresh();
      toast('Address removed');
    },
    onError: () => {
      setRemoving(null);
      toast('Unable to remove this address. Please try again.');
    }
  });

  const promote = useMutation({
    mutationFn: (id: string) => api.promoteAddress(id),
    onSuccess: () => {
      refresh();
      toast('Default address updated');
    },
    onError: () => toast('Unable to change your default address. Please try again.')
  });

  const items = addresses.data ?? [];
  const formOpen = adding || Boolean(editing);

  return (
    <section className="account-main">
      <AccountHead title="Addresses" description="Choose where your next find should arrive." />

      <div className="settings-card">
        <div className="settings-card-head">
          <div>
            <span className="card-kicker">DELIVERY</span>
            <h2>Saved addresses</h2>
          </div>
          <button className="btn btn-primary" type="button" onClick={() => setAdding(true)}>
            <Plus size={15} strokeWidth={1.8} aria-hidden="true" /> Add address
          </button>
        </div>

        {addresses.isLoading ? <LoadingBlock label="Loading your addresses…" /> : null}
        {addresses.isError ? <ErrorBlock label="Unable to load your addresses. Please try again." /> : null}
        {addresses.isSuccess && !items.length ? (
          <EmptyState title="No saved addresses yet." hint="Add one and checkout will offer it straight away." />
        ) : null}

        {items.length ? (
          <div className="address-list">
            {items.map((address) => {
              const id = addressId(address);
              return (
                <article key={id} className={address.is_default ? 'address-card default' : 'address-card'}>
                  <div className="address-line">
                    <strong>{address.recipient_name}</strong>
                    {address.is_default ? <span className="status-chip success">Default</span> : null}
                  </div>
                  <p>{address.phone}</p>
                  <p>{formatAddress(address)}</p>
                  <div>
                    <button className="text-action" type="button" onClick={() => setEditing(address)}>
                      Edit
                    </button>
                    <button className="text-action" type="button" onClick={() => setRemoving(address)}>
                      Remove
                    </button>
                    {address.is_default ? null : (
                      <button className="text-action" type="button" disabled={promote.isPending} onClick={() => promote.mutate(id)}>
                        Set as default
                      </button>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        ) : null}
      </div>

      {formOpen ? (
        <AddressForm
          address={editing}
          busy={create.isPending || update.isPending}
          error={error}
          fields={fields}
          onSubmit={(payload) => {
            if (editing) update.mutate({ id: addressId(editing), payload });
            else create.mutate(payload);
          }}
          onCancel={closeForm}
        />
      ) : null}

      {removing ? (
        <ConfirmDialog
          title="Remove this address?"
          message="It disappears from checkout. Orders already placed keep the copy they were sent with."
          confirmLabel="Remove address"
          busy={remove.isPending}
          onConfirm={() => remove.mutate(addressId(removing))}
          onCancel={() => setRemoving(null)}
        />
      ) : null}
    </section>
  );
}
