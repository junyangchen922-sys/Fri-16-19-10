import string
import unicodedata

from django.core.exceptions import ValidationError


class PasswordComplexityValidator:
    def validate(self, password, user=None):
        categories = {unicodedata.category(char) for char in password}
        letters_and_numbers = any(category.startswith("L") for category in categories) and "Nd" in categories
        mixed_case = "Ll" in categories and "Lu" in categories
        punctuation = any(char in string.punctuation or unicodedata.category(char).startswith("P") for char in password)
        if not (letters_and_numbers and (mixed_case or punctuation)):
            raise ValidationError(self.get_help_text(), code="password_complexity")

    def get_help_text(self):
        return "Your password must contain letters and numbers, plus both uppercase and lowercase letters or punctuation."
