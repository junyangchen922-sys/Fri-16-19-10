import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, avatarSource, profileValue, userLabel, type ApiError, type ProfileUpdate } from '../../api';
import { AvatarUploader, avatarSlot } from '../../components/AvatarUploader';
import { hasFailedUpload, hasPendingUpload, type UploadSlot } from '../../components/ImageUploader';
import { useToast } from '../../components/ToastProvider';
import { SESSION_KEY, useSession } from '../auth/session';
import { AccountHead, SUMMARY_KEY } from './AccountLayout';

/** The editable half of the account, in the order the prototype shows it. */
type Draft = { display_name: string; email: string; phone: string; location: string; bio: string };

const EMPTY: Draft = { display_name: '', email: '', phone: '', location: '', bio: '' };

/** The avatar the account arrived with: the stored handle and what it renders as. */
type AvatarOriginal = { fileId: string; url: string };

const NO_AVATAR: AvatarOriginal = { fileId: '', url: '' };

/**
 * Turns the avatar tile into the part of the profile payload that changes it.
 *
 * A picked file is already stored by the time this runs, so only its handle
 * travels with Save changes. Removing the photo clears both sources, because
 * clearing the upload alone would fall back to a link that is still on file and
 * the photo would appear not to have gone anywhere.
 */
export function avatarChange(slots: UploadSlot[], original: AvatarOriginal): ProfileUpdate {
  const tile = slots.find((slot) => slot.status === 'ready');
  if (!tile) {
    const payload: ProfileUpdate = {};
    if (original.fileId) payload.avatar_file_id = null;
    if (original.url) payload.avatar_url = '';
    return payload;
  }
  if (tile.fileId && tile.fileId !== original.fileId) return { avatar_file_id: Number(tile.fileId) };
  return {};
}

/**
 * Sends only what the member actually changed. `PATCH /auth/me` is partial, so
 * an untouched email is left out entirely and cannot collide with itself in the
 * backend's uniqueness check.
 */
export function changedFields(draft: Draft, original: Draft): ProfileUpdate {
  const payload: ProfileUpdate = {};
  for (const key of Object.keys(draft) as Array<keyof Draft>) {
    if (draft[key].trim() !== original[key].trim()) payload[key] = draft[key].trim();
  }
  return payload;
}

/** Contact details shown on every order, edited in the prototype's settings card. */
export function PersonalDetailsPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const toast = useToast();
  const { user } = useSession();

  const [original, setOriginal] = useState<Draft>(EMPTY);
  const [draft, setDraft] = useState<Draft>(EMPTY);
  const [fields, setFields] = useState<Record<string, string[]>>({});
  const [alert, setAlert] = useState('');
  const [avatar, setAvatar] = useState<UploadSlot[]>([]);
  const [avatarOriginal, setAvatarOriginal] = useState<AvatarOriginal>(NO_AVATAR);

  /* The session may still be loading on first paint, so the form is filled in
     when it lands rather than starting from a copy that is already stale. */
  useEffect(() => {
    if (!user) return;
    const loaded: Draft = {
      display_name: profileValue(user, 'display_name') || '',
      email: user.email || '',
      phone: profileValue(user, 'phone') || '',
      location: profileValue(user, 'location') || '',
      bio: profileValue(user, 'bio') || ''
    };
    setOriginal(loaded);
    setDraft(loaded);

    const stored: AvatarOriginal = {
      fileId: String(profileValue(user, 'avatar_file_id') ?? ''),
      url: avatarSource(user)
    };
    setAvatarOriginal(stored);
    setAvatar(avatarSlot(stored.url, stored.fileId ? Number(stored.fileId) : null));
  }, [user]);

  const save = useMutation({
    mutationFn: (payload: ProfileUpdate) => api.updateProfile(payload),
    onSuccess: () => {
      setFields({});
      setAlert('');
      setOriginal(draft);
      queryClient.invalidateQueries({ queryKey: SESSION_KEY });
      queryClient.invalidateQueries({ queryKey: SUMMARY_KEY });
      toast('Profile updated');
    },
    onError: (error: ApiError) => {
      setFields(error.fields ?? {});
      setAlert(error.message || 'Unable to save your details. Please try again.');
    }
  });

  const set = (key: keyof Draft) => (event: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
    setDraft((current) => ({ ...current, [key]: event.target.value }));

  const submit = () => {
    if (hasPendingUpload(avatar)) {
      setAlert('Your photo is still uploading.');
      return;
    }
    if (hasFailedUpload(avatar)) {
      setAlert('Retry or remove the photo that failed to upload.');
      return;
    }
    const payload = { ...changedFields(draft, original), ...avatarChange(avatar, avatarOriginal) };
    if (!Object.keys(payload).length) {
      setAlert('Nothing has changed yet.');
      return;
    }
    setAlert('');
    save.mutate(payload);
  };

  const name = userLabel(user);
  const error = (key: string) => (fields[key]?.length ? <span className="field-error">{fields[key][0]}</span> : null);

  return (
    <section className="account-main">
      <AccountHead title="Personal details" description="Keep your contact information current across every order." />

      <div className="settings-card">
        <div className="settings-card-head">
          <div>
            <span className="card-kicker">YOUR PROFILE</span>
            <h2>Personal details</h2>
          </div>
          <AvatarUploader value={avatar} onChange={setAvatar} disabled={save.isPending} />
        </div>

        <div className="settings-form">
          <label>
            Display name
            <input value={draft.display_name} onChange={set('display_name')} />
            {error('display_name')}
          </label>
          <label>
            Email address
            <input type="email" value={draft.email} onChange={set('email')} />
            {error('email')}
          </label>
          <label>
            Phone number
            <input value={draft.phone} onChange={set('phone')} />
            {error('phone')}
          </label>
          <label>
            Location
            <input value={draft.location} onChange={set('location')} />
            {error('location')}
          </label>
          <label>
            Bio
            <textarea rows={3} value={draft.bio} onChange={set('bio')} />
            {error('bio')}
          </label>
        </div>

        {alert ? (
          <p className="form-alert" role="alert">
            {alert}
          </p>
        ) : null}

        <div className="settings-actions">
          <button className="btn btn-outline" type="button" onClick={() => navigate('/account')}>
            Cancel
          </button>
          <button className="btn btn-primary" type="button" disabled={save.isPending} onClick={submit}>
            {save.isPending ? 'Saving…' : 'Save changes'}
          </button>
        </div>
      </div>
    </section>
  );
}
