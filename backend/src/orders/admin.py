from django.contrib import admin

from .models import Order, OrderEvent, OrderReview

admin.site.register(Order)
admin.site.register(OrderEvent)
admin.site.register(OrderReview)
