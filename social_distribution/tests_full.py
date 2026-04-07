"""
Comprehensive unit/service tests for social_distribution.

Covers:
  - Author model (identity, UUID stability, fqid)
  - Entry model (fqid auto-generation, visibility, serial stability)
  - Comment model (fqid auto-generation, ordering)
  - Like model (fqid auto-generation, duplicate prevention)
  - CommentLike model (fqid auto-generation, object field)
  - Follow model (unique_together, status transitions)
  - Social services (is_following, is_friend, get_followers, etc.)
  - Entry services (get_entries_for visibility rules, pagination helpers)
  - GitHub event parsing (_github_event_to_entry, all event types)
  - GitHub activity sync (sync_github_activity — mocked HTTP)

Run with:
    python manage.py test tests_full
"""

import uuid
from unittest.mock import MagicMock, patch

from django.contrib.auth.models import User
from django.test import TestCase

from authors.models import Author
from entries.models import Comment, CommentLike, Entry, Like
from entries.services import (
    _github_event_to_entry,
    get_entries_for,
    get_friends_author_access,
    get_public_author_access,
    get_unlisted_author_access,
    sync_github_activity,
)
from social.models import Follow
from social.services import (
    get_follow_requests,
    get_followers,
    get_followings,
    get_friends_of,
    is_following,
    is_friend,
)

TEST_HOST = "http://testserver/api"


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def make_user_and_author(username="alice", password="testpass123", verified=True):
    """Create a User + Author pair. Returns (user, author)."""
    user = User.objects.create_user(username=username, password=password)
    author = Author(
        user=user,
        display_name=username.capitalize(),
        admin_verified=verified,
    )
    author.fqid = f"{TEST_HOST}/authors/{author.serial}"
    author.save()
    return user, author


def make_entry(author, title="Hello", content="World",
               content_type="text/plain", visibility="PUBLIC"):
    entry = Entry(author=author, title=title, content=content,
                  content_type=content_type, visibility=visibility)
    entry.save()
    return entry


def make_comment(entry, author, content="A comment"):
    comment = Comment(entry=entry, author=author, content=content)
    comment.save()
    return comment


def make_follow(actor, target, status="ACCEPTED"):
    return Follow.objects.create(actor=actor, target=target, status=status)


# ===========================================================================
# AUTHOR MODEL TESTS
# ===========================================================================

class AuthorModelTests(TestCase):
    """UUID stability and fqid correctness."""

    def test_author_has_uuid_serial(self):
        _, author = make_user_and_author("alice")
        self.assertIsInstance(author.serial, uuid.UUID)

    def test_author_serial_stable_after_update(self):
        _, author = make_user_and_author("alice")
        original = author.serial
        author.display_name = "Alice Updated"
        author.save()
        author.refresh_from_db()
        self.assertEqual(author.serial, original)

    def test_author_fqid_contains_serial(self):
        _, author = make_user_and_author("bob")
        self.assertIn(str(author.serial), author.fqid)

    def test_multiple_authors_have_unique_serials(self):
        _, a1 = make_user_and_author("carol")
        _, a2 = make_user_and_author("dave")
        self.assertNotEqual(a1.serial, a2.serial)

    def test_multiple_authors_exist_independently(self):
        for name in ("eve", "frank", "grace"):
            make_user_and_author(name)
        self.assertEqual(Author.objects.filter(is_remote=False).count(), 3)

    def test_author_save_requires_fqid(self):
        user = User.objects.create_user(username="nofqid", password="pass")
        author = Author(user=user, display_name="NoFqid")
        with self.assertRaises(ValueError):
            author.save()

    def test_author_fqid_unique_constraint(self):
        user1 = User.objects.create_user(username="x1", password="pass")
        user2 = User.objects.create_user(username="x2", password="pass")
        fqid = "http://example.com/api/authors/shared-fqid"
        a1 = Author(user=user1, display_name="X1", fqid=fqid)
        a1.save()
        a2 = Author(user=user2, display_name="X2", fqid=fqid)
        with self.assertRaises(Exception):
            a2.save()

    def test_author_is_remote_defaults_false(self):
        _, author = make_user_and_author("local_user")
        self.assertFalse(author.is_remote)

    def test_remote_author_can_be_created(self):
        user = User.objects.create_user(username="ghost", password="x")
        fqid = "http://remote.example.com/api/authors/some-uuid"
        author = Author(user=user, display_name="Remote", fqid=fqid, is_remote=True)
        author.save()
        self.assertTrue(author.is_remote)

    def test_author_str(self):
        _, author = make_user_and_author("zara")
        self.assertEqual(str(author), "Zara")

    def test_author_admin_verified_defaults_false(self):
        user = User.objects.create_user(username="unverified", password="pass")
        fqid = f"{TEST_HOST}/authors/{uuid.uuid4()}"
        author = Author(user=user, display_name="Unverified", fqid=fqid)
        author.save()
        self.assertFalse(author.admin_verified)

    def test_author_optional_fields_default_empty(self):
        _, author = make_user_and_author("opttest")
        self.assertEqual(author.github, "")
        self.assertEqual(author.profile_image, "")
        self.assertEqual(author.description, "")


# ===========================================================================
# ENTRY MODEL TESTS
# ===========================================================================

class EntryModelTests(TestCase):

    def setUp(self):
        _, self.alice = make_user_and_author("alice")

    def test_entry_fqid_auto_generated_on_save(self):
        entry = make_entry(self.alice)
        self.assertTrue(entry.fqid)

    def test_entry_fqid_format(self):
        entry = make_entry(self.alice)
        expected = f"{self.alice.fqid}/entries/{entry.serial}"
        self.assertEqual(entry.fqid, expected)

    def test_entry_serial_stable_after_update(self):
        entry = make_entry(self.alice, title="Original")
        original_serial = entry.serial
        entry.title = "Updated"
        entry.save()
        entry.refresh_from_db()
        self.assertEqual(entry.serial, original_serial)

    def test_entry_fqid_not_regenerated_after_update(self):
        entry = make_entry(self.alice)
        original_fqid = entry.fqid
        entry.title = "Changed"
        entry.save()
        entry.refresh_from_db()
        self.assertEqual(entry.fqid, original_fqid)

    def test_entry_default_visibility_is_public(self):
        entry = make_entry(self.alice)
        self.assertEqual(entry.visibility, "PUBLIC")

    def test_entry_stores_content_type(self):
        entry = make_entry(self.alice, content_type="text/markdown")
        entry.refresh_from_db()
        self.assertEqual(entry.content_type, "text/markdown")

    def test_entry_visibility_friends(self):
        entry = make_entry(self.alice, visibility="FRIENDS")
        self.assertEqual(entry.visibility, "FRIENDS")

    def test_entry_visibility_unlisted(self):
        entry = make_entry(self.alice, visibility="UNLISTED")
        self.assertEqual(entry.visibility, "UNLISTED")

    def test_entry_str_contains_title(self):
        entry = make_entry(self.alice, title="My Title")
        self.assertIn("My Title", str(entry))

    def test_entry_str_contains_author(self):
        entry = make_entry(self.alice, title="My Title")
        self.assertIn("Alice", str(entry))

    def test_entry_github_event_id_defaults_empty(self):
        entry = make_entry(self.alice)
        self.assertEqual(entry.github_event_id, "")

    def test_entry_fqid_contains_entries_segment(self):
        entry = make_entry(self.alice)
        self.assertIn("/entries/", entry.fqid)


# ===========================================================================
# COMMENT MODEL TESTS
# ===========================================================================

class CommentModelTests(TestCase):

    def setUp(self):
        _, self.alice = make_user_and_author("alice")
        _, self.bob = make_user_and_author("bob")
        self.entry = make_entry(self.alice, visibility="PUBLIC")

    def test_comment_fqid_auto_generated(self):
        comment = make_comment(self.entry, self.bob)
        expected = f"{self.bob.fqid}/commented/{comment.serial}"
        self.assertEqual(comment.fqid, expected)

    def test_comment_fqid_not_regenerated_on_update(self):
        comment = make_comment(self.entry, self.bob, content="First")
        original_fqid = comment.fqid
        comment.content = "Updated"
        comment.save()
        comment.refresh_from_db()
        self.assertEqual(comment.fqid, original_fqid)

    def test_comment_fqid_contains_commented_segment(self):
        comment = make_comment(self.entry, self.bob)
        self.assertIn("/commented/", comment.fqid)

    def test_comments_ordered_newest_first(self):
        c1 = make_comment(self.entry, self.alice, content="First comment")
        c2 = make_comment(self.entry, self.bob, content="Second comment")
        comments = list(Comment.objects.filter(entry=self.entry))
        self.assertEqual(comments[0], c2)
        self.assertEqual(comments[1], c1)

    def test_comment_str(self):
        comment = make_comment(self.entry, self.bob)
        self.assertIn("Alice", str(comment))   # entry author
        self.assertIn("Bob", str(comment))     # comment author


# ===========================================================================
# LIKE MODEL TESTS
# ===========================================================================

class LikeModelTests(TestCase):

    def setUp(self):
        _, self.alice = make_user_and_author("alice")
        _, self.bob = make_user_and_author("bob")
        self.entry = make_entry(self.alice, visibility="PUBLIC")

    def test_like_fqid_auto_generated(self):
        like = Like.objects.create(entry=self.entry, author=self.bob)
        expected = f"{self.bob.fqid}/liked/{like.serial}"
        self.assertEqual(like.fqid, expected)

    def test_like_fqid_not_regenerated_on_resave(self):
        like = Like.objects.create(entry=self.entry, author=self.bob)
        original_fqid = like.fqid
        like.save()
        self.assertEqual(like.fqid, original_fqid)

    def test_duplicate_like_raises_integrity_error(self):
        Like.objects.create(entry=self.entry, author=self.bob)
        with self.assertRaises(Exception):
            Like.objects.create(entry=self.entry, author=self.bob)

    def test_like_str(self):
        like = Like.objects.create(entry=self.entry, author=self.bob)
        self.assertIn("Bob", str(like))

    def test_like_unique_per_author_and_entry(self):
        _, carol = make_user_and_author("carol")
        Like.objects.create(entry=self.entry, author=self.bob)
        Like.objects.create(entry=self.entry, author=carol)
        self.assertEqual(Like.objects.filter(entry=self.entry).count(), 2)


# ===========================================================================
# COMMENT LIKE MODEL TESTS
# ===========================================================================

class CommentLikeModelTests(TestCase):

    def setUp(self):
        _, self.alice = make_user_and_author("alice")
        _, self.bob = make_user_and_author("bob")
        self.entry = make_entry(self.alice, visibility="PUBLIC")
        self.comment = make_comment(self.entry, self.alice, content="Nice!")

    def test_comment_like_fqid_auto_generated(self):
        cl = CommentLike.objects.create(comment=self.comment, author=self.bob)
        expected = f"{self.bob.fqid}/liked/{cl.serial}"
        self.assertEqual(cl.fqid, expected)

    def test_comment_like_object_field_points_to_comment_fqid(self):
        cl = CommentLike.objects.create(comment=self.comment, author=self.bob)
        self.assertEqual(cl.object, self.comment.fqid)

    def test_duplicate_comment_like_raises_error(self):
        CommentLike.objects.create(comment=self.comment, author=self.bob)
        with self.assertRaises(Exception):
            CommentLike.objects.create(comment=self.comment, author=self.bob)

    def test_comment_like_str(self):
        cl = CommentLike.objects.create(comment=self.comment, author=self.bob)
        self.assertIn("Bob", str(cl))


# ===========================================================================
# FOLLOW MODEL TESTS
# ===========================================================================

class FollowModelTests(TestCase):

    def setUp(self):
        _, self.alice = make_user_and_author("alice")
        _, self.bob = make_user_and_author("bob")

    def test_follow_default_status_is_pending(self):
        follow = Follow.objects.create(actor=self.alice, target=self.bob)
        self.assertEqual(follow.status, "PENDING")

    def test_follow_status_can_be_set_accepted(self):
        follow = Follow.objects.create(actor=self.alice, target=self.bob,
                                       status="ACCEPTED")
        self.assertEqual(follow.status, "ACCEPTED")

    def test_follow_status_can_be_set_rejected(self):
        follow = Follow.objects.create(actor=self.alice, target=self.bob,
                                       status="REJECTED")
        self.assertEqual(follow.status, "REJECTED")

    def test_duplicate_follow_raises_error(self):
        Follow.objects.create(actor=self.alice, target=self.bob)
        with self.assertRaises(Exception):
            Follow.objects.create(actor=self.alice, target=self.bob)

    def test_follow_str(self):
        follow = Follow.objects.create(actor=self.alice, target=self.bob)
        text = str(follow)
        self.assertIn("Alice", text)
        self.assertIn("Bob", text)

    def test_reverse_follow_allowed(self):
        Follow.objects.create(actor=self.alice, target=self.bob)
        Follow.objects.create(actor=self.bob, target=self.alice)
        self.assertEqual(Follow.objects.count(), 2)

    def test_follow_uses_uuid_primary_key(self):
        follow = Follow.objects.create(actor=self.alice, target=self.bob)
        self.assertIsInstance(follow.id, uuid.UUID)

    def test_status_update(self):
        follow = Follow.objects.create(actor=self.alice, target=self.bob,
                                       status="PENDING")
        follow.status = "ACCEPTED"
        follow.save()
        follow.refresh_from_db()
        self.assertEqual(follow.status, "ACCEPTED")


# ===========================================================================
# SOCIAL SERVICE TESTS — is_following / is_friend
# ===========================================================================

class IsFollowingTests(TestCase):

    def setUp(self):
        _, self.alice = make_user_and_author("alice")
        _, self.bob = make_user_and_author("bob")

    def test_is_following_true_when_accepted(self):
        Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")
        self.assertTrue(is_following(self.alice, self.bob))

    def test_is_following_false_when_pending(self):
        Follow.objects.create(actor=self.alice, target=self.bob, status="PENDING")
        self.assertFalse(is_following(self.alice, self.bob))

    def test_is_following_false_when_rejected(self):
        Follow.objects.create(actor=self.alice, target=self.bob, status="REJECTED")
        self.assertFalse(is_following(self.alice, self.bob))

    def test_is_following_false_when_no_follow_exists(self):
        self.assertFalse(is_following(self.alice, self.bob))

    def test_is_following_not_symmetric(self):
        Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")
        self.assertTrue(is_following(self.alice, self.bob))
        self.assertFalse(is_following(self.bob, self.alice))

    def test_is_following_after_status_changes_to_accepted(self):
        follow = Follow.objects.create(actor=self.alice, target=self.bob,
                                       status="PENDING")
        self.assertFalse(is_following(self.alice, self.bob))
        follow.status = "ACCEPTED"
        follow.save()
        self.assertTrue(is_following(self.alice, self.bob))

    def test_is_following_false_after_follow_deleted(self):
        follow = Follow.objects.create(actor=self.alice, target=self.bob,
                                       status="ACCEPTED")
        follow.delete()
        self.assertFalse(is_following(self.alice, self.bob))


class IsFriendTests(TestCase):

    def setUp(self):
        _, self.alice = make_user_and_author("alice")
        _, self.bob = make_user_and_author("bob")
        _, self.carol = make_user_and_author("carol")

    def test_is_friend_true_when_mutual(self):
        Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")
        Follow.objects.create(actor=self.bob, target=self.alice, status="ACCEPTED")
        self.assertTrue(is_friend(self.alice, self.bob))
        self.assertTrue(is_friend(self.bob, self.alice))

    def test_is_friend_false_when_one_way(self):
        Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")
        self.assertFalse(is_friend(self.alice, self.bob))

    def test_is_friend_false_when_no_follows(self):
        self.assertFalse(is_friend(self.alice, self.bob))

    def test_is_friend_false_when_pending_both_ways(self):
        Follow.objects.create(actor=self.alice, target=self.bob, status="PENDING")
        Follow.objects.create(actor=self.bob, target=self.alice, status="PENDING")
        self.assertFalse(is_friend(self.alice, self.bob))

    def test_unfollowing_ends_friendship(self):
        Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")
        Follow.objects.create(actor=self.bob, target=self.alice, status="ACCEPTED")
        self.assertTrue(is_friend(self.alice, self.bob))
        Follow.objects.filter(actor=self.alice, target=self.bob).delete()
        self.assertFalse(is_friend(self.alice, self.bob))
        self.assertFalse(is_friend(self.bob, self.alice))

    def test_is_friend_not_transitive(self):
        """Alice-Bob are friends, Bob-Carol are friends, but Alice-Carol are NOT."""
        Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")
        Follow.objects.create(actor=self.bob, target=self.alice, status="ACCEPTED")
        Follow.objects.create(actor=self.bob, target=self.carol, status="ACCEPTED")
        Follow.objects.create(actor=self.carol, target=self.bob, status="ACCEPTED")
        self.assertFalse(is_friend(self.alice, self.carol))


# ===========================================================================
# SOCIAL SERVICE TESTS — get_followers / get_followings / get_follow_requests
# ===========================================================================

class GetFollowersFollowingsTests(TestCase):

    def setUp(self):
        _, self.alice = make_user_and_author("alice")
        _, self.bob = make_user_and_author("bob")
        _, self.carol = make_user_and_author("carol")

    def test_get_followings_returns_accepted_only(self):
        Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")
        Follow.objects.create(actor=self.alice, target=self.carol, status="PENDING")
        qs = get_followings(self.alice)
        target_ids = list(qs.values_list("target", flat=True))
        self.assertIn(self.bob.id, target_ids)
        self.assertNotIn(self.carol.id, target_ids)

    def test_get_followers_returns_accepted_only(self):
        Follow.objects.create(actor=self.bob, target=self.alice, status="ACCEPTED")
        Follow.objects.create(actor=self.carol, target=self.alice, status="PENDING")
        qs = get_followers(self.alice)
        actor_ids = list(qs.values_list("actor", flat=True))
        self.assertIn(self.bob.id, actor_ids)
        self.assertNotIn(self.carol.id, actor_ids)

    def test_get_follow_requests_returns_pending_only(self):
        Follow.objects.create(actor=self.bob, target=self.alice, status="PENDING")
        Follow.objects.create(actor=self.carol, target=self.alice, status="ACCEPTED")
        pending = get_follow_requests(self.alice)
        self.assertEqual(pending.count(), 1)
        self.assertEqual(pending.first().actor, self.bob)

    def test_get_followings_empty_when_none(self):
        self.assertEqual(get_followings(self.alice).count(), 0)

    def test_get_followers_empty_when_none(self):
        self.assertEqual(get_followers(self.alice).count(), 0)

    def test_get_follow_requests_empty_when_none(self):
        self.assertEqual(get_follow_requests(self.alice).count(), 0)


class GetFriendsOfTests(TestCase):

    def setUp(self):
        _, self.alice = make_user_and_author("alice")
        _, self.bob = make_user_and_author("bob")
        _, self.carol = make_user_and_author("carol")

    def test_get_friends_of_returns_mutual_followers(self):
        Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")
        Follow.objects.create(actor=self.bob, target=self.alice, status="ACCEPTED")
        friends = get_friends_of(self.alice)
        self.assertIn(self.bob.id, friends)

    def test_get_friends_of_excludes_one_way_follows(self):
        Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")
        friends = get_friends_of(self.alice)
        self.assertNotIn(self.bob.id, friends)

    def test_get_friends_of_empty_when_no_follows(self):
        friends = get_friends_of(self.alice)
        self.assertEqual(len(friends), 0)

    def test_get_friends_of_returns_multiple_friends(self):
        Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")
        Follow.objects.create(actor=self.bob, target=self.alice, status="ACCEPTED")
        Follow.objects.create(actor=self.alice, target=self.carol, status="ACCEPTED")
        Follow.objects.create(actor=self.carol, target=self.alice, status="ACCEPTED")
        friends = get_friends_of(self.alice)
        self.assertIn(self.bob.id, friends)
        self.assertIn(self.carol.id, friends)
        self.assertEqual(len(friends), 2)


# ===========================================================================
# ENTRY FEED VISIBILITY TESTS — get_entries_for()
# ===========================================================================

class EntryFeedTests(TestCase):
    """get_entries_for() correctly applies visibility and relationship rules."""

    def setUp(self):
        _, self.alice = make_user_and_author("alice")
        _, self.bob = make_user_and_author("bob")
        _, self.carol = make_user_and_author("carol")

    def test_public_entry_visible_to_everyone(self):
        entry = make_entry(self.bob, visibility="PUBLIC")
        feed = get_entries_for(self.alice)
        self.assertIn(entry, feed)

    def test_unlisted_entry_visible_to_follower(self):
        Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")
        entry = make_entry(self.bob, visibility="UNLISTED")
        feed = get_entries_for(self.alice)
        self.assertIn(entry, feed)

    def test_unlisted_entry_not_visible_to_non_follower(self):
        entry = make_entry(self.bob, visibility="UNLISTED")
        feed = get_entries_for(self.alice)
        self.assertNotIn(entry, feed)

    def test_friends_entry_visible_to_mutual_friend(self):
        Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")
        Follow.objects.create(actor=self.bob, target=self.alice, status="ACCEPTED")
        entry = make_entry(self.bob, visibility="FRIENDS")
        feed = get_entries_for(self.alice)
        self.assertIn(entry, feed)

    def test_friends_entry_not_visible_to_one_way_follower(self):
        """Alice follows Bob but Bob doesn't follow back — not friends."""
        Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")
        entry = make_entry(self.bob, visibility="FRIENDS")
        feed = get_entries_for(self.alice)
        self.assertNotIn(entry, feed)

    def test_friends_entry_not_visible_to_stranger(self):
        entry = make_entry(self.bob, visibility="FRIENDS")
        feed = get_entries_for(self.carol)
        self.assertNotIn(entry, feed)

    def test_deleted_entry_never_visible(self):
        entry = make_entry(self.bob, visibility="DELETED")
        feed = get_entries_for(self.alice)
        self.assertNotIn(entry, feed)

    def test_deleted_entry_not_visible_to_owner(self):
        entry = make_entry(self.alice, visibility="DELETED")
        feed = get_entries_for(self.alice)
        self.assertNotIn(entry, feed)

    def test_author_sees_own_public_entry(self):
        entry = make_entry(self.alice, visibility="PUBLIC")
        feed = get_entries_for(self.alice)
        self.assertIn(entry, feed)

    def test_author_sees_own_friends_entry(self):
        entry = make_entry(self.alice, visibility="FRIENDS")
        feed = get_entries_for(self.alice)
        self.assertIn(entry, feed)

    def test_author_sees_own_unlisted_entry(self):
        entry = make_entry(self.alice, visibility="UNLISTED")
        feed = get_entries_for(self.alice)
        self.assertIn(entry, feed)

    def test_feed_ordered_most_recent_first(self):
        e1 = make_entry(self.alice, title="First")
        e2 = make_entry(self.alice, title="Second")
        feed = list(get_entries_for(self.alice))
        self.assertLess(feed.index(e2), feed.index(e1))

    def test_pending_follow_does_not_grant_unlisted_access(self):
        Follow.objects.create(actor=self.alice, target=self.bob, status="PENDING")
        entry = make_entry(self.bob, visibility="UNLISTED")
        feed = get_entries_for(self.alice)
        self.assertNotIn(entry, feed)

    def test_carol_sees_bob_public_entry_without_follow(self):
        entry = make_entry(self.bob, visibility="PUBLIC")
        feed = get_entries_for(self.carol)
        self.assertIn(entry, feed)

    def test_multiple_visibility_types_in_feed(self):
        Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")
        Follow.objects.create(actor=self.bob, target=self.alice, status="ACCEPTED")
        pub = make_entry(self.bob, visibility="PUBLIC")
        unl = make_entry(self.bob, visibility="UNLISTED")
        fri = make_entry(self.bob, visibility="FRIENDS")
        del_ = make_entry(self.bob, visibility="DELETED")
        feed = get_entries_for(self.alice)
        self.assertIn(pub, feed)
        self.assertIn(unl, feed)
        self.assertIn(fri, feed)
        self.assertNotIn(del_, feed)


# ===========================================================================
# ENTRY PAGINATION HELPERS
# ===========================================================================

class EntryPaginationTests(TestCase):

    def setUp(self):
        _, self.alice = make_user_and_author("alice")
        for i in range(5):
            make_entry(self.alice, title=f"Public {i}", visibility="PUBLIC")
        for i in range(3):
            make_entry(self.alice, title=f"Unlisted {i}", visibility="UNLISTED")
        for i in range(2):
            make_entry(self.alice, title=f"Friends {i}", visibility="FRIENDS")

    def test_get_public_author_access_returns_only_public(self):
        data, count = get_public_author_access(self.alice, 1, 10)
        self.assertIsNotNone(data)
        self.assertEqual(count, 5)

    def test_get_public_author_access_pagination(self):
        data, count = get_public_author_access(self.alice, 1, 3)
        self.assertIsNotNone(data)
        self.assertEqual(len(data), 3)
        self.assertEqual(count, 5)

    def test_get_public_author_access_bad_page_returns_none(self):
        data, count = get_public_author_access(self.alice, 999, 10)
        self.assertIsNone(data)
        self.assertIsNone(count)

    def test_get_unlisted_author_access_returns_public_and_unlisted(self):
        data, count = get_unlisted_author_access(self.alice, 1, 20)
        self.assertIsNotNone(data)
        self.assertEqual(count, 8)  # 5 public + 3 unlisted

    def test_get_friends_author_access_returns_all_non_deleted(self):
        data, count = get_friends_author_access(self.alice, 1, 20)
        self.assertIsNotNone(data)
        self.assertEqual(count, 10)  # 5 + 3 + 2

    def test_get_public_author_access_excludes_unlisted(self):
        data, count = get_public_author_access(self.alice, 1, 20)
        titles = [e.title for e in data]
        for t in titles:
            self.assertTrue(t.startswith("Public"))

    def test_get_friends_author_access_excludes_deleted(self):
        make_entry(self.alice, title="Deleted", visibility="DELETED")
        data, count = get_friends_author_access(self.alice, 1, 20)
        titles = [e.title for e in data]
        self.assertNotIn("Deleted", titles)


# ===========================================================================
# GITHUB EVENT PARSING TESTS — _github_event_to_entry()
# ===========================================================================

class GitHubEventParsingTests(TestCase):
    """Tests for the _github_event_to_entry() pure function."""

    def _push_event(self, event_id="1", repo="user/repo", commits=None, ref="refs/heads/main"):
        return {
            "id": event_id,
            "type": "PushEvent",
            "repo": {"name": repo},
            "payload": {
                "ref": ref,
                "commits": commits or [],
            },
        }

    def _event(self, etype, repo="user/repo", payload=None):
        return {
            "id": "99",
            "type": etype,
            "repo": {"name": repo},
            "payload": payload or {},
        }

    def test_push_event_with_commits_returns_title_and_content(self):
        commits = [{"message": "fix: correct typo"}, {"message": "feat: add thing"}]
        event = self._push_event(commits=commits)
        title, content = _github_event_to_entry(event)
        self.assertTrue(title)
        self.assertTrue(content)
        self.assertIn("2", title)  # "2 commit(s)"

    def test_push_event_without_commits_returns_branch_info(self):
        event = self._push_event(ref="refs/heads/dev")
        title, content = _github_event_to_entry(event)
        self.assertTrue(title)
        self.assertIn("dev", title)

    def test_push_event_includes_repo_name(self):
        event = self._push_event(repo="octocat/Hello-World",
                                 commits=[{"message": "init"}])
        title, _ = _github_event_to_entry(event)
        self.assertIn("octocat/Hello-World", title)

    def test_create_event_returns_title(self):
        event = self._event("CreateEvent", payload={"ref_type": "branch", "ref": "feat-x"})
        title, content = _github_event_to_entry(event)
        self.assertTrue(title)
        self.assertIn("feat-x", title)

    def test_create_event_repository(self):
        event = self._event("CreateEvent", payload={"ref_type": "repository", "ref": None})
        title, _ = _github_event_to_entry(event)
        self.assertTrue(title)

    def test_pull_request_event_opened(self):
        payload = {
            "action": "opened",
            "pull_request": {
                "title": "My PR",
                "html_url": "https://github.com/user/repo/pull/1",
                "number": 1,
            },
        }
        title, _ = _github_event_to_entry(self._event("PullRequestEvent", payload=payload))
        self.assertIn("Opened", title)
        self.assertIn("My PR", title)

    def test_pull_request_event_closed(self):
        payload = {
            "action": "closed",
            "pull_request": {
                "title": "Fix bug",
                "html_url": "https://github.com/u/r/pull/2",
                "number": 2,
            },
        }
        title, _ = _github_event_to_entry(self._event("PullRequestEvent", payload=payload))
        self.assertIn("Closed", title)

    def test_issues_event_opened(self):
        payload = {
            "action": "opened",
            "issue": {
                "title": "Bug report",
                "html_url": "https://github.com/u/r/issues/10",
                "number": 10,
            },
        }
        title, _ = _github_event_to_entry(self._event("IssuesEvent", payload=payload))
        self.assertIn("Bug report", title)
        self.assertIn("10", title)

    def test_watch_event_star(self):
        title, _ = _github_event_to_entry(self._event("WatchEvent"))
        self.assertIn("Starred", title)
        self.assertIn("user/repo", title)

    def test_fork_event(self):
        payload = {"forkee": {"full_name": "fork-user/repo"}}
        title, _ = _github_event_to_entry(self._event("ForkEvent", payload=payload))
        self.assertIn("Forked", title)
        self.assertIn("fork-user/repo", title)

    def test_release_event(self):
        payload = {
            "release": {
                "tag_name": "v1.0.0",
                "html_url": "https://github.com/u/r/releases/tag/v1.0.0",
            }
        }
        title, _ = _github_event_to_entry(self._event("ReleaseEvent", payload=payload))
        self.assertIn("v1.0.0", title)

    def test_delete_event(self):
        payload = {"ref_type": "branch", "ref": "old-branch"}
        title, _ = _github_event_to_entry(self._event("DeleteEvent", payload=payload))
        self.assertIn("Deleted", title)
        self.assertIn("old-branch", title)

    def test_unknown_event_returns_empty_strings(self):
        title, content = _github_event_to_entry(self._event("SomeUnknownEvent"))
        self.assertEqual(title, "")
        self.assertEqual(content, "")

    def test_commit_messages_truncated_to_five(self):
        commits = [{"message": f"commit {i}"} for i in range(10)]
        event = self._push_event(commits=commits)
        _, content = _github_event_to_entry(event)
        # Content should only contain references to first 5 commits
        self.assertIn("commit 0", content)
        self.assertNotIn("commit 5", content)

    def test_content_uses_markdown(self):
        commits = [{"message": "do stuff"}]
        event = self._push_event(repo="me/myrepo", commits=commits)
        _, content = _github_event_to_entry(event)
        self.assertIn("**", content)   # markdown bold

    def test_push_event_repo_url_in_content(self):
        commits = [{"message": "add file"}]
        event = self._push_event(repo="myorg/myrepo", commits=commits)
        _, content = _github_event_to_entry(event)
        self.assertIn("https://github.com/myorg/myrepo", content)


# ===========================================================================
# GITHUB SYNC TESTS — sync_github_activity()
# ===========================================================================

class GitHubSyncTests(TestCase):
    """sync_github_activity() with mocked HTTP and cache."""

    def setUp(self):
        _, self.alice = make_user_and_author("alice")
        self.alice.github = "https://github.com/alice"
        self.alice.save()

    def _mock_event(self, event_id, etype="PushEvent", commits=None):
        return {
            "id": event_id,
            "type": etype,
            "repo": {"name": "alice/repo"},
            "payload": {
                "ref": "refs/heads/main",
                "commits": commits or [{"message": "do stuff"}],
            },
        }

    @patch("entries.services.cache")
    @patch("entries.services.requests.get")
    def test_sync_creates_entries_for_new_events(self, mock_get, mock_cache):
        mock_cache.get.return_value = None
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = [
            self._mock_event("ev1"),
            self._mock_event("ev2"),
        ]
        mock_get.return_value = mock_resp

        sync_github_activity(self.alice)

        self.assertEqual(Entry.objects.filter(author=self.alice).count(), 2)

    @patch("entries.services.cache")
    @patch("entries.services.requests.get")
    def test_sync_deduplicates_known_events(self, mock_get, mock_cache):
        mock_cache.get.return_value = None
        Entry.objects.create(
            author=self.alice, title="Old", content="old",
            content_type="text/markdown", visibility="PUBLIC",
            github_event_id="ev1",
        )

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = [
            self._mock_event("ev1"),   # already exists
            self._mock_event("ev2"),   # new
        ]
        mock_get.return_value = mock_resp

        sync_github_activity(self.alice)

        self.assertEqual(Entry.objects.filter(author=self.alice).count(), 2)

    @patch("entries.services.cache")
    @patch("entries.services.requests.get")
    def test_sync_skips_unknown_event_types(self, mock_get, mock_cache):
        mock_cache.get.return_value = None
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = [
            {"id": "ev99", "type": "UnknownEvent", "repo": {"name": "u/r"},
             "payload": {}},
        ]
        mock_get.return_value = mock_resp

        sync_github_activity(self.alice)

        self.assertEqual(Entry.objects.filter(author=self.alice).count(), 0)

    @patch("entries.services.cache")
    @patch("entries.services.requests.get")
    def test_sync_does_nothing_when_cached(self, mock_get, mock_cache):
        mock_cache.get.return_value = True   # cache hit — already synced

        sync_github_activity(self.alice)

        mock_get.assert_not_called()
        self.assertEqual(Entry.objects.filter(author=self.alice).count(), 0)

    def test_sync_does_nothing_when_no_github(self):
        self.alice.github = ""
        self.alice.save()
        with patch("entries.services.requests.get") as mock_get:
            sync_github_activity(self.alice)
            mock_get.assert_not_called()

    @patch("entries.services.cache")
    @patch("entries.services.requests.get")
    def test_sync_does_nothing_on_non_200_response(self, mock_get, mock_cache):
        mock_cache.get.return_value = None
        mock_resp = MagicMock()
        mock_resp.status_code = 403
        mock_get.return_value = mock_resp

        sync_github_activity(self.alice)

        self.assertEqual(Entry.objects.filter(author=self.alice).count(), 0)

    @patch("entries.services.cache")
    @patch("entries.services.requests.get")
    def test_sync_entries_are_public_and_markdown(self, mock_get, mock_cache):
        mock_cache.get.return_value = None
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = [self._mock_event("ev100")]
        mock_get.return_value = mock_resp

        sync_github_activity(self.alice)

        entry = Entry.objects.get(github_event_id="ev100")
        self.assertEqual(entry.visibility, "PUBLIC")
        self.assertEqual(entry.content_type, "text/markdown")

    @patch("entries.services.cache")
    @patch("entries.services.requests.get")
    def test_sync_sets_cache_to_prevent_repeated_calls(self, mock_get, mock_cache):
        mock_cache.get.return_value = None
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = []
        mock_get.return_value = mock_resp

        sync_github_activity(self.alice)

        mock_cache.set.assert_called_once()

    @patch("entries.services.cache")
    @patch("entries.services.requests.get")
    def test_sync_handles_request_exception_gracefully(self, mock_get, mock_cache):
        mock_cache.get.return_value = None
        mock_get.side_effect = Exception("Network error")

        # Should not raise
        try:
            sync_github_activity(self.alice)
        except Exception:
            self.fail("sync_github_activity raised an exception")

    @patch("entries.services.cache")
    @patch("entries.services.requests.get")
    def test_sync_extracts_username_from_github_url(self, mock_get, mock_cache):
        mock_cache.get.return_value = None
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = []
        mock_get.return_value = mock_resp

        self.alice.github = "https://github.com/real_alice/"
        self.alice.save()
        sync_github_activity(self.alice)

        called_url = mock_get.call_args[0][0]
        self.assertIn("real_alice", called_url)
