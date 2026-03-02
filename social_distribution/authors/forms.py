from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError

from .models import Author


def validate_github_url(value):
    # Custom validator to ensure GitHub URLs start with:
    # https://github.com/
    # Raises a ValidationError if the URL is invalid.
    if value and not value.startswith("https://github.com/"):
        raise ValidationError("Please enter a valid GitHub profile URL (https://github.com/username)")

class SignUpForm(UserCreationForm):
    # Extends Django's UserCreationForm to include
    # additional Author profile fields:
    # - display_name
    # - github
    # - profile_image
    # - description
    # Saves the core User model; Author is created separately in the view.
    display_name = forms.CharField(max_length=200)
    github = forms.URLField(required=False, validators=[validate_github_url])
    profile_image = forms.URLField(required=False)
    description = forms.CharField(widget=forms.Textarea, required=False)

    class Meta:
        model = User
        fields = ("username", "password1", "password2", "display_name", "github", "profile_image", "description")

class AuthorEditForm(forms.ModelForm):
    # Form for editing an existing Author profile.
    # Allows updating display name, GitHub URL,
    # profile image URL, and description.
    github = forms.URLField(required=False, validators=[validate_github_url])
    
    class Meta:
        model = Author
        fields = ("display_name", "github", "profile_image", "description")

class LoginForm(AuthenticationForm):
    def confirm_login_allowed(self, user):
        # Special case: neither of these types of users necessarily have an
        # author object associated with them
        if (user.is_staff or user.is_superuser):
            return super().confirm_login_allowed(user)

        try:
            author_data = Author.objects.get(user = user)

            # For a user story
            if (not author_data.admin_verified):
                # Gets passed to "form.non_field_errors" when using HTML
                raise ValidationError("You have not been verified by an administrator yet.")

        except Author.DoesNotExist:
            raise ValidationError("Account Not Found")

        return super().confirm_login_allowed(user)
