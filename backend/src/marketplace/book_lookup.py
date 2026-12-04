"""A bounded, cached Open Library lookup used only to assist book listings."""

import json
from datetime import timedelta
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.utils import timezone

from .models import BookLookupCache

CACHE_LIFETIME = timedelta(days=30)
MAX_RESPONSE_BYTES = 256_000


class BookLookupUnavailable(Exception):
    pass


def normalize_isbn(value):
    isbn = str(value or "").replace("-", "").replace(" ", "").upper()
    if len(isbn) == 13 and isbn.isdigit():
        total = sum((1 if index % 2 == 0 else 3) * int(digit) for index, digit in enumerate(isbn))
        return isbn if total % 10 == 0 else None
    if len(isbn) == 10 and isbn[:9].isdigit() and (isbn[9].isdigit() or isbn[9] == "X"):
        total = sum((10 - index) * int(digit) for index, digit in enumerate(isbn[:9]))
        total += 10 if isbn[9] == "X" else int(isbn[9])
        return isbn if total % 11 == 0 else None
    return None


def fetch_book(isbn):
    """Fetch one fixed-host URL; caller controls only a validated ISBN."""

    query = urlencode({"bibkeys": f"ISBN:{isbn}", "jscmd": "data", "format": "json"})
    request = Request(
        f"https://openlibrary.org/api/books?{query}",
        headers={"Accept": "application/json", "User-Agent": "SecondStory/1.0 (student book listing lookup)"},
    )
    try:
        with urlopen(request, timeout=3) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise BookLookupUnavailable("The book service returned too much data.")
        data = json.loads(raw)
    except (HTTPError, URLError, TimeoutError, ValueError, OSError) as exc:
        raise BookLookupUnavailable("The book service is temporarily unavailable.") from exc

    book = data.get(f"ISBN:{isbn}") if isinstance(data, dict) else None
    if not isinstance(book, dict) or not isinstance(book.get("title"), str):
        return None
    authors = book.get("authors") if isinstance(book.get("authors"), list) else []
    publishers = book.get("publishers") if isinstance(book.get("publishers"), list) else []
    cover = book.get("cover") if isinstance(book.get("cover"), dict) else {}
    return {
        "isbn": isbn,
        "title": book["title"][:200],
        "authors": [author["name"][:200] for author in authors if isinstance(author, dict) and isinstance(author.get("name"), str)][:5],
        "publishers": [publisher["name"][:200] for publisher in publishers if isinstance(publisher, dict) and isinstance(publisher.get("name"), str)][:3],
        "publish_date": str(book.get("publish_date") or "")[:100],
        "cover_url": cover.get("medium", "") if isinstance(cover.get("medium"), str) else "",
        "source_url": f"https://openlibrary.org/isbn/{isbn}",
    }


def lookup_book(isbn):
    cached = BookLookupCache.objects.filter(pk=isbn).first()
    if cached and cached.fetched_at >= timezone.now() - CACHE_LIFETIME:
        return cached.metadata, True
    try:
        result = fetch_book(isbn)
    except BookLookupUnavailable:
        if cached:
            return cached.metadata, True
        raise
    if result is not None:
        BookLookupCache.objects.update_or_create(isbn=isbn, defaults={"metadata": result})
    return result, False
