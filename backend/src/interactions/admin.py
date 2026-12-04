from django.contrib import admin
from .models import Comment, Favourite

admin.site.register(Comment)
admin.site.register(Favourite)
