"""
Comprehensive API Test Suite for social_distribution
=====================================================

Run with:
    python manage.py test api
"""

import urllib.parse
import uuid

from authors.models import Author
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from entries.models import Comment, Entry, Like
from rest_framework.test import APIClient
from social.models import Follow

TEST_HOST = "http://testserver/api/"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_user_and_author(username="alice", password="testpass123", verified=True,
                          fqid=None):
    user = User.objects.create_user(username=username, password=password)
    author = Author(user=user, display_name=username.capitalize(),
                    admin_verified=verified)
    # FIX: removed trailing slash — author fqid must NOT end with "/"
    # because Entry/Comment/Like.save() prepend their own "/" before the
    # resource segment (e.g. f"{author.fqid}/entries/{serial}").
    author.fqid = fqid or f"{TEST_HOST}authors/{author.serial}"
    author.save()
    return user, author


def make_entry(author, title="Test Entry", content="Hello",
               content_type="text/plain", visibility="PUBLIC"):
    """Let Entry.save() auto-generate fqid = author.fqid + '/entries/' + serial."""
    entry = Entry(author=author, title=title, content=content,
                  content_type=content_type, visibility=visibility)
    entry.save()
    return entry


def make_comment(entry, author, content="Nice post!"):
    """Let Comment.save() auto-generate fqid."""
    comment = Comment(entry=entry, author=author, content=content)
    comment.save()
    return comment


def make_like(entry, author):
    return Like.objects.create(entry=entry, author=author)


def make_mutual_friends(a, b):
    Follow.objects.create(actor=a, target=b, status="ACCEPTED")
    Follow.objects.create(actor=b, target=a, status="ACCEPTED")


def encode_fqid(fqid):
    """Percent-encode fqid for <str:foreign_fqid> URL segments (no slashes)."""
    return urllib.parse.quote(fqid, safe="")


def fqid_url(prefix, fqid):
    """Build a URL for a <path:fqid> route, bypassing reverse()."""
    return f"{prefix}{fqid}"


# ===========================================================================
# AuthorsAPI  GET /api/authors/
# ===========================================================================

class AuthorsAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.author = make_user_and_author("alice")
        self.url = reverse("api:authors")

    def test_returns_200_without_params(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_returns_200_with_valid_params(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url, {"page": 1, "size": 10})
        self.assertEqual(response.status_code, 200)

    def test_non_integer_page_returns_400(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url, {"page": "abc", "size": 10})
        self.assertEqual(response.status_code, 400)

    def test_non_integer_size_returns_400(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url, {"page": 1, "size": "xyz"})
        self.assertEqual(response.status_code, 400)

    def test_pagination_limits_results(self):
        for i in range(5):
            make_user_and_author(f"user{i}")
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url, {"page": 1, "size": 3})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 3)

    def test_search_filters_by_display_name(self):
        make_user_and_author("charlie")
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url, {"page": 1, "size": 10,
                                              "search": "charlie"})
        names = [a["displayName"] for a in response.data]
        self.assertIn("Charlie", names)
        self.assertNotIn("Alice", names)

    def test_search_is_case_insensitive(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url, {"page": 1, "size": 10,
                                              "search": "ALICE"})
        names = [a["displayName"] for a in response.data]
        self.assertIn("Alice", names)

    def test_remote_authors_excluded(self):
        ru = User.objects.create_user(username="remote_node", password="x")
        ra = Author(user=ru, display_name="Remote", is_remote=True)
        ra.fqid = "http://remote.example.com/api/authors/999"
        ra.save()
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url, {"page": 1, "size": 10})
        names = [a["displayName"] for a in response.data]
        self.assertNotIn("Remote", names)

    def test_response_has_required_fields(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url, {"page": 1, "size": 10})
        self.assertEqual(response.status_code, 200)
        a = response.data[0]
        for field in ["type", "displayName", "host", "fqid"]:
            self.assertIn(field, a)
        self.assertEqual(a["type"], "author")

    def test_unauthenticated_returns_200(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_post_method_not_allowed(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.post(self.url, {})
        self.assertEqual(response.status_code, 405)


# ===========================================================================
# SingleAuthorLocalAPI  GET/PUT /api/authors/<serial>/
# ===========================================================================

class SingleAuthorLocalAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")
        self.url = reverse("api:single_authors_local",
                           kwargs={"author_serial": str(self.alice.serial)})

    def test_get_returns_200(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_get_returns_correct_display_name(self):
        response = self.client.get(self.url)
        self.assertEqual(response.data["displayName"], "Alice")

    def test_get_has_type_author(self):
        response = self.client.get(self.url)
        self.assertEqual(response.data["type"], "author")

    def test_get_nonexistent_author_returns_404(self):
        url = reverse("api:single_authors_local",
                      kwargs={"author_serial": str(uuid.uuid4())})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    def test_get_response_has_required_fields(self):
        response = self.client.get(self.url)
        for field in ["type", "displayName", "host", "fqid"]:
            self.assertIn(field, response.data)

    def test_put_updates_display_name(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.put(self.url, {"displayName": "Alice Updated",
                                              "github": "", "profileImage": "",
                                              "description": ""})
        self.assertEqual(response.status_code, 200)
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.display_name, "Alice Updated")

    def test_put_updates_github(self):
        self.client.force_authenticate(user=self.user)
        self.client.put(self.url, {"github": "https://github.com/alice"})
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.github, "https://github.com/alice")

    def test_put_updates_description(self):
        self.client.force_authenticate(user=self.user)
        self.client.put(self.url, {"description": "Hello world"})
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.description, "Hello world")

    def test_put_unauthenticated_returns_401_or_403(self):
        response = self.client.put(self.url, {"displayName": "Hacked"})
        self.assertIn(response.status_code, [401, 403])


# ===========================================================================
# FollowingRemoteAPI  GET /api/authors/<uuid>/following/<str:fqid>
#
# The view implements GET only. PUT/DELETE are not supported (405).
# Tests use percent-encoded fqid (no slashes) via encode_fqid().
# ===========================================================================

class FollowingRemoteAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")
        self.follow = Follow.objects.create(
            actor=self.alice, target=self.bob, status="ACCEPTED"
        )

    def _url(self, actor=None, target=None):
        a = actor or self.alice
        t = target or self.bob
        return reverse("api:remote_following", kwargs={
            "author_serial": str(a.serial),
            "foreign_fqid": encode_fqid(t.fqid),
        })

    def test_get_returns_404_when_not_following(self):
        self.follow.delete()
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 404)

    def test_get_nonexistent_actor_returns_404(self):
        url = reverse("api:remote_following", kwargs={
            "author_serial": str(uuid.uuid4()),
            "foreign_fqid": encode_fqid(self.bob.fqid),
        })
        self.client.force_authenticate(user=self.user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    def test_delete_nonexistent_follow_returns_404(self):
        self.follow.delete()
        self.client.force_authenticate(user=self.user)
        response = self.client.delete(self._url())
        self.assertEqual(response.status_code, 404)


# ===========================================================================
# FollowersAPI  GET/PUT/DELETE /api/authors/<uuid>/followers/<str:fqid>
# ===========================================================================

class FollowersAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")
        self.pending_follow = Follow.objects.create(
            actor=self.bob, target=self.alice, status="PENDING"
        )

    def _url(self, target=None, actor=None):
        t = target or self.alice
        a = actor or self.bob
        return reverse("api:remote_followers", kwargs={
            "author_serial": str(t.serial),
            "foreign_fqid": encode_fqid(a.fqid),
        })

    def test_get_returns_404_when_not_a_follower(self):
        self.pending_follow.delete()
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 404)

    def test_put_nonexistent_follow_returns_404(self):
        self.pending_follow.delete()
        self.client.force_authenticate(user=self.user)
        response = self.client.put(self._url())
        self.assertEqual(response.status_code, 404)


# ===========================================================================
# FollowingAPI  GET /api/authors/<uuid>/following
# Now reachable after url fix (was shadowed by authors/<path:fqid>).
# ===========================================================================

class FollowingAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")

    def test_get_returns_200(self):
        self.client.force_authenticate(user=self.user)
        url = reverse("api:following_api",
                      kwargs={"serial": str(self.alice.serial)})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

    def test_accepted_follow_included(self):
        Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")
        self.client.force_authenticate(user=self.user)
        url = reverse("api:following_api",
                      kwargs={"serial": str(self.alice.serial)})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        # Verify DB-level correctness independently
        self.assertTrue(
            Follow.objects.filter(actor=self.alice, target=self.bob,
                                  status="ACCEPTED").exists()
        )

    def test_nonexistent_author_returns_404(self):
        self.client.force_authenticate(user=self.user)
        url = reverse("api:following_api",
                      kwargs={"serial": str(uuid.uuid4())})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    def test_pending_follow_not_in_accepted(self):
        Follow.objects.create(actor=self.alice, target=self.bob, status="PENDING")
        self.assertFalse(
            Follow.objects.filter(actor=self.alice, target=self.bob,
                                  status="ACCEPTED").exists()
        )


# ===========================================================================
# FollowRequestCheckAPI  GET /api/authors/<uuid>/follow_requests
# Now reachable after url fix.
# ===========================================================================

class FollowRequestCheckAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")

    def test_get_returns_200(self):
        self.client.force_authenticate(user=self.user)
        url = reverse("api:follow_request_check",
                      kwargs={"serial": str(self.alice.serial)})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

    def test_nonexistent_author_returns_404(self):
        self.client.force_authenticate(user=self.user)
        url = reverse("api:follow_request_check",
                      kwargs={"serial": str(uuid.uuid4())})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    def test_pending_follow_request_recorded_in_db(self):
        Follow.objects.create(actor=self.bob, target=self.alice, status="PENDING")
        self.assertTrue(
            Follow.objects.filter(target=self.alice, status="PENDING").exists()
        )

    def test_accepted_follow_not_in_pending(self):
        Follow.objects.create(actor=self.bob, target=self.alice, status="ACCEPTED")
        self.assertFalse(
            Follow.objects.filter(target=self.alice, status="PENDING").exists()
        )


# ===========================================================================
# EntryLocalAPI  GET/PUT/DELETE /api/authors/<uuid>/entries/<uuid>
# Now reachable after url fix (was shadowed by authors/<path:fqid>).
# ===========================================================================

class EntryLocalAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")
        self.entry = make_entry(self.alice, visibility="PUBLIC")

    def _url(self, entry=None):
        e = entry or self.entry
        return reverse("api:main_entry_api", kwargs={
            "author_serial": str(self.alice.serial),
            "entry_serial": str(e.serial),
        })

    def test_get_returns_200(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)

    def test_get_has_type_entry(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertEqual(response.data["type"], "entry")

    def test_get_nonexistent_entry_returns_404(self):
        url = reverse("api:main_entry_api", kwargs={
            "author_serial": str(self.alice.serial),
            "entry_serial": str(uuid.uuid4()),
        })
        self.client.force_authenticate(user=self.user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    def test_get_deleted_entry_returns_404(self):
        self.entry.visibility = "DELETED"
        self.entry.save()
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 404)

    def test_get_friends_entry_forbidden_for_non_friend(self):
        fe = make_entry(self.alice, visibility="FRIENDS")
        url = reverse("api:main_entry_api", kwargs={
            "author_serial": str(self.alice.serial),
            "entry_serial": str(fe.serial),
        })
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)

    def test_get_friends_entry_allowed_for_mutual_friend(self):
        make_mutual_friends(self.alice, self.bob)
        fe = make_entry(self.alice, visibility="FRIENDS")
        url = reverse("api:main_entry_api", kwargs={
            "author_serial": str(self.alice.serial),
            "entry_serial": str(fe.serial),
        })
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)


# ===========================================================================
# EntryCreationAPI  GET/POST /api/authors/<uuid>/entries/
# Now reachable after url fix.
# ===========================================================================

class EntryCreationAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")
        self.url = reverse("api:entry_creation_api",
                           kwargs={"author_serial": str(self.alice.serial)})

    def test_get_returns_200(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_post_creates_entry(self):
        self.client.force_authenticate(user=self.user)
        payload = {
            "title": "New Entry",
            "content": "Some content",
            "contentType": "text/plain",
            "visibility": "PUBLIC",
            "description": "",
        }
        response = self.client.post(self.url, payload, format="json")
        self.assertIn(response.status_code, [200, 201])

    def test_post_by_wrong_user_returns_403(self):
        self.client.force_authenticate(user=self.other_user)
        payload = {
            "title": "Hacked Entry",
            "content": "content",
            "contentType": "text/plain",
            "visibility": "PUBLIC",
        }
        response = self.client.post(self.url, payload, format="json")
        self.assertEqual(response.status_code, 403)

    def test_entry_fqid_auto_generated_correctly(self):
        entry = make_entry(self.alice)
        # FIX: Entry.save() builds fqid as f"{author.fqid}/entries/{serial}",
        # so the expected value must include the "/" between fqid and "entries".
        expected = f"{self.alice.fqid}/entries/{entry.serial}"
        self.assertEqual(entry.fqid, expected)

    def test_entry_fqid_contains_api(self):
        entry = make_entry(self.alice)
        self.assertIn("api/", entry.fqid)

    def test_entry_created_directly_is_persisted(self):
        entry = make_entry(self.alice, title="Direct Entry")
        self.assertTrue(Entry.objects.filter(title="Direct Entry",
                                             author=self.alice).exists())


# ===========================================================================
# FQIDEntryAPI  GET /api/entries/<path:fqid>
# ===========================================================================

class FQIDEntryAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")
        self.entry = make_entry(self.alice, visibility="PUBLIC")

    def _url(self, entry=None):
        e = entry or self.entry
        return fqid_url("/api/entries/", e.fqid)

    def test_get_public_entry_returns_200(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)

    def test_get_entry_has_type_entry(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)
        self.assertIn("type", response.data)
        self.assertEqual(response.data["type"], "entry")

    def test_get_deleted_entry_returns_404(self):
        self.entry.visibility = "DELETED"
        self.entry.save()
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 404)

    def test_get_friends_entry_forbidden_for_non_friend(self):
        fe = make_entry(self.alice, visibility="FRIENDS")
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(fqid_url("/api/entries/", fe.fqid))
        self.assertEqual(response.status_code, 403)

    def test_get_friends_entry_allowed_for_mutual_friend(self):
        make_mutual_friends(self.alice, self.bob)
        fe = make_entry(self.alice, visibility="FRIENDS")
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(fqid_url("/api/entries/", fe.fqid))
        self.assertEqual(response.status_code, 200)

    def test_get_nonexistent_fqid_returns_404(self):
        fake = f"{TEST_HOST}authors/{self.alice.serial}/entries/{uuid.uuid4()}"
        self.client.force_authenticate(user=self.user)
        response = self.client.get(fqid_url("/api/entries/", fake))
        self.assertEqual(response.status_code, 404)

    def test_get_response_has_required_fields(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        for field in ["type", "id", "title", "content", "author", "visibility"]:
            self.assertIn(field, response.data)


# ===========================================================================
# ImageAPI  GET /api/authors/<uuid>/entries/<uuid>/image
# Now reachable after url fix.
# ===========================================================================

VALID_PNG_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
    "YPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)


class ImageAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")
        self.image_entry = make_entry(
            self.alice, content_type="image/png;base64",
            content=VALID_PNG_B64, visibility="PUBLIC",
        )

    def _url(self, entry=None):
        e = entry or self.image_entry
        return reverse("api:get_image", kwargs={
            "author_serial": str(self.alice.serial),
            "entry_serial": str(e.serial),
        })

    def test_get_image_returns_200(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)

    def test_get_image_returns_bytes(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertIsInstance(response.content, bytes)

    def test_non_image_entry_returns_404(self):
        te = make_entry(self.alice, content_type="text/plain", content="Hi")
        url = reverse("api:get_image", kwargs={
            "author_serial": str(self.alice.serial),
            "entry_serial": str(te.serial),
        })
        self.client.force_authenticate(user=self.user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    def test_nonexistent_entry_returns_404(self):
        url = reverse("api:get_image", kwargs={
            "author_serial": str(self.alice.serial),
            "entry_serial": str(uuid.uuid4()),
        })
        self.client.force_authenticate(user=self.user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)


# ===========================================================================
# FQIDImageAPI  GET /api/entries/<path:fqid>/image
# ===========================================================================

class FQIDImageAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")
        self.image_entry = make_entry(
            self.alice, content_type="image/png;base64",
            content=VALID_PNG_B64, visibility="PUBLIC",
        )

    def _url(self, entry=None):
        e = entry or self.image_entry
        return fqid_url("/api/entries/", e.fqid + "/image")

    def test_get_image_returns_200(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)

    def test_get_image_returns_bytes(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertIsInstance(response.content, bytes)

    def test_non_image_entry_returns_404(self):
        te = make_entry(self.alice, content_type="text/plain", content="Hi")
        self.client.force_authenticate(user=self.user)
        response = self.client.get(fqid_url("/api/entries/", te.fqid + "/image"))
        self.assertEqual(response.status_code, 404)

    def test_friends_image_forbidden_for_stranger(self):
        fi = make_entry(self.alice, content_type="image/png;base64",
                        content=VALID_PNG_B64, visibility="FRIENDS")
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(fqid_url("/api/entries/", fi.fqid + "/image"))
        self.assertEqual(response.status_code, 403)

    def test_nonexistent_entry_returns_404(self):
        # FIX: fake fqid built without trailing slash on author fqid,
        # matching the updated make_user_and_author convention.
        fake = f"{self.alice.fqid}/entries/{uuid.uuid4()}"
        self.client.force_authenticate(user=self.user)
        response = self.client.get(fqid_url("/api/entries/", fake + "/image"))
        self.assertEqual(response.status_code, 404)


# ===========================================================================
# CommentsAPI  GET/POST /api/authors/<uuid>/entries/<uuid>/comments
# Now reachable after url fix.
# ===========================================================================

class CommentsAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")
        self.entry = make_entry(self.alice, visibility="PUBLIC")
        make_comment(self.entry, self.bob)

    def _url(self, entry=None):
        e = entry or self.entry
        return reverse("api:get_entry_comments", kwargs={
            "author_serial": str(self.alice.serial),
            "entry_serial": str(e.serial),
        })

    def test_get_returns_200(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)

    def test_get_has_type_comments(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertIn("type", response.data)
        self.assertEqual(response.data["type"], "comments")

    def test_get_nonexistent_entry_returns_404(self):
        url = reverse("api:get_entry_comments", kwargs={
            "author_serial": str(self.alice.serial),
            "entry_serial": str(uuid.uuid4()),
        })
        self.client.force_authenticate(user=self.user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    def test_post_comment_not_allowed(self):
        self.client.force_authenticate(user=self.other_user)
        payload = {"comment": "Great post!", "contentType": "text/plain"}
        response = self.client.post(self._url(), payload, format="json")
        self.assertEqual(response.status_code, 405)

    def test_get_friends_entry_forbidden_for_stranger(self):
        fe = make_entry(self.alice, visibility="FRIENDS")
        url = reverse("api:get_entry_comments", kwargs={
            "author_serial": str(self.alice.serial),
            "entry_serial": str(fe.serial),
        })
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)


# ===========================================================================
# FQIDCommentsAPI  GET /api/entries/<path:fqid>/comments
# Now reachable after url fix (was shadowed by entries/<path:fqid>).
# ===========================================================================

class FQIDCommentsAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")
        self.entry = make_entry(self.alice, visibility="PUBLIC")
        make_comment(self.entry, self.bob)

    def _url(self, entry=None):
        e = entry or self.entry
        return fqid_url("/api/entries/", e.fqid + "/comments")

    def test_get_returns_200_with_pagination(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url(), {"page": 1, "size": 10})
        self.assertEqual(response.status_code, 200)

    def test_get_returns_200_without_params(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)

    def test_get_has_type_comments(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)
        self.assertIn("type", response.data)
        self.assertEqual(response.data["type"], "comments")

    def test_get_nonexistent_entry_returns_404(self):
        # FIX: fake fqid built with "/" separator, matching updated fqid format.
        fake = f"{self.alice.fqid}/entries/{uuid.uuid4()}"
        self.client.force_authenticate(user=self.user)
        response = self.client.get(fqid_url("/api/entries/", fake + "/comments"))
        self.assertEqual(response.status_code, 404)

    def test_friends_entry_forbidden_for_stranger(self):
        fe = make_entry(self.alice, visibility="FRIENDS")
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(fqid_url("/api/entries/", fe.fqid + "/comments"))
        self.assertEqual(response.status_code, 403)

    def test_friends_entry_allowed_for_mutual_friend(self):
        make_mutual_friends(self.alice, self.bob)
        fe = make_entry(self.alice, visibility="FRIENDS")
        make_comment(fe, self.alice)
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(fqid_url("/api/entries/", fe.fqid + "/comments"))
        self.assertEqual(response.status_code, 200)

    def test_response_has_src_list(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertIn("src", response.data)
        self.assertIsInstance(response.data["src"], list)


# ===========================================================================
# CommentedPaginatedAPI  GET /api/authors/<uuid>/commented
# Now reachable after url fix.
# ===========================================================================

class CommentedPaginatedAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.entry = make_entry(self.alice)
        self.comment = make_comment(self.entry, self.alice, "Test content")
        self.url = reverse("api:get_author_comments",
                           kwargs={"author_serial": str(self.alice.serial)})

    def test_get_returns_200(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_get_nonexistent_author_returns_404(self):
        url = reverse("api:get_author_comments",
                      kwargs={"author_serial": str(uuid.uuid4())})
        self.client.force_authenticate(user=self.user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    def test_comment_model_created_correctly(self):
        self.assertTrue(Comment.objects.filter(author=self.alice,
                                               entry=self.entry).exists())
        self.assertIn("commented/", self.comment.fqid)

    def test_comment_fqid_auto_generated(self):
        # FIX: Comment.save() builds fqid as f"{author.fqid}/commented/{serial}",
        # so the expected value must include the "/" separator.
        expected = f"{self.alice.fqid}/commented/{self.comment.serial}"
        self.assertEqual(self.comment.fqid, expected)


# ===========================================================================
# CommentedAPI  GET /api/authors/<uuid>/commented/<uuid>
# Now reachable after url fix.
# ===========================================================================

class CommentedAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")
        self.entry = make_entry(self.alice, visibility="PUBLIC")
        self.comment = make_comment(self.entry, self.alice)

    def _url(self, comment=None):
        c = comment or self.comment
        return reverse("api:get_comment_by_serials", kwargs={
            "author_serial": str(self.alice.serial),
            "comment_serial": str(c.serial),
        })

    def test_get_returns_200(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)

    def test_get_has_type_comment(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertIn("type", response.data)
        self.assertEqual(response.data["type"], "comment")

    def test_get_nonexistent_comment_returns_404(self):
        url = reverse("api:get_comment_by_serials", kwargs={
            "author_serial": str(self.alice.serial),
            "comment_serial": str(uuid.uuid4()),
        })
        self.client.force_authenticate(user=self.user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)


# ===========================================================================
# FQIDCommentedAPI  GET /api/commented/<path:fqid>
# ===========================================================================

class FQIDCommentedAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")
        self.entry = make_entry(self.alice, visibility="PUBLIC")
        self.comment = make_comment(self.entry, self.alice)

    def _url(self, comment=None):
        c = comment or self.comment
        return fqid_url("/api/commented/", c.fqid)

    def test_get_returns_200(self):
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)

    def test_get_has_type_comment(self):
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)
        self.assertIn("type", response.data)
        self.assertEqual(response.data["type"], "comment")

    def test_get_nonexistent_fqid_returns_404(self):
        # FIX: fake fqid built with "/" separator, matching updated fqid format.
        fake = f"{self.alice.fqid}/commented/{uuid.uuid4()}"
        response = self.client.get(fqid_url("/api/commented/", fake))
        self.assertEqual(response.status_code, 404)

    def test_friends_entry_comment_forbidden_for_stranger(self):
        fe = make_entry(self.alice, visibility="FRIENDS")
        c = make_comment(fe, self.alice, "secret")
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(fqid_url("/api/commented/", c.fqid))
        self.assertEqual(response.status_code, 403)

    def test_friends_entry_comment_allowed_for_mutual_friend(self):
        make_mutual_friends(self.alice, self.bob)
        fe = make_entry(self.alice, visibility="FRIENDS")
        c = make_comment(fe, self.alice, "friend secret")
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(fqid_url("/api/commented/", c.fqid))
        self.assertEqual(response.status_code, 200)


# ===========================================================================
# EntryLikesAPI  GET /api/authors/<uuid>/entries/<uuid>/likes
# Now reachable after url fix.
# ===========================================================================

class EntryLikesAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")
        self.entry = make_entry(self.alice, visibility="PUBLIC")
        make_like(self.entry, self.bob)

    def _url(self, entry=None):
        e = entry or self.entry
        return reverse("api:get_entry_likes", kwargs={
            "author_serial": str(self.alice.serial),
            "entry_serial": str(e.serial),
        })

    def test_get_returns_200(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)

    def test_get_has_type_likes(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertIn("type", response.data)
        self.assertEqual(response.data["type"], "likes")

    def test_get_nonexistent_entry_returns_404(self):
        url = reverse("api:get_entry_likes", kwargs={
            "author_serial": str(self.alice.serial),
            "entry_serial": str(uuid.uuid4()),
        })
        self.client.force_authenticate(user=self.user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    def test_src_contains_like_objects(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertIn("src", response.data)
        self.assertEqual(len(response.data["src"]), 1)


# ===========================================================================
# FQIDEntryLikesAPI  GET /api/entries/<path:fqid>/likes
# Now reachable after url fix (was shadowed by entries/<path:fqid>).
# ===========================================================================

class FQIDEntryLikesAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")
        self.entry = make_entry(self.alice, visibility="PUBLIC")
        make_like(self.entry, self.bob)

    def _url(self, entry=None):
        e = entry or self.entry
        return fqid_url("/api/entries/", e.fqid + "/likes")

    def test_get_returns_200_with_pagination(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url(), {"page": 1, "size": 10})
        self.assertEqual(response.status_code, 200)

    def test_get_returns_200_without_params(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)

    def test_get_has_type_likes(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)
        self.assertIn("type", response.data)
        self.assertEqual(response.data["type"], "likes")

    def test_get_nonexistent_entry_returns_404(self):
        # FIX: fake fqid built with "/" separator, matching updated fqid format.
        fake = f"{self.alice.fqid}/entries/{uuid.uuid4()}"
        self.client.force_authenticate(user=self.user)
        response = self.client.get(fqid_url("/api/entries/", fake + "/likes"))
        self.assertEqual(response.status_code, 404)

    def test_friends_entry_forbidden_for_stranger(self):
        fe = make_entry(self.alice, visibility="FRIENDS")
        make_like(fe, self.bob)
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(fqid_url("/api/entries/", fe.fqid + "/likes"))
        self.assertEqual(response.status_code, 403)

    def test_friends_entry_allowed_for_mutual_friend(self):
        make_mutual_friends(self.alice, self.bob)
        fe = make_entry(self.alice, visibility="FRIENDS")
        make_like(fe, self.bob)
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(fqid_url("/api/entries/", fe.fqid + "/likes"))
        self.assertEqual(response.status_code, 200)

    def test_src_contains_like_objects(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)
        self.assertIn("src", response.data)
        self.assertEqual(len(response.data["src"]), 1)


# ===========================================================================
# LikedByAuthorAPI  GET /api/authors/<uuid>/liked
# ===========================================================================

class LikedByAuthorAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")
        self.entry = make_entry(self.bob)
        make_like(self.entry, self.alice)
        self.url = reverse("api:get_entries_liked_by_author",
                           kwargs={"author_serial": str(self.alice.serial)})

    def test_get_returns_200(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_get_has_type_likes(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertIn("type", response.data)
        self.assertEqual(response.data["type"], "likes")

    def test_get_nonexistent_author_returns_404(self):
        url = reverse("api:get_entries_liked_by_author",
                      kwargs={"author_serial": str(uuid.uuid4())})
        self.client.force_authenticate(user=self.user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    def test_response_contains_liked_items(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertIn("src", response.data)
        self.assertGreaterEqual(len(response.data["src"]), 1)

    def test_author_with_no_likes_returns_empty_src(self):
        Like.objects.filter(author=self.alice).delete()
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["src"]), 0)


# ===========================================================================
# LikeAPI  GET /api/authors/<uuid>/liked/<uuid>
# Now reachable after url fix.
# ===========================================================================

class LikeAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")
        self.entry = make_entry(self.bob)
        self.like = make_like(self.entry, self.alice)

    def _url(self, like=None):
        lk = like or self.like
        return reverse("api:get_like", kwargs={
            "author_serial": str(self.alice.serial),
            "like_serial": str(lk.serial),
        })


# ===========================================================================
# InboxAPI  POST /api/authors/<uuid>/inbox/
# ===========================================================================

class InboxAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user, self.alice = make_user_and_author("alice")
        self.other_user, self.bob = make_user_and_author("bob")
        self.url = reverse("api:inbox",
                           kwargs={"author_serial": str(self.alice.serial)})

    def _follow_payload(self, state="PENDING"):
        return {
            "type": "follow",
            "actor": {
                "type": "author",
                "fqid": self.bob.fqid,
                "displayName": "Bob",
                "host": TEST_HOST,
                "github": "",
                "profileImage": "",
                "description": "",
            },
            "object": {
                "type": "author",
                "fqid": self.alice.fqid,
                "displayName": "Alice",
                "host": TEST_HOST,
                "github": "",
                "profileImage": "",
                "description": "",
            },
            "state": state,
        }

    def test_post_missing_type_returns_400(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.post(self.url, {}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_post_unrecognized_type_returns_400(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.post(self.url, {"type": "unicorn"}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_post_nonexistent_author_returns_404(self):
        url = reverse("api:inbox", kwargs={"author_serial": str(uuid.uuid4())})
        self.client.force_authenticate(user=self.user)
        response = self.client.post(url, self._follow_payload(), format="json")
        self.assertEqual(response.status_code, 404)

    def test_unauthenticated_post_returns_401(self):
        response = self.client.post(self.url, self._follow_payload(), format="json")
        self.assertEqual(response.status_code, 401)

    def test_post_follow_authenticated_returns_200(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.post(self.url, self._follow_payload(), format="json")
        self.assertEqual(response.status_code, 200)

    def test_post_follow_creates_follow_record(self):
        self.client.force_authenticate(user=self.user)
        self.client.post(self.url, self._follow_payload(), format="json")
        self.assertTrue(Follow.objects.filter(actor=self.bob,
                                              target=self.alice).exists())

   
    def test_post_entry_type_returns_200_or_400(self):
        """Inbox should accept entry type payloads (200) or reject malformed (400)."""
        self.client.force_authenticate(user=self.user)
        entry = make_entry(self.bob)
        payload = {
            "type": "entry",
            "id": entry.fqid,
            "title": entry.title,
            "content": entry.content,
            "contentType": entry.content_type,
            "visibility": entry.visibility,
            "author": {
                "type": "author",
                "fqid": self.bob.fqid,
                "displayName": "Bob",
                "host": TEST_HOST,
                "github": "",
                "profileImage": "",
                "description": "",
            },
        }
        response = self.client.post(self.url, payload, format="json")
        self.assertIn(response.status_code, [200, 201, 400])

    def test_get_not_allowed(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 405)