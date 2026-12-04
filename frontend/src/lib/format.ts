/**
 * Presentation helpers shared by every screen.
 *
 * The API returns machine-readable values (decimal strings, snake-case
 * condition codes, ISO timestamps); the prototype design shows human copy, so
 * the conversion lives here rather than being repeated in components.
 */

/** Item conditions accepted by the backend, in the order shown to sellers. */
export const CONDITIONS: Array<{ value: string; label: string }> = [
  { value: 'new', label: 'New' },
  { value: 'like_new', label: 'Like new' },
  { value: 'good', label: 'Good' },
  { value: 'fair', label: 'Fair' },
  { value: 'poor', label: 'Poor' }
];

/** Fallback artwork for listings whose image URL is missing or broken. */
export const PLACEHOLDER_IMAGE =
  'data:image/svg+xml;utf8,' +
  encodeURIComponent(
    '<svg xmlns="http://www.w3.org/2000/svg" width="600" height="450">' +
      '<rect width="600" height="450" fill="#f1efe9"/>' +
      '<text x="300" y="238" text-anchor="middle" font-family="Helvetica,Arial,sans-serif" font-size="21" fill="#b3b8c0">No image</text>' +
      '</svg>'
  );

/**
 * Formats a price for the `.price` and `.detail-price` blocks. The stylesheet
 * prepends the currency symbol, so only the number is returned.
 */
export function formatPrice(value: number | string | undefined | null): string {
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) return '0';
  return Number.isInteger(numeric)
    ? numeric.toLocaleString('en-AU')
    : numeric.toLocaleString('en-AU', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

/** Turns a backend condition code such as `like_new` into `Like new`. */
export function conditionLabel(value: string | undefined | null): string {
  if (!value) return 'Unspecified';
  const known = CONDITIONS.find((condition) => condition.value === value);
  if (known) return known.label;
  const words = value.replace(/_/g, ' ').trim();
  return words ? words[0].toUpperCase() + words.slice(1) : 'Unspecified';
}

/** Absolute date used in comment headers and listing facts. */
export function formatDate(value: string | undefined | null): string {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  return date.toLocaleDateString('en-AU', { day: 'numeric', month: 'short', year: 'numeric' });
}

/** Coarse relative age, matching the prototype's "2 days ago" wording. */
export function relativeTime(value: string | undefined | null): string {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  const seconds = Math.max(0, Math.round((Date.now() - date.getTime()) / 1000));
  if (seconds < 60) return 'just now';
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes} minute${minutes === 1 ? '' : 's'} ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} hour${hours === 1 ? '' : 's'} ago`;
  const days = Math.round(hours / 24);
  if (days < 30) return `${days} day${days === 1 ? '' : 's'} ago`;
  return formatDate(value);
}

/**
 * Deterministic placeholder avatar for a member, seeded with the username by
 * the same service the prototype used so every screen stays visually stable.
 * Call it only after `memberAvatar` or `avatarSource` came back empty, which
 * means the member never uploaded a photo and set no external link.
 */
export function avatarFor(name: string | undefined | null, size = 120): string {
  const seed = encodeURIComponent((name || 'member').toLowerCase());
  return `https://i.pravatar.cc/${size}?u=${seed}`;
}

/** Replaces a broken image with the local placeholder exactly once. */
export function fallbackImage(event: React.SyntheticEvent<HTMLImageElement>): void {
  const image = event.currentTarget;
  if (image.dataset.fallbackApplied === 'true') return;
  image.dataset.fallbackApplied = 'true';
  image.src = PLACEHOLDER_IMAGE;
}

/** Human copy for each order status, used by the card badge and the tabs. */
export const ORDER_STATUS_LABELS: Record<string, string> = {
  to_pay: 'To pay',
  to_ship: 'To ship',
  to_receive: 'To receive',
  to_review: 'To review',
  completed: 'Completed',
  refund_requested: 'Refund requested',
  refunded: 'Refunded',
  cancelled: 'Cancelled'
};

/** Human copy for each listing status shown on the For sale tabs. */
export const LISTING_STATUS_LABELS: Record<string, string> = {
  active: 'Active',
  reserved: 'Reserved',
  sold: 'Sold',
  draft: 'Draft'
};

/** Turns `to_receive` into `To receive`, falling back to the raw code. */
export function orderStatusLabel(status: string | undefined | null): string {
  if (!status) return 'Unknown';
  return ORDER_STATUS_LABELS[status] ?? conditionLabel(status);
}

/** Turns `reserved` into `Reserved`, falling back to the raw code. */
export function listingStatusLabel(status: string | undefined | null): string {
  if (!status) return 'Active';
  return LISTING_STATUS_LABELS[status] ?? conditionLabel(status);
}

/**
 * One-line rendering of a saved address. Orders keep their own snapshot of this
 * text, so the same shape is used for both and blank parts are dropped.
 */
export function formatAddress(address: {
  line1?: string;
  line2?: string;
  city?: string;
  state_region?: string;
  postcode?: string;
  country?: string;
}): string {
  return [address.line1, address.line2, address.city, address.state_region, address.postcode, address.country]
    .map((part) => (part || '').trim())
    .filter(Boolean)
    .join(', ');
}
