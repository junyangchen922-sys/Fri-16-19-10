from django.contrib import admin
from .models import BookLookupCache, Category, Listing, ListingImage

admin.site.register(Category)
admin.site.register(Listing)
admin.site.register(ListingImage)
admin.site.register(BookLookupCache)
