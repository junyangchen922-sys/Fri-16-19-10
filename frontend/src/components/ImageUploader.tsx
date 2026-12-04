import { ChevronLeft, ChevronRight, ImagePlus, Loader2, RotateCcw, Star, Trash2 } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import {
  api,
  mediaFileId,
  mediaUrl,
  type ApiError,
  type ListingImage,
  type ListingImageInput,
  type MediaFile
} from '../api';
import { fallbackImage, PLACEHOLDER_IMAGE } from '../lib/format';
import { ACCEPTED_IMAGE_ATTRIBUTE, MAX_LISTING_IMAGES, validateImageFile } from '../lib/imageRules';

/**
 * One tile of the uploader.
 *
 * `key` identifies the tile for its whole life, including while the upload is
 * still in flight and no server handle exists yet. `url` is an object URL at
 * first and the stored address afterwards, and `objectUrl` remembers what has
 * to be revoked.
 */
export type UploadSlot = {
  key: string;
  fileId: string;
  url: string;
  status: 'uploading' | 'ready' | 'failed';
  file?: File;
  objectUrl?: string;
  error?: string;
};

let slotSequence = 0;

/** Tile identity, unique within the tab and independent of any server id. */
export function nextSlotKey(): string {
  slotSequence += 1;
  return `slot-${slotSequence}`;
}

/** Turns an image the API already stores into a settled tile for the editor. */
export function slotFromImage(image: ListingImage): UploadSlot {
  return {
    key: nextSlotKey(),
    fileId: image.file_id ? String(image.file_id) : '',
    url: mediaUrl(image.url || image.image_url || ''),
    status: 'ready'
  };
}

/** True while at least one tile is still being sent. */
export const hasPendingUpload = (slots: UploadSlot[]) => slots.some((slot) => slot.status === 'uploading');

/** True when a tile failed and is waiting for a retry or a removal. */
export const hasFailedUpload = (slots: UploadSlot[]) => slots.some((slot) => slot.status === 'failed');

/**
 * Writable `images` array for the listing endpoints. The order shown is the
 * order sent, the first entry is the cover, and unsettled tiles are left out
 * so a half-uploaded photo can never reach the server.
 */
export function imagePayload(slots: UploadSlot[]): ListingImageInput[] {
  return slots
    .filter((slot) => slot.status === 'ready' && (slot.fileId || slot.url))
    .map((slot, index) => {
      const entry: ListingImageInput = slot.fileId ? { file_id: Number(slot.fileId) } : { image_url: slot.url };
      if (index === 0) entry.is_primary = true;
      return entry;
    });
}

type Props = {
  /** Tiles in display order, owned by the parent form. */
  value: UploadSlot[];
  onChange: (next: UploadSlot[]) => void;
  /** Most tiles allowed. One turns the control into a single-image picker. */
  max?: number;
  /** Identifier for the file input, so a parent label can point at it. */
  inputId?: string;
  /** Copy on the picker, which differs between a listing and an avatar. */
  pickerLabel?: string;
  /** Blocks picking while the surrounding form is busy. */
  disabled?: boolean;
};

/**
 * Ordered image picker backed by `POST /uploads`.
 *
 * The component is controlled: the parent holds the array so it can send the
 * order the member arranged and block submission while an upload is pending.
 * Each file is validated locally, previewed from an object URL, and replaced by
 * the stored address once the server answers. A failed tile stays on screen
 * with a retry action rather than disappearing, since silently dropping a photo
 * a member chose is worse than showing them the failure.
 */
export function ImageUploader({
  value,
  onChange,
  max = MAX_LISTING_IMAGES,
  inputId = 'image-uploader',
  pickerLabel = 'Add photos',
  disabled = false
}: Props) {
  const [notices, setNotices] = useState<string[]>([]);
  const [dropActive, setDropActive] = useState(false);
  const [dragIndex, setDragIndex] = useState<number | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  /* Object URLs created by this component, revoked on unmount. Without this the
     decoded bitmaps of every photo picked stay alive for the life of the tab. */
  const created = useRef<Set<string>>(new Set());

  /* Mirror of the controlled value. An upload settles long after the render that
     started it, so its callback reads the latest array from here rather than
     from a closure that has since gone stale. */
  const latest = useRef(value);
  latest.current = value;

  useEffect(
    () => () => {
      created.current.forEach(revokePreview);
      created.current.clear();
    },
    []
  );

  const single = max === 1;
  const full = value.length >= max;
  const locked = disabled || (full && !single);

  function previewFor(file: File): string {
    if (typeof URL === 'undefined' || typeof URL.createObjectURL !== 'function') return '';
    const url = URL.createObjectURL(file);
    created.current.add(url);
    return url;
  }

  function revokePreview(url?: string): void {
    if (!url) return;
    if (typeof URL !== 'undefined' && typeof URL.revokeObjectURL === 'function') URL.revokeObjectURL(url);
    created.current.delete(url);
  }

  function update(change: (slots: UploadSlot[]) => UploadSlot[]): void {
    const next = change(latest.current);
    latest.current = next;
    onChange(next);
  }

  function settle(slot: UploadSlot, media: MediaFile): UploadSlot {
    revokePreview(slot.objectUrl);
    return {
      key: slot.key,
      fileId: mediaFileId(media),
      url: mediaUrl(media.url),
      status: 'ready'
    };
  }

  function send(key: string, file: File): void {
    api
      .uploadImage(file)
      .then((media) => update((slots) => slots.map((slot) => (slot.key === key ? settle(slot, media) : slot))))
      .catch((error: ApiError) =>
        update((slots) =>
          slots.map((slot) =>
            slot.key === key
              ? { ...slot, status: 'failed', error: error?.message || `Could not upload ${file.name}.` }
              : slot
          )
        )
      );
  }

  function addFiles(incoming: File[]): void {
    const files = incoming.filter(Boolean);
    if (!files.length) return;

    /* A single-image picker replaces what is there instead of reporting that
       the limit was reached, which is what changing an avatar means. */
    const starting = single ? [] : latest.current;
    if (single) latest.current.forEach((slot) => revokePreview(slot.objectUrl));

    const room = Math.max(0, max - starting.length);
    const problems: string[] = [];
    const accepted: UploadSlot[] = [];

    for (const file of files) {
      if (accepted.length >= room) {
        problems.push(`${file.name || 'One file'} was not added because the limit of ${max} is reached.`);
        continue;
      }
      const problem = validateImageFile(file);
      if (problem) {
        problems.push(problem);
        continue;
      }
      const preview = previewFor(file);
      accepted.push({ key: nextSlotKey(), fileId: '', url: preview, status: 'uploading', file, objectUrl: preview });
    }

    setNotices(problems);
    if (!accepted.length) return;

    update(() => [...starting, ...accepted]);
    accepted.forEach((slot) => send(slot.key, slot.file as File));
  }

  function retry(slot: UploadSlot): void {
    if (!slot.file) return;
    const file = slot.file;
    update((slots) => slots.map((item) => (item.key === slot.key ? { ...item, status: 'uploading', error: '' } : item)));
    send(slot.key, file);
  }

  function remove(slot: UploadSlot): void {
    revokePreview(slot.objectUrl);
    setNotices([]);
    update((slots) => slots.filter((item) => item.key !== slot.key));
  }

  function move(index: number, delta: number): void {
    update((slots) => {
      const target = index + delta;
      if (target < 0 || target >= slots.length) return slots;
      const next = [...slots];
      [next[index], next[target]] = [next[target], next[index]];
      return next;
    });
  }

  function promote(index: number): void {
    update((slots) => {
      if (index <= 0 || index >= slots.length) return slots;
      const next = [...slots];
      const [picked] = next.splice(index, 1);
      next.unshift(picked);
      return next;
    });
  }

  function reorder(from: number, to: number): void {
    update((slots) => {
      if (from === to || from < 0 || to < 0 || from >= slots.length || to >= slots.length) return slots;
      const next = [...slots];
      const [picked] = next.splice(from, 1);
      next.splice(to, 0, picked);
      return next;
    });
  }

  function filesFrom(event: React.DragEvent): File[] {
    return Array.from(event.dataTransfer?.files ?? []);
  }

  return (
    <div className="uploader">
      <div
        className={`upload-grid${dropActive ? ' dropping' : ''}`}
        onDragOver={(event) => {
          event.preventDefault();
          setDropActive(true);
        }}
        onDragLeave={() => setDropActive(false)}
        onDrop={(event) => {
          event.preventDefault();
          setDropActive(false);
          const files = filesFrom(event);
          if (files.length && !disabled) addFiles(files);
        }}
      >
        {value.map((slot, index) => (
          <figure
            key={slot.key}
            className={`upload-tile${slot.status === 'failed' ? ' failed' : ''}${dragIndex === index ? ' dragging' : ''}`}
            draggable={!single && slot.status === 'ready'}
            onDragStart={() => setDragIndex(index)}
            onDragEnd={() => setDragIndex(null)}
            onDragOver={(event) => {
              if (dragIndex !== null) event.preventDefault();
            }}
            onDrop={(event) => {
              if (dragIndex === null || filesFrom(event).length) return;
              event.preventDefault();
              event.stopPropagation();
              reorder(dragIndex, index);
              setDragIndex(null);
            }}
          >
            <img src={slot.url || PLACEHOLDER_IMAGE} alt={`Photo ${index + 1}`} onError={fallbackImage} />

            {slot.status === 'uploading' ? (
              <span className="upload-spinner" role="status">
                <Loader2 size={18} strokeWidth={2} aria-hidden="true" />
                <span className="visually-hidden">Uploading</span>
              </span>
            ) : null}

            {index === 0 && slot.status === 'ready' && !single ? <span className="status-chip cover-chip">Cover</span> : null}

            <figcaption className="upload-actions">
              {!single ? (
                <>
                  <button
                    type="button"
                    className="tile-action"
                    aria-label={`Move photo ${index + 1} earlier`}
                    disabled={index === 0}
                    onClick={() => move(index, -1)}
                  >
                    <ChevronLeft size={14} strokeWidth={2} aria-hidden="true" />
                  </button>
                  <button
                    type="button"
                    className="tile-action"
                    aria-label={`Move photo ${index + 1} later`}
                    disabled={index === value.length - 1}
                    onClick={() => move(index, 1)}
                  >
                    <ChevronRight size={14} strokeWidth={2} aria-hidden="true" />
                  </button>
                  {index > 0 && slot.status === 'ready' ? (
                    <button
                      type="button"
                      className="tile-action"
                      aria-label={`Set photo ${index + 1} as cover`}
                      onClick={() => promote(index)}
                    >
                      <Star size={14} strokeWidth={2} aria-hidden="true" />
                    </button>
                  ) : null}
                </>
              ) : null}
              {slot.status === 'failed' ? (
                <button
                  type="button"
                  className="tile-action"
                  aria-label={`Retry uploading photo ${index + 1}`}
                  onClick={() => retry(slot)}
                >
                  <RotateCcw size={14} strokeWidth={2} aria-hidden="true" />
                </button>
              ) : null}
              <button
                type="button"
                className="tile-action danger"
                aria-label={`Remove photo ${index + 1}`}
                onClick={() => remove(slot)}
              >
                <Trash2 size={14} strokeWidth={2} aria-hidden="true" />
              </button>
            </figcaption>

            {slot.status === 'failed' ? <p className="upload-error">{slot.error || 'Upload failed.'}</p> : null}
          </figure>
        ))}

        <div className="upload-picker">
          <input
            ref={inputRef}
            id={inputId}
            className="visually-hidden"
            type="file"
            multiple={!single}
            accept={ACCEPTED_IMAGE_ATTRIBUTE}
            disabled={locked}
            onChange={(event) => {
              addFiles(Array.from(event.target.files ?? []));
              /* Clearing the input lets the same file be picked again after it
                 was removed, which the browser otherwise treats as no change. */
              event.target.value = '';
            }}
          />
          <label className={`upload-picker-label${locked ? ' disabled' : ''}`} htmlFor={inputId}>
            <ImagePlus size={16} strokeWidth={1.8} aria-hidden="true" />
            <span>{full && !single ? `Limit of ${max} reached` : pickerLabel}</span>
          </label>
        </div>
      </div>

      <p className="upload-hint">
        {single
          ? 'JPEG, PNG or WebP, up to 5 MB.'
          : `JPEG, PNG or WebP, up to 5 MB each, ${max} photos at most. Drag a photo, or use the arrows, to reorder; the first one is the cover.`}
      </p>

      {notices.map((notice) => (
        <span key={notice} className="field-error" role="alert">
          {notice}
        </span>
      ))}
    </div>
  );
}
