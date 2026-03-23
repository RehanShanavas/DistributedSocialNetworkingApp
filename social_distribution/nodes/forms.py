from django import forms

from .models import RemoteNode


class RemoteNodeForm(forms.ModelForm):
    password = forms.CharField(
        widget=forms.PasswordInput(render_value=True),
        help_text="Password used for outgoing HTTP Basic Auth to this node.",
    )

    class Meta:
        model = RemoteNode
        fields = ["url", "username", "password", "is_enabled"]
        widgets = {
            "url": forms.URLInput(attrs={"placeholder": "https://othernode.com/"}),
            "username": forms.TextInput(attrs={"placeholder": "e.g. social_distrib_inbox"}),
        }
        help_texts = {
            "url": "Base URL of the remote node. Must end with '/'.",
            "username": "Username the remote node expects for incoming requests.",
            "is_enabled": "Uncheck to block all communication with this node.",
        }