import base64

import requests
from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from requests.auth import HTTPBasicAuth
from rest_framework import status
from rest_framework.response import Response

from api.node_adapters import format_fqid
from authors.models import Author
from entries.models import Comment, CommentLike, Entry, Like
from entries.services import (get_friends_author_access,
                              get_public_author_access,
                              get_unlisted_author_access)
from nodes.models import RemoteNode
from social.models import Follow
from social.services import is_friend

from .serializers import (AuthorSerializer, CommentLikeSerializer,
                          CommentLikesSerializer, CommentSerializer,
                          CommentsSerializer, EntriesSerializer,
                          EntrySerializer, GeneralLikesSerializer,
                          LikeSerializer, LikesSerializer)

# ---------------------------------------------------------------------------
# Outgoing auth helpers
# ---------------------------------------------------------------------------

def get_auth_for_url(url: str) -> HTTPBasicAuth | None:
    nodes = RemoteNode.objects.filter(is_enabled=True)
    print(f"[get_auth_for_url] Looking for auth for URL: {url}")

    url = url.rstrip("/")
    for node in nodes:
        node_url = node.url.rstrip("/")
        if url.startswith(node_url):
            print(f"[get_auth_for_url] Matched node {node.url} -> username={node.username}, password={node.password}")
            return HTTPBasicAuth(node.username, node.password)
    print(f"[get_auth_for_url] No matching node found — sending with NO auth")
    return None



def send_post_request(url: str, data: dict) -> requests.Response:
    if not url.endswith("/"):
        url = url + "/"
    if "mintcream" in url:
        url = url[:-1]

    auth = get_auth_for_url(url)
    print(f"[send_post_request] POST {url} | auth={'None' if auth is None else auth.username}")
    print("DATA : : : :",data)
    resp = requests.post(url, json=data, auth=auth, timeout=10)
    print(f"[send_post_request] Response: {resp.status_code}")
    resp.raise_for_status()
    return resp


def send_get_request(url: str) -> requests.Response:
    """
    GET a remote URL using node-to-node Basic Auth.
    Raises requests.HTTPError on non-2xx responses.
    """
    auth = get_auth_for_url(url)
    resp = requests.get(url, auth=auth, timeout=10)
    resp.raise_for_status()
    return resp


# ---------------------------------------------------------------------------
# Incoming auth helper
# ---------------------------------------------------------------------------

def authenticate_remote_node(request) -> bool:
    """
    Validate that an incoming request carries HTTP Basic Auth credentials
    matching a known, enabled RemoteNode.

    Returns True if the request is from a trusted remote node.
    Returns False otherwise (should result in 401).
    """
    auth_header = request.META.get("HTTP_AUTHORIZATION", "")
    print(f"[authenticate_remote_node] header={auth_header!r}")
    if not auth_header.startswith("Basic "):
        return False
    
    print("HAS AUTH")
    try:
        decoded = base64.b64decode(auth_header[6:]).decode("utf-8")
        print("DECODED:")
        print(decoded)
        username, password = decoded.split(":", 1)
    except Exception:
        return False

    print(f"[authenticate_remote_node] username={username!r} password={password!r}")

    # Incoming auth is validated against InboxCredential, not RemoteNode.
    # RemoteNode stores outgoing credentials (what we send out).
    # InboxCredential stores incoming credentials (what others send to us).
    from nodes.models import InboxCredential
    cred = InboxCredential.objects.filter(username=username, is_enabled=True).first()
    if cred:
        print(f"[authenticate_remote_node] found_cred={cred} stored_password={cred.password!r}")
    else:
        print(f"[authenticate_remote_node] no credential found for username={username!r}")
    return cred is not None and cred.password == password



def get_auth(request) -> bool:
    """
    Returns True if the request is authenticated — either via a local Django
    session or valid remote node Basic Auth credentials.
    """
    if request.user.is_authenticated:
        return True
    return authenticate_remote_node(request)


# ---------------------------------------------------------------------------
# Deserialization helpers
# ---------------------------------------------------------------------------

def deserialize_json(obj, data_names, json):
    # Pass data from a json dict to an object obj.
    # obj        - The object to fill with data.
    # data_names - A dict where keys are attributes to set on obj, and values
    #              are lists of candidate keys to look for in json.
    # json       - The dict to extract data from.
    for data in data_names.keys():
        stored_value = False

        for data_alias in data_names[data]:
            try:
                value = json[data_alias]
            except KeyError:
                continue

            setattr(obj, data, value)
            stored_value = True
            break

        if not stored_value:
            class_str = str(type(obj))
            return None, f"{class_str} {data} DNE. Tried: {data_names[data]}"

    return obj, ""


def get_field_from_json(json, field_aliases: list):
    data = None
    for alias in field_aliases:
        try:
            data = json[alias]
        except Exception:
            continue

        if data:
            break

    return data

def get_fqid_from_json(json):
    # Returns an fqid field from a given JSON object (or None if DNE).
    # Useful for getting the fqid of an object that should already be stored
    # in the database without deserializing the entire object.
    fqid_names = ["id", "fqid"]
    return get_field_from_json(json, fqid_names)

def deserialize_author(author_json, user):
    # Convert a remote author JSON API Object into an Author Model.
    # Does NOT save — call .save() on the returned model.
    # Updates an existing model with the same fqid if one already exists.
    # Returns (author, errors) — errors is an empty string on success.
    data_names = {
        "fqid": ["id", "fqid"],
        "github": ["github"],
        "profile_image": ["profileImage", "profile_image"],
        "description": ["description"],
        "display_name": ["displayName"],
    }

    author, errors = deserialize_json(Author(), data_names, author_json)

    if not errors:
        author.fqid = format_fqid(author.fqid)
        # Ensure non-nullable string fields never get None
        author.github = author.github or ""
        author.profile_image = author.profile_image or ""
        author.description = author.description or ""
        author.display_name = author.display_name or ""
    if not errors and not Author.objects.filter(fqid=author.fqid).exists():
        author.user = user
        author.is_remote = True
    elif not errors:
        saved_author = Author.objects.get(fqid=author.fqid)
        saved_author.github = author.github
        saved_author.profile_image = author.profile_image
        saved_author.description = author.description
        saved_author.display_name = author.display_name
        return saved_author, errors

    return author, errors


def deserialize_entry(entry_json):
    # Convert a JSON API entry into an Entry Model.
    # Does NOT save — call .save() on the returned model.
    # Updates an existing model with the same fqid if one already exists.
    # Requires the author to already be in the database.
    # Returns (entry, errors) — errors is an empty string on success.
    data_names = {
        "fqid": ["id", "fqid"],
        "title": ["title"],
        "description": ["description"],
        "content": ["content"],
        "content_type": ["contentType", "content_type"],
        "visibility": ["visibility"],
        "published": ["published"],
        "updated": ["updated", "published"],
    }

    entry, errors = deserialize_json(Entry(), data_names, entry_json)

    if errors:
        return None, errors

    author_json = entry_json.get("author")
    fqid = get_fqid_from_json(author_json)

    if fqid is None:
        return None, "fqid not found in json entry."
    fqid = format_fqid(fqid)

    try:
        entry.author = Author.objects.get(fqid=fqid)
    except Author.DoesNotExist:
        return None, f"Entry Author {fqid} DNE yet."

    if Entry.objects.filter(fqid=entry.fqid).exists():
        saved_entry = Entry.objects.get(fqid=entry.fqid)
        saved_entry.title = entry.title
        saved_entry.description = entry.description
        saved_entry.content = entry.content
        saved_entry.content_type = entry.content_type
        saved_entry.visibility = entry.visibility
        saved_entry.updated = entry.updated
        return saved_entry, ""

    return entry, ""


def deserialize_entries(entries_json):
    # Convert a collection of entries from JSON API Objects to Entry models.
    # Does NOT save — call .save() on each returned model.
    # Returns (entries_list, errors) — errors is an empty string on success.
    entries = []

    for i, entry in enumerate(entries_json.get("src", [])):
        entry_data, errors = deserialize_entry(entry)

        if errors:
            return entries, f"Entry {i}: {errors}"

        entries.append(entry_data)

    return entries, ""


def deserialize_like(like_json):
    # Convert a like JSON API Object to a Like model.
    # Requires both authors involved to already exist in the DB.
    # Does NOT save — call .save() on the returned model.
    # Returns (like, errors) — errors is an empty string on success.
    data_names = {
        "fqid": ["id", "fqid"],
        "published": ["published"],
    }

    like, errors = deserialize_json(Like(), data_names, like_json)

    if errors:
        return None, errors

    like.fqid = format_fqid(like.fqid)
    if Like.objects.filter(fqid=like.fqid).exists():
        saved_like = Like.objects.get(fqid=like.fqid)
        saved_like.published = like.published
        return saved_like, ""

    author_json = like_json.get("author")
    fqid = get_fqid_from_json(author_json)

    if fqid is None:
        return None, "Unable to find author fqid in like."
    fqid = format_fqid(fqid)

    try:
        like.author = Author.objects.get(fqid=fqid)
    except Author.DoesNotExist:
        return None, f"Like Author {fqid} DNE yet."

    fqid = like_json.get("object")
    try:
        fqid = format_fqid(fqid)
        entry = Entry.objects.get(fqid=fqid)
    except Exception:
        return None, f"Attempt to like entry with non-existent fqid {fqid}"

    like.entry = entry
    return like, ""


def deserialize_likes(likes_json):
    # Convert a Likes JSON API Object into a list of Like models.
    # Does NOT save. Returns (likes_list, errors).
    likes = []

    likes_obj = likes_json.get("src")
    if likes_obj is None:
        return likes, ""

    for like in likes_obj:
        like_model, errors = deserialize_like(like)

        if errors:
            return None, errors

        likes.append(like_model)

    return likes, ""


def deserialize_comment(comment_json):
    # Deserialize a Comment JSON API Object into a Comment model.
    # Requires the entry and author to already be saved in the DB.
    # Does NOT save. Returns (comment, errors).
    data_names = {
        "fqid": ["id", "fqid"],
        "content": ["comment", "content"],
        "published": ["published"],
    }

    comment, errors = deserialize_json(Comment(), data_names, comment_json)

    if errors:
        return None, errors

    if Comment.objects.filter(fqid=comment.fqid).exists():
        saved_comment = Comment.objects.get(fqid=comment.fqid)
        saved_comment.content = comment.content
        saved_comment.published = comment.published
        return saved_comment, ""

    fqid = comment_json.get("entry")
    try:
        fqid = format_fqid(fqid)
        entry = Entry.objects.get(fqid=fqid)
        comment.entry = entry
    except Entry.DoesNotExist:
        return None, f"Entry with fqid {fqid} DNE"

    fqid = get_fqid_from_json(comment_json.get("author"))
    try:
        fqid = format_fqid(fqid)
        comment.author = Author.objects.get(fqid=fqid)
    except Author.DoesNotExist:
        return None, f"Comment Author {fqid} DNE yet."

    return comment, ""


def deserialize_comments(comments_json):
    # Deserialize a Comments JSON API Object into a list of Comment models.
    # Does NOT save. Returns (comments_list, errors).
    comments = []

    comments_obj = comments_json.get("src")
    if comments_obj is None:
        return comments, ""

    for comment in comments_obj:
        comment_model, errors = deserialize_comment(comment)

        if errors:
            return None, errors

        comments.append(comment_model)

    return comments, ""


def deserialize_follow(follow_json):
    actor_fqid = follow_json.get("actor")
    object_fqid = follow_json.get("object")

    if not actor_fqid or not object_fqid:
        return None, "Missing actor or object in follow"

    actor_fqid = format_fqid(actor_fqid)
    object_fqid = format_fqid(object_fqid)
    try:
        actor = Author.objects.get(fqid=actor_fqid)
    except Author.DoesNotExist:
        return None, f"Follow Actor {actor_fqid} DNE yet."

    try:
        target = Author.objects.get(fqid=object_fqid)
    except Author.DoesNotExist:
        return None, f"Follow Target {object_fqid} DNE yet."

    if Follow.objects.filter(actor=actor, target=target).exists():
        updated_follow = Follow.objects.get(actor=actor, target=target)
        updated_follow.status = "PENDING"
        updated_follow.save()
        return updated_follow, ""

    follow = Follow(actor=actor, target=target, status="PENDING")
    return follow, ""


def deserialize_comment_like(commentlike_json):
    # Deserialize a CommentLike JSON API Object into a CommentLike model.
    # A CommentLike is any Like whose "object" field contains "commented/".
    # Requires the author and comment to already be in the DB.
    # Does NOT save. Returns (comment_like, errors).
    data_names = {
        "published": ["published"],
        "fqid": ["fqid", "id"],
        "object": ["object"],
    }

    comment_like, errors = deserialize_json(CommentLike(), data_names, commentlike_json)
    if errors:
        return None, errors
    comment_like.fqid = format_fqid(comment_like.fqid)
    comment_like.object = format_fqid(comment_like.object)

    if CommentLike.objects.filter(fqid=comment_like.fqid).exists():
        saved_commentlike = CommentLike.objects.get(fqid=comment_like.fqid)
        saved_commentlike.published = comment_like.published
        return saved_commentlike, ""

    fqid = get_fqid_from_json(commentlike_json.get("author"))
    try:
        fqid = format_fqid(fqid)
        comment_like.author = Author.objects.get(fqid=fqid)
    except Author.DoesNotExist:
        return None, f"Author {fqid} DNE yet."

    fqid = commentlike_json.get("object")
    try:
        fqid = format_fqid(fqid)
        comment_like.comment = Comment.objects.get(fqid=fqid)
    except Comment.DoesNotExist:
        return None, f"Comment {fqid} DNE yet."

    return comment_like, errors


def deserialize_comment_likes(commentlikes_json):
    # Deserialize a CommentLikes JSON API Object into CommentLike models.
    # Does NOT save. Returns (likes_list, errors).
    likes = []

    if commentlikes_json is None:
        return likes, ""

    for like in commentlikes_json:
        like_model, errors = deserialize_comment_like(like)

        if errors:
            return None, errors

        likes.append(like_model)

    return likes, ""


def deserialize_general_like(general_like_json):
    # Determine whether to deserialize into a Like or a CommentLike,
    # based on whether the "object" field contains "commented/".
    obj = general_like_json.get("object", "")
    if "comment" in obj:
        return deserialize_comment_like(general_like_json)
    else:
        return deserialize_like(general_like_json)


def deserialize_general_likes(general_likes_json):
    # Deserializes a Likes API Object that may contain either Like or
    # CommentLike objects. Returns (likes_list, errors).
    likes = []

    general_obj = general_likes_json.get("src")
    if general_obj is None:
        return likes, ""

    for like in general_obj:
        like_model, errors = deserialize_general_like(like)

        if errors:
            return None, errors

        likes.append(like_model)

    return likes, ""


# ---------------------------------------------------------------------------
# Pagination / request helpers
# ---------------------------------------------------------------------------

def get_paginated_info(request):
    # Gets and filters page number and size from a request's query params.
    # Defaults to page_number=1 and size=5.
    # Returns (page_num, size, error_message_or_None).
    try:
        page_num = int(request.query_params.get("page", 1))
        size = int(request.query_params.get("size", 5))
    except Exception:
        return 0, 0, "Ensure Page Number and Size are valid integers"

    return page_num, size, None


def return_serializer(serializer):
    # Return a DRF Response from a serializer:
    # 200 + data if valid, 400 + errors if invalid, 400 if None.
    if serializer is not None and serializer.is_valid():
        return Response(serializer.data, status=status.HTTP_200_OK)
    elif serializer is not None:
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    else:
        return Response("Unable to serialize data.", status=status.HTTP_400_BAD_REQUEST)


def validate_requester_perms(user, entry):
    # Determines the level of access a user should have for a given entry.
    # Used when the requester already has the link (so follower check is skipped).
    # Returns (requester_or_None, access_level) where access_level is
    # "FRIENDS" or "UNLISTED".
    if user.is_anonymous:
        return None, "UNLISTED"

    try:
        requester = Author.objects.get(user=user)
    except Author.DoesNotExist:
        return None, "UNLISTED"

    friends = is_friend(requester, entry.author)

    if entry.visibility != "FRIENDS":
        return requester, "UNLISTED"
    elif friends:
        return requester, "FRIENDS"
    else:
        return requester, "UNLISTED"


# ---------------------------------------------------------------------------
# Serializer factory helpers
# ---------------------------------------------------------------------------

def make_paginated_likes(entry, page_num, size):
    # Create a paginated LikesSerializer for an entry.
    # Returns None if the requested page is invalid.
    likes = Like.objects.filter(entry=entry).order_by("-published")
    likes = likes.exclude(entry__visibility="DELETED")

    paginator = Paginator(likes, size)

    try:
        like_info = paginator.get_page(page_num)
    except (PageNotAnInteger, EmptyPage):
        return None

    src = LikeSerializer(like_info.object_list, many=True)

    data = {
        "src": src.data,
        "web": entry.fqid.replace("api/", ""),
        "id": entry.fqid + "/likes",
        "page_number": page_num,
        "size": min(likes.count(), size),
        "count": likes.count(),
    }

    return LikesSerializer(data=data)


def make_likes_serializer(entry):
    # Create a LikesSerializer for the first 5 likes of an entry.
    # Includes metadata such as entry ID, page number (default 1),
    # page size, and total like count.
    likes = Like.objects.filter(entry=entry).order_by("-published")
    likes_size = min(likes.count(), 5)

    return LikesSerializer(data={
        "src": LikeSerializer(likes[:5], many=True).data,
        "web": entry.fqid.replace("api/", ""),
        "id": entry.fqid + "/likes",
        "page_number": 1,
        "size": likes_size,
        "count": likes.count(),
    })


def make_comments_serializer(entry):
    # Create a CommentsSerializer for the first 5 comments of an entry.
    # Includes metadata such as entry ID, page number (default 1),
    # page size, and total comment count.
    comments = Comment.objects.filter(entry=entry).order_by("-published")
    comments_size = min(comments.count(), 5)

    src = []
    for comment in comments[:5]:
        comment_serializer = make_comment_serializer(comment)
        if comment_serializer is not None and comment_serializer.is_valid():
            src.append(comment_serializer.data)

    return CommentsSerializer(data={
        "src": src,
        "web": entry.fqid.replace("api/", ""),
        "id": entry.fqid + "/comments",
        "page_number": 1,
        "size": comments_size,
        "count": comments.count(),
    })


def make_author_comments_serializer(author):
    # Create a CommentsSerializer for the first 5 comments made by a
    # specific author. Includes metadata and a constructed API endpoint ID.
    comments = Comment.objects.filter(author=author).order_by("-published")
    comments = comments.exclude(entry__visibility="DELETED")
    comments_size = min(comments.count(), 5)

    src = []
    for comment in comments[:5]:
        comment_serializer = make_comment_serializer(comment)
        if comment_serializer is not None and comment_serializer.is_valid():
            src.append(comment_serializer.data)

    return CommentsSerializer(data={
        "src": src,
        "web": author.fqid.replace("api/", ""),
        "id": author.fqid + "commented",
        "page_number": 1,
        "size": comments_size,
        "count": comments.count(),
    })


def make_paginated_comment_likes(comment, page=1, num_likes=5):
    # Create a paginated CommentLikesSerializer for a comment.
    # Returns None if the requested page is invalid.
    comm_likes = CommentLike.objects.filter(
        object=comment.fqid
    ).order_by("-published")
    comm_likes = comm_likes.exclude(comment__entry__visibility="DELETED")

    like_paginator = Paginator(comm_likes, num_likes)

    try:
        comment_like_info = like_paginator.get_page(page)
    except (PageNotAnInteger, EmptyPage):
        return None

    src = CommentLikeSerializer(comment_like_info.object_list, many=True)

    data = {
        "src": src.data,
        "id": comment.fqid + "/likes",
        "web": comment.fqid.replace("api/", "") + "/likes",
        "page_number": page,
        "size": min(num_likes, comm_likes.count()),
        "count": comm_likes.count(),
    }

    return CommentLikesSerializer(data=data)


def make_paginated_general_likes(author, page_num=1, size=5):
    # Create a paginated GeneralLikesSerializer combining entry likes and
    # comment likes for a given author, sorted by published date.
    comm_like = CommentLike.objects.filter(
        author=author
    ).order_by("-published")
    comm_like = comm_like.exclude(comment__entry__visibility="DELETED")

    likes = Like.objects.filter(author=author).order_by("-published")
    likes = likes.exclude(entry__visibility="DELETED")

    comment_like_paginator = Paginator(comm_like, size)
    like_paginator = Paginator(likes, size)

    try:
        comment_like_info = comment_like_paginator.get_page(page_num)
        like_info = like_paginator.get_page(page_num)
    except (PageNotAnInteger, EmptyPage):
        return None

    general_likes = []
    like_idx = 0
    comment_like_idx = 0

    while True:
        if len(general_likes) == size:
            break
        elif like_idx >= len(like_info) and comment_like_idx >= len(comment_like_info):
            break

        if like_idx >= len(like_info):
            comment_like = CommentLikeSerializer(
                comment_like_info.object_list[comment_like_idx]
            )
            general_likes.append(comment_like.data)
            comment_like_idx += 1
            continue
        elif comment_like_idx >= len(comment_like_info):
            like = LikeSerializer(like_info.object_list[like_idx])
            general_likes.append(like.data)
            like_idx += 1
            continue

        like = like_info.object_list[like_idx]
        comment_like = comment_like_info[comment_like_idx]

        if like.published >= comment_like.published:
            general_likes.append(LikeSerializer(like).data)
            like_idx += 1
        else:
            general_likes.append(CommentLikeSerializer(comment_like).data)
            comment_like_idx += 1

    data = {
        "src": general_likes,
        "id": author.fqid + "/liked",
        "web": "NA",
        "page_number": page_num,
        "size": min(comm_like.count() + likes.count(), size),
        "count": comm_like.count() + likes.count(),
    }

    return GeneralLikesSerializer(data=data)


def make_comment_serializer(comment, likes_page_num=1, num_likes=5):
    # Build a CommentSerializer for a single comment, including its likes.
    comm_like = CommentLike.objects.filter(
        object=comment.fqid
    ).order_by("-published")
    comm_like = comm_like.exclude(comment__entry__visibility="DELETED")

    like_paginator = Paginator(comm_like, num_likes)

    try:
        comment_like_info = like_paginator.get_page(likes_page_num)
    except (PageNotAnInteger, EmptyPage):
        return None

    src = CommentLikeSerializer(comment_like_info.object_list, many=True)
    comment_author_serializer = AuthorSerializer(comment.author)

    data = {
        "src": src.data,
        "fqid": comment.fqid,
        "author": comment_author_serializer.data,
        "comment": comment.content,
        "published": comment.published,
        "entry": comment.entry.fqid,
    }

    return CommentSerializer(data=data)


def make_paginated_comments(entry, page_num, size):
    # Create a paginated CommentsSerializer for an entry.
    # Returns None if the requested page is invalid.
    comments = Comment.objects.filter(entry=entry).order_by("-published")
    comments = comments.exclude(entry__visibility="DELETED")

    paginator = Paginator(comments, size)

    try:
        comments_info = paginator.get_page(page_num)
    except (PageNotAnInteger, EmptyPage):
        return None

    src = []
    for comment in comments_info.object_list:
        comment_serializer = make_comment_serializer(comment)
        if comment_serializer is not None and comment_serializer.is_valid():
            src.append(comment_serializer.data)
        elif comment_serializer is not None:
            print(comment_serializer.errors)

    data = {
        "src": src,
        "web": entry.fqid.replace("api/", ""),
        "id": entry.fqid + "/comments",
        "page_number": page_num,
        "size": min(size, comments.count()),
        "count": comments.count(),
    }

    return CommentsSerializer(data=data)


def paginated_author_comments(author, page_num, size, is_remote=False):
    # Create a paginated CommentsSerializer for comments made by a specific
    # author. If is_remote=True, excludes FRIENDS-visibility entries.
    # Returns None if the requested page is invalid.
    comments = Comment.objects.filter(author=author).order_by("-published")
    comments = comments.exclude(entry__visibility="DELETED")

    if is_remote:
        comments = comments.exclude(entry__visibility="FRIENDS")

    paginator = Paginator(comments, size)

    try:
        comments_info = paginator.get_page(page_num)
    except (PageNotAnInteger, EmptyPage):
        return None

    src = []
    for comment in comments_info.object_list:
        comment_serializer = make_comment_serializer(comment)
        if comment_serializer is not None and comment_serializer.is_valid():
            src.append(comment_serializer.data)
        elif comment_serializer is not None:
            print(comment_serializer.errors)

    return CommentSerializer(data=src, many=True)


def make_entry_serializer(author, entry, num_comments=5, comment_page_num=1,
                          num_likes=5, like_page_num=1):
    # Serialize a single entry using EntrySerializer, including paginated
    # likes and comments.
    comments = make_paginated_comments(entry, comment_page_num, num_comments)
    likes = make_paginated_likes(entry, like_page_num, num_likes)

    if comments is None or likes is None:
        return None

    if not comments.is_valid():
        print(comments.errors)
    if not likes.is_valid():
        print(likes.errors)

    if not comments.is_valid() or not likes.is_valid():
        return None

    author_data = AuthorSerializer(author)

    serializer = EntrySerializer(data={
        "id": entry.fqid,
        "web": entry.fqid.replace("api/", ""),
        "title": entry.title,
        "content": entry.content,
        "description": entry.description,
        "contentType": entry.content_type,
        "likes": likes.data,
        "comments": comments.data,
        "author": author_data.data,
        "visibility": entry.visibility,
        "published": entry.published,
        "updated": entry.updated,
    })

    return serializer


def make_entries_serializer(author, entries, page_num, size, count):
    # Serialize a collection of entries into EntriesSerializer format.
    # Includes pagination metadata (page number, size, total count).
    src = []
    for entry in entries.object_list:
        entry_serializer = make_entry_serializer(author, entry)

        if entry_serializer is not None and entry_serializer.is_valid():
            src.append(entry_serializer.data)

    serializer = EntriesSerializer(data={
        "src": src,
        "page_number": page_num,
        "size": size,
        "count": count,
    })

    return serializer


def make_public_entries_serializer(author, page_num, size):
    # Retrieve and serialize PUBLIC entries for an author.
    # Returns None if pagination is invalid.
    public_entries, total_count = get_public_author_access(author, page_num, size)
    if public_entries is None:
        return None
    return make_entries_serializer(author, public_entries, page_num, size, total_count)


def make_unlisted_entries_serializer(author, page_num, size):
    # Retrieve and serialize PUBLIC + UNLISTED entries for an author.
    # Used when the requester is following the author.
    unlisted_entries, total_count = get_unlisted_author_access(author, page_num, size)
    if unlisted_entries is None:
        return None
    return make_entries_serializer(author, unlisted_entries, page_num, size, total_count)


def make_friends_entries_serializer(author, page_num, size):
    # Retrieve and serialize PUBLIC + UNLISTED + FRIENDS entries for an author.
    # Used when the requester is a friend or the author themselves.
    friends_entries, total_count = get_friends_author_access(author, page_num, size)
    if friends_entries is None:
        return None
    return make_entries_serializer(author, friends_entries, page_num, size, total_count)
