from base64 import b64decode

from authors.models import Author
from django.core.paginator import Paginator
from django.shortcuts import render
from entries.models import Comment, Entry, Like
from rest_framework import status
from rest_framework.authentication import (BasicAuthentication,
                                           SessionAuthentication)
from rest_framework.permissions import (IsAuthenticated,
                                        IsAuthenticatedOrReadOnly)
from rest_framework.response import Response
from rest_framework.views import APIView
from social.services import (get_follow_requests, get_followings, is_following,
                             is_friend)

from serializers import (AuthorSerializer, CommentSerializer,
                         CommentsSerializer, EntrySerializer, FollowSerializer,
                         LikeSerializer, LikesSerializer)


# Create your views here.
class SingleAuthorLocalAPI(APIView):
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get(self, request, author_serial, format=None):
        try:
            author = Author.objects.get(serial=author_serial)
        except Author.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        author_data = AuthorSerializer(author)

        return Response(author_data, status=status.HTTP_200_OK)

    def post(self, request, author_serial, format=None):
        try:
            author = Author.objects.get(serial=author_serial)
        except Author.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        if author.user != request.user:
            return Response(status=status.HTTP_403_FORBIDDEN)

        author_data = AuthorSerializer(request.data)

        if author_data.is_valid():
            author_data.save()
            return Response(author_data.data, status=status.HTTP_200_OK)

        return Response(author_data.errors, status=status.HTTP_400_BAD_REQUEST)

class AuthorsAPI(APIView):
    authentication_classes = [BasicAuthentication]

    def get(self, request, format=None):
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

        authors = AuthorSerializer(pages.get_page(page_num), many=True)

        return Response(authors.data, status=status.HTTP_200_OK)

class FollowingAPI(APIView):
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request, serial, format=None):
        try:
            author = Author.objects.get(serial=serial)
        except Author.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        if author.user != request.user:
            return Response(status=status.HTTP_403_FORBIDDEN)

        following = get_followings(author).values_list('target', flat=True)

        following_authors = AuthorSerializer(following, many=True)

        return Response(following_authors.data, status=status.HTTP_200_OK)

class FollowRequestCheckAPI(APIView):
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request, serial, format=None):
        try:
            author = Author.objects.get(serial=serial)
        except Author.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        if (author.user != request.user):
            return Response(status=status.HTTP_403_FORBIDDEN)

        requests = get_follow_requests(author).values_list('target', flat=True)

        potential_followers = AuthorSerializer(requests, many=True)

        return Response(potential_followers.data, status=status.HTTP_200_OK)

    def post(self, request, serial, format=None):
        return Response(status=status.HTTP_501_NOT_IMPLEMENTED)

class EntryLocalAPI(APIView):
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get(self, request, author_serial, entry_serial, format=None):
        try:
            author = Author.objects.get(serial=author_serial)
            entry = Entry.objects.get(serial=entry_serial, author=author)
            requester = Author.objects.get(user=request.user)
        except (Entry.DoesNotExist, Author.DoesNotExist):
            return Response(status=status.HTTP_404_NOT_FOUND)

        if entry.visibility == "FRIENDS" and not is_friend(author, requester):
            if author != requester:
                return Response(status=status.HTTP_403_FORBIDDEN)

        likes = Like.objects.filter(entry=entry).order_by("-published")
        comments = Comment.objects.filter(entry=entry).order_by("-published")
        likes_size = min(likes.count(), 5)
        comments_size = min(comments.count(), 5)

        like_serial = LikesSerializer(data={
                                      "likes": likes[:5], 
                                      "entry_id": entry.fqid,
                                      "id": entry.fqid + "/likes",
                                      "page_number": 1,
                                      "size": likes_size,
                                      "count": likes.count()
                                      })
        comments_serial = CommentsSerializer(data={
                                             "comments": comments[:5],
                                             "entry_id": entry.fqid,
                                             "id": entry.fqid + "/comments",
                                             "page_number": 1,
                                             "size": comments_size,
                                             "count": comments.count()
                                             })

        entry_serializer = EntrySerializer(entry, data={
                                                  "author": author,
                                                  "likes": likes,
                                                  "comments": comments
                                                  })

        return Response(entry_serializer.data, status=status.HTTP_200_OK)

    def delete(self, request, author_serial, entry_serial, format=None):
        try:
            author = Author.objects.get(serial=author_serial)
            entry = Entry.objects.get(serial=entry_serial, author=author)
        except (Entry.DoesNotExist, Author.DoesNotExist):
            return Response(status=status.HTTP_404_NOT_FOUND)

        if author.user != request.user:
            return Response(status=status.HTTP_403_FORBIDDEN)

        entry.delete()

        return Response(status=status.HTTP_200_OK)

    def put(self, request, author_serial, entry_serial, format=None):
        try:
            author = Author.objects.get(serial=author_serial)
            entry = Entry.objects.get(serial=entry_serial, author=author)
        except (Entry.DoesNotExist, Author.DoesNotExist):
            return Response(status=status.HTTP_404_NOT_FOUND)

        if author.user != request.user:
            return Response(status=status.HTTP_403_FORBIDDEN)

        try:
            entry.title = request.data.get("title")
            entry.description = request.data.get("description")
            entry.content_type = request.data.get("content_type")
            entry.visbility = request.data.get("visibility")
            entry.content = request.data.get("content")

            entry.save()
        except KeyError:
            return Response(status=status.HTTP_400_BAD_REQUEST)

        return Response(status=status.HTTP_200_OK)

class FQIDEntryAPI(APIView):
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request, fqid, format=None):
        try:
            entry = Entry.objects.get(fqid=fqid)
        except Entry.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        if entry.visibility == "FRIENDS":
            try:
                requester = Author.objects.get(user=entry.user)

                is_author = requester == entry.author
                assert (is_friend(requester, entry.author) or
                        requester == entry.author)
            except (Author.DoesNotExist, AssertionError):
                return Response(status=status.HTTP_403_FORBIDDEN)

        likes = Like.objects.filter(entry=entry).order_by("-published")
        comments = Comment.objects.filter(entry=entry).order_by("-published")
        likes_size = min(likes.count(), 5)
        comments_size = min(comments.count(), 5)

        like_serial = LikesSerializer(data={
                                      "likes": likes[:5], 
                                      "entry_id": entry.fqid,
                                      "id": entry.fqid + "/likes",
                                      "page_number": 1,
                                      "size": likes_size,
                                      "count": likes.count()
                                      })
        comments_serial = CommentsSerializer(data={
                                             "comments": comments[:5],
                                             "entry_id": entry.fqid,
                                             "id": entry.fqid + "/comments",
                                             "page_number": 1,
                                             "size": comments_size,
                                             "count": comments.count()
                                             })

        entry_serializer = EntrySerializer(entry, data={
                                                  "author": author,
                                                  "likes": likes,
                                                  "comments": comments
                                                  })

        return Response(entry_serializer.data, status=status.HTTP_200_OK)

class EntryCreationAPI(APIView):
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get(self, request, author_serial, format=None):
        try:
            author = Author.objects.get(serial=author_serial)
        except Author.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        if not request.user.is_authenticated:
            return Response(status=status.HTTP_200_OK)

        if request.user.is_authenticated and request.user == author.user:
            return Response(status=status.HTTP_200_OK)

        requester = Author.objects.get(user=request.user)

        if is_friend(requester, author):
            return Response(status=status.HTTP_200_OK)

        if is_following(requester, author):
            return Response(status=status.HTTP_200_OK)

        return Response(status=status.HTTP_400_BAD_REQUEST)

    def post(self, request, author_serial, format=None):
        try:
            author = Author.objects.get(serial=author_serial)
        except Author.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        if request.user != author.user:
            return Response(status=status.HTTP_403_FORBIDDEN)

        serialized_entry = EntrySerializer(request.data)

        if serialized_entry.is_valid():
            serialized_entry.save()
            return Response(serialized_entry.data, status=status.HTTP_200_OK)

        return Response(serialized_entry.errors, status=status.HTTP_400_BAD_REQUEST)


class ImageAPI(APIView):
    authentication_classes = [BasicAuthentication, SessionAuthentication]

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
        return Response(b64decode(entry.content), status=status.HTTP_200_OK)

    def post(self, request, author_serial, entry_serial):
        try:
            entry = Entry.objects.get(serial=entry_serial)
        except Entry.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        return self.get_image_request(request, entry)

class FQIDImageAPI(ImageAPI):
    authentication_classes = [BasicAuthentication]

    def post(self, request, fqid):
        try:
            entry = Entry.objects.get(fqid=fqid)
        except Entry.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        return super().get_image_request(request, entry)

class InboxAPI(APIView):
    authentication_classes = [BasicAuthentication]

    def post_entry(self, request, author):
        return Response(status=status.HTTP_501_NOT_IMPLEMENTED)

    def post_follow(self, request, author):
        return Response(status=status.HTTP_501_NOT_IMPLEMENTED)

    def post_comment(self, request, author):
        return Response(status=status.HTTP_501_NOT_IMPLEMENTED)

    def post_like(self, request, author):
        return Response(status=status.HTTP_501_NOT_IMPLEMENTED)

    def post(self, request, author_serial, format=None):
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
