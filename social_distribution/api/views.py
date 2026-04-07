from base64 import b64decode

from api.node_adapters import format_fqid
from api.serializers import (AuthorSerializer, CommentLikeSerializer,
                             CommentSerializer, CommentsSerializer,
                             EntrySerializer, FollowSerializer, LikeSerializer,
                             LikesSerializer)
from api.services import (deserialize_author, deserialize_comment,
                          deserialize_comment_likes, deserialize_comments,
                          deserialize_entry, deserialize_follow,
                          deserialize_general_like, deserialize_like,
                          deserialize_likes, get_field_from_json,
                          get_paginated_info, make_comment_serializer,
                          make_comments_serializer, make_entry_serializer,
                          make_friends_entries_serializer,
                          make_likes_serializer, make_paginated_comment_likes,
                          make_paginated_comments,
                          make_paginated_general_likes,
                          make_public_entries_serializer,
                          make_unlisted_entries_serializer,
                          paginated_author_comments, return_serializer,
                          send_post_request, validate_requester_perms)
from authors.models import Author
from django.contrib.auth.models import User
from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.db.models import QuerySet
from django.db.utils import IntegrityError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from rest_framework import status
from rest_framework.authentication import (BasicAuthentication,
                                           SessionAuthentication)
from rest_framework.permissions import (AllowAny, IsAuthenticated,
                                        IsAuthenticatedOrReadOnly)
from rest_framework.response import Response
from rest_framework.views import APIView
from social.models import Follow
from social.services import (get_follow_requests, get_followings, is_following,
                             is_friend)

from entries.models import Comment, CommentLike, Entry, Like


# Create your views here.
class SingleAuthorLocalAPI(APIView):
    # API endpoint for a single local author.
    # GET: Retrieve author details.
    # PUT: Update author profile (only allowed for the owner).
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    permission_classes = [IsAuthenticatedOrReadOnly]
    queryset = User.objects.all()

    def get(self, request, author_serial):
        author = get_object_or_404(Author, serial=author_serial)

        author_data = AuthorSerializer(author)

        return Response(author_data.data, status=status.HTTP_200_OK)

    def put(self, request, author_serial):
        author = get_object_or_404(Author, serial=author_serial)

        if author.user != request.user:
            return Response("Attempt to modify another user's data.",
                            status=status.HTTP_403_FORBIDDEN)

        attributes = ["display_name", "github", "profile_image", 
                      "description"]
        api_keys = ["displayName", "github", "profileImage", "description"]

        for i in range(len(attributes)):
            if api_keys[i] not in request.data:
                continue

            setattr(author, attributes[i], request.data.get(api_keys[i]))

        try:
            author.save()
        except IntegrityError as e:
            return Response(str(e), status=status.HTTP_400_BAD_REQUEST)

        return Response(status=status.HTTP_200_OK)

class FQIDSingleAuthorAPI(APIView):
    # NEW FOR REMOTE USERS:
    # Retrieve an author from the backend using its FQID
    # Requires HTTP Basic Auth
    # Returns a Serialized Author object
    authentication_classes = [BasicAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = User.objects.all()

    def get(self, request, fqid):
        author = get_object_or_404(Author, fqid=fqid)

        author_data = AuthorSerializer(author)

        return Response(author_data.data, status=status.HTTP_200_OK)

class AuthorsAPI(APIView):
    # Paginated list of all authors.
    # Requires page and size query parameters.
    # Uses Basic Authentication.
    authentication_classes = [BasicAuthentication]
    queryset = User.objects.all()

    def get(self, request):
        page_num, size, errors = get_paginated_info(request)

        if errors is not None:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)

        search = request.query_params.get("search", "").strip()
        qs = Author.objects.filter(is_remote=False).order_by("id")
        if search:
            qs = qs.filter(display_name__icontains=search)
        pages = Paginator(qs, size)
        try:
            author_page = pages.get_page(page_num)
        except (PageNotAnInteger, EmptyPage):
            return Response("Unable to retrieve requested page", 
                            status=status.HTTP_400_BAD_REQUEST)

        authors = AuthorSerializer(author_page, many=True)

        return Response(authors.data, status=status.HTTP_200_OK)

class FollowingAPI(APIView):
    # Retrieve the list of authors the given author is following.
    # Only accessible by the author themselves.
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = User.objects.all()

    def get(self, request, serial):
        author = get_object_or_404(Author, serial=serial)

        if author.user != request.user:
            return Response("Attempt to get data from another Author.",
                            status=status.HTTP_403_FORBIDDEN)

        following = get_followings(author).values_list('target', flat=True)
        following = Author.objects.filter(id__in=following)

        following_authors = AuthorSerializer(following, many=True)

        return Response(following_authors.data, status=status.HTTP_200_OK)

class FollowingRemoteAPI(APIView):
    # NEW:
    # Requires HTTP Basic Auth (and checks which user is making a request
    # in the case of DELETE and PUT)
    #
    # GET: Return 200 if author_serial is following foreign_fqid, else 404
    #
    # DELETE: Return 200 when author_serial unfollows foreign_fqid
    #     - Requires author_serial to be the one making the request, else 403
    #     - Returns 404 if either author cannot be found locally,
    #       or follow DNE
    # 
    # PUT: Return 200 and send a follow request to foreign_fqid from
    #      author_serial
    #    - If the follow target is on a remote node, sends a POST
    #      request to http://service_name/api/authors/foreign_serial/inbox
    #      with a Follow JSON object
    #        - Returns 500 if this request cannot be completed correctly
    #        - Authomatically assumes author_serial now follows foreign_fqid,
    #          as per project specifications
    #    - Returns 404 if either author cannot be found locally
    authentication_classes = [BasicAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = User.objects.all()

    def get(self, request, author_serial, foreign_fqid):
        author = get_object_or_404(Author, serial=author_serial)
        foreign = get_object_or_404(Author, fqid=foreign_fqid)

        if is_following(author, foreign):
            return Response(status=status.HTTP_200_OK)

        return Response("Follow DNE", status=status.HTTP_404_NOT_FOUND)

    def delete(self, request, author_serial, foreign_fqid):
        author = get_object_or_404(Author, serial=author_serial)
        foreign = get_object_or_404(Author, fqid=foreign_fqid)

        if author.user != request.user:
            return Response(status=status.HTTP_403_FORBIDDEN)

        follow = get_object_or_404(Follow, actor=author, target=foreign)

        follow.delete()

        return Response(status=status.HTTP_200_OK)

    def put(self, request, author_serial, foreign_fqid):
        author = get_object_or_404(Author, serial=author_serial)
        foreign = get_object_or_404(Author, fqid=foreign_fqid)

        if author.user != request.user:
            return Response(status=status.HTTP_403_FORBIDDEN)

        follow = Follow(actor=author, target=foreign, status="PENDING")
        follow.save()

        if foreign.is_remote:
            serialized_follow = FollowSerializer(follow)

            try:
                send_post_request(foreign.fqid + "inbox/", 
                                  serialized_follow.data)
            except Exception as e:
                state = status.HTTP_500_INTERNAL_SERVER_ERROR
                return Response(str(e), status=state)

            # Spec says to asusme a follow is accepted after remote POST
            follow.status = "ACCEPTED"
            follow.save()

        return Response(status=status.HTTP_200_OK)

class FollowersAPI(APIView):
    # NEW:
    #
    # Requires Http Basic Auth (and checks if the user making the request
    # has serial author_serial when making a PUT request).
    #
    # PUT: Return 200 if accepting foreign_fqid's follow request
    #     - Returns 404 if either author in the follow DNE, or if
    #       the follow DNE.
    #     - Returns 403 if someone who's not the author is trying to accept
    #
    # DELETE: Return 200 if rejecting a follow request, or deleting it
    #     - Returns 404 if either author in the follow DNE, or if
    #       the follow DNE.
    #     - Returns 403 if someone who's not the author is trying this
    #     - If the request is being REJECTED, and the author is on a remote
    #       node, a POST request is sent to their inbox to update the follow
    #       status remotely.
    #           - Returns 500 with an Exception if this fails
    #
    # GET: Return 200 if foreign_fqid is following author_serial, else 404
    authentication_classes = [BasicAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = User.objects.all()

    def put(self, request, author_serial, foreign_fqid):
        author = get_object_or_404(Author, serial=author_serial)
        foreign = get_object_or_404(Author, fqid=foreign_fqid)

        if request.user != author.user:
            return Response(status=status.HTTP_403_FORBIDDEN)

        follow = get_object_or_404(Follow, actor=foreign, target=author)

        follow.status = "ACCEPTED"
        follow.save()

        # Notify remote node of acceptance
        if foreign.is_remote:
            from api.node_adapters import get_accept_payload
            payload = get_accept_payload(author, follow)
            try:
                send_post_request(foreign.fqid + "inbox/", payload)
            except Exception as e:
                print(f"[FollowersAPI.put] failed to send Accept to remote: {e}")

        return Response(status=status.HTTP_200_OK)


    def delete(self, request, author_serial, foreign_fqid):
        author = get_object_or_404(Author, serial=author_serial)
        foreign = get_object_or_404(Author, fqid=foreign_fqid)

        if request.user != author.user:
            return Response(status=status.HTTP_403_FORBIDDEN)

        follow = get_object_or_404(Follow, actor=foreign, target=author)

        if follow.status == "ACCEPTED":
            follow.delete()

            return Response("Unfollowed", status=status.HTTP_200_OK)

        elif follow.status != "PENDING":
            return Response("Already Done", status=status.HTTP_200_OK)

        follow.status = "REJECTED"
        follow.save()

        if foreign.is_remote:
            serialized_follow = FollowSerializer(follow)

            try:
                send_post_request(foreign.fqid + "inbox/", 
                                  serialized_follow.data)
            except Exception as e:
                state = status.HTTP_500_INTERNAL_SERVER_ERROR
                return Response(str(e), status=state)

    def get(self, request, author_serial, foreign_fqid):
        author = get_object_or_404(Author, serial=author_serial)
        foreign = get_object_or_404(Author, fqid=foreign_fqid)

        if is_following(foreign, author):
            return Response(status=status.HTTP_200_OK)

        # As required in spec
        return Response(status=status.HTTP_404_NOT_FOUND)

class FollowRequestCheckAPI(APIView):
    # Retrieve pending follow requests for the given author.
    # Only accessible by the author themselves.
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = User.objects.all()

    def get(self, request, serial):
        author = get_object_or_404(Author, serial=serial)

        if author.user != request.user:
            return Response("Attempt to get data from another Author.",
                            status=status.HTTP_403_FORBIDDEN)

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
        author = get_object_or_404(Author, serial=author_serial)
        entry = get_object_or_404(Entry.objects.exclude(visibility="DELETED"),
                                  serial=entry_serial, author=author)

        requester, perms = validate_requester_perms(request.user, entry)

        if entry.visibility == "FRIENDS" and perms != "FRIENDS":
            return Response(status=status.HTTP_403_FORBIDDEN)

        entry_serializer = make_entry_serializer(author, entry)

        return return_serializer(entry_serializer)

    def delete(self, request, author_serial, entry_serial):
        author = get_object_or_404(Author, serial=author_serial)
        entry = get_object_or_404(Entry.objects.exclude(visibility="DELETED"),
                                  serial=entry_serial, author=author)

        if author.user != request.user:
            return Response(status=status.HTTP_403_FORBIDDEN)

        # We still want the admin to be able to access them, so we'll just
        # signal that it's deleted
        entry.visibility = "DELETED"
        entry.save()

        return Response(status=status.HTTP_200_OK)

    def put(self, request, author_serial, entry_serial):
        author = get_object_or_404(Author, serial=author_serial)
        entry = get_object_or_404(Entry.objects.exclude(visibility="DELETED"),
                                  serial=entry_serial, author=author)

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
            return Response("Unable to save entry.", 
                            status=status.HTTP_400_BAD_REQUEST)

        return Response(status=status.HTTP_200_OK)

class FQIDEntryAPI(APIView):
    # Retrieve a single entry using its fully-qualified ID (fqid).
    # Enforces FRIENDS visibility rules.
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = User.objects.all()

    def get(self, request, fqid):
        # For simplicity, some devices register localhost as 127.0.0.1:8000
        entry = get_object_or_404(Entry.objects.exclude(visibility="DELETED"),
                                  fqid=fqid)

        requester, perms = validate_requester_perms(request.user, entry)
        if perms != "FRIENDS" and entry.visibility == "FRIENDS":
            return Response(status=status.HTTP_403_FORBIDDEN)

        entry_serializer = make_entry_serializer(entry.author, entry)

        return return_serializer(entry_serializer)

class EntryCreationAPI(APIView):
    # API endpoint for listing and creating entries.
    # GET: Paginated list of entries for an author,
    #      filtered by relationship (public, unlisted, friends).
    # POST: Create a new entry (author only).
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    permission_classes = [IsAuthenticatedOrReadOnly]
    queryset = User.objects.all()

    def get(self, request, author_serial):
        page_num, size, errors = get_paginated_info(request)

        if errors is not None:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)

        author = get_object_or_404(Author, serial=author_serial)

        entry_serializer = None
        if request.user.is_anonymous:
            entry_serializer = make_public_entries_serializer(author,
                                                              page_num, size)

        elif request.user.is_authenticated and request.user == author.user:
            entry_serializer = make_friends_entries_serializer(author,
                                                               page_num, size)

        if entry_serializer is not None and entry_serializer.is_valid():
            return Response(entry_serializer.data, status=status.HTTP_200_OK)

        requester = get_object_or_404(Author, serial=author_serial)

        if is_friend(requester, author):
            entry_serializer = make_friends_entries_serializer(author,
                                                               page_num, size)

        elif is_following(requester, author):
            entry_serializer = make_unlisted_entries_serializer(author,
                                                                page_num, size)

        else:
            entry_serializer = make_public_entries_serializer(author, page_num,
                                                              size)

        return return_serializer(entry_serializer)

    def post(self, request, author_serial):
        author = get_object_or_404(Author, serial=author_serial)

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
        requester, perms = validate_requester_perms(request.user, entry)

        if entry.visibility == "FRIENDS" and not perms == "FRIENDS":
            return Response(status=status.HTTP_403_FORBIDDEN)

        # Both our supported image types (png, jpeg) contain this format for the content type
        if (not ("image" in entry.content_type) or 
            not ("base64" in entry.content_type)):
            return Response(status=status.HTTP_404_NOT_FOUND)

        # Return the image binary so that it can be decoded at the endpoint into an image
        return HttpResponse(b64decode(entry.content), 
                            content_type=entry.content_type)

    def get(self, request, author_serial, entry_serial, format=None):
        entry = get_object_or_404(Entry.objects.exclude(visibility="DELETED"),
                                  serial=entry_serial)

        return self.get_image_request(request, entry)

class FQIDImageAPI(APIView):
    # Retrieve image content using entry FQID.
    # Enforces FRIENDS visibility rules.
    authentication_classes = [BasicAuthentication]
    queryset = User.objects.all()

    def get_image_request(self, request, entry):
        requester, perms = validate_requester_perms(request.user, entry)

        if entry.visibility == "FRIENDS" and not perms == "FRIENDS":
            return Response(status=status.HTTP_403_FORBIDDEN)

        # Both our supported image types (png, jpeg) contain this format for the content type
        if (not ("image" in entry.content_type) or 
            not ("base64" in entry.content_type)):
            return Response(status=status.HTTP_404_NOT_FOUND)

        # Return the image binary so that it can be decoded at the endpoint into an image
        return HttpResponse(b64decode(entry.content), 
                            content_type = entry.content_type)

    def get(self, request, fqid, format=None):
        entry = get_object_or_404(Entry.objects.exclude(visibility="DELETED"),
                                  fqid = fqid)

        return self.get_image_request(request, entry)

class CommentsAPI(APIView):
    # Retrieve all comments for an entry.
    # Enforces FRIENDS visibility rules.
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    queryset = User.objects.all()

    def get(self, request, author_serial, entry_serial):
        entry = get_object_or_404(Entry.objects.exclude(visibility="DELETED"),
                                  serial=entry_serial)

        page_num, size, errors = get_paginated_info(request)

        if errors is not None:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)

        requester, perms = validate_requester_perms(request.user, entry)
        if entry.visibility == "FRIENDS" and not perms == "FRIENDS":
            return Response(status=status.HTTP_403_FORBIDDEN)

        comment_serializer = make_paginated_comments(entry, page_num, size)

        return return_serializer(comment_serializer)

class FQIDCommentsAPI(APIView):
    # Retrieve all comments for an entry using FQID.
    # Enforces FRIENDS visibility rules.
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    queryset = User.objects.all()

    def get(self, request, fqid):
        entry = get_object_or_404(Entry.objects.exclude(visibility="DELETED"),
                                  fqid=fqid)

        page_num, size, errors = get_paginated_info(request)

        if errors is not None:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)

        requester, perms = validate_requester_perms(request.user, entry)
        if entry.visibility == "FRIENDS" and not perms == "FRIENDS":
            return Response(status=status.HTTP_403_FORBIDDEN)

        comment_serializer = make_paginated_comments(entry, page_num, size)

        return return_serializer(comment_serializer)

class FQIDRemoteCommentsAPI(APIView):
    # NEW:
    # Requires HTTP Basic Auth
    #
    # GET: Return a JSON representation of a Comment Object (and 200)
    #     - Return 404 if either the author, entry, or remote comment
    #       are not found.
    #     - Return 400 if something goes wrong when serializing
    #       the comment object requested by fqid
    authentication_classes = [BasicAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = User.objects.all()

    def get(self, request, author_serial, entry_serial, foreign_fqid):
        author = get_object_or_404(Author, author_serial)
        entry = get_object_or_404(Entry.objects.exclude(visibility="DELETED"),
                                  serial=entry_serial, author=author)

        comment = get_object_or_404(fqid=foreign_fqid)

        serialized_comment = make_comment_serializer(comment)

        return return_serializer(serialized_comment)

class CommentedPaginatedAPI(APIView):
    # Paginated list of comments made by a specific author.
    # GET: Retrieve paginated comments.
    # POST: Create a new comment (local author only).
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    permission_classes = [IsAuthenticatedOrReadOnly]
    queryset = User.objects.all()

    def get(self, request, author_serial):
        page_num, size, errors = get_paginated_info(request)

        if errors is not None:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)

        author = get_object_or_404(Author, serial=author_serial)

        # A remote request should only get public and unlisted entries
        # from this, so we update the function call to account for that.
        if request.META.get("HTTP_REFERER") != request.get_host():
            comment_serializer = paginated_author_comments(author, page_num,
                                                           size, True)
        else:
            comment_serializer = paginated_author_comments(author, page_num, 
                                                           size)

        return return_serializer(comment_serializer)


    def post(self, request, author_serial):
        author = get_object_or_404(Author, serial=author_serial)

        if (request.user != author.user):
            return Response(status=status.HTTP_403_FORBIDDEN)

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

        except (KeyError, Entry.DoesNotExist) as e:
            return Response(str(e), status=status.HTTP_400_BAD_REQUEST)

        return Response(status=status.HTTP_200_OK)

class CommentedAPI(APIView):
    # Retrieve a specific comment by author and comment serial.
    # Enforces FRIENDS visibility rules.
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    queryset = User.objects.all()

    # get(id=comment_serial) → get(serial=comment_serial)
    def get(self, request, author_serial, comment_serial):
        author = get_object_or_404(Author, serial=author_serial)
        comment = get_object_or_404(Comment, serial=comment_serial, 
                                    author=author)

        requester, perms = validate_requester_perms(request.user, 
                                                    comment.entry)

        if comment.entry.visibility == "FRIENDS" and perms != "FRIENDS":
            return Response(status=status.HTTP_403_FORBIDDEN)

        comment_serializer = make_comment_serializer(comment)

        return return_serializer(comment_serializer)

class FQIDAuthorCommentedAPI(APIView):
    # Retrieve a list of comments from a given Author using their FQID
    # Enforces FRIENDS visibility rules.
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    queryset = User.objects.all()

    def get(self, request, fqid):
        page_num, size, errors = get_paginated_info(request)

        if errors is not None:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)

        author = get_object_or_404(Author, fqid=fqid)

        comment_serializer = paginated_author_comments(author, page_num, size)

        return return_serializer(comment_serializer)


class FQIDCommentedAPI(APIView):
    # Retrieve a specific comment using FQID.
    # Enforces FRIENDS visibility rules.
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    queryset = User.objects.all()

    def get(self, request, fqid):
        comment = get_object_or_404(Comment, fqid=fqid)

        requester, perms = validate_requester_perms(request.user, 
                                                    comment.entry)

        if comment.entry.visibility == "FRIENDS" and perms != "FRIENDS":
            return Response(status=status.HTTP_403_FORBIDDEN)

        comment_serializer = make_comment_serializer(comment)

        return return_serializer(comment_serializer)

class EntryLikesAPI(APIView):
    # Check who liked a given Entry
    # Enforces FRIENDS visibility rules
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    queryset = User.objects.all()

    def get(self, request, author_serial, entry_serial):
        page_num, size, errors = get_paginated_info(request)

        if errors is not None:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)

        try:
            author = Author.objects.get(serial=author_serial)
            entry = Entry.objects.get(author=author, serial=entry_serial)
        except (Author.DoesNotExist, Entry.DoesNotExist):
            return Response(status=status.HTTP_404_NOT_FOUND)
 
        requester, perms = validate_requester_perms(request.user, entry)

        if entry.visibility == "FRIENDS" and perms != "FRIENDS":
            return Response(status=status.HTTP_403_FORBIDDEN)

        likes_serializer = make_likes_serializer(entry)

        return return_serializer(likes_serializer)

class FQIDEntryLikesAPI(APIView):
    # Check who liked a given Entry using the Entry's FQID
    # Enforces FRIENDS visibility rules
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    queryset = User.objects.all()

    def get(self, request, fqid):
        page_num, size, errors = get_paginated_info(request)

        if errors is not None:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)

        entry = get_object_or_404(Entry.objects.exclude(visibility="DELETED"),
                                  fqid=fqid)
 
        requester, perms = validate_requester_perms(request.user, entry)

        if entry.visibility == "FRIENDS" and perms != "FRIENDS":
            return Response(status=status.HTTP_403_FORBIDDEN)

        likes_serializer = make_likes_serializer(entry)

        return return_serializer(likes_serializer)

class CommentLikesAPI(APIView):
    # Checks who liked a given Comment
    # Enforces FRIENDS visibility rules
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    queryset = User.objects.all()

    def get(self, request, author_serial, entry_serial, comment_fqid):
        page_num, size, errors = get_paginated_info(request)

        if errors is not None:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)

        entry = get_object_or_404(Entry.objects.exclude(visibility="DELETED"),
                                  serial=entry_serial)
        comment = get_object_or_404(Comment, fqid=fqid)
        author = get_object_or_404(Author, serial=author_serial)

        requester, perms = validate_requester_perms(request.user, entry)

        if entry.visibility == "FRIENDS" and perms != "FRIENDS":
            return Response(status=status.HTTP_403_FORBIDDEN)

        comment_likes_serializer = make_paginated_comment_likes(
                                                               comment, 
                                                               page_num, 
                                                               size
        )

        return return_serializer(comment_likes_serializer)


class LikedByAuthorAPI(APIView):
    authentication_classes = [BasicAuthentication]
    queryset = User.objects.all()

    def get(self, request, author_serial):
        author = get_object_or_404(Author, serial=author_serial)

        general_serializer = make_paginated_general_likes(author)

        return return_serializer(general_serializer)

class FQIDLikedByAuthorAPI(APIView):
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    queryset = User.objects.all()

    def get(self, request, fqid):
        author = get_object_or_404(Author, fqid=fqid)

        general_serializer = make_paginated_general_likes(author)

        return return_serializer(general_serializer)

class LikeAPI(APIView):
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    queryset = User.objects.all()

    def get(self, request, author_serial, like_serial):
        author = get_object_or_404(Author, serial=author_serial)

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

        return return_serializer(like)

class FQIDLikeAPI(APIView):
    authentication_classes = [BasicAuthentication, SessionAuthentication]
    queryset = User.objects.all()

    def get(self, request, fqid):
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

        return return_serializer(like)

class InboxAPI(APIView):
    authentication_classes = []
    permission_classes = []
    queryset = User.objects.all()

    def _get_ghost_user(self, request):
        """Return a real User for use as ghost user when request is anonymous."""
        if request.user.is_authenticated:
            return request.user
        import uuid as _uuid
        ghost_user = User.objects.create_user(
            username=f"remote_{_uuid.uuid4().hex[:10]}",
            password=_uuid.uuid4().hex,
        )
        return ghost_user

    def error_response(self, error):
        print(f"400 ERROR FROM INBOX: {error}")
        return Response(error, status=status.HTTP_400_BAD_REQUEST)

    def post_entry(self, request, author):
        ghost_user = self._get_ghost_user(request)
        author, error = deserialize_author(request.data.get("author"), ghost_user)
        if error:
            return self.error_response(error)
        author.fqid = format_fqid(author.fqid)
        author.save()

        entry, error = deserialize_entry(request.data)
        if error:
            return self.error_response(error)
        entry.fqid = format_fqid(entry.fqid)
        entry.save()

        comment_data = get_field_from_json(request.data, ["comments"])
        if comment_data:
            comments, error = deserialize_comments(comment_data)
            if error:
                return self.error_response(error)
            for comment in comments:
                comment.fqid = format_fqid(comment.fqid)
                comment.save()
        else:
            print(f"DESERIALIZE ENTRY {entry.fqid}: Comments not attached.")

        like_data = get_field_from_json(request.data, ["likes"])
        if like_data:
            likes, error = deserialize_likes(like_data)
            if error:
                return self.error_response(error)
            for like in likes:
                like.fqid = format_fqid(like.fqid)
                like.save()
        else:
            print(f"DESERIALIZE ENTRY {entry.fqid}: Likes not attached.")

        comment_likes_data = get_field_from_json(comment_data, ["src"])
        if comment_likes_data:
            for com in comment_likes_data:
                comment_like_data = get_field_from_json(com, ["src"])

                if not comment_like_data:
                    return Response("A comment is missing likes", status=status.HTTP_400_BAD_REQUEST)

                comment_likes, error = deserialize_comment_likes(comment_like_data)
                if error:
                    return self.error_response(error)
                for comment_like in comment_likes:
                    comment_like.fqid = format_fqid(comment_like.fqid)
                    comment_like.object = format_fqid(comment_like.object)
                    comment_like.save()
        else:
            print(f"DESERIALIZE ENTRY {entry.fqid}: Commnet likes not attached.")

        return Response(status=status.HTTP_200_OK)

    def post_follow(self, request, author):
        from social.models import Follow

        accepted_actor_params = ["actor", "follower"]
        accepted_object_params = ["object", "following"]

        actor_fqid = get_field_from_json(request.data, ["actor", "follower"])
        object_fqid = get_field_from_json(request.data, ["object", "following"])

        # Commented out just in case
        # actor_fqid = request.data.get("actor")
        # object_fqid = request.data.get("object")

        if not actor_fqid or not object_fqid:
            return self.error_response("Missing actor or object")

        print(f"FOLLOW_REQUEST ACTOR: {actor_fqid}, {type(actor_fqid)}")
        print(f"FOLLOW_REQUEST object: {object_fqid}, {type(object_fqid)}")

        # Get or create actor
        if isinstance(actor_fqid, str):
            try:
                actor_fqid = format_fqid(actor_fqid)
                actor = Author.objects.get(fqid=actor_fqid)
            except Author.DoesNotExist:
                ghost_user = self._get_ghost_user(request)
                actor = Author(
                    user=ghost_user,
                    display_name="Remote Author",
                    fqid=actor_fqid,
                    is_remote=True,
                    github="",
                    profile_image="",
                    description="",
                )
                actor.save()
        elif isinstance(actor_fqid, dict):
            try:
                fqid = format_fqid(get_field_from_json(actor_fqid, ["id", "fqid"]))
                actor = Author.objects.get(fqid=fqid)
            except Author.DoesNotExist:
                ghost_user = self._get_ghost_user(request)
                actor = Author(
                        user=ghost_user,
                        display_name=get_field_from_json(actor_fqid, ["display_name", "displayName"]),
                        fqid=get_field_from_json(actor_fqid, ["id", "fqid"]),
                        is_remote=True,
                        github=get_field_from_json(actor_fqid, ["github"]),
                        profile_image=get_field_from_json(actor_fqid, ["profile_image", "profileImage"]),
                        description=get_field_from_json(actor_fqid, ["description"])
                )
                actor.save()

        # Get or create target
        if isinstance(object_fqid, str):
            try:
                object_fqid = format_fqid(object_fqid)
                obj = Author.objects.get(fqid=object_fqid)
            except Author.DoesNotExist:
                ghost_user = self._get_ghost_user(request)
                obj = Author(
                    user=ghost_user,
                    display_name="Remote Author",
                    fqid=object_fqid,
                    is_remote=True,
                    github="",
                    profile_image="",
                    description="",
                )
                obj.save()
        elif isinstance(object_fqid, dict):
            try:
                fqid = format_fqid(get_field_from_json(object_fqid, ["id", "fqid"]))
                obj = (Author.objects.filter(fqid=fqid).first() or Author.objects.filter(fqid=fqid + "/").first()) #CHANGED THIS LINE BECAUSE THESE MEDIUM-AQUAMARINE PEOPLE ARE SENDING IT WITH THE '/'
            except Author.DoesNotExist:
                ghost_user = self._get_ghost_user(request)
                obj = Author(
                        user=ghost_user,
                        display_name=get_field_from_json(object_fqid, ["display_name", "displayName"]),
                        fqid=get_field_from_json(object_fqid, ["id", "fqid"]),
                        is_remote=True,
                        github=get_field_from_json(object_fqid, ["github"]) or "", #INTERGRITY ERROR FIX BRO
                        profile_image=get_field_from_json(object_fqid, ["profile_image", "profileImage"]) or "", #INTERGRITY ERROR FIX BRO
                        description=get_field_from_json(object_fqid, ["description"])
                )
                obj.save()


        # Handle unfollow — type "Reject" means delete the follow
        activity_type = request.data.get("type", "")
        if activity_type == "Reject":
            Follow.objects.filter(actor=actor, target=obj).delete()
            return Response(status=status.HTTP_200_OK)

        # Create or update follow
        follow, created = Follow.objects.get_or_create(
            actor=actor,
            target=obj,
            defaults={"status": "PENDING"},
        )
        if not created:
            follow.status = "PENDING"
            follow.save()
            return Response("follow successfully created.", status=status.HTTP_200_OK)

        return Response(status=status.HTTP_200_OK)

    def post_comment(self, request, author):
        ghost_user = self._get_ghost_user(request)

        author, err = deserialize_author(request.data.get("author"), ghost_user)
        if err:
            return self.error_response(err)
        author.fqid = format_fqid(author.fqid)
        author.save()

        comment, err = deserialize_comment(request.data)
        comment.fqid = format_fqid(comment.fqid)
        if err:
            return self.error_response(err)
        comment.save()

        return Response(status=status.HTTP_200_OK)

    def post_like(self, request, author):
        ghost_user = self._get_ghost_user(request)

        author, err = deserialize_author(request.data.get("author"), ghost_user)
        if err:
            return self.error_response(err)
        author.fqid = format_fqid(author.fqid)
        author.save()

        like, err = deserialize_general_like(request.data)
        if err:
            return self.error_response(err)
        like.fqid = format_fqid(like.fqid)
        like.save()

        return Response(status=status.HTTP_200_OK)

    def post(self, request, author_serial):
        from api.services import authenticate_remote_node
        if not request.user.is_authenticated and not authenticate_remote_node(request):
            return Response(
                {"detail": "Invalid username/password."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        author = get_object_or_404(Author, serial=author_serial)

        print(f"[InboxAPI] data={request.data}")

        if "type" not in request.data:
            return Response(status=status.HTTP_400_BAD_REQUEST)

        post_type = request.data.get("type", "").lower()
        print(f"[InboxAPI] post_type={post_type!r}")

        type_handlers = {
            "entry": self.post_entry,
            "follow": self.post_follow,
            "comment": self.post_comment,
            "like": self.post_like,
            "accept": self.post_accept,
            "reject": self.post_reject,
            "follow-response": self.post_follow_response,  # we just want to match with the medium-aquamarine because they are not ready to change their response body
        }

        if post_type in type_handlers:
            return type_handlers[post_type](request, author)

        print(f"[InboxAPI] unrecognized type: {post_type!r}")
        return Response(f"Unrecognized inbox item type {post_type}",
                        status=status.HTTP_400_BAD_REQUEST)


    def post_accept(self, request, author):
        from social.models import Follow
        object_data = request.data.get("object", {})
        actor_fqid = object_data.get("actor")
        object_fqid = object_data.get("object")
        
        if not actor_fqid or not object_fqid:
            return self.error_response("Missing actor or object in Accept")

        actor_fqid = format_fqid(actor_fqid)
        object_fqid = format_fqid(object_fqid)

        try:
            actor = Author.objects.get(fqid=actor_fqid)
        except Author.DoesNotExist:
            return self.error_response("Actor not found")
        try:
            target = Author.objects.get(fqid=object_fqid)
        except Author.DoesNotExist:
            return self.error_response("Target not found")

        follow = Follow.objects.filter(actor=actor, target=target).first()
        if follow:
            follow.status = "ACCEPTED"
            follow.save()
        else:
            return Response(f"{actor.fqid}, {target.fqid} follow not found.", status=status.HTTP_404_NOT_FOUND)

        return Response(status=status.HTTP_200_OK)


    def post_reject(self, request, author):
        from social.models import Follow
        object_data = request.data.get("object", {})
        actor_fqid = object_data.get("actor")
        object_fqid = object_data.get("object")
        
        if not actor_fqid or not object_fqid:
            return self.error_response("Missing actor or object in Reject")

        actor_fqid = format_fqid(actor_fqid)
        object_fqid = format_fqid(object_fqid)

        try:
            actor = Author.objects.get(fqid=actor_fqid)
            target = Author.objects.get(fqid=object_fqid)
        except Author.DoesNotExist:
            return self.error_response("Author not found")

        Follow.objects.filter(actor=actor, target=target).delete()

        return Response(status=status.HTTP_200_OK)
    
    # to match with the medium-aquamarine response body
    def post_follow_response(self, request, author):
        from social.models import Follow

        actor_fqid = request.data.get("actor")
        object_fqid = request.data.get("object")
        status_val = request.data.get("status", "").lower()

        if not actor_fqid or not object_fqid or not status_val:
            return self.error_response("Missing actor, object, or status in follow-response")

        actor_fqid = format_fqid(actor_fqid)
        object_fqid = format_fqid(object_fqid)

        def get_author_by_fqid(fqid):
            return (
                Author.objects.filter(fqid=fqid).first() or
                Author.objects.filter(fqid=fqid + "/").first()
            )

        actor = get_author_by_fqid(actor_fqid)
        if not actor:
            return self.error_response(f"Actor {actor_fqid} not found")

        target = get_author_by_fqid(object_fqid)
        if not target:
            return self.error_response(f"Target {object_fqid} not found")

        if status_val == "accept":
            follow = Follow.objects.filter(actor=actor, target=target).first()
            if follow:
                follow.status = "ACCEPTED"
                follow.save()

        elif status_val in ("reject", "delete"):
            Follow.objects.filter(actor=actor, target=target).delete()

        return Response(status=status.HTTP_200_OK)