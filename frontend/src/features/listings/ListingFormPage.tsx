import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { api, categoryId, categoryLabel, userId, type ApiError, type BookLookup, type Listing, type ListingDraft, type ListingStatus } from '../../api';
import {
  hasFailedUpload,
  hasPendingUpload,
  imagePayload,
  ImageUploader,
  slotFromImage,
  type UploadSlot
} from '../../components/ImageUploader';
import { ErrorBlock, LoadingBlock } from '../../components/StateBlock';
import { useToast } from '../../components/ToastProvider';
import { CONDITIONS } from '../../lib/format';
import { useSession } from '../auth/session';

type Draft = { title: string; description: string; price: string; category: string; condition: string; status: 'active' | 'draft' };
type Errors = Partial<Record<keyof Draft | 'images', string>>;

const EMPTY: Draft = { title: '', description: '', price: '', category: '', condition: '', status: 'active' };

/** Stored images in the order the seller arranged them, cover first. */
function slotsFrom(listing: Listing): UploadSlot[] {
  return (listing.images ?? [])
    .slice()
    .sort((left, right) => {
      if (left.is_primary !== right.is_primary) return left.is_primary ? -1 : 1;
      return (left.display_order ?? 0) - (right.display_order ?? 0);
    })
    .map(slotFromImage)
    .filter((slot) => Boolean(slot.url));
}

/** Field-level validation, using the exact messages prescribed by the report. */
function validate(draft: Draft): Errors {
  const errors: Errors = {};
  if (!draft.title.trim()) errors.title = 'Title is required';
  if (!draft.description.trim()) errors.description = 'Description is required';
  const price = Number(draft.price);
  if (!draft.price.trim() || !Number.isFinite(price) || price < 0) errors.price = 'Price must be a non-negative number';
  if (!draft.category) errors.category = 'Please select a category';
  if (!draft.condition) errors.condition = 'Please select an item condition';
  return errors;
}

/** Turns a stored listing into form values. */
function draftFrom(listing: Listing): Draft {
  const category = typeof listing.category === 'object' && listing.category ? categoryId(listing.category) : String(listing.category_id ?? '');
  return {
    title: listing.title ?? '',
    description: listing.description ?? '',
    price: String(listing.price ?? ''),
    category,
    condition: listing.item_condition ?? '',
    status: listing.status === 'draft' ? 'draft' : 'active'
  };
}

/**
 * Single form for publishing and editing a listing. The mode is decided by the
 * route: `/listings/new` starts empty, `/listings/:id/edit` loads the listing
 * and refuses anyone who does not own it.
 */
export function ListingFormPage() {
  const { listingId } = useParams();
  const editing = Boolean(listingId);
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const toast = useToast();
  const { user } = useSession();

  const [draft, setDraft] = useState<Draft>(EMPTY);
  const [images, setImages] = useState<UploadSlot[]>([]);
  const [errors, setErrors] = useState<Errors>({});
  const [failure, setFailure] = useState('');
  const [isbn, setIsbn] = useState('');
  const [book, setBook] = useState<BookLookup | null>(null);
  const [lookupError, setLookupError] = useState('');
  /* Remembered so an edit that never touched the photos does not resend the
     whole set, and so removing every photo is recognised as a deliberate act. */
  const [storedImages, setStoredImages] = useState(0);

  const categories = useQuery({ queryKey: ['categories'], queryFn: api.categories, staleTime: 300_000 });
  const existing = useQuery({ queryKey: ['listing', listingId], queryFn: () => api.listing(String(listingId)), enabled: editing });
  const bookLookup = useMutation({
    mutationFn: (value: string) => api.lookupBook(value),
    onSuccess: (result) => { setBook(result); setLookupError(''); },
    onError: (error: ApiError) => { setBook(null); setLookupError(error.message || 'Book lookup failed. You can still enter the item manually.'); }
  });

  const applyBook = () => {
    if (!book) return;
    const books = (categories.data ?? []).find((category) => categoryLabel(category).toLowerCase() === 'books');
    const details = [book.authors.length ? `Author: ${book.authors.join(', ')}` : '',
      book.publishers.length ? `Publisher: ${book.publishers.join(', ')}` : '',
      book.publish_date ? `Published: ${book.publish_date}` : '', `ISBN: ${book.isbn}`].filter(Boolean).join('\n');
    setDraft((current) => ({ ...current, title: book.title, description: details,
      category: books ? categoryId(books) : current.category }));
    setErrors((current) => ({ ...current, title: undefined, description: undefined, category: undefined }));
  };

  useEffect(() => {
    if (!existing.data) return;
    setDraft(draftFrom(existing.data));
    const slots = slotsFrom(existing.data);
    setImages(slots);
    setStoredImages(slots.length);
  }, [existing.data]);

  const save = useMutation({
    mutationFn: (values: Draft) => {
      const photos = imagePayload(images);
      const payload = {
        title: values.title.trim(),
        description: values.description.trim(),
        price: values.price.trim(),
        category_id: Number(values.category),
        item_condition: values.condition,
        status: values.status as ListingStatus
      } as unknown as ListingDraft;
      /* The array replaces the stored set, so it is sent whenever there is
         something to store or when the seller cleared what was there. */
      if (photos.length || storedImages) payload.images = photos;
      return editing ? api.updateListing(String(listingId), payload) : api.createListing(payload);
    },
    onSuccess: (listing) => {
      queryClient.invalidateQueries({ queryKey: ['listings'] });
      queryClient.invalidateQueries({ queryKey: ['my-listings'] });
      queryClient.invalidateQueries({ queryKey: ['listing', listingId] });
      toast(editing ? 'Changes saved' : 'Listing published');
      navigate(`/listings/${listing.listing_id ?? listing.id ?? listingId}`, { replace: true });
    },
    onError: (error: ApiError) => {
      const fields = error.fields ?? {};
      setErrors({
        title: fields.title?.[0],
        description: fields.description?.[0],
        price: fields.price?.[0],
        category: fields.category_id?.[0],
        condition: fields.item_condition?.[0],
        status: fields.status?.[0],
        images: fields.images?.[0]
      });
      setFailure(editing ? 'Unable to save changes. Please try again.' : 'Unable to publish listing. Please try again.');
    }
  });

  const submit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setFailure('');
    const found = validate(draft);
    /* A tile that failed would be dropped from the payload without a word, so
       the seller is asked to retry or remove it first. */
    if (hasFailedUpload(images)) found.images = 'Retry or remove the photo that failed to upload.';
    setErrors(found);
    if (Object.keys(found).length) return;
    save.mutate(draft);
  };

  const change = (field: keyof Draft, value: string) => {
    setDraft((current) => ({ ...current, [field]: value }));
    setErrors((current) => ({ ...current, [field]: undefined }));
  };

  if (editing && existing.isLoading) {
    return (
      <main className="page-wrap">
        <LoadingBlock label="Loading listing…" />
      </main>
    );
  }

  /* Saving mid-upload would store a listing whose photo does not exist yet. */
  const uploading = hasPendingUpload(images);

  const ownsListing =
    !editing ||
    (existing.data && typeof existing.data.seller === 'object' && userId(existing.data.seller) === userId(user));

  if (editing && (existing.isError || !ownsListing)) {
    return (
      <main className="page-wrap">
        <Link className="back-link" to="/marketplace">
          <ArrowLeft size={14} strokeWidth={1.8} aria-hidden="true" /> Back to explore
        </Link>
        <ErrorBlock label="This listing is unavailable" />
      </main>
    );
  }

  return (
    <main className="page-wrap">
      <Link className="back-link" to={editing ? `/listings/${listingId}` : '/marketplace'}>
        <ArrowLeft size={14} strokeWidth={1.8} aria-hidden="true" /> {editing ? 'Back to listing' : 'Back to explore'}
      </Link>

      <div className="settings-card">
        <div className="settings-card-head">
          <div>
            <span className="card-kicker">{editing ? 'EDIT LISTING' : 'NEW LISTING'}</span>
            <h2>{editing ? 'Update your listing' : 'Post an item'}</h2>
          </div>
        </div>

        <form className="listing-form" onSubmit={submit} noValidate>
          <div className="book-lookup">
            <label htmlFor="book-isbn">Book ISBN (optional)</label>
            <div className="form-row">
              <input id="book-isbn" value={isbn} inputMode="numeric" placeholder="ISBN-10 or ISBN-13"
                onChange={(event) => { setIsbn(event.target.value); setBook(null); setLookupError(''); }} />
              <button className="btn btn-outline" type="button" disabled={bookLookup.isPending || !isbn.trim()}
                onClick={() => bookLookup.mutate(isbn.trim())}>
                {bookLookup.isPending ? 'Looking up…' : 'Look up book'}
              </button>
            </div>
            <p>Optional Open Library details for books. You can always enter the item manually.</p>
            {lookupError ? <p className="field-error" role="status">{lookupError}</p> : null}
            {book ? <div className="book-lookup-result">
              {book.cover_url ? <img src={book.cover_url} alt="Book cover preview" /> : null}
              <div><strong>{book.title}</strong>
                {book.authors.length ? <p>{book.authors.join(', ')}</p> : null}
                <a href={book.source_url} target="_blank" rel="noreferrer">View on Open Library</a>
                <button className="btn btn-outline" type="button" onClick={applyBook}>Use book details</button>
              </div>
            </div> : null}
          </div>
          <label htmlFor="listing-photos">Photos</label>
          <ImageUploader inputId="listing-photos" value={images} onChange={setImages} disabled={save.isPending} />
          {errors.images ? <span className="field-error">{errors.images}</span> : null}

          <label htmlFor="listing-title">Title</label>
          <input
            id="listing-title"
            className={errors.title ? 'invalid' : ''}
            value={draft.title}
            maxLength={200}
            onChange={(event) => change('title', event.target.value)}
          />
          {errors.title ? <span className="field-error">{errors.title}</span> : null}

          <label htmlFor="listing-description">Description</label>
          <textarea
            id="listing-description"
            className={errors.description ? 'invalid' : ''}
            value={draft.description}
            onChange={(event) => change('description', event.target.value)}
          />
          {errors.description ? <span className="field-error">{errors.description}</span> : null}

          <div className="form-row">
            <div>
              <label htmlFor="listing-price">Price (AUD)</label>
              <input
                id="listing-price"
                className={errors.price ? 'invalid' : ''}
                inputMode="decimal"
                value={draft.price}
                onChange={(event) => change('price', event.target.value)}
              />
              {errors.price ? <span className="field-error">{errors.price}</span> : null}
            </div>
            <div>
              <label htmlFor="listing-condition">Condition</label>
              <select
                id="listing-condition"
                className={errors.condition ? 'invalid' : ''}
                value={draft.condition}
                onChange={(event) => change('condition', event.target.value)}
              >
                <option value="">Select a condition</option>
                {CONDITIONS.map((condition) => (
                  <option key={condition.value} value={condition.value}>
                    {condition.label}
                  </option>
                ))}
              </select>
              {errors.condition ? <span className="field-error">{errors.condition}</span> : null}
            </div>
          </div>

          <label htmlFor="listing-category">Category</label>
          <select
            id="listing-category"
            className={errors.category ? 'invalid' : ''}
            value={draft.category}
            onChange={(event) => change('category', event.target.value)}
          >
            <option value="">Select a category</option>
            {(categories.data ?? []).map((category) => (
              <option key={categoryId(category)} value={categoryId(category)}>
                {categoryLabel(category)}
              </option>
            ))}
          </select>
          {errors.category ? <span className="field-error">{errors.category}</span> : null}

          <label htmlFor="listing-status">Listing status</label>
          <select id="listing-status" value={draft.status} onChange={(event) => change('status', event.target.value as Draft['status'])}>
            <option value="active">Published</option>
            <option value="draft">Draft (only you can see it)</option>
          </select>
          {errors.status ? <span className="field-error">{errors.status}</span> : null}

          {failure ? <p className="form-alert">{failure}</p> : null}

          <div className="settings-actions">
            <button className="btn btn-outline" type="button" onClick={() => navigate(-1)}>
              Cancel
            </button>
            <button className="btn btn-primary" type="submit" disabled={save.isPending || uploading}>
              {uploading ? 'Waiting for photos…' : save.isPending ? 'Saving…' : editing ? 'Save changes' : draft.status === 'draft' ? 'Save draft' : 'Publish listing'}
            </button>
          </div>
        </form>
      </div>
    </main>
  );
}
