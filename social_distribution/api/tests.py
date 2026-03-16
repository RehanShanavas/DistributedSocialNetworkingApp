"""
API Test Suite for social_distribution

Covers:
  - AuthorsAPI          GET /api/authors/
  - SingleAuthorAPI     GET/PUT /api/authors/<serial>/
  - FollowingAPI        GET /api/authors/<serial>/following
  - FollowRequestAPI    GET /api/authors/<serial>/follow_requests
  - EntryLocalAPI       GET/PUT/DELETE /api/authors/<serial>/entries/<serial>
  - EntryCreationAPI    GET/POST /api/authors/<serial>/entries/
  - CommentsAPI         GET /api/authors/<serial>/entries/<serial>/comments
  - CommentedAPI        GET /api/authors/<serial>/commented/<id>
  - CommentedPaginatedAPI GET/POST /api/authors/<serial>/commented

Run with:
    python manage.py test api
"""

import base64

from authors.models import Author
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from entries.models import Comment, Entry, Like
from rest_framework.test import APIClient
from social.models import Follow


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_user_and_author(username="alice", password="testpass123", verified=True):
    user = User.objects.create_user(username=username, password=password)
    author = Author.objects.create(
        user=user,
        display_name=username.capitalize(),
        admin_verified=verified,
    )
    return user, author


def make_entry(author, title="Test Entry", content="Hello",
               content_type="text/plain", visibility="PUBLIC"):
    return Entry.objects.create(
        author=author,
        title=title,
        content=content,
        content_type=content_type,
        visibility=visibility,
    )


def make_comment(entry, author, content="Nice post!"):
    return Comment.objects.create(entry=entry, author=author, content=content)


# ===========================================================================
# AuthorsAPI  GET /api/authors/?page=1&size=10
# ===========================================================================

class AuthorsAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.author = make_user_and_author("alice")
        self.url = reverse("api:authors")

    def test_get_authors_requires_page_and_size(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 400)

    def test_get_authors_returns_list(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url, {"page": 1, "size": 10})
        self.assertEqual(response.status_code, 200)

    def test_get_authors_pagination(self):
        for i in range(5):
            make_user_and_author(f"user{i}")
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url, {"page": 1, "size": 3})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 3)

    def test_get_authors_invalid_page_returns_400(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url, {"page": 0, "size": 10})
        self.assertEqual(response.status_code, 400)

    def test_get_authors_invalid_size_returns_400(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url, {"page": 1, "size": -1})
        self.assertEqual(response.status_code, 400)

    def test_get_authors_non_integer_returns_400(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url, {"page": "abc", "size": 10})
        self.assertEqual(response.status_code, 400)


# ===========================================================================
# SingleAuthorLocalAPI  GET/PUT /api/authors/<author_serial>/
# ===========================================================================

class SingleAuthorAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.author = make_user_and_author("alice")
        self.other_user, self.other_author = make_user_and_author("bob")
        self.url = reverse("api:single_authors_local",
                           kwargs={"author_serial": str(self.author.serial)})

    def test_get_author_returns_200(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_get_author_returns_correct_data(self):
        response = self.client.get(self.url)
        self.assertEqual(response.data["displayName"], "Alice")

    def test_get_author_contains_type_field(self):
        response = self.client.get(self.url)
        self.assertEqual(response.data["type"], "author")

    def test_get_nonexistent_author_returns_404(self):
        import uuid
        url = reverse("api:single_authors_local",
                      kwargs={"author_serial": str(uuid.uuid4())})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    def test_put_author_updates_display_name(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.put(self.url, {
            "displayName": "Alice Updated",
            "github": "",
            "profile_image": "",
            "description": "",
        })
        self.assertEqual(response.status_code, 200)
        self.author.refresh_from_db()
        self.assertEqual(self.author.display_name, "Alice Updated")

    def test_put_author_by_wrong_user_returns_403(self):
        self.client.force_authenticate(user=self.other_user)
        response = self.client.put(self.url, {
            "display_name": "Hacked",
            "github": "",
            "profile_image": "",
            "description": "",
        })
        self.assertEqual(response.status_code, 403)
        self.author.refresh_from_db()
        self.assertNotEqual(self.author.display_name, "Hacked")

    def test_put_author_unauthenticated_returns_403(self):
        response = self.client.put(self.url, {"display_name": "Hacked"})
        self.assertIn(response.status_code, [401, 403])


# ===========================================================================
# FollowingAPI  GET /api/authors/<serial>/following
# ===========================================================================

class FollowingAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")
        self.url = reverse("api:following_api",
                           kwargs={"serial": str(self.alice.serial)})

    def test_get_following_requires_authentication(self):
        response = self.client.get(self.url)
        self.assertIn(response.status_code, [401, 403])

    def test_get_following_returns_200_for_owner(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_get_following_forbidden_for_other_user(self):
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

    def test_get_following_returns_followed_authors(self):
        Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        # Response should contain bob's data
        display_names = [a["displayName"] for a in response.data]
        self.assertIn("Bob", display_names)

    def test_get_following_excludes_pending_follows(self):
        Follow.objects.create(actor=self.alice, target=self.bob, status="PENDING")
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        display_names = [a["displayName"] for a in response.data]
        self.assertNotIn("Bob", display_names)

    def test_get_following_nonexistent_author_returns_404(self):
        import uuid
        url = reverse("api:following_api",
                      kwargs={"serial": str(uuid.uuid4())})
        self.client.force_authenticate(user=self.user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)


# ===========================================================================
# FollowRequestCheckAPI  GET /api/authors/<serial>/follow_requests
# ===========================================================================

class FollowRequestAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")
        self.url = reverse("api:follow_request_check",
                           kwargs={"serial": str(self.alice.serial)})

    def test_get_follow_requests_requires_auth(self):
        response = self.client.get(self.url)
        self.assertIn(response.status_code, [401, 403])

    def test_get_follow_requests_forbidden_for_other_user(self):
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

    def test_get_follow_requests_returns_200_for_owner(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)


# ===========================================================================
# EntryLocalAPI  GET/PUT/DELETE /api/authors/<author_serial>/entries/<entry_serial>
# ===========================================================================

class EntryLocalAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")
        self.entry = make_entry(self.alice, title="Alice's Entry")

    def _url(self, author=None, entry=None):
        a = author or self.alice
        e = entry or self.entry
        return reverse("api:main_entry_api", kwargs={
            "author_serial": str(a.serial),
            "entry_serial": str(e.serial),
        })

    # -- GET --

    def test_get_public_entry_returns_200(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)

    def test_get_entry_contains_type_field(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertEqual(response.data["type"], "entry")

    def test_get_friends_entry_forbidden_for_non_friend(self):
        friends_entry = make_entry(self.alice, title="Friends Only",
                                   visibility="FRIENDS")
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(self._url(entry=friends_entry))
        self.assertEqual(response.status_code, 403)

    def test_get_friends_entry_allowed_for_owner(self):
        friends_entry = make_entry(self.alice, title="Friends Only",
                                   visibility="FRIENDS")
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url(entry=friends_entry))
        self.assertEqual(response.status_code, 200)

    def test_get_friends_entry_allowed_for_mutual_friend(self):
        Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")
        Follow.objects.create(actor=self.bob, target=self.alice, status="ACCEPTED")
        friends_entry = make_entry(self.alice, title="Friends Only",
                                   visibility="FRIENDS")
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(self._url(entry=friends_entry))
        self.assertEqual(response.status_code, 200)

    def test_get_nonexistent_entry_returns_404(self):
        import uuid
        url = reverse("api:main_entry_api", kwargs={
            "author_serial": str(self.alice.serial),
            "entry_serial": str(uuid.uuid4()),
        })
        self.client.force_authenticate(user=self.user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    # -- PUT --

    def test_put_entry_updates_title(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.put(self._url(), {
            "title": "Updated Title",
            "description": "",
            "content_type": "text/plain",
            "content": "Updated content",
            "visibility": "PUBLIC",
        })
        self.assertEqual(response.status_code, 200)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.title, "Updated Title")

    def test_put_entry_by_wrong_user_returns_403(self):
        self.client.force_authenticate(user=self.other_user)
        response = self.client.put(self._url(), {
            "title": "Hacked",
            "description": "",
            "content_type": "text/plain",
            "content": "Hacked",
            "visibility": "PUBLIC",
        })
        self.assertEqual(response.status_code, 403)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.title, "Alice's Entry")

    # -- DELETE --

    def test_delete_entry_by_owner_returns_200(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.delete(self._url())
        self.assertEqual(response.status_code, 200)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.visibility, "DELETED")

    def test_delete_entry_by_wrong_user_returns_403(self):
        self.client.force_authenticate(user=self.other_user)
        response = self.client.delete(self._url())
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Entry.objects.filter(serial=self.entry.serial).exists())

    def test_delete_entry_unauthenticated_returns_403(self):
        response = self.client.delete(self._url())
        self.assertIn(response.status_code, [401, 403])


# ===========================================================================
# EntryCreationAPI  GET/POST /api/authors/<author_serial>/entries/
# ===========================================================================

class EntryCreationAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")
        self.url = reverse("api:entry_creation_api",
                           kwargs={"author_serial": str(self.alice.serial)})

    def test_get_entries_requires_page_and_size(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 400)

    # def test_get_public_entries_anonymous(self):
    #     make_entry(self.alice, title="Public", visibility="PUBLIC")
    #     make_entry(self.alice, title="Friends", visibility="FRIENDS")
    #     response = self.client.get(self.url, {"page": 1, "size": 10})
    #     self.assertEqual(response.status_code, 200)

    # def test_get_entries_owner_sees_all(self):
    #     make_entry(self.alice, title="Public", visibility="PUBLIC")
    #     make_entry(self.alice, title="Friends Only", visibility="FRIENDS")
    #     self.client.force_authenticate(user=self.user)
    #     response = self.client.get(self.url, {"page": 1, "size": 10})
    #     self.assertEqual(response.status_code, 200)

    def test_get_entries_nonexistent_author_returns_404(self):
        import uuid
        url = reverse("api:entry_creation_api",
                      kwargs={"author_serial": str(uuid.uuid4())})
        response = self.client.get(url, {"page": 1, "size": 10})
        self.assertEqual(response.status_code, 404)

    def test_get_entries_invalid_page_returns_400(self):
        response = self.client.get(self.url, {"page": 0, "size": 10})
        self.assertEqual(response.status_code, 400)


# ===========================================================================
# CommentsAPI  GET /api/authors/<author_serial>/entries/<entry_serial>/comments
# ===========================================================================

class CommentsAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")
        self.entry = make_entry(self.alice, visibility="PUBLIC")
        self.comment = make_comment(self.entry, self.bob)

    def _url(self, entry=None):
        e = entry or self.entry
        return reverse("api:get_entry_comments", kwargs={
            "author_serial": str(self.alice.serial),
            "entry_serial": str(e.serial),
        })

    def test_get_comments_returns_200(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)

    def test_get_comments_nonexistent_entry_returns_404(self):
        import uuid
        url = reverse("api:get_entry_comments", kwargs={
            "author_serial": str(self.alice.serial),
            "entry_serial": str(uuid.uuid4()),
        })
        self.client.force_authenticate(user=self.user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    def test_get_comments_on_friends_entry_forbidden_for_non_friend(self):
        friends_entry = make_entry(self.alice, visibility="FRIENDS")
        make_comment(friends_entry, self.alice, "secret")
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(self._url(entry=friends_entry))
        self.assertEqual(response.status_code, 403)

    def test_get_comments_on_friends_entry_allowed_for_mutual_friend(self):
        Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")
        Follow.objects.create(actor=self.bob, target=self.alice, status="ACCEPTED")
        friends_entry = make_entry(self.alice, visibility="FRIENDS")
        make_comment(friends_entry, self.alice, "friend comment")
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(self._url(entry=friends_entry))
        self.assertEqual(response.status_code, 200)

    def test_get_comments_response_contains_type_comments(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertEqual(response.data["type"], "comments")


# ===========================================================================
# CommentedPaginatedAPI  GET/POST /api/authors/<author_serial>/commented
# ===========================================================================

class CommentedPaginatedAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")
        self.entry = make_entry(self.alice)
        self.url = reverse("api:get_author_comments",
                           kwargs={"author_serial": str(self.alice.serial)})

    def test_get_requires_page_and_size(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 400)

    def test_get_returns_200_with_params(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url, {"page": 1, "size": 10})
        self.assertEqual(response.status_code, 200)

    def test_get_nonexistent_author_returns_404(self):
        import uuid
        url = reverse("api:get_author_comments",
                      kwargs={"author_serial": str(uuid.uuid4())})
        self.client.force_authenticate(user=self.user)
        response = self.client.get(url, {"page": 1, "size": 10})
        self.assertEqual(response.status_code, 404)

    def test_post_comment_by_owner_returns_200(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.post(self.url, {
            "type": "comment",
            "entry": self.entry.fqid,
            "content": "My own comment",
        })
        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            Comment.objects.filter(author=self.alice, entry=self.entry).exists()
        )

    def test_post_comment_wrong_user_returns_403(self):
        self.client.force_authenticate(user=self.other_user)
        response = self.client.post(self.url, {
            "type": "comment",
            "entry": self.entry.fqid,
            "content": "Sneaky comment",
        })
        self.assertEqual(response.status_code, 403)

    def test_post_comment_missing_type_returns_400(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.post(self.url, {
            "entry": self.entry.fqid,
            "content": "No type field",
        })
        self.assertEqual(response.status_code, 400)

    def test_post_comment_wrong_type_returns_400(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.post(self.url, {
            "type": "like",
            "entry": self.entry.fqid,
            "content": "Wrong type",
        })
        self.assertEqual(response.status_code, 400)

    def test_post_comment_invalid_entry_fqid_returns_400(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.post(self.url, {
            "type": "comment",
            "entry": "http://invalid/fqid/doesnotexist",
            "content": "Bad fqid",
        })
        self.assertEqual(response.status_code, 400)


# ===========================================================================
# CommentedAPI  GET /api/authors/<author_serial>/commented/<comment_serial>
# ===========================================================================

class CommentedAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")
        self.entry = make_entry(self.alice)
        self.comment = make_comment(self.entry, self.alice, "Hello!")

    def _url(self, author=None, comment=None):
        a = author or self.alice
        c = comment or self.comment
        # c.id → c.serial
        return reverse("api:get_comment_by_serials", kwargs={
            "author_serial": str(a.serial),
            "comment_serial": str(c.serial),
        })

    def test_get_comment_returns_200(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)

    def test_get_comment_contains_type_field(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertEqual(response.data["type"], "comment")

    def test_get_comment_nonexistent_returns_404(self):
        import uuid
        # 99999 → uuid.uuid4()
        url = reverse("api:get_comment_by_serials", kwargs={
            "author_serial": str(self.alice.serial),
            "comment_serial": str(uuid.uuid4()),
        })
        self.client.force_authenticate(user=self.user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    def test_get_comment_on_friends_entry_forbidden_for_non_friend(self):
        friends_entry = make_entry(self.alice, visibility="FRIENDS")
        comment = make_comment(friends_entry, self.alice, "secret")
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(self._url(comment=comment))
        self.assertEqual(response.status_code, 403)

    def test_get_comment_on_friends_entry_allowed_for_mutual_friend(self):
        Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")
        Follow.objects.create(actor=self.bob, target=self.alice, status="ACCEPTED")
        friends_entry = make_entry(self.alice, visibility="FRIENDS")
        comment = make_comment(friends_entry, self.alice, "friend secret")
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(self._url(comment=comment))
        self.assertEqual(response.status_code, 200)


# ===========================================================================
# ImageAPI  GET /api/authors/<author_serial>/entries/<entry_serial>/image
# ===========================================================================

class ImageAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")

        # Minimal valid 1x1 PNG as base64
        self.valid_b64 = (
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
            "YPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
        )
        self.image_entry = make_entry(
            self.alice,
            content_type="image/png;base64",
            content=self.valid_b64,
            visibility="PUBLIC",
        )

    def _url(self, entry=None):
        e = entry or self.image_entry
        return reverse("api:get_image", kwargs={
            "author_serial": str(self.alice.serial),
            "entry_serial": str(e.serial),
        })

    def test_get_image_returns_200(self):
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)

    def test_get_image_returns_binary_content(self):
        response = self.client.get(self._url())
        self.assertIsInstance(response.content, bytes)

    def test_get_non_image_entry_returns_404(self):
        text_entry = make_entry(self.alice, content_type="text/plain",
                                content="Hello", visibility="PUBLIC")
        response = self.client.get(self._url(entry=text_entry))
        self.assertEqual(response.status_code, 404)

    def test_get_friends_image_forbidden_for_non_friend(self):
        friends_image = make_entry(
            self.alice,
            content_type="image/png;base64",
            content=self.valid_b64,
            visibility="FRIENDS",
        )
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(self._url(entry=friends_image))
        self.assertEqual(response.status_code, 403)

    def test_get_nonexistent_entry_returns_404(self):
        import uuid
        url = reverse("api:get_image", kwargs={
            "author_serial": str(self.alice.serial),
            "entry_serial": str(uuid.uuid4()),
        })
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)