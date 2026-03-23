from authors.models import Author
from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.forms.models import model_to_dict
from entries.models import Comment, CommentLike, Entry, Like
from entries.services import (get_friends_author_access,
                              get_public_author_access,
                              get_unlisted_author_access)
from requests import request as httpRequest
from rest_framework import status
from rest_framework.response import Response
from social.models import Follow
from social.services import is_friend

from api.serializers import (AuthorSerializer, CommentLikeSerializer,
                             CommentLikesSerializer, CommentSerializer,
                             CommentsSerializer, EntriesSerializer,
                             EntrySerializer, GeneralLikesSerializer,
                             LikeSerializer, LikesSerializer)


# FIXME: These are a hardcoded username and password I use.
# User stories need it to be a bit more fancy than this so that
# you can determine the server we need auth for and respond accordingly
def get_auth():
    # Get the HTTP Basic Auth info (username, password) for a given
    # webserver.
    return ("social_distrib_inbox", "royalblue1")

def send_post_request(url, json):
    # Send a post request to the given url containing the provided json.
    # This is mainly used for sending JSON objects to an Inbox API.
    auth = get_auth()

    response = httpRequest(
                           "POST",
                            url,
                            json=json,
                            auth=auth
                          )

    response.raise_for_status()

def deserialize_json(obj, data_names, json):
    # Pass data from a json file to an object obj
    # obj - The object to fill with data
    # data_names - A dictionary where the keys are the values we will set in
    #              obj, while the values are a list of candidate keys to check
    #              in the json
    # json - The json to extract data from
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

def get_fqid_from_json(json):
    # Returns an fqid field from a given JSON object (or None if DNE)
    # Useful for getting the fqid of an object that should already
    # be stored in a database, and you don't want to deserialize an
    # entire object.
    fqid_names = ["id", "fqid"]

    fqid = None

    for name in fqid_names:
        try:
            fqid = json[name]
        except KeyError:
            continue

        if fqid is not None:
            break

    return fqid

def deserialize_author(author_json, user):
    # Convert a remote author JSON API Object into an Author Model
    # NOTE: This does not actually save any data! You will need to call
    # .save() on the returned data (assuming there are no errors)
    # - updates an existing model with the same fqid in the JSON if one exists
    #     - still returns a model in this case
    # - Currently only supports deserializing into a "Remote Author" (set
    #   author.is_remote to True), but you can easily fix that since it
    #   doesn't get saved in this function.
    # - returns None, errors (str to print or use in a Response) if something
    #   goes wrong.

    # data_names' values should be updated to account for how other nodes
    # define their JSON API objects.
    data_names = {
        "fqid": ["id", "fqid"],
        "github": ["github"],
        "profile_image": ["profileImage", "profile_image"],
        "description": ["description"],
        "display_name": ["displayName"]
    }

    author, errors = deserialize_json(Author(), data_names, author_json)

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
    # Convert a JSON API entry into an Entry Model
    # Does not account for any likes or comments stored inside the entry
    #     - To fix this, use the other deserialize calls accordingly
    # NOTE: Requires the assumption that the author was initialized before this
    # NOTE: This does not actually save any data! You will need to call
    # .save() on the returned data (assuming there are no errors)
    # - updates an existing model with the same fqid in the JSON if one exists
    #     - still returns a model in this case
    # - returns None, errors (str to print or use in a Response) if something
    #   goes wrong.

    # data_names' values should be updated to account for how other nodes
    # define their JSON API objects.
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
        return None, errors

    author_json = entry_json.get("author")
    fqid = get_fqid_from_json(author_json)

    if fqid is None:
        return None, "fqid not found in json entry."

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
    # Convert a collection of entries from JSON API Objects to Entry models
    # Requires the same assumptions as deserialize_entry(entry_json)
    # NOTE: This does not actually save any data! You will need to call
    # .save() on the returned data (assuming there are no errors)
    # - updates an existing model with the same fqid in the JSON if one exists
    #     - still returns a model in this case
    # - returns None, errors (str to print or use in a Response) if something
    #   goes wrong.
    entries = []

    i = 0
    for entry in entries_json.get("src"):
        entry_data, errors = deserialize_entry(entry)

        if errors:
            return entries, f"Entry: {i} " + errors

        entries.append(entry_data)

        i += 1


    return entries, ""

def deserialize_like(like_json):
    # Convert a like JSON API Object to a Like model
    # Requires the assumption that both authors involved already exist in the DB
    # NOTE: This does not actually save any data! You will need to call
    # .save() on the returned data (assuming there are no errors)
    # - updates an existing model with the same fqid in the JSON if one exists
    #     - still returns a model in this case
    # - returns None, errors (str to print or use in a Response) if something
    #   goes wrong.
    data_names = {
        "fqid": ["id", "fqid"],
        "published": ["published"]
    }

    like, errors = deserialize_json(Like(), data_names, like_json)

    if errors:
        return None, errors

    if Like.objects.filter(fqid=like.fqid).exists():
        saved_like = Like.objects.get(fqid=like.fqid)
        saved_like.published = like.published
        return Like.objects.get(fqid=like.fqid), ""

    author_json = like_json.get("author")
    fqid = get_fqid_from_json(author_json)

    if fqid is None:
        return None, "Unable to find author fqid in like."

    try:
        like.author = Author.objects.get(fqid=fqid)
    except Author.DoesNotExist:
        return None, f"Like Author {fqid} DNE yet."

    fqid = like_json.get("object")
    try:
        entry = Entry.objects.get(fqid=fqid)
    except Exception:
        error = f"Attempt to like entry with non-existent fqid {fqid}"
        return None, error

    like.entry = entry

    return like, ""

def deserialize_likes(likes_json):
    # Convert a Likes JSON API Object into a list of Like models
    # requires the same assumptions as deserialize_like(like_json)
    # NOTE: This does not actually save any data! You will need to call
    # .save() on the returned data (assuming there are no errors)
    # - updates an existing model with the same fqid in the JSON if one exists
    #     - still returns a model in this case
    # - returns None, errors (str to print or use in a Response) if something
    #   goes wrong.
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
    # Deserialize a Comment JSON API Object into a Comment model
    # NOTE: This does not actually save any data! You will need to call
    # .save() on the returned data (assuming there are no errors)
    # - updates an existing model with the same fqid in the JSON if one exists
    #     - still returns a model in this case
    # - returns None, errors (str to print or use in a Response) if something
    #   goes wrong.
    # Requires the assumption that the entry and author were saved earlier

    data_names = {
        "fqid": ["id", "fqid"],
        "content": ["comment", "content"],
        "published": ["published"]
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
        entry = Entry.objects.get(fqid=fqid)
        comment.entry = entry
    except Entry.DoesNotExist:
        error = f"Entry with fqid {fqid} DNE"
        return None, error

    fqid = get_fqid_from_json(comment_json.get("author"))
    try:
        comment.author = Author.objects.get(fqid=fqid)
    except Author.DoesNotExist:
        return None, f"Comment Author {fqid} DNE yet."

    return comment, ""

def deserialize_comments(comments_json):
    # Deserialize a Comments JSON API Object into a list of Comment models
    # NOTE: This does not actually save any data! You will need to call
    # .save() on the returned data (assuming there are no errors)
    # - updates an existing model with the same fqid in the JSON if one exists
    #     - still returns a model in this case
    # - returns None, errors (str to print or use in a Response) if something
    #   goes wrong.
    # Requires the assumption that the entry and author were saved earlier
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
    # Deserialize a Follow JSON API Object into a Follow model
    # NOTE: This does not actually save any data! You will need to call
    # .save() on the returned data (assuming there are no errors)
    # - updates an existing model with the same fqid in the JSON if one exists
    #     - still returns a model in this case
    # - returns None, errors (str to print or use in a Response) if something
    #   goes wrong.
    # Requires the assumption that both Authors are in the DB


    data_names = {
        "status": ["state"]
    }

    follow, errors = deserialize_json(Follow(), data_names, follow_json)

    if errors:
        return None, errors

    fqid = get_fqid_from_json(follow_json.get("actor"))
    try:
        follow.actor = Author.objects.get(fqid=fqid)
    except Author.DoesNotExist:
        return None, f"Follow Actor {fqid} DNE yet."

    fqid = get_fqid_from_json(follow_json.get("object"))
    try:
        follow.target = Author.objects.get(fqid=fqid)
    except Author.DoesNotExist:
        return None, f"Follow Target {fqid} DNE yet."

    if Follow.objects.filter(actor=follow.actor,
                             target=follow.target).exists():

        updated_follow = Follow.objects.get(actor=follow.actor,
                                            target=follow.target)

        updated_follow.status = follow.status
        updated_follow.save()

        return updated_follow, ""

    return follow, ""

def deserialize_comment_like(commentlike_json):
    # Deserialize a CommentLike JSON API Object into a CommentLike model
    #    - A CommentLike JSON API Object is any Like API Object whose "object"
    #      field contains "commented/" (implying it's attached to a Comment)
    # NOTE: This does not actually save any data! You will need to call
    # .save() on the returned data (assuming there are no errors)
    # - updates an existing model with the same fqid in the JSON if one exists
    #     - still returns a model in this case
    # - returns None, errors (str to print or use in a Response) if something
    #   goes wrong.
    # Requires the assumption that the author and comment are in the DB

    data_names = {
        "published": ["published"],
        "fqid": ["fqid"],
        "object": ["object"]
    }

    comment_like, errors = deserialize_json(CommentLike(), data_names,
                                             commentlike_json)
    if errors:
        return None, errors

    if CommentLike.objects.filter(fqid=comment_like.fqid).exists():
        saved_commentlike = CommentLike.objects.get(fqid=comment_like.fqid)
        saved_commentlike.published = comment_like.published
        return saved_commentlike, ""

    fqid = get_fqid_from_json(commentlike_json.get("author"))
    try:
        comment_like.author = Author.objects.get(fqid=fqid)
    except Author.DoesNotExist:
        return None, f"Author {fqid} DNE yet."
    fqid = commentlike_json.get("object")
    try:
        comment_like.comment = Comment.objects.get(fqid=fqid)
    except Comment.DoesNotExist:
        return None, f"Comment {fqid} DNE yet."

    return comment_like, errors

def deserialize_comment_likes(commentlikes_json):
    # Deserialize a CommentLikes JSON API Object into CommentLike models
    #    - A CommentLike JSON API Object is any Like API Object whose "object"
    #      field contains "commented/" (implying it's attached to a Comment)
    # NOTE: This does not actually save any data! You will need to call
    # .save() on the returned data (assuming there are no errors)
    # - updates an existing model with the same fqid in the JSON if one exists
    #     - still returns a model in this case
    # - returns None, errors (str to print or use in a Response) if something
    #   goes wrong.
    # Requires the assumption that the author and comment are in the DB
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
    # Determine whether to deserialize into a Like or a CommentLike
    # SEE: deserialize_like, deserialize_comment_like for more info
    obj = general_like_json.get("object")
    comment = "commented" in obj

    # This should be a string with the object (comment / entry) fqid
    # We use this to determine if we should create a comment like or an
    # entry like
    if comment:
        return deserialize_comment_like(general_like_json)
    else:
        return deserialize_like(general_like_json)

def deserialize_general_likes(general_likes_json):
    # Deserializes a Likes API Object that could have either
    # Like Models to convert, or CommentLike models to convert
    likes = []

    general_obj = general_likes_json.get("src")
    if general_obj is None:
        return likes, ""

    for like in general_obj:
        like, errors = deserialize_general_likes(like)

        if errors:
            return None, errors

        likes.append(like)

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
    # Return either a serializer's data (and 200)
    # the errors when serializing (and 400)
    # or a note that we could not serialize the data at all (and 400)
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
    # Determines the level of access a user should have for a
    # given entry.
    #    - Generally used assuming the requester has the link,
    #      so even if they aren't following the entry's author,
    #      we will assume access is valid as per specification.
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
    comments = comments.exclude(entry__visibility="DELETED")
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

    output = LikesSerializer(data=data)

    return output

def make_paginated_comment_likes(comment, page=1, num_likes=5):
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
        "count": comm_likes.count()
    }

    return CommentLikesSerializer(data=data)

def make_paginated_general_likes(author, page_num=1, size=5):
    comm_like = CommentLike.objects.filter(
                                               author=author
                                              ).order_by("-published")
    comm_like = comm_like.exclude(comment__entry__visibility="DELETED")

    likes = Like.objects.filter(
                                author=author
                               ).order_by("-published")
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
        "size": min(comm_like.count() + likes.count(), size),
        "count": comm_like.count() + likes.count()
    }

    return GeneralLikesSerializer(data=data)


def make_comment_serializer(comment, likes_page_num=1, num_likes=5):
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
        "entry": comment.entry.fqid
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

        if comment_serializer.is_valid():
            src.append(comment_serializer.data)
        else:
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
    # Create a paginated CommentsSerializer for comments
    # made by a specific author.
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
