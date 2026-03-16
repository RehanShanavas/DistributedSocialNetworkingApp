from base64 import b64decode

from django.contrib.auth.models import User
from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.db.models import QuerySet
from django.db.utils import IntegrityError
from django.http import HttpResponse
from django.shortcuts import render
from rest_framework import status
from rest_framework.authentication import (BasicAuthentication,
                                           SessionAuthentication)
from rest_framework.permissions import (AllowAny, IsAuthenticated,
                                        IsAuthenticatedOrReadOnly)
from rest_framework.response import Response
from rest_framework.views import APIView

from api.serializers import (AuthorSerializer, CommentLikeSerializer,
                             CommentSerializer, CommentsSerializer,
                             EntrySerializer, FollowSerializer, LikeSerializer,
                             LikesSerializer)
from api.services import (make_comment_serializer, make_comments_serializer,
                          make_entry_serializer,
                          make_friends_entries_serializer,
                          make_likes_serializer, make_paginated_comment_likes,
                          make_paginated_comments,
                          make_paginated_general_likes,
                          make_public_entries_serializer,
                          make_unlisted_entries_serializer,
                          paginated_author_comments)
from authors.models import Author
from entries.models import Comment, CommentLike, Entry, Like
from social.services import (get_follow_requests, get_followings, is_following,
                             is_friend)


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

        pages = Paginator(Author.objects.order_by("id"), authors_per_page)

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
        except (Entry.DoesNotExist, Author.DoesNotExist, TypeError):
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
        except (Entry.DoesNotExist, Author.DoesNotExist, TypeError):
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

        required_details = ["title", "content", "contentType", "visibility"]
        for detail in required_details:
            if detail not in request.data:
                return Response(f"Missing Required Data: {detail}", 
                                status.HTTP_400_BAD_REQUEST)

        details = required_details + ["description"]
        detail_info = {}
        try:
            for detail in details:
                if detail not in request.data:
                    continue

                detail_info[detail] = request.data.get(detail)
        except Exception as e:
            return Response(str(e), status=status.HTTP_400_BAD_REQUEST)

        entry = Entry(author=author)

        if detail_info["visibility"] not in entry.VISIBILITY_CHOICES[:-1]:
            return Response(f"Visibility not in " \
                            f"{entry.VISIBILITY_CHOICES[:-1]}")

        for detail in detail_info.keys():
            detail_name = detail
            if detail == "contentType":
                detail_name = "content_type"
            setattr(entry, detail_name, detail_info[detail])

        entry.save()

        return Response(status=status.HTTP_200_OK)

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

            except (Author.DoesNotExist, AssertionError, TypeError):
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

            except (Author.DoesNotExist, AssertionError, TypeError):
                return Response(status=status.HTTP_403_FORBIDDEN)

        # Both our supported image types (png, jpeg) contain this format for the content type
        if (not ("image" in entry.content_type) or 
            not ("base64" in entry.content_type)):
            return Response(status=status.HTTP_404_NOT_FOUND)

        # Return the image binary so that it can be decoded at the endpoint into an image
        return HttpResponse(b64decode(entry.content))

    def get(self, request, fqid, format=None):
        fqid = str(fqid.replace("127.0.0.1", "localhost"))
        try:
            entry = Entry.objects.get(fqid=fqid)
        except Entry.DoesNotExist:
            return Response(f"{fqid} not found", 
                            status=status.HTTP_404_NOT_FOUND)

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
            except (Author.DoesNotExist, AssertionError, TypeError):
                return Response(status=status.HTTP_403_FORBIDDEN)

        comment_serializer = make_paginated_comments(entry, 1, 5)

        if comment_serializer is not None and comment_serializer.is_valid():
            return Response(comment_serializer.data, 
                            status=status.HTTP_200_OK)

        elif comment_serializer is not None:
            return Response(comment_serializer.errors,
                            status = status.HTTP_400_BAD_REQUEST)
        else:
            return Response("Unable to serialize comment.", 
                            status=status.HTTP_400_BAD_REQUEST)

class FQIDCommentsAPI(APIView):
    # Retrieve all comments for an entry using FQID.
    # Enforces FRIENDS visibility rules.
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    queryset = User.objects.all()

    def get(self, request, fqid):
        fqid = str(fqid).replace("127.0.0.1", "localhost:8000")

        try:
            entry = Entry.objects.get(fqid=fqid)
        except Entry.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        if (entry.visibility == "FRIENDS"):
            try:
                requester = Author.objects.get(user=request.user)
                assert(is_friend(requester, entry.author) or 
                       requester == entry.author)
            except (Author.DoesNotExist, AssertionError, TypeError):
                return Response(status=status.HTTP_403_FORBIDDEN)

        # Says to always traditionally only bring 5 in spec, but you can
        # change it later
        comment_serializer = make_paginated_comments(entry, 1, 5)

        if comment_serializer is not None and comment_serializer.is_valid():
            return Response(comment_serializer.data, 
                            status=status.HTTP_200_OK)

        elif comment_serializer is not None:
            return Response(comment_serializer.errors,
                            status = status.HTTP_400_BAD_REQUEST)
        else:
            return Response("Unable to serialize comment.", 
                            status=status.HTTP_400_BAD_REQUEST)


class CommentedPaginatedAPI(APIView):
    # Paginated list of comments made by a specific author.
    # GET: Retrieve paginated comments.
    # POST: Create a new comment (local author only).
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    permission_classes = [IsAuthenticatedOrReadOnly]
    queryset = User.objects.all()

    # NOTE: Currently does not support check if the request is local / remote
    def get(self, request, author_serial):
        page_num = request.query_params.get('page', None)
        size = request.query_params.get('size', None)

        if page_num is None or size is None:
            return Response("Provide a page number and size.", 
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

        comment_serializer = paginated_author_comments(author, page_num, size)

        if comment_serializer is not None and comment_serializer.is_valid():
            return Response(comment_serializer.data, 
                            status=status.HTTP_200_OK)

        elif comment_serializer is not None:
            return Response(comment_serializer.errors,
                            status = status.HTTP_400_BAD_REQUEST)
        else:
            return Response("Unable to serialize comment.", 
                            status=status.HTTP_400_BAD_REQUEST)


    def post(self, request, author_serial):
        try:
            author = Author.objects.get(serial=author_serial)
        except Author.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        if (request.user != author.user):
            return Response(f"{request.user} != {author.user}",
                            status=status.HTTP_403_FORBIDDEN)

        #added "type" check, fixed "comment" → "content" field, fixed loop
        if request.data.get("type") != "comment":
            return Response("type must be 'comment'",
                            status=status.HTTP_400_BAD_REQUEST)

        for field in ["entry", "content"]:
            if field not in request.data:
                return Response(f"Required {field} parameter not found",
                                status=status.HTTP_400_BAD_REQUEST)

        try:
            entry = Entry.objects.get(fqid=request.data.get("entry"))
            content = request.data.get("content")
            Comment.objects.create(entry=entry, author=author, content=content)

        except (KeyError, Entry.DoesNotExist):
            return Response(status=status.HTTP_400_BAD_REQUEST)

        return Response(status=status.HTTP_200_OK)

class CommentedAPI(APIView):
    # Retrieve a specific comment by author and comment serial.
    # Enforces FRIENDS visibility rules.
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    queryset = User.objects.all()

    # get(id=comment_serial) → get(serial=comment_serial)
    def get(self, request, author_serial, comment_serial):
        try:
            author = Author.objects.get(serial=author_serial)
            comment = Comment.objects.get(serial=comment_serial, author=author)
        except (Comment.DoesNotExist, Author.DoesNotExist):
            return Response(status=status.HTTP_404_NOT_FOUND)

        if (comment.entry.visibility == "FRIENDS"):
            try:
                requester = Author.objects.get(user=request.user)
                assert(is_friend(requester, author) or
                       requester == author)
            except (Author.DoesNotExist, AssertionError, TypeError):
                return Response(status=status.HTTP_403_FORBIDDEN)

        comment_serializer = make_comment_serializer(comment)

        if comment_serializer is not None and comment_serializer.is_valid():
            return Response(comment_serializer.data, 
                            status=status.HTTP_200_OK)

        elif comment_serializer is not None:
            return Response(comment_serializer.errors,
                            status = status.HTTP_400_BAD_REQUEST)
        else:
            return Response("Unable to serialize comment.", 
                            status=status.HTTP_400_BAD_REQUEST)

class FQIDAuthorCommentedAPI(APIView):
    # Retrieve a list of comments from a given Author using their FQID
    # Enforces FRIENDS visibility rules.
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    queryset = User.objects.all()

    def get(self, request, fqid):
        fqid = str(fqid).replace("127.0.0.1", "localhost")

        page_num = request.query_params.get('page', None)
        size = request.query_params.get('size', None)

        if page_num is None or size is None:
            return Response("Provide a page number and size.", 
                            status=status.HTTP_400_BAD_REQUEST)

        try:
            author = Author.objects.get(fqid=fqid)
        except Author.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        try:
            page_num = int(page_num)
            authors_per_page = int(size)

            if page_num < 1 or authors_per_page < 1:
                raise ValueError

        except ValueError:
            return Response(status=status.HTTP_400_BAD_REQUEST)

        comment_serializer = paginated_author_comments(author, page_num, size)

        if comment_serializer is not None and comment_serializer.is_valid():
            return Response(comment_serializer.data, 
                            status=status.HTTP_200_OK)

        elif comment_serializer is not None:
            return Response(comment_serializer.errors,
                            status = status.HTTP_400_BAD_REQUEST)
        else:
            return Response("Unable to serialize comment.", 
                            status=status.HTTP_400_BAD_REQUEST)


class FQIDCommentedAPI(APIView):
    # Retrieve a specific comment using FQID.
    # Enforces FRIENDS visibility rules.
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    queryset = User.objects.all()

    def get(self, request, fqid):
        fqid = str(fqid).replace("127.0.0.1", "localhost")

        try:
            comment = Comment.objects.get(fqid=fqid)
        except Comment.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        if (comment.entry.visibility == "FRIENDS"):
            try:
                requester = Author.objects.get(user=request.user)
                assert(is_friend(requester, comment.entry.author) or
                       requester == comment.entry.author)
            except (Author.DoesNotExist, AssertionError, TypeError):
                return Response(status=status.HTTP_403_FORBIDDEN)

        comment_serializer = make_comment_serializer(comment)

        if comment_serializer is not None and comment_serializer.is_valid():
            return Response(comment_serializer.data, 
                            status=status.HTTP_200_OK)

        elif comment_serializer is not None:
            return Response(comment_serializer.errors,
                            status = status.HTTP_400_BAD_REQUEST)
        else:
            return Response("Unable to serialize comment.", 
                            status=status.HTTP_400_BAD_REQUEST)

class EntryLikesAPI(APIView):
    # Check who liked a given Entry
    # Enforces FRIENDS visibility rules
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    queryset = User.objects.all()

    def get(self, request, author_serial, entry_serial):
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
            entry = Entry.objects.get(author=author, serial=entry_serial)
        except (Author.DoesNotExist, Entry.DoesNotExist):
            return Response(status=status.HTTP_404_NOT_FOUND)
 
        if (entry.visibility == "FRIENDS"):
            try:
                requester = Author.objects.get(user=request.user)
                assert(is_friend(requester, entry.author) or
                       requester == entry.author)
            except (Author.DoesNotExist, AssertionError, TypeError):
                return Response(status=status.HTTP_403_FORBIDDEN)

        likes_serializer = make_likes_serializer(entry)

        if likes_serializer is not None and likes_serializer.is_valid():
            return Response(likes_serializer.data, 
                            status=status.HTTP_200_OK)

        elif likes_serializer is not None:
            return Response(likes_serializer.errors,
                            status = status.HTTP_400_BAD_REQUEST)
        else:
            return Response("Unable to serialize likes.", 
                            status=status.HTTP_400_BAD_REQUEST)


class FQIDEntryLikesAPI(APIView):
    # Check who liked a given Entry using the Entry's FQID
    # Enforces FRIENDS visibility rules
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    queryset = User.objects.all()

    def get(self, request, fqid):
        fqid = str(fqid).replace("127.0.0.1", "localhost")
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
            entry = Entry.objects.get(fqid=fqid)
        except (Author.DoesNotExist, Entry.DoesNotExist):
            return Response(status=status.HTTP_404_NOT_FOUND)
 
        if (entry.visibility == "FRIENDS"):
            try:
                requester = Author.objects.get(user=request.user)
                assert(is_friend(requester, entry.author) or
                       requester == entry.author)
            except (Author.DoesNotExist, AssertionError, TypeError):
                return Response(status=status.HTTP_403_FORBIDDEN)

        likes_serializer = make_likes_serializer(entry)

        if likes_serializer is not None and likes_serializer.is_valid():
            return Response(likes_serializer.data, 
                            status=status.HTTP_200_OK)

        elif likes_serializer is not None:
            return Response(likes_serializer.errors,
                            status = status.HTTP_400_BAD_REQUEST)
        else:
            return Response("Unable to serialize likes.", 
                            status=status.HTTP_400_BAD_REQUEST)

class CommentLikesAPI(APIView):
    # Checks who liked a given Comment
    # Enforces FRIENDS visibility rules
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    queryset = User.objects.all()

    def get(self, request, author_serial, entry_serial, comment_fqid):
        fqid = str(fqid).replace("127.0.0.1", "localhost")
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
            comment = Comment.objects.get(fqid=fqid)
            author = Author.objects.get(serial=author_serial)
            entry = Entry.objects.get(serial=entry_serial)
        except (Comment.DoesNotExist, Author.DoesNotExist):
            return Response(status=status.HTTP_400_BAD_REQUEST)

        if (entry.visibility == "FRIENDS"):
            try:
                requester = Author.objects.get(user=request.user)
                assert(is_friend(requester, entry.author) or
                       requester == entry.author)
            except (Author.DoesNotExist, AssertionError, TypeError):
                return Response(status=status.HTTP_403_FORBIDDEN)

        comment_likes_serializer = make_paginated_comment_likes(
                                                               comment, 
                                                               page_num, 
                                                               size
        )

        if comment_likes_serializer is not None and likes_serializer.is_valid():
            return Response(comment_likes_serializer.data, 
                            status=status.HTTP_200_OK)

        elif comment_likes_serializer is not None:
            return Response(comment_likes_serializer.errors,
                            status = status.HTTP_400_BAD_REQUEST)
        else:
            return Response("Unable to serialize comment_likes.", 
                            status=status.HTTP_400_BAD_REQUEST)


class LikedByAuthorAPI(APIView):
    authentication_classes = [BasicAuthentication]
    queryset = User.objects.all()

    def get(self, request, author_serial):
        try:
            author = Author.objects.get(serial=author_serial)
        except Author.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        print("WE GOT HERE")
        general_serializer = make_paginated_general_likes(author)

        if general_serializer is not None and general_serializer.is_valid():
            return Response(general_serializer.data, 
                            status=status.HTTP_200_OK)
        elif general_serializer is not None:
            return Response(general_serializer.errors,
                            status=status.HTTP_400_BAD_REQUEST)
        else:
            return Response(status=status.HTTP_400_BAD_REQUEST)

class FQIDLikedByAuthorAPI(APIView):
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    queryset = User.objects.all()

    def get(self, request, fqid):
        fqid = str(fqid).replace("127.0.0.1", "localhost")

        try:
            author = Author.objects.get(fqid=fqid)
        except Author.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        general_serializer = make_paginated_general_likes(author)

        if general_serializer is not None and general_serializer.is_valid():
            return Response(general_serializer.data, 
                            status=status.HTTP_200_OK)
        elif general_serializer is not None:
            return Response(general_serializer.errors,
                            status=status.HTTP_400_BAD_REQUEST)
        else:
            return Response(status=status.HTTP_400_BAD_REQUEST)

class LikeAPI(APIView):
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    queryset = User.objects.all()

    def get(self, request, author_serial, like_serial):
        try:
            author = Author.objects.get(serial=author_serial)
        except Author.DoesNotExist:
            return response(status=status.HTTP_404_NOT_FOUND)

        is_comment_like = False
        try:
            like = Like.objects.get(serial=like_serial)
            like = LikeSerializer(data = {
                "author": author,
                "fqid": like.fqid,
                "published": like.published,
                "object": like.entry.fqid
            })
        except Like.DoesNotExist:
            is_comment_like = True

        if is_comment_like:
            try:
                like = CommentLike.objects.get(serial=like_serial)
                like = CommentLikeSerializer(data = {
                    "author": author,
                    "published": like.published,
                    "fqid": like.fqid,
                    "object": like.object
                })
            except CommentLike.DoesNotExist:
                return response("Given Like is not an entry or comment like.",
                                status=status.HTTP_404_NOT_FOUND)

        if like is not None and like.is_valid():
            return Response(like.data, status=status.HTTP_200_OK)
        elif like is not None:
            return Response(like.errors, status=status.HTTP_400_BAD_REQUEST)
        else:
            return Response("Unable to serialize like.", 
                            status=status.HTTP_400_BAD_REQUEST)

class FQIDLikeAPI(APIView):
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    queryset = User.objects.all()

    def get(self, request, fqid):
        fqid = str(fqid).replace("127.0.0.1", "localhost")

        is_comment_like = False
        try:
            like = Like.objects.get(fqid=fqid)
            author_data = AuthorSerializer(like.author)
            like = LikeSerializer(data = {
                "author": author_data.data,
                "fqid": like.fqid,
                "published": like.published,
                "object": like.entry.fqid
            })
        except Like.DoesNotExist:
            is_comment_like = True

        if is_comment_like:
            try:
                like = CommentLike.objects.get(fqid=fqid)
                author_data = AuthorSerializer(like.author)
                like = CommentLikeSerializer(data = {
                    "author": author_data.data,
                    "published": like.published,
                    "fqid": like.fqid,
                    "object": like.object
                })
            except CommentLike.DoesNotExist:
                return response("Given Like is not an entry or comment like.",
                                status=status.HTTP_404_NOT_FOUND)

        if like is not None and like.is_valid():
            return Response(like.data, status=status.HTTP_200_OK)
        elif like is not None:
            return Response(like.errors, status=status.HTTP_400_BAD_REQUEST)
        else:
            return Response("Unable to serialize like.", 
                            status=status.HTTP_400_BAD_REQUEST)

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
