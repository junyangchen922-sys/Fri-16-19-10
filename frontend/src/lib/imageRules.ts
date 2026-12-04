/**
 * Client-side upload limits.
 *
 * Every rule here is also enforced by the backend; these copies exist so a
 * member learns that a 20 MB photo is too large before spending a minute
 * sending it. A check that runs in the browser is a courtesy and never a
 * control, so nothing downstream may assume it happened.
 */

/** Largest file the upload endpoint accepts, in bytes. */
export const MAX_IMAGE_BYTES = 5 * 1024 * 1024;

/** Most images one listing may show. */
export const MAX_LISTING_IMAGES = 8;

/**
 * Formats the server accepts. SVG is absent deliberately: it can carry script
 * and would be served from the application's own origin.
 */
export const ACCEPTED_IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp'];

/** Value for the file input's `accept` attribute. */
export const ACCEPTED_IMAGE_ATTRIBUTE = ACCEPTED_IMAGE_TYPES.join(',');

/** Rounded size for a message, in the unit a person would use. */
export function formatFileSize(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) return '0 KB';
  if (bytes < 1024) return `${Math.round(bytes)} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/**
 * Reason the file cannot be uploaded, or an empty string when it may be. The
 * filename is part of the message because a member who picked six photos at
 * once needs to know which one was refused.
 */
export function validateImageFile(file: File): string {
  const name = file.name || 'This file';
  if (!ACCEPTED_IMAGE_TYPES.includes(file.type)) {
    return `${name} is not a JPEG, PNG or WebP image.`;
  }
  if (file.size > MAX_IMAGE_BYTES) {
    return `${name} is ${formatFileSize(file.size)}, over the ${formatFileSize(MAX_IMAGE_BYTES)} limit.`;
  }
  return '';
}
