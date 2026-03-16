from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.forms.models import model_to_dict

from api.serializers import (AuthorSerializer, CommentLikeSerializer,
                             CommentLikesSerializer, CommentSerializer,
                             CommentsSerializer, EntriesSerializer,
                             EntrySerializer, GeneralLikesSerializer,
                             LikeSerializer, LikesSerializer)
from entries.models import Comment, CommentLike, Like
from entries.services import (get_friends_author_access,
                              get_public_author_access,
                              get_unlisted_author_access)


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

    serializer = EntrySerializer(data = {
                                    "id": entry.fqid,
                                    "serial": entry.serial,
                                    "web": entry.fqid.replace("api/", ""),
                                    "title": entry.title,
                                    "content": entry.content,
                                    "description": entry.description,
                                    "contentType": entry.content_type,
                                    "likes": likes.data,
                                    "comments": comments.data,
                                    "author": author,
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
