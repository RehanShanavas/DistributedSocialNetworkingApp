from django.contrib import admin

from .models import Comment, CommentLike, Entry, Like


class EntryAdmin(admin.ModelAdmin):
    readonly_fields = ["serial", "published", "updated"]

    title = ("title")

    list_filter = ["content_type", "visibility"]
    list_display = ["title", "content_type", "visibility"]

    fieldsets = [
        ("Admin Info", {"fields": ["serial"]}),
        ("Header Info", {"fields": ["title", "author", "content_type", "visibility", "published", "updated"]}),
        ("Content", {"fields": ["content"]})
    ]

admin.site.register(Entry, EntryAdmin)
admin.site.register(Comment)
admin.site.register(CommentLike)
admin.site.register(Like)
