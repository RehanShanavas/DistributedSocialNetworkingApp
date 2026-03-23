from django.contrib import admin

from .models import Author


class AuthorAdmin(admin.ModelAdmin):
    readonly_fields = ["serial"]

    title = ("display_name")

    list_filter = ["admin_verified", "is_remote"]
    list_display = ["display_name", "admin_verified"]

    fieldsets = [
        ("Admin Info", {"fields": ["user", "admin_verified", "serial", "is_remote"]}),
        ("Public Info", {"fields": ["display_name", "github", "profile_image", "description"]})
    ]

admin.site.register(Author, AuthorAdmin)
