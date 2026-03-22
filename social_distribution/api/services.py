from authors.models import Author
from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.forms.models import model_to_dict
from entries.models import Comment, CommentLike, Entry, Like
from entries.services import (get_friends_author_access,
                              get_public_author_access,
                              get_unlisted_author_access)
from rest_framework import status
from rest_framework.response import Response
from social.models import Follow
from social.services import is_friend

from api.serializers import (AuthorSerializer, CommentLikeSerializer,
                             CommentLikesSerializer, CommentSerializer,
                             CommentsSerializer, EntriesSerializer,
                             EntrySerializer, GeneralLikesSerializer,
                             LikeSerializer, LikesSerializer)


def deserialize_json(obj, data_names, json):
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

def deserialize_author(author_json, user):
    # Github, profileImage, description, displayName
    data_names = {
        "fqid": ["id", "fqid"],
        "github": ["github"],
        "profile_image": ["profileImage", "profile_image"],
        "description": ["description"],
        "display_name": ["displayName"]
    }

    author, errors = deserialize_json(Author(), data_names, author_json)

    if not errors and not Author.objects.filter(fqid=author.fqid).exists():
        print("WE SAVED THE AUTHOR")
        author.user = user
        author.is_remote = True
        author.save()
    elif not errors:
        print(f"Author with fqid {author.fqid} already exists")
        author = Author.objects.get(fqid=author.fqid)

    return author, errors

def deserialize_entry(entry_json, user):
    # need to do author, likes, and comments separately
    data_names = {
        "fqid": ["id", "fqid"],
        "title": ["title"],
        "description": ["description"],
        "content": ["content"],
        "content_type": ["contentType", "content_type"],
        "visibility": ["visibility"],
        "published": ["published"],
        "updated": ["updated"],
    }

    entry, errors = deserialize_json(Entry(), data_names, entry_json)

    if errors:
        return [None, None, None, None], errors

    author_json = entry_json.get("author")
    if author_json is None:
        author, errors = None, "'author' field not found"
    else:
        author, errors = deserialize_author(author_json, user)

    if errors:
        return [None, None, None, None], errors

    if Entry.objects.filter(fqid=entry.fqid).exists():
        print(f"Duplicate fqid: {entry.fqid}")
        entry = Entry.objects.get(fqid=entry.fqid)

    entry.author = author

    print("We saved the entry")
    entry.save()

    if entry_json.get("comments") is None:
        comments, errors = None, "'comments' field not found"
    else:
        comments, errors = deserialize_comments(entry_json.get("comments"),
                                                user)

    if errors:
        return [None, None, None, None], errors

    if entry_json.get("likes") is None:
        likes, errors = None, "'likes' field not found"
    else:
        likes, errors = deserialize_likes(entry_json.get("likes"), user)

    if errors:
        return [None, None, None, None], errors

    return [entry, author, likes, comments], ""

def deserialize_entries(entries_json, user):
    entries = []

    i = 0
    for entry in entries_json.get("src"):
        entry_data, errors = deserialize_entry(entry, user)

        if errors:
            return entries, f"Entry: {i} " + errors

        entries.append(entry_data)

        i += 1


    return entries, ""

def deserialize_like(like_json, user):
    # handle two authors later
    data_names = {
        "fqid": ["id", "fqid"],
        "published": ["published"]
    }

    like, errors = deserialize_json(Like(), data_names, like_json)

    if errors:
        return [None, None, None], errors

    if Like.objects.filter(fqid=like.fqid).exists():
        print(f"Like with fqid {like.fqid} already exists.")
        return Like.objects.get(fqid=like.fqid), ""

    author, errors = deserialize_author(like_json.get("author"), user)

    if errors:
        return [None, None, None], errors

    like.author = author

    fqid = like_json.get("object")
    try:
        entry = Entry.objects.get(fqid=fqid)
    except Exception:
        error = f"Attempt to like entry with non-existent fqid {fqid}"
        return [None, None, None], error

    like.entry = entry

    print("We saved a like")
    like.save()

    return (like, author, entry), ""

def deserialize_likes(likes_json, user):
    likes = []

    likes_obj = likes_json.get("src")
    if likes_obj is None:
        return likes, ""

    for like in likes_obj:
        like_model, errors = deserialize_like(like, user)

        if not errors:
            return likes, errors


        likes.append(like_model)

    return likes, ""

def deserialize_comment(comment_json, user):
    # entry, author, src we'll have to deal with later
    data_names = {
        "fqid": ["id", "fqid"],
        "content": ["comment", "content"],
        "published": ["published"]
    }

    comment, errors = deserialize_json(Comment(), data_names, comment_json)

    if errors:
        return [None, None, None, None], errors

    if Comment.objects.filter(fqid=comment.fqid).exists():
        print(f"Comment with fqid {comment.fqid} already exists.")
        return Comment.objects.get(fqid=comment.fqid), ""

    fqid = comment_json.get("entry")
    try:
        entry = Entry.objects.get(fqid=fqid)
        comment.entry = entry
    except Entry.DoesNotExist:
        error = f"Entry with fqid {fqid} DNE"
        return [None, None, None, None], error

    author, errors = deserialize_author(comment_json.get("author"), user)

    if errors:
        return [None, None, None, None], errors

    comment.author = author

    src, errors = deserialize_comment_likes(comment_json.get("src"), user)

    if errors:
        return [None, None, None, None], errors

    print("We saved the comment.")
    comment.save()

    return [comment, entry, author, src], ""

def deserialize_comments(comments_json, user):
    comments = []

    comments_obj = comments_json.get("src")

    if comments_obj is None:
        return comments, ""

    for comment in comments_obj:
        comment_model, errors = deserialize_comment(comment, user)

        if errors:
            return comments, errors

        comments.append(comment_model)

    return comments, ""

def deserialize_follow(follow_json, user):
    data_names = {
        "status": ["state"]
    }

    follow, errors = deserialize_json(Follow(), data_names, follow_json)

    if errors:
        return [None, None, None], errors

    actor, errors = deserialize_author(follow_json.get("actor"), user)

    if errors:
        return [None, None, None], errors

    follow.actor = actor

    target, errors = deserialize_author(follow_json.get("object"), user)

    if errors:
        return [None, None, None], errors

    follow.target = target

    if Follow.objects.filter(actor=follow.actor,
                             target=follow.target).exists():

        updated_follow = Follow.objects.get(actor=follow.actor,
                                            target=follow.target)

        updated_follow.status = follow.status
        updated_follow.save()

        return updated_follow, ""

    print("We saved the follow")
    follow.save()

    return [follow, actor, target], ""

def deserialize_comment_like(commentlike_json, user):
    # handle author separately later
    data_names = {
        "published": ["published"],
        "fqid": ["fqid"],
        "object": ["object"]
    }

    comment_like, errors = deserialize_json(CommentLike(), data_names,
                                             commentlike_json)
    if errors:
        return [comment_like, None], errors

    author, errors = deserialize_author(commentlike_json.get("author"), user)

    if errors:
        return [comment_like, author], errors

    if CommentLike.objects.filter(fqid=comment_like.fqid).exists():
        return CommentLike.objects.filter(fqid=comment_like.fqid), ""

    comment_like.author = author
    return [comment_like, author], errors

def deserialize_comment_likes(commentlikes_json, user):
    likes = []

    if commentlikes_json is None:
        return likes, ""

    for like in commentlikes_json:
        like_model, errors = deserialize_comment_like(like, user)

        if errors:
            return likes, errors

        likes.append(like_model)

    return likes, ""

def deserialize_general_likes(general_likes_json, user):
    likes = []

    general_obj = general_likes_json.get("src")
    if general_obj is None:
        return likes, ""

    for like in general_obj:
        errors = ""

        # This should be a string with the object (comment / entry) fqid
        # We use this to determine if we should create a comment like or an
        # entry like
        obj = like.get("object")

        comment = obj.contains("commented")
        if comment:
            like_model, errors = deserialize_comment_like(like, user)

        # Make absolutely certain we aren't getting a weird endpoint
        elif obj.contains("entries") and not comment:
            like_model, errors = deserialize_like(like, user)

        if errors:
            return likes, errors

    return likes, ""

def get_paginated_info(request):
    # Gets and filters page number and size from a request
    # Defaults to page number = 1 and size = 5 in the event
    # that one is not provided.
    # Returns a page number, a size, and a message if there's an
    # error processing the query (None otherwise)
    try:
        page_num = int(request.query_params.get('page', 1))
        authors_per_page = int(request.query_params.get('size', 5))
    except Exception:
        return 0, 0, "Ensure Page Number and Size are valid integers"

    return page_num, authors_per_page, None

def return_serializer(serializer):
    if serializer is not None and serializer.is_valid():
        return Response(serializer.data, 
                        status=status.HTTP_200_OK)

    elif serializer is not None:
        return Response(serializer.errors,
                        status = status.HTTP_400_BAD_REQUEST)
    else:
        return Response("Unable to serialize data.",
                        status=status.HTTP_400_BAD_REQUEST)

def validate_requester_perms(user, entry):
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

def make_likes_serializer(entry):
    # Create a LikesSerializer for the first 5 likes of an entry.
    # Includes metadata such as entry ID, page number (default 1),
    # page size, and total like count.
    likes = Like.objects.filter(entry=entry).order_by("-published")
    likes_size = min(likes.count(), 5)

    return LikesSerializer({
        "likes": likes[:5],
        "entry_id": entry.fqid,
        "id": entry.fqid + "/likes",
        "page_number": 1,
        "size": likes_size,
        "count": likes.count()
    })


def make_comments_serializer(entry):
    # Create a CommentsSerializer for the first 5 comments of an entry.
    # Includes metadata such as entry ID, page number (default 1),
    # page size, and total comment count.
    comments = Comment.objects.filter(entry=entry).order_by("-published")
    comments_size = min(comments.count(), 5)

    return CommentsSerializer({
        "src": comments[:5],
        "web": entry.fqid.replace("api/", ""),
        "id": entry.fqid + "/comments",
        "page_number": 1,
        "size": comments_size,
        "count": comments.count()
    })


def make_author_comments_serializer(author):
    # Create a CommentsSerializer for the first 5 comments
    # made by a specific author.
    # Includes metadata and a constructed API endpoint ID.
    comments = Comment.objects.filter(author=author).order_by("-published")
    comments_size = min(comments.count(), 5)

    url_id = "http://localhost:8000/api/authors" + author.fqid + "/commented"
    return CommentsSerializer({
        "src": comments[:5],
        "web": author.fqid.replace("api/", ""),
        "id": url_id,
        "page_number": 1,
        "size": comments_size,
        "count": comments.count()
    })


def make_paginated_likes(entry, page_num, size):
    # Create a paginated LikesSerializer for an entry.
    # Returns None if the requested page is invalid.
    likes = Like.objects.filter(entry=entry).order_by("-published")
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
        "size": size,
        "count": likes.count(),
    }

    output = LikesSerializer(data=data)

    return output

def make_paginated_comment_likes(comment, page=1, num_likes=5):
    comment_likes = CommentLike.objects.filter(
                                               object=comment.fqid
                                              ).order_by("-published")

    like_paginator = Paginator(comment_likes, num_likes)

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
        "size": num_likes,
        "count": comment_likes.count()
    }

    return CommentLikesSerializer(data=data)

def make_paginated_general_likes(author, page_num=1, size=5):
    comment_likes = CommentLike.objects.filter(
                                               author=author
                                              ).order_by("-published")

    likes = Like.objects.filter(
                                author=author
                               ).order_by("-published")

    comment_like_paginator = Paginator(comment_likes, size)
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
        if len(likes) == size:
            break
        elif (like_idx >= len(like_info) and 
              comment_like_idx >= len(comment_like_info)):
            break

        if like_idx >= len(like_info):
            comment_like = CommentLikeSerializer(comment_like_info.object_list[comment_like_idx])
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

        # Tie breaking is arbitrary and will likely never need to happen,
        # but there's probably some edge case that needs to account for it
        if like.published >= comment_like.published:
            like = LikeSerializer(like)
            general_likes.append(like.data)
            like_idx += 1

        else:
            comment_like = CommentLikeSerializer(comment_like)
            general_likes.append(comment_like.data)
            comment_like_idx += 1

    data = {
        "src": general_likes,
        "id": author.fqid + "/liked",
        "web": "NA", # Not really a centralized place for this
        "page_number": page_num,
        "size": size,
        "count": comment_likes.count() + likes.count()
    }

    return GeneralLikesSerializer(data=data)


def make_comment_serializer(comment, likes_page_num=1, num_likes=5):
    comment_likes = CommentLike.objects.filter(
                                               object=comment.fqid
                                              ).order_by("-published")

    like_paginator = Paginator(comment_likes, num_likes)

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
        "entry": comment.entry.fqid
    }

    return CommentSerializer(data=data)

def make_paginated_comments(entry, page_num, size):
    # Create a paginated CommentsSerializer for an entry.
    # Returns None if the requested page is invalid.
    comments = Comment.objects.filter(entry=entry).order_by("-published")
    paginator = Paginator(comments, size)

    try:
        comments_info = paginator.get_page(page_num)
    except (PageNotAnInteger, EmptyPage):
        return None

    src = []
    for comment in comments_info.object_list:
        comment_serializer = make_comment_serializer(comment)

        if comment_serializer.is_valid():
            src.append(comment_serializer.data)
        else:
            print(comment_serializer.errors)

    data = {
        "src": src,
        "web": entry.fqid.replace("api/", ""),
        "id": entry.fqid + "/comments",
        "page_number": page_num,
        "size": size,
        "count": comments.count(),
    }

    return CommentsSerializer(data=data)

def paginated_author_comments(author, page_num, size):
    # Create a paginated CommentsSerializer for comments
    # made by a specific author.
    # Returns None if the requested page is invalid.
    comments = Comment.objects.filter(author=author).order_by("-published")
    paginator = Paginator(comments, size)

    try:
        comments_info = paginator.get_page(page_num)
    except (PageNotAnInteger, EmptyPage):
        return None

    src = []
    for comment in comments_info.object_list:
        comment_serializer = make_comment_serializer(comment)

        if comment_serializer.is_valid():
            src.append(comment_serializer.data)
        else:
            print(comment_serializer.errors)

    return CommentSerializer(data=src, many=True)


def make_entry_serializer(author, entry, num_comments=5, comment_page_num=1,
                          num_likes=5, like_page_num=1):
    # Serialize a single entry using EntrySerializer.
    # (Author parameter included for consistency/future expansion.)

    comments = make_paginated_comments(entry, comment_page_num, num_comments)
    likes = make_paginated_likes(entry, like_page_num, num_likes)

    if not comments.is_valid():
        print(comments.errors)
    elif not likes.is_valid():
        print(likes.errors)

    if not comments.is_valid() or not likes.is_valid():
        return None

    author = AuthorSerializer(author)

    serializer = EntrySerializer(data = {
                                    "id": entry.fqid,
                                    "web": entry.fqid.replace("api/", ""),
                                    "title": entry.title,
                                    "content": entry.content,
                                    "description": entry.description,
                                    "contentType": entry.content_type,
                                    "likes": likes.data,
                                    "comments": comments.data,
                                    "author": author.data,
                                    "visibility": entry.visibility,
                                    "published": entry.published,
                                    "updated": entry.updated
    })

    return serializer


def make_entries_serializer(author, entries, page_num, size, count):
    # Serialize a collection of entries into EntriesSerializer format.
    # Includes pagination metadata (page number, size, total count).
    src = []
    for entry in entries.object_list:
        entry_serializer = make_entry_serializer(author, entry)

        if entry_serializer.is_valid():
            src.append(entry_serializer.data)

    serializer = EntriesSerializer(data = {
        "src": src,
        "page_number": page_num,
        "size": size,
        "count": count
    })

    return serializer

def make_public_entries_serializer(author, page_num, size):
    # Retrieve and serialize PUBLIC entries for an author.
    # Returns None if pagination is invalid.
    public_entries, total_count = get_public_author_access(author,
                                                           page_num, size)
    if public_entries is None:
        return None

    return make_entries_serializer(author, public_entries,
                                   page_num, size, total_count)


def make_unlisted_entries_serializer(author, page_num, size):
    # Retrieve and serialize PUBLIC + UNLISTED entries for an author.
    # Used when requester is following the author.
    unlisted_entries, total_count = get_unlisted_author_access(author,
                                                               page_num, size)
    if unlisted_entries is None:
        return None

    return make_entries_serializer(author, unlisted_entries,
                                   page_num, size, total_count)


def make_friends_entries_serializer(author, page_num, size):
    # Retrieve and serialize PUBLIC + UNLISTED + FRIENDS entries
    # for an author.
    # Used when requester is a friend or the author themselves.
    friends_entries, total_count = get_friends_author_access(author,
                                                             page_num, size)
    if friends_entries is None:
        return None

    return make_entries_serializer(author, friends_entries,
                                   page_num, size, total_count)
