"""Small helpers shared by the unit and regression suites."""

import io

from PIL import Image

from accounts.models import Address, User, UserProfile
from interactions.models import Comment, Favourite
from marketplace.models import Category, Listing, ListingImage
from orders.models import Order
from orders.services import TRANSITIONS, apply_transition, place_order, submit_review
from uploads.models import MediaFile
from uploads.storage import normalise_image

DEFAULT_PASSWORD = "Password123!"


def make_user(username="alice", email=None, password=DEFAULT_PASSWORD, display_name=None, **profile_fields):
    user = User.objects.create_user(username, email or f"{username}@example.com", password)
    if display_name is not None or profile_fields:
        UserProfile.objects.create(user=user, display_name=display_name or "", **profile_fields)
    return user


def make_category(name="Books"):
    category, _ = Category.objects.get_or_create(category_name=name)
    return category


def make_listing(seller, category=None, title="Django Book", description="A useful guide", price="10.00", item_condition="good", status=Listing.Status.ACTIVE):
    return Listing.objects.create(
        seller=seller,
        category=category or make_category(),
        title=title,
        description=description,
        price=price,
        item_condition=item_condition,
        status=status,
    )


def make_image(listing, url="https://example.com/a.jpg", display_order=0, is_primary=True):
    return ListingImage.objects.create(listing=listing, image_url=url, display_order=display_order, is_primary=is_primary)


def image_bytes(width=40, height=30, fmt="PNG", colour=(200, 80, 40), orientation=None):
    """Encode a small solid-colour image in memory.

    Building fixtures with Pillow rather than committing binary files keeps the
    repository free of test blobs and lets a test state the exact size, format
    and EXIF orientation it needs.
    """

    image = Image.new("RGB", (width, height), colour)
    buffer = io.BytesIO()
    options = {}
    if orientation is not None:
        exif = Image.Exif()
        exif[274] = orientation
        options["exif"] = exif
    image.save(buffer, format=fmt, **options)
    return buffer.getvalue()


def make_media_file(owner, raw=None, name="photo.png", **image_options):
    """Store one upload for ``owner`` through the production write path.

    Going through :func:`normalise_image` and :meth:`MediaFile.store_normalised`
    means a fixture row is byte-for-byte what the endpoint would have written,
    including the checksum that drives de-duplication.
    """

    return MediaFile.store_normalised(owner, normalise_image(raw if raw is not None else image_bytes(**image_options)), name)


def make_upload_image(listing, media=None, owner=None, display_order=0, is_primary=True):
    """Attach an uploaded file to a listing as one of its images."""

    return ListingImage.objects.create(
        listing=listing,
        file=media or make_media_file(owner or listing.seller),
        image_url="",
        display_order=display_order,
        is_primary=is_primary,
    )


def make_comment(listing, sender, content="Is this still available?"):
    return Comment.objects.create(listing=listing, sender=sender, content=content)


def make_favourite(user, listing):
    return Favourite.objects.create(user=user, listing=listing)


def make_address(user, recipient_name="Alice A.", is_default=False, **overrides):
    fields = {
        "phone": "0400000000",
        "line1": "1 Test Street",
        "line2": "",
        "city": "Sydney",
        "state_region": "NSW",
        "postcode": "2000",
    }
    fields.update(overrides)
    address = Address.objects.create(user=user, recipient_name=recipient_name, **fields)
    if is_default:
        address.make_default()
    return address


#: Shortest action sequence that drives a fresh order into each status. The
#: ``completed`` path stops at ``to_review`` because the last hop is owned by
#: ``submit_review`` rather than by the transition table.
PATHS = {
    Order.Status.TO_PAY: [],
    Order.Status.TO_SHIP: ["pay"],
    Order.Status.TO_RECEIVE: ["pay", "ship"],
    Order.Status.TO_REVIEW: ["pay", "ship", "confirm"],
    Order.Status.COMPLETED: ["pay", "ship", "confirm"],
    Order.Status.CANCELLED: ["cancel"],
    Order.Status.REFUNDED: ["pay", "refund"],
}


def advance_order(order, actions):
    """Apply a list of transition names with whichever party is allowed to."""

    for action in actions:
        actor = order.buyer if TRANSITIONS[action].actor_role == "buyer" else order.seller
        apply_transition(order=order, actor=actor, action=action)
    return order


def make_order(buyer, listing, address=None, status=Order.Status.TO_PAY, rating=5, comment=""):
    """Place an order through the service layer and drive it to ``status``.

    Going through the services rather than ``Order.objects.create`` keeps the
    listing status and the event trail consistent with what the API produces.
    """

    order = place_order(buyer=buyer, listing=listing, address=address)
    advance_order(order, PATHS[status])
    if status == Order.Status.COMPLETED:
        submit_review(order=order, actor=buyer, rating=rating, comment=comment)
    return order
