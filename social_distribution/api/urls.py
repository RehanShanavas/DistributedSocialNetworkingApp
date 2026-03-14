from django.urls import path

from . import views

app_name = "api"

urlpatterns = [
    path("authors/", views.AuthorsAPI.as_view(), name="authors"),
    path("authors/<uuid:author_serial>/", 
         views.SingleAuthorLocalAPI.as_view(), name="single_authors_local"),
    path("authors/<uuid:serial>/following", views.FollowingAPI.as_view(),
         name="following_api"),
    path("authors/<uuid:serial>/follow_requests", 
         views.FollowRequestCheckAPI.as_view(), name="follow_request_check"),
    path("authors/<uuid:author_serial>/entries/<uuid:entry_serial>",
         views.EntryLocalAPI.as_view(), name="main_entry_api"),
    path("entries/<path:fqid>", views.FQIDEntryAPI.as_view(),
         name="entry_view_fqid"),
    path("authors/<uuid:author_serial>/entries/", 
         views.EntryCreationAPI.as_view(), name="entry_creation_api"),
    path("authors/<uuid:author_serial>/entries/<uuid:entry_serial>/image",
         views.ImageAPI.as_view(), name="get_image"),
    path("entries/<path:fqid>/image", views.FQIDImageAPI.as_view(),
         name="get_image_by_fqid"),
    path("authors/<uuid:author_serial>/entries/<uuid:entry_serial>/comments",
         views.CommentsAPI.as_view(), name="get_entry_comments"),
    path("entries/<path:fqid>/comments", views.FQIDCommentsAPI.as_view(),
         name="get_entry_comments_fqid"),
    path("authors/<uuid:author_serial>/commented", 
         views.CommentedPaginatedAPI.as_view(), name="get_author_comments"),
    path("authors/<uuid:author_serial>/commented/<int:comment_serial>",
         views.CommentedAPI.as_view(), name="get_comment_by_serials"),
    path("commented/<path:fqid>", 
         views.FQIDCommentedAPI.as_view(), name="get_comment_by_fqid")
]
