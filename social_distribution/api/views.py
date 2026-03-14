from base64 import b64decode

from authors.models import Author
from django.contrib.auth.models import User
from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.db.utils import IntegrityError
from django.http import HttpResponse
from django.shortcuts import render
from entries.models import Comment, Entry, Like
from rest_framework import status
from rest_framework.authentication import (BasicAuthentication,
                                           SessionAuthentication)
from rest_framework.permissions import (AllowAny, IsAuthenticated,
                                        IsAuthenticatedOrReadOnly)
from rest_framework.response import Response
from rest_framework.views import APIView
from social.services import (get_follow_requests, get_followings, is_following,
                             is_friend)

from api.serializers import (AuthorSerializer, CommentSerializer,
                             CommentsSerializer, EntrySerializer,
                             FollowSerializer, LikeSerializer, LikesSerializer)
from api.services import (make_comments_serializer, make_entry_serializer,
                          make_friends_entries_serializer,
                          make_likes_serializer,
                          make_public_entries_serializer,
                          make_unlisted_entries_serializer,
                          paginated_author_comments)


# Create your views here.
class SingleAuthorLocalAPI(APIView):
    # API endpoint for a single local author.
    # GET: Retrieve author details.
    # PUT: Update author profile (only allowed for the owner).
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    permission_classes = [IsAuthenticatedOrReadOnly]
    queryset = User.objects.all()

    def get(self, request, author_serial):
        try:
            author = Author.objects.get(serial=author_serial)
        except Author.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        author_data = AuthorSerializer(author)

        return Response(author_data.data, status=status.HTTP_200_OK)

    def put(self, request, author_serial):
        try:
            author = Author.objects.get(serial=author_serial)
        except Author.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        if author.user != request.user:
            return Response(status=status.HTTP_403_FORBIDDEN)

        attributes = ["display_name", "github", "profile_image", 
                      "description"]
        api_keys = ["displayName", "github", "profileImage", "description"]
        for i in range(len(attributes)):
            if api_keys[i] not in request.data:
                continue

            setattr(author, attributes[i], request.data.get(api_keys[i]))

        try:
            author.save()
        except IntegrityError:
            return Response(status=status.HTTP_400_BAD_REQUEST)

        return Response(status=status.HTTP_200_OK)


class AuthorsAPI(APIView):
    # Paginated list of all authors.
    # Requires page and size query parameters.
    # Uses Basic Authentication.
    authentication_classes = [BasicAuthentication]
    queryset = User.objects.all()

    def get(self, request):
        page_num = request.query_params.get('page', None)
        authors_per_page = request.query_params.get('size', None)

        if page_num is None or authors_per_page is None:
            return Response(status=status.HTTP_400_BAD_REQUEST)
        try:
            page_num = int(page_num)
            authors_per_page = int(authors_per_page)

            if page_num < 1 or authors_per_page < 1:
                raise ValueError

        except ValueError:
            return Response(status=status.HTTP_400_BAD_REQUEST)

        pages = Paginator(Author.objects.all(), authors_per_page)

        try:
            author_page = pages.get_page(page_num)
        except (PageNotAnInteger, EmptyPage):
            return Response(status=status.HTTP_400_BAD_REQUEST)

        authors = AuthorSerializer(author_page, many=True)

        return Response(authors.data, status=status.HTTP_200_OK)

class FollowingAPI(APIView):
    # Retrieve the list of authors the given author is following.
    # Only accessible by the author themselves.
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = User.objects.all()

    def get(self, request, serial):
        try:
            author = Author.objects.get(serial=serial)
        except Author.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        if author.user != request.user:
            return Response(status=status.HTTP_403_FORBIDDEN)

        following = get_followings(author).values_list('target', flat=True)
        following = Author.objects.filter(id__in=following)

        following_authors = AuthorSerializer(following, many=True)

        return Response(following_authors.data, status=status.HTTP_200_OK)

class FollowRequestCheckAPI(APIView):
    # Retrieve pending follow requests for the given author.
    # Only accessible by the author themselves.
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = User.objects.all()

    def get(self, request, serial):
        try:
            author = Author.objects.get(serial=serial)
        except Author.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        if (author.user != request.user):
            return Response(status=status.HTTP_403_FORBIDDEN)

        requests = get_follow_requests(author).values_list('actor', flat=True)
        requests = Author.objects.filter(id__in=requests)

        potential_followers = AuthorSerializer(requests, many=True)

        return Response(potential_followers.data, status=status.HTTP_200_OK)

class EntryLocalAPI(APIView):
    # API endpoint for a single entry by author and serial.
    # GET: Retrieve entry (with visibility checks).
    # PUT: Update entry (owner only).
    # DELETE: Delete entry (owner only).
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    permission_classes = [IsAuthenticatedOrReadOnly]
    queryset = User.objects.all()

    def get(self, request, author_serial, entry_serial):
        try:
            author = Author.objects.get(serial=author_serial)
            entry = Entry.objects.exclude(visibility="DELETED").get(
                        serial=entry_serial, 
                        author=author
                        )
            requester = Author.objects.get(user=request.user)
        except (Entry.DoesNotExist, Author.DoesNotExist):
            return Response(status=status.HTTP_404_NOT_FOUND)

        if entry.visibility == "FRIENDS" and not is_friend(author, requester):
            if author != requester:
                return Response(status=status.HTTP_403_FORBIDDEN)

        entry_serializer = make_entry_serializer(author, entry)

        if entry_serializer is not None and entry_serializer.is_valid():
            return Response(entry_serializer.data, 
                            status=status.HTTP_200_OK)

        elif entry_serializer is not None:
            return Response(entry_serializer.errors,
                            status = status.HTTP_400_BAD_REQUEST)
        else:
            return Response("Unable to serialize entry.", 
                            status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, author_serial, entry_serial):
        try:
            author = Author.objects.get(serial=author_serial)
            entry = Entry.objects.exclude(visibility="DELETED").get(
                        serial=entry_serial, 
                        author=author
                        )
        except (Entry.DoesNotExist, Author.DoesNotExist):
            return Response(status=status.HTTP_404_NOT_FOUND)

        if author.user != request.user:
            return Response(status=status.HTTP_403_FORBIDDEN)

        # We still want the admin to be able to access them, so we'll just
        # signal that it's deleted
        entry.visibility = "DELETED"
        entry.save()

        return Response(status=status.HTTP_200_OK)

    def put(self, request, author_serial, entry_serial):
        try:
            author = Author.objects.get(serial=author_serial)
            entry = Entry.objects.exclude(visibility="DELETED").get(
                        serial=entry_serial, 
                        author=author
                        )
        except (Entry.DoesNotExist, Author.DoesNotExist):
            return Response(status=status.HTTP_404_NOT_FOUND)

        if author.user != request.user:
            return Response(status=status.HTTP_403_FORBIDDEN)

        field_names = ["title", "description", "contentType", "visibility",
                       "content"]
        for name in field_names:
            if name not in request.data:
                continue

            setattr(entry, name, request.data.get(name))

        try:
            entry.save()
        except IntegrityError:
            return Response(status=status.HTTP_400_BAD_REQUEST)

        return Response(status=status.HTTP_200_OK)

class FQIDEntryAPI(APIView):
    # Retrieve a single entry using its fully-qualified ID (fqid).
    # Enforces FRIENDS visibility rules.
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = User.objects.all()

    def get(self, request, fqid):
        # For simplicity, some devices register localhost as 127.0.0.1:8000
        fqid = str(fqid).replace("127.0.0.1", "localhost")

        try:
            entry = Entry.objects.exclude(visibility="DELETED").get(fqid=fqid)
        except Entry.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        if entry.visibility == "FRIENDS":
            try:
                requester = Author.objects.get(user=entry.user)

                assert (is_friend(requester, entry.author) or
                        requester == entry.author)
            except (Author.DoesNotExist, AssertionError):
                return Response(status=status.HTTP_403_FORBIDDEN)

        entry_serializer = make_entry_serializer(entry.author, entry)

        if entry_serializer is not None and entry_serializer.is_valid():
            return Response(entry_serializer.data, 
                            status=status.HTTP_200_OK)

        elif entry_serializer is not None:
            return Response(entry_serializer.errors,
                            status = status.HTTP_400_BAD_REQUEST)
        else:
            return Response("Unable to serialize entry.", 
                            status=status.HTTP_400_BAD_REQUEST)

class EntryCreationAPI(APIView):
    # API endpoint for listing and creating entries.
    # GET: Paginated list of entries for an author,
    #      filtered by relationship (public, unlisted, friends).
    # POST: Create a new entry (author only).
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    permission_classes = [IsAuthenticatedOrReadOnly]
    queryset = User.objects.all()

    def get(self, request, author_serial):
        page_num = request.query_params.get('page', None)
        size = request.query_params.get('size', None)

        if page_num is None or size is None:
            return Response("Add page and size query params.",
                            status=status.HTTP_400_BAD_REQUEST)
        try:
            page_num = int(page_num)
            authors_per_page = int(size)

            if page_num < 1 or authors_per_page < 1:
                raise ValueError

        except ValueError:
            return Response(status=status.HTTP_400_BAD_REQUEST)

        try:
            author = Author.objects.get(serial=author_serial)
        except Author.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        entry_serializer = None
        if request.user.is_anonymous:
            entry_serializer = make_public_entries_serializer(author,
                                                              page_num, size)

        elif request.user.is_authenticated and request.user == author.user:
            entry_serializer = make_friends_entries_serializer(author,
                                                               page_num, size)

        if entry_serializer is not None and entry_serializer.is_valid():
            return Response(entry_serializer.data, status=status.HTTP_200_OK)

        requester = Author.objects.get(user=request.user)

        if is_friend(requester, author):
            entry_serializer = make_friends_entries_serializer(author,
                                                               page_num, size)

        elif is_following(requester, author):
            entry_serializer = make_unlisted_entries_serializer(author,
                                                                page_num, size)

        else:
            entry_serializer = make_public_entries_serializer(author, page_num,
                                                              size)

        if entry_serializer is not None and entry_serializer.is_valid():
            return Response(entry_serializer.data, 
                            status=status.HTTP_200_OK)

        elif entry_serializer is not None:
            return Response(entry_serializer.errors,
                            status = status.HTTP_400_BAD_REQUEST)
        else:
            return Response("Unable to serialize entry.", 
                            status=status.HTTP_400_BAD_REQUEST)

    def post(self, request, author_serial):
        try:
            author = Author.objects.get(serial=author_serial)
        except Author.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        if request.user != author.user:
            return Response(status=status.HTTP_403_FORBIDDEN)

        required_details = ["title", "content", "contentType"]
        if serialized_entry.is_valid():
            print(serialized_entry.data)
            # serialized_entry.save()
            return Response(serialized_entry.data, status=status.HTTP_200_OK)

        return Response(serialized_entry.errors, status=status.HTTP_400_BAD_REQUEST)


class ImageAPI(APIView):
    # Retrieve image content for an entry by author and serial.
    # Enforces FRIENDS visibility rules.
    # Returns decoded base64 image binary.
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    queryset = User.objects.all()

    def get_image_request(self, request, entry, format=None):
        if entry.visibility == "FRIENDS":
            try:
                requester = Author.objects.get(user=request.user)

                assert (is_friend(requester, entry.author) or 
                        requester == entry.author)

            except (Author.DoesNotExist, AssertionError):
                return Response(status=status.HTTP_403_FORBIDDEN)

        # Both our supported image types (png, jpeg) contain this format for the content type
        if (not ("image" in entry.content_type) or 
            not ("base64" in entry.content_type)):
            return Response(status=status.HTTP_404_NOT_FOUND)

        # Return the image binary so that it can be decoded at the endpoint into an image
        return HttpResponse(b64decode(entry.content))

    def get(self, request, author_serial, entry_serial, format=None):
        try:
            entry = Entry.objects.get(serial=entry_serial)
        except Entry.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        return self.get_image_request(request, entry)

class FQIDImageAPI(APIView):
    # Retrieve image content using entry FQID.
    # Enforces FRIENDS visibility rules.
    authentication_classes = [BasicAuthentication]
    queryset = User.objects.all()

    def get_image_request(self, request, entry):
        if entry.visibility == "FRIENDS":
            try:
                requester = Author.objects.get(user=request.user)

                assert (is_friend(requester, entry.author) or 
                        requester == entry.author)

            except (Author.DoesNotExist, AssertionError):
                return Response(status=status.HTTP_403_FORBIDDEN)

        # Both our supported image types (png, jpeg) contain this format for the content type
        if (not ("image" in entry.content_type) or 
            not ("base64" in entry.content_type)):
            return Response(status=status.HTTP_404_NOT_FOUND)

        # Return the image binary so that it can be decoded at the endpoint into an image
        return HttpResponse(b64decode(entry.content))

    def get(self, request, fqid, format=None):
        try:
            entry = Entry.objects.get(fqid=fqid)
        except Entry.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        return self.get_image_request(request, entry)

class CommentsAPI(APIView):
    # Retrieve all comments for an entry.
    # Enforces FRIENDS visibility rules.
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    queryset = User.objects.all()

    def get(self, request, author_serial, entry_serial):
        try:
            entry = Entry.objects.get(serial=entry_serial)
        except Entry.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        if (entry.visibility == "FRIENDS"):
            try:
                requester = Author.objects.get(user=request.user)
                assert(is_friend(requester, entry.author) or 
                       requester == entry.author)
            except (Author.DoesNotExist, AssertionError):
                return Response(status=status.HTTP_403_FORBIDDEN)

        comment_serializer = make_comments_serializer(entry)

        return Response(comment_serializer.data, status=status.HTTP_200_OK)

class FQIDCommentsAPI(APIView):
    # Retrieve all comments for an entry using FQID.
    # Enforces FRIENDS visibility rules.
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    queryset = User.objects.all()

    def get(self, request, fqid):
        try:
            entry = Entry.objects.get(fqid=fqid)
        except Entry.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        if (entry.visibility == "FRIENDS"):
            try:
                requester = Author.objects.get(user=request.user)
                assert(is_friend(requester, entry.author) or 
                       requester == entry.author)
            except (Author.DoesNotExist, AssertionError):
                return Response(status=status.HTTP_403_FORBIDDEN)

        comment_serializer = make_comments_serializer(entry)

        return Response(comment_serializer.data, status=status.HTTP_200_OK)


class CommentedPaginatedAPI(APIView):
    # Paginated list of comments made by a specific author.
    # GET: Retrieve paginated comments.
    # POST: Create a new comment (local author only).
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    permission_classes = [IsAuthenticatedOrReadOnly]
    queryset = User.objects.all()

    # NOTE: currently does not support remote accesses
    def get(self, request, author_serial):
        page_num = request.query_params.get('page', None)
        size = request.query_params.get('size', None)

        if page_num is None or size is None:
            return Response(status=status.HTTP_400_BAD_REQUEST)
        try:
            page_num = int(page_num)
            authors_per_page = int(size)

            if page_num < 1 or authors_per_page < 1:
                raise ValueError

        except ValueError:
            return Response(status=status.HTTP_400_BAD_REQUEST)

        try:
            author = Author.objects.get(serial=author_serial)
        except Author.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        comments = paginated_author_comments(author, page_num, size)

        if comments is None:
            return Response(status=status.HTTP_404_NOT_FOUND)

        return Response(comments.data, status=status.HTTP_200_OK)

    def post(self, request, author_serial):
        try:
            author = Author.objects.get(serial=author_serial)
        except Author.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        if (request.user != author.user):
            return Response(status=status.HTTP_403_FORBIDDEN)

        if (not ("type" in request.data) or 
            request.data.get("type") != "comment"):
            return Response(status=status.HTTP_400_BAD_REQUEST)

        try:
            entry = Entry.objects.get(fqid=request.data.get("entry"))
            content = request.data.get("content")
            comment = Comment.objects.create(
                                             entry=entry,
                                             author=author,
                                             content=content
                                            )

            comment.save()

        except (KeyError, Entry.DoesNotExist):
            return Response(status=status.HTTP_400_BAD_REQUEST)

        return Response(status=status.HTTP_200_OK)

class CommentedAPI(APIView):
    # Retrieve a specific comment by author and comment serial.
    # Enforces FRIENDS visibility rules.
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    queryset = User.objects.all()

    def get(self, request, author_serial, comment_serial):
        try:
            author = Author.objects.get(serial=author_serial)
            comment = Comment.objects.get(id=comment_serial, author=author)
        except (Comment.DoesNotExist, Author.DoesNotExist):
            return Response(status=status.HTTP_404_NOT_FOUND)

        if (comment.entry.visibility == "FRIENDS"):
            try:
                requester = Author.objects.get(user=request.user)
                assert(is_friend(requester, author) or
                       requester == author)
            except (Author.DoesNotExist, AssertionError):
                return Response(status=status.HTTP_403_FORBIDDEN)

        comment_serializer = CommentSerializer(comment)

        return Response(comment_serializer.data, status=status.HTTP_200_OK)

class FQIDCommentedAPI(APIView):
    # Retrieve a specific comment using FQID.
    # Enforces FRIENDS visibility rules.
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    queryset = User.objects.all()

    def get(self, request, fqid):
        try:
            comment = Comment.objects.get(fqid=fqid)
        except Comment.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        if (comment.entry.visibility == "FRIENDS"):
            try:
                requester = Author.objects.get(user=request.user)
                assert(is_friend(requester, comment.entry.author) or
                       requester == comment.entry.author)
            except (Author.DoesNotExist, AssertionError):
                return Response(status=status.HTTP_403_FORBIDDEN)

        comment_serializer = CommentSerializer(comment)

        return Response(comment_serializer.data, status=status.HTTP_200_OK)

class InboxAPI(APIView):
    # Inbox endpoint for receiving federated objects.
    # POST: Dispatch incoming object based on type:
    # - entry
    # - follow
    # - comment
    # - like
    # Currently returns 501 (Not Implemented).
    authentication_classes = [BasicAuthentication]
    queryset = User.objects.all()

    def post_entry(self, request, author):
        return Response(status=status.HTTP_501_NOT_IMPLEMENTED)

    def post_follow(self, request, author):
        return Response(status=status.HTTP_501_NOT_IMPLEMENTED)

    def post_comment(self, request, author):
        return Response(status=status.HTTP_501_NOT_IMPLEMENTED)

    def post_like(self, request, author):
        return Response(status=status.HTTP_501_NOT_IMPLEMENTED)

    def post(self, request, author_serial):
        try:
            author = Author.objects.get(serial=author_serial)
        except Author.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        if "type" not in request.data:
            return Response(status=status.HTTP_400_BAD_REQUEST)

        post_type = request.data.get("type")

        type_handlers = {
            "entry": self.post_entry,
            "follow": self.post_follow,
            "comment": self.post_comment,
            "like": self.post_like
        }

        if post_type in type_handlers:
            return type_handlers[post_type](request, author)

        return Response(status=status.HTTP_400_BAD_REQUEST)
