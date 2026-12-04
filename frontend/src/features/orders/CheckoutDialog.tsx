import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { addressId, api, type Address, type ApiError, type Listing } from '../../api';
import { ErrorBlock, LoadingBlock } from '../../components/StateBlock';
import { useToast } from '../../components/ToastProvider';
import { ADDRESSES_KEY } from '../account/AddressesPage';
import { SUMMARY_KEY } from '../account/AccountLayout';
import { formatAddress, formatPrice } from '../../lib/format';

/**
 * Address the dialog opens on: the default one when the account has it, else
 * the first saved address, so the common case needs no selection at all.
 */
export function preferredAddress(addresses: Address[]): Address | null {
  return addresses.find((address) => address.is_default) ?? addresses[0] ?? null;
}

/**
 * Checkout step for a listing. Placing an order reserves the listing and moves
 * it to `to_pay`; payment itself is mocked, which the copy states plainly so
 * nobody expects a card to be charged. A 409 means somebody else reserved the
 * item first, and that is reported as such rather than as a generic failure.
 */
export function CheckoutDialog({ listing, listingId, onCancel }: { listing: Listing; listingId: string; onCancel: () => void }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const toast = useToast();
  const [selected, setSelected] = useState('');
  const [error, setError] = useState('');

  const addresses = useQuery({ queryKey: ADDRESSES_KEY, queryFn: api.addresses });

  /* The address list arrives after the dialog opens, so the default is chosen
     once it lands instead of leaving the radio group empty. */
  useEffect(() => {
    if (selected || !addresses.data?.length) return;
    const preferred = preferredAddress(addresses.data);
    if (preferred) setSelected(addressId(preferred));
  }, [addresses.data, selected]);

const place = useMutation({
    mutationFn: () => api.createOrder(listingId, selected),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['listing', listingId] });
      queryClient.invalidateQueries({ queryKey: ['listings'] });
      queryClient.invalidateQueries({ queryKey: ['purchases'] });
      queryClient.invalidateQueries({ queryKey: SUMMARY_KEY });
      toast('Order placed');
      navigate('/account/purchased');
    },
    onError: (failure: ApiError) =>
      setError(
        failure.status === 409
          ? failure.message || 'Someone else reserved this item first.'
          : failure.message || 'Unable to place this order. Please try again.'
      )
  });

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !place.isPending) onCancel();
    };
    document.addEventListener('keydown', onKeyDown);
    return () => document.removeEventListener('keydown', onKeyDown);
  }, [onCancel, place.isPending]);

  const items = addresses.data ?? [];

  return (
    <div className="dialog-backdrop" role="presentation" onClick={() => { if (!place.isPending) onCancel(); }}>
      <div className="dialog-card dialog-wide" role="dialog" aria-modal="true" aria-label="Checkout" onClick={(event) => event.stopPropagation()}>
        <h2>Buy this item</h2>
        <p>
          {listing.title} · <strong className="checkout-price">{formatPrice(listing.price)}</strong>
        </p>

        {addresses.isLoading ? <LoadingBlock label="Loading your addresses…" /> : null}
        {addresses.isError ? <ErrorBlock label="Unable to load your addresses. Please try again." /> : null}

        {addresses.isSuccess && !items.length ? (
          <p className="thread-empty">
            You have no delivery address yet. <Link to="/account/addresses">Add one first</Link> and come back to finish.
          </p>
        ) : null}

        {items.length ? (
          <div className="checkout-addresses" role="radiogroup" aria-label="Delivery address">
            {items.map((address) => {
              const id = addressId(address);
              return (
                <label key={id} className={id === selected ? 'checkout-address selected' : 'checkout-address'}>
                  <input
                    type="radio"
                    name="delivery-address"
                    value={id}
                    checked={id === selected}
                    onChange={() => setSelected(id)}
                  />
                  <span>
                    <strong>{address.recipient_name}</strong>
                    {address.phone ? ` · ${address.phone}` : ''}
                    <i>{formatAddress(address)}</i>
                  </span>
                </label>
              );
            })}
          </div>
        ) : null}

        <p className="checkout-note">Payment is mocked in this build: placing the order reserves the item and records it as awaiting payment.</p>

        {error ? (
          <p className="form-alert" role="alert">
            {error}
          </p>
        ) : null}

        <div className="dialog-actions">
          <button type="button" className="btn btn-outline" disabled={place.isPending} onClick={onCancel}>
            Cancel
          </button>
          <button type="button" className="btn btn-primary" disabled={!selected || place.isPending} onClick={() => place.mutate()}>
            {place.isPending ? 'Working…' : 'Place order'}
          </button>
        </div>
      </div>
    </div>
  );
}
