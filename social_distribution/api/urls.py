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
    path("entries/<path:fqid>/image", views.FQIDImageAPI.as_view(),
         name="get_image_by_fqid"),
    path("entries/<path:fqid>", views.FQIDEntryAPI.as_view(),
         name="entry_view_fqid"),
    path("authors/<uuid:author_serial>/entries/", 
         views.EntryCreationAPI.as_view(), name="entry_creation_api"),
    path("authors/<uuid:author_serial>/entries/<uuid:entry_serial>/image",
         views.ImageAPI.as_view(), name="get_image"),
    path("authors/<uuid:author_serial>/entries/<uuid:entry_serial>/comments",
         views.CommentsAPI.as_view(), name="get_entry_comments"),
    path("entries/<path:fqid>/comments", views.FQIDCommentsAPI.as_view(),
         name="get_entry_comments_fqid"),
    path("authors/<uuid:author_serial>/commented/<uuid:comment_serial>",
         views.CommentedAPI.as_view(), name="get_comment_by_serials"),
     # moved <uuid:author_serial>/commented before <path:fqid>/commented
    path("authors/<uuid:author_serial>/commented",
         views.CommentedPaginatedAPI.as_view(), name="get_author_comments"),
    path("authors/<path:fqid>/commented",
         views.FQIDAuthorCommentedAPI.as_view(),
         name="get_author_comments_by_fqid"),
    path("commented/<path:fqid>", 
         views.FQIDCommentedAPI.as_view(), name="get_comment_by_fqid"),
    path("authors/<uuid:author_serial>/entries/<uuid:entry_serial>/likes",
         views.EntryLikesAPI.as_view(), name="get_entry_likes"),
    path("entries/<path:fqid>/likes",
         views.FQIDEntryLikesAPI.as_view(), name="get_entry_likes_by_fqid"),
    path("authors/<uuid:author_serial>/entries/<uuid:entry_serial>/comments/<path:comment_fqid>/likes",
         views.CommentLikesAPI.as_view(), name="get_likes_by_comment_fqid"),
    path("authors/<uuid:author_serial>/liked",
         views.LikedByAuthorAPI.as_view(), name="get_entries_liked_by_author"),
    path("authors/<path:fqid>/liked", views.FQIDLikedByAuthorAPI.as_view(),
         name="get_entries_liked_by_author_by_fqid"),
    path("authors/<uuid:author_serial>/liked/<uuid:like_serial>", 
         views.LikeAPI.as_view(), name="get_like"),
    path("liked/<path:fqid>", views.FQIDLikeAPI.as_view(), name="get_like_by_fqid")
]
