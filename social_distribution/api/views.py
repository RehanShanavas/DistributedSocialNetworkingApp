from authors.models import Author
from django.core.paginator import Paginator
from django.shortcuts import render
from rest_framework import status
from rest_framework.authentication import (BasicAuthentication,
                                           SessionAuthentication)
from rest_framework.permissions import (IsAuthenticated,
                                        IsAuthenticatedOrReadOnly)
from rest_framework.response import Response
from rest_framework.views import APIView
from social.services import get_follow_requests, get_followings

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

        return Response(author_data)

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

        return Response(authors.data)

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

        return Response(following_authors.data)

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

        return Response(potential_followers.data)
