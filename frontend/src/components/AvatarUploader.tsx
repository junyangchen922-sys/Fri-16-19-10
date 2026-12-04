import { ImageUploader, nextSlotKey, type UploadSlot } from './ImageUploader';

type Props = {
  /** Zero or one tile. An empty array means the member has no photo. */
  value: UploadSlot[];
  onChange: (next: UploadSlot[]) => void;
  disabled?: boolean;
};

/**
 * Builds the single settled tile for an avatar the account already has.
 * `fileId` is empty when the stored avatar is an external link, which the
 * details form reads to decide whether anything needs sending.
 */
export function avatarSlot(url: string, fileId?: number | null): UploadSlot[] {
  if (!url) return [];
  return [{ key: nextSlotKey(), fileId: fileId ? String(fileId) : '', url, status: 'ready' }];
}

/**
 * Single-image picker for a profile photo, drawn as a circle beside the details
 * form. It is the listing uploader with the maximum set to one, so the checks,
 * the object-URL previews and the retry behaviour are shared rather than
 * written twice.
 */
export function AvatarUploader({ value, onChange, disabled = false }: Props) {
  return (
    <div className="avatar-uploader">
      <ImageUploader
        inputId="account-avatar"
        max={1}
        pickerLabel={value.length ? 'Replace' : 'Add photo'}
        value={value}
        onChange={onChange}
        disabled={disabled}
      />
    </div>
  );
}
