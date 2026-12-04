"""Exception types shared across the apps.

Django REST Framework has no built-in 409, and the account-centre endpoints
need one in several places: buying a reserved listing, moving an order along a
transition its status does not allow, and deleting a listing an order still
protects.
"""

from rest_framework.exceptions import APIException


class Conflict(APIException):
    status_code = 409
    default_detail = "This request conflicts with the current state of the resource."
    default_code = "conflict"
