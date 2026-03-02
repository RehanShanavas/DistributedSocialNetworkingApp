from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator

from api.serializers import (CommentsSerializer, EntriesSerializer,
                             EntrySerializer, LikesSerializer)
from entries.models import Comment, Like
from entries.services import (get_friends_author_access,
                              get_public_author_access,
                              get_unlisted_author_access)


def make_likes_serializer(entry):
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
    comments = Comment.objects.filter(entry=entry).order_by("-published")
    comments_size = min(comments.count(), 5)

    return CommentsSerializer({
        "comments": comments[:5],
        "entry_id": entry.fqid,
        "id": entry.fqid + "/comments",
        "page_number": 1,
        "size": comments_size,
        "count": comments.count()
    })


def make_author_comments_serializer(author):
    comments = Comment.objects.filter(author=author).order_by("-published")
    comments_size = min(comments.count(), 5)

    url_id = "http://localhost:8000/api/authors" + author.fqid + "/commented"
    return CommentsSerializer({
        "comments": comments[:5],
        "entry_id": author.fqid,
        "id": url_id,
        "page_number": 1,
        "size": comments_size,
        "count": comments.count()
    })


def make_paginated_likes(entry, page_num, size):
    likes = Like.objects.filter(entry=entry).order_by("-published")
    paginator = Paginator(likes, size)

    try:
        like_info = paginator.get_page(page_num)
    except (PageNotAnInteger, EmptyPage):
        return None

    return LikesSerializer({
        "likes": like_info,
        "entry_id": entry.fqid,
        "id": entry.fqid + "/likes",
        "page_number": page_num,
        "size": size,
        "count": likes.count()
    })


def make_paginated_comments(entry, page_num, size):
    comments = Comment.objects.filter(entry=entry).order_by("-published")
    paginator = Paginator(comments, size)

    try:
        comments_info = paginator.get_page(page_num)
    except (PageNotAnInteger, EmptyPage):
        return None

    return CommentsSerializer({
        "comments": comments_info,
        "entry_id": entry.fqid,
        "id": entry.fqid + "/comments",
        "page_number": page_num,
        "size": size,
        "count": comments.count()
    })


def paginated_author_comments(author, page_num, size):
    comments = Comment.objects.filter(author=author).order_by("-published")
    paginator = Paginator(comments, size)

    try:
        comments_info = paginator.get_page(page_num)
    except (PageNotAnInteger, EmptyPage):
        return None

    return CommentsSerializer({
        "comments": comments_info,
        "entry_id": author.fqid,
        "id": author.fqid + "/commented",
        "page_number": page_num,
        "size": size,
        "count": comments.count()
    })


def make_entry_serializer(author, entry):
    return EntrySerializer(entry)


def make_entries_serializer(author, entries, page_num, size, count):
    serialized_entries = EntrySerializer(entries, many=True)

    return EntriesSerializer({
        "entries": serialized_entries.data,
        "page_number": page_num,
        "size": size,
        "count": count
    })


def make_public_entries_serializer(author, page_num, size):
    public_entries, total_count = get_public_author_access(author,
                                                           page_num, size)
    if public_entries is None:
        return None

    return make_entries_serializer(author, public_entries,
                                   page_num, size, total_count)


def make_unlisted_entries_serializer(author, page_num, size):
    unlisted_entries, total_count = get_unlisted_author_access(author,
                                                               page_num, size)
    if unlisted_entries is None:
        return None

    return make_entries_serializer(author, unlisted_entries,
                                   page_num, size, total_count)


def make_friends_entries_serializer(author, page_num, size):
    friends_entries, total_count = get_friends_author_access(author,
                                                             page_num, size)
    if friends_entries is None:
        return None

    return make_entries_serializer(author, friends_entries,
                                   page_num, size, total_count)