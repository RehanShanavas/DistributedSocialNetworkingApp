from django import forms
from .models import Entry, Comment

CONTENT_TYPE_CHOICES = [
    ("text/plain", "Plain Text"),
    ("text/markdown", "CommonMark (Markdown)"),
    ("image/png;base64", "Image (PNG)"),
    ("image/jpeg;base64", "Image (JPEG)"),
]

class EntryForm(forms.ModelForm):
    content_type = forms.ChoiceField(
        choices=CONTENT_TYPE_CHOICES,
        widget=forms.Select(attrs={"class": "form-input"})
    )
    class Meta:
        model = Entry
        fields = ["title", "description", "content_type", "content", "visibility"]
        widgets = {
            "title":       forms.TextInput(attrs={"class": "form-input", "placeholder": "Title"}),
            "description": forms.Textarea(attrs={"class": "form-input", "rows": 2, "placeholder": "Short description (optional)"}),
            "content":     forms.Textarea(attrs={"class": "form-input", "rows": 8, "placeholder": "Write something..."}),
            "visibility":  forms.Select(attrs={"class": "form-input"}),
        }

class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ["content"]
        widgets = {
            "content": forms.Textarea(attrs={
                "class": "form-input",
                "rows": 2,
                "placeholder": "Write a comment...",
            })
        }