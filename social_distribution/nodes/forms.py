from django import forms

from .models import InboxCredential, RemoteNode


class RemoteNodeForm(forms.ModelForm):
    password = forms.CharField(
        widget=forms.PasswordInput(render_value=True),
        help_text="Password this node sends when calling the remote node's API.",
    )

    class Meta:
        model = RemoteNode
        fields = ["url", "username", "password", "is_enabled"]
        widgets = {
            "url": forms.URLInput(attrs={
                "placeholder": "https://otherteam.herokuapp.com/"
            }),
            "username": forms.TextInput(attrs={
                "placeholder": "e.g. royalblue_node"
            }),
        }
        help_texts = {
            "url": "Base URL of the remote node. Must end with '/'.",
            "username": "Username to send when calling this node's API.",
            "is_enabled": "Uncheck to block all communication without deleting.",
        }


class InboxCredentialForm(forms.ModelForm):
    password = forms.CharField(
        widget=forms.PasswordInput(render_value=True),
        help_text="Password the remote node must send to reach your inbox.",
    )

    class Meta:
        model = InboxCredential
        fields = ["label", "username", "password", "is_enabled"]
        widgets = {
            "label": forms.TextInput(attrs={
                "placeholder": "e.g. Team Orange"
            }),
            "username": forms.TextInput(attrs={
                "placeholder": "e.g. orange_node"
            }),
        }
        help_texts = {
            "label": "A note to remind you which team this is for.",
            "username": "Username the remote team sends in their Basic Auth header.",
            "is_enabled": "Uncheck to block this team's incoming requests.",
        }