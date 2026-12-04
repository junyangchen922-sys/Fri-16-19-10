import { Link } from 'react-router-dom';
import {
  idFor,
  imageFor,
  memberAvatar,
  orderCounterpart,
  orderId,
  orderListing,
  type Order,
  type OrderAction,
  type OrderStatus
} from '../../api';
import { avatarFor, fallbackImage, formatDate, formatPrice, orderStatusLabel, PLACEHOLDER_IMAGE } from '../../lib/format';

/** Which side of the order the signed-in member is on. */
export type OrderRole = 'buyer' | 'seller';

/** A button the card offers. `review` opens the rating dialog instead of posting a transition. */
export type OrderActionButton = { action: OrderAction | 'review'; label: string };

/**
 * Buttons for a status and a role, following the backend transition table:
 * only the buyer may pay, cancel, confirm, request a refund and review,
 * while only the seller may ship or approve a refund. A closed order offers nothing.
 */
export function actionsFor(status: OrderStatus, role: OrderRole): OrderActionButton[] {
  if (role === 'buyer') {
    if (status === 'to_pay') return [{ action: 'cancel', label: 'Cancel order' }, { action: 'pay', label: 'Pay now' }];
    if (status === 'to_ship') return [{ action: 'refund', label: 'Request a refund' }];
    if (status === 'to_receive')
      return [{ action: 'refund', label: 'Request a refund' }, { action: 'confirm', label: 'Confirm delivery' }];
    if (status === 'to_review') return [{ action: 'review', label: 'Leave a review' }];
    return [];
  }
  if (status === 'to_ship') return [{ action: 'ship', label: 'Mark as shipped' }];
  if (status === 'refund_requested') return [{ action: 'approve_refund', label: 'Approve refund' }];
  return [];
}

/** Newest recorded transition, which supplies the card's detail line. */
function latestEvent(order: Order) {
  const events = order.events ?? [];
  if (!events.length) return null;
  return events.reduce((newest, event) =>
    new Date(event.created_at ?? 0).getTime() >= new Date(newest.created_at ?? 0).getTime() ? event : newest
  );
}

function detailLine(order: Order): string {
  const event = latestEvent(order);
  if (event?.note) return event.note;
  if (event?.to_status) return `${orderStatusLabel(event.to_status)} · ${formatDate(event.created_at)}`;
  if (order.shipping_snapshot) return order.shipping_snapshot;
  return `Placed ${formatDate(order.created_at)}`;
}

/**
 * The prototype's order card, serving Purchased, Sold and the overview's recent
 * strip. Payment is mocked end to end, so "Pay now" only moves the order on.
 */
export function OrderCard({
  order,
  role,
  busy = false,
  onAction
}: {
  order: Order;
  role: OrderRole;
  busy?: boolean;
  onAction?: (action: OrderAction | 'review', order: Order) => void;
}) {
  const listing = orderListing(order);
  const counterpart = orderCounterpart(order, role);
  const name = counterpart?.profile?.display_name || counterpart?.display_name || counterpart?.username || (role === 'buyer' ? 'Seller' : 'Buyer');
  const image = listing ? imageFor(listing) || PLACEHOLDER_IMAGE : PLACEHOLDER_IMAGE;
  const title = listing?.title || 'Listing';
  const actions = onAction ? actionsFor(order.status, role) : [];

  return (
    <article className="order-card">
      <div className="order-card-head">
        <div className="order-seller">
          <img src={memberAvatar(counterpart) || avatarFor(name, 80)} alt="" onError={fallbackImage} />
          <strong>{name}</strong>
          <span>{role === 'buyer' ? 'Seller' : 'Buyer'}</span>
        </div>
        <strong className="order-status">{orderStatusLabel(order.status)}</strong>
      </div>

      <div className="order-card-body">
        <img className="order-image" src={image} alt={title} onError={fallbackImage} />
        <div className="order-copy">
          <h3>{title}</h3>
          <p>{detailLine(order)}</p>
          <div className="order-price">
            <strong>{formatPrice(order.unit_price)}</strong>
            <span>Qty 1</span>
          </div>
        </div>
      </div>

      <div className="order-card-foot">
        {listing ? (
          <Link className="subtle-action" to={`/listings/${idFor(listing)}`}>
            View listing
          </Link>
        ) : (
          <span className="subtle-action">Order #{orderId(order)}</span>
        )}
        <div className="order-actions">
          {actions.map((button, index) => (
            <button
              key={button.action}
              type="button"
              className={index === actions.length - 1 ? 'btn btn-primary' : 'btn btn-outline'}
              disabled={busy}
              onClick={() => onAction?.(button.action, order)}
            >
              {button.label}
            </button>
          ))}
        </div>
      </div>
    </article>
  );
}
