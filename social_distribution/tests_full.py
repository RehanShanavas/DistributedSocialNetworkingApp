# """
# Comprehensive Django test covering:
#   - Identity user stories
#   - Posting user stories
#   - Following/Friends user stories
#   - Comments/Likes user stories
# """

# import uuid
# #magicmock -> fake object, can configure to return whatever you want (like a fake HTTP response)
# #patch -> temporarily replace a function/object with a fake for the duration of one test
# from unittest.mock import MagicMock, patch

# from django.contrib.auth.models import User
# from django.test import Client, TestCase
# from django.urls import reverse

# from authors.models import Author
# from entries.models import Comment, CommentLike, Entry, Like
# from entries.services import (_github_event_to_entry, get_entries_for,
#                               sync_github_activity)
# from social.models import Follow
# from social.services import is_following, is_friend

# # ---------------------------------------------------------------------------
# # Helpers
# # ---------------------------------------------------------------------------

# def make_user_and_author(username="alice", password="testpass123", verified=True):
#     """Create a User + Author pair and return (user, author)."""
#     user = User.objects.create_user(username=username, password=password)
#     author = Author.objects.create(
#         user=user,
#         display_name=username.capitalize(),
#         admin_verified=verified,
#     )
#     return user, author


# def make_entry(author, title="Hello", content="World",
#                content_type="text/plain", visibility="PUBLIC"):
#     return Entry.objects.create(
#         author=author,
#         title=title,
#         content=content,
#         content_type=content_type,
#         visibility=visibility,
#     )


# def make_comment(entry, author, content="A comment"):
#     return Comment.objects.create(entry=entry, author=author, content=content)


# def _make_push_event(event_id="111", repo="user/repo", commits=None, ref="refs/heads/main"):
#     """Return a minimal PushEvent dict."""
#     payload = {"ref": ref, "commits": commits or []}
#     return {"id": event_id, "type": "PushEvent",
#             "repo": {"name": repo}, "payload": payload}


# def _make_event(event_id, etype, repo="user/repo", payload=None):
#     return {"id": event_id, "type": etype,
#             "repo": {"name": repo}, "payload": payload or {}}

# # ===========================================================================
# # IDENTITY TESTS
# # ===========================================================================

# class AuthorIdentityTests(TestCase):
#     """
#     User story: Consistent identity — UUIDs and fqid don't change after creation.
#     User story: Multiple authors can be hosted on a single node.
#     """

#     def test_author_has_stable_uuid(self):
#         """Serial (UUID) is assigned once and never changes."""
#         _, author = make_user_and_author("alice")
#         original_serial = author.serial

#         author.display_name = "Alice Updated"
#         author.save()

#         author.refresh_from_db()
#         self.assertEqual(author.serial, original_serial)

#     def test_author_fqid_contains_serial(self):
#         """fqid is built from the author's serial, making it predictable."""
#         _, author = make_user_and_author("bob")
#         self.assertIn(str(author.serial), author.fqid)

#     def test_multiple_authors_have_unique_serials(self):
#         """Each author on the node gets a distinct UUID."""
#         _, a1 = make_user_and_author("carol")
#         _, a2 = make_user_and_author("dave")
#         self.assertNotEqual(a1.serial, a2.serial)

#     def test_multiple_authors_can_exist(self):
#         """The node can host more than one author."""
#         for name in ("eve", "frank", "grace"):
#             make_user_and_author(name)
#         self.assertEqual(Author.objects.count(), 3)

#     def test_entry_has_stable_uuid(self):
#         """Entry serial never changes after creation."""
#         _, author = make_user_and_author("hank")
#         entry = make_entry(author)
#         original_serial = entry.serial

#         entry.title = "Updated title"
#         entry.save()

#         entry.refresh_from_db()
#         self.assertEqual(entry.serial, original_serial)

#     def test_entry_fqid_contains_author_and_entry_serials(self):
#         """Entry fqid encodes both author and entry serials."""
#         _, author = make_user_and_author("ivy")
#         entry = make_entry(author)
#         self.assertIn(str(author.serial), entry.fqid)
#         self.assertIn(str(entry.serial), entry.fqid)


# # ===========================================================================
# # PUBLIC PROFILE TESTS
# # ===========================================================================

# class PublicProfileTests(TestCase):
#     """
#     User story: Public profile page shows author info and their public entries
#                 (most recent first).
#     User story: Browser-accessible profile management.
#     """

#     def setUp(self):
#         self.client = Client()
#         self.user, self.author = make_user_and_author("alice")

#     def _profile_url(self, author=None):
#         a = author or self.author
#         return reverse("authors:public_profile", kwargs={"author_serial": str(a.serial)})

#     def test_public_profile_returns_200(self):
#         response = self.client.get(self._profile_url())
#         self.assertEqual(response.status_code, 200)

#     def test_public_profile_shows_display_name(self):
#         response = self.client.get(self._profile_url())
#         self.assertContains(response, self.author.display_name)

#     def test_public_profile_shows_only_public_entries(self):
#         pub = make_entry(self.author, title="Public Post", visibility="PUBLIC")
#         make_entry(self.author, title="Friends Post", visibility="FRIENDS")
#         make_entry(self.author, title="Deleted Post", visibility="DELETED")

#         response = self.client.get(self._profile_url())
#         self.assertContains(response, pub.title)
#         self.assertNotContains(response, "Friends Post")
#         self.assertNotContains(response, "Deleted Post")

#     def test_public_profile_entries_ordered_most_recent_first(self):
#         """Most recent entry appears before older ones."""
#         old = make_entry(self.author, title="Old Entry")
#         new = make_entry(self.author, title="New Entry")

#         response = self.client.get(self._profile_url())
#         content = response.content.decode()
#         self.assertLess(content.index("New Entry"), content.index("Old Entry"))

#     def test_profile_page_accessible_without_login(self):
#         """Anonymous users can view public profiles."""
#         response = self.client.get(self._profile_url())
#         self.assertEqual(response.status_code, 200)


# class EditProfileTests(TestCase):
#     """
#     User story: Author can edit their profile via the browser (name, description,
#                 picture, GitHub).
#     """

#     def setUp(self):
#         self.client = Client()
#         self.user, self.author = make_user_and_author("alice")
#         self.client.login(username="alice", password="testpass123")

#     def _edit_url(self):
#         return reverse("authors:edit_profile")

#     def test_edit_profile_get_returns_200(self):
#         response = self.client.get(self._edit_url())
#         self.assertEqual(response.status_code, 200)

#     def test_edit_profile_requires_login(self):
#         self.client.logout()
#         response = self.client.get(self._edit_url())
#         self.assertNotEqual(response.status_code, 200)  # redirect to login

#     def test_edit_profile_updates_display_name(self):
#         self.client.post(self._edit_url(), {
#             "display_name": "Alice Wonderland",
#             "github": "",
#             "profile_image": "",
#             "description": "",
#         })
#         self.author.refresh_from_db()
#         self.assertEqual(self.author.display_name, "Alice Wonderland")

#     def test_edit_profile_updates_description(self):
#         self.client.post(self._edit_url(), {
#             "display_name": "Alice",
#             "github": "",
#             "profile_image": "",
#             "description": "I love Django.",
#         })
#         self.author.refresh_from_db()
#         self.assertEqual(self.author.description, "I love Django.")

#     def test_edit_profile_updates_github(self):
#         self.client.post(self._edit_url(), {
#             "display_name": "Alice",
#             "github": "https://github.com/alice",
#             "profile_image": "",
#             "description": "",
#         })
#         self.author.refresh_from_db()
#         self.assertEqual(self.author.github, "https://github.com/alice")

#     def test_edit_profile_invalid_github_rejected(self):
#         response = self.client.post(self._edit_url(), {
#             "display_name": "Alice",
#             "github": "https://notgithub.com/alice",
#             "profile_image": "",
#             "description": "",
#         })
#         # Form should be re-rendered (200), not redirect (302)
#         self.assertEqual(response.status_code, 200)
#         self.author.refresh_from_db()
#         self.assertNotEqual(self.author.github, "https://notgithub.com/alice")


# # ===========================================================================
# # POSTING TESTS
# # ===========================================================================

# class EntryCreateTests(TestCase):
#     """
#     User story: Authors can create entries via the browser.
#     User story: Entries support plain text, CommonMark, and images.
#     """

#     def setUp(self):
#         self.client = Client()
#         self.user, self.author = make_user_and_author("alice")
#         self.client.login(username="alice", password="testpass123")

#     def _create_url(self):
#         return reverse("add_entry")

#     def test_create_entry_get_returns_200(self):
#         response = self.client.get(self._create_url())
#         self.assertEqual(response.status_code, 200)

#     def test_create_entry_requires_login(self):
#         self.client.logout()
#         response = self.client.get(self._create_url())
#         self.assertNotEqual(response.status_code, 200)

#     def test_create_plain_text_entry(self):
#         self.client.post(self._create_url(), {
#             "title": "My first post",
#             "description": "",
#             "content_type": "text/plain",
#             "content": "Hello world",
#             "visibility": "PUBLIC",
#         })
#         self.assertTrue(Entry.objects.filter(title="My first post").exists())

#     def test_create_markdown_entry(self):
#         self.client.post(self._create_url(), {
#             "title": "Markdown Post",
#             "description": "",
#             "content_type": "text/markdown",
#             "content": "# Heading\n\nSome **bold** text",
#             "visibility": "PUBLIC",
#         })
#         entry = Entry.objects.get(title="Markdown Post")
#         self.assertEqual(entry.content_type, "text/markdown")

#     def test_create_image_entry(self):
#         self.client.post(self._create_url(), {
#             "title": "Image Post",
#             "description": "",
#             "content_type": "image/png;base64",
#             "content": "base64encodeddata==",
#             "visibility": "PUBLIC",
#         })
#         entry = Entry.objects.get(title="Image Post")
#         self.assertEqual(entry.content_type, "image/png;base64")

#     def test_entry_author_is_logged_in_user(self):
#         self.client.post(self._create_url(), {
#             "title": "Ownership Test",
#             "description": "",
#             "content_type": "text/plain",
#             "content": "Some content",
#             "visibility": "PUBLIC",
#         })
#         entry = Entry.objects.get(title="Ownership Test")
#         self.assertEqual(entry.author, self.author)

#     def test_entry_model_stores_content_type(self):
#         """Model correctly persists content_type field."""
#         entry = make_entry(self.author, content_type="text/markdown")
#         entry.refresh_from_db()
#         self.assertEqual(entry.content_type, "text/markdown")


# class EntryEditTests(TestCase):
#     """
#     User story: Author can edit their own entries (without delete/re-create).
#     User story: Other authors CANNOT edit someone else's entries.
#     """

#     def setUp(self):
#         self.client = Client()
#         self.user, self.author = make_user_and_author("alice")
#         self.other_user, self.other_author = make_user_and_author("bob")
#         self.entry = make_entry(self.author, title="Original Title")
#         self.client.login(username="alice", password="testpass123")

#     def _edit_url(self, entry=None):
#         e = entry or self.entry
#         return reverse("entry_edit", kwargs={"serial": str(e.serial)})

#     def test_edit_entry_get_returns_200_for_owner(self):
#         response = self.client.get(self._edit_url())
#         self.assertEqual(response.status_code, 200)

#     def test_edit_entry_updates_title(self):
#         self.client.post(self._edit_url(), {
#             "title": "Updated Title",
#             "description": "",
#             "content_type": "text/plain",
#             "content": "World",
#             "visibility": "PUBLIC",
#         })
#         self.entry.refresh_from_db()
#         self.assertEqual(self.entry.title, "Updated Title")

#     def test_edit_preserves_serial(self):
#         """Editing doesn't change the entry's UUID."""
#         original_serial = self.entry.serial
#         self.client.post(self._edit_url(), {
#             "title": "New Title",
#             "description": "",
#             "content_type": "text/plain",
#             "content": "New content",
#             "visibility": "PUBLIC",
#         })
#         self.entry.refresh_from_db()
#         self.assertEqual(self.entry.serial, original_serial)

#     def test_other_author_cannot_edit_entry(self):
#         """A different logged-in author receives 403 when trying to edit."""
#         self.client.login(username="bob", password="testpass123")
#         response = self.client.post(self._edit_url(), {
#             "title": "Hacked Title",
#             "description": "",
#             "content_type": "text/plain",
#             "content": "Hacked",
#             "visibility": "PUBLIC",
#         })
#         self.assertEqual(response.status_code, 403)
#         self.entry.refresh_from_db()
#         self.assertEqual(self.entry.title, "Original Title")

#     def test_unauthenticated_user_cannot_edit_entry(self):
#         self.client.logout()
#         response = self.client.post(self._edit_url(), {
#             "title": "Hacked",
#             "description": "",
#             "content_type": "text/plain",
#             "content": "Hacked",
#             "visibility": "PUBLIC",
#         })
#         self.assertNotEqual(response.status_code, 200)
#         self.entry.refresh_from_db()
#         self.assertEqual(self.entry.title, "Original Title")


# class EntryDeleteTests(TestCase):
#     """
#     User story: Author can delete their own entries.
#     User story: Other authors CANNOT delete someone else's entries.
#     """

#     def setUp(self):
#         self.client = Client()
#         self.user, self.author = make_user_and_author("alice")
#         self.other_user, self.other_author = make_user_and_author("bob")
#         self.entry = make_entry(self.author)
#         self.client.login(username="alice", password="testpass123")

#     def _delete_url(self, entry=None):
#         e = entry or self.entry
#         return reverse("entry_delete", kwargs={"serial": str(e.serial)})

#     def test_owner_can_soft_delete_entry(self):
#         self.client.post(self._delete_url())
#         self.entry.refresh_from_db()
#         self.assertEqual(self.entry.visibility, "DELETED")

#     def test_other_author_cannot_delete_entry(self):
#         self.client.login(username="bob", password="testpass123")
#         response = self.client.post(self._delete_url())
#         self.assertEqual(response.status_code, 403)
#         self.entry.refresh_from_db()
#         self.assertNotEqual(self.entry.visibility, "DELETED")

#     def test_delete_confirmation_page_renders(self):
#         response = self.client.get(self._delete_url())
#         self.assertEqual(response.status_code, 200)


# class EntryDetailTests(TestCase):
#     """
#     User story: Entry detail page is accessible via a stable URL.
#     User story: Friends-only entries are hidden from non-friends.
#     """

#     def setUp(self):
#         self.client = Client()
#         self.user, self.author = make_user_and_author("alice")
#         self.other_user, self.other_author = make_user_and_author("bob")

#     def _detail_url(self, entry):
#         return reverse("entry_detail", kwargs={"serial": str(entry.serial)})

#     def test_public_entry_visible_to_anonymous(self):
#         entry = make_entry(self.author, visibility="PUBLIC")
#         response = self.client.get(self._detail_url(entry))
#         self.assertEqual(response.status_code, 200)

#     def test_friends_entry_hidden_from_non_friend(self):
#         entry = make_entry(self.author, visibility="FRIENDS")
#         self.client.login(username="bob", password="testpass123")
#         response = self.client.get(self._detail_url(entry))
#         self.assertEqual(response.status_code, 403)

#     def test_friends_entry_visible_to_owner(self):
#         entry = make_entry(self.author, visibility="FRIENDS")
#         self.client.login(username="alice", password="testpass123")
#         response = self.client.get(self._detail_url(entry))
#         self.assertEqual(response.status_code, 200)

#     def test_deleted_entry_hidden_from_other_author(self):
#         entry = make_entry(self.author, visibility="DELETED")
#         self.client.login(username="bob", password="testpass123")
#         response = self.client.get(self._detail_url(entry))
#         self.assertEqual(response.status_code, 403)


# # ===========================================================================
# # ENTRY FEED / VISIBILITY SERVICE TESTS
# # ===========================================================================

# class EntryFeedTests(TestCase):
#     """
#     Verifies get_entries_for() returns the correct set of entries based on
#     follow/friend relationships.
#     """

#     def setUp(self):
#         _, self.alice = make_user_and_author("alice")
#         _, self.bob = make_user_and_author("bob")
#         _, self.carol = make_user_and_author("carol")

#         # Alice follows Bob (accepted)
#         Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")

#         # Bob and Carol are friends (mutual follows)
#         Follow.objects.create(actor=self.bob, target=self.carol, status="ACCEPTED")
#         Follow.objects.create(actor=self.carol, target=self.bob, status="ACCEPTED")

#     def test_alice_sees_bobs_public_entries(self):
#         entry = make_entry(self.bob, title="Bob Public", visibility="PUBLIC")
#         feed = get_entries_for(self.alice)
#         self.assertIn(entry, feed)

#     def test_alice_sees_bobs_unlisted_entries_because_she_follows(self):
#         entry = make_entry(self.bob, title="Bob Unlisted", visibility="UNLISTED")
#         feed = get_entries_for(self.alice)
#         self.assertIn(entry, feed)

#     def test_alice_cannot_see_bobs_friends_only_entries(self):
#         """Alice follows Bob but Bob doesn't follow Alice, so they aren't friends."""
#         entry = make_entry(self.bob, title="Bob Friends", visibility="FRIENDS")
#         feed = get_entries_for(self.alice)
#         self.assertNotIn(entry, feed)

#     def test_bob_sees_carol_friends_entry_because_mutual_follow(self):
#         entry = make_entry(self.carol, title="Carol Friends", visibility="FRIENDS")
#         feed = get_entries_for(self.bob)
#         self.assertIn(entry, feed)

#     def test_alice_cannot_see_carols_friends_entry(self):
#         entry = make_entry(self.carol, title="Carol Private", visibility="FRIENDS")
#         feed = get_entries_for(self.alice)
#         self.assertNotIn(entry, feed)

#     def test_author_sees_their_own_friends_entries(self):
#         entry = make_entry(self.alice, title="My Own Friends Post", visibility="FRIENDS")
#         feed = get_entries_for(self.alice)
#         self.assertIn(entry, feed)


# # ===========================================================================
# # FOLLOWING / FRIENDS TESTS
# # ===========================================================================

# class FollowTests(TestCase):
#     """
#     User story: Follow/unfollow local authors.
#     User story: Approve or deny follow requests.
#     User story: Know about follow requests.
#     User story: Mutual follows create friendship.
#     """

#     def setUp(self):
#         self.client = Client()
#         self.user_a, self.alice = make_user_and_author("alice")
#         self.user_b, self.bob = make_user_and_author("bob")

#     # -- Sending follow requests --

#     def test_author_can_send_follow_request(self):
#         self.client.login(username="alice", password="testpass123")
#         self.client.post(
#             reverse("follow",
#                     kwargs={"author_serial": str(self.bob.serial)})
#         )
#         follow = Follow.objects.filter(actor=self.alice, target=self.bob).first()
#         self.assertIsNotNone(follow)
#         self.assertEqual(follow.status, "PENDING")

#     def test_author_cannot_follow_themselves(self):
#         self.client.login(username="alice", password="testpass123")
#         self.client.post(
#             reverse("follow",
#                     kwargs={"author_serial": str(self.alice.serial)})
#         )
#         self.assertFalse(
#             Follow.objects.filter(actor=self.alice, target=self.alice).exists()
#         )

#     # -- Approving / rejecting --

#     def test_target_can_approve_follow_request(self):
#         follow = Follow.objects.create(actor=self.alice, target=self.bob, status="PENDING")
#         self.client.login(username="bob", password="testpass123")
#         self.client.post(
#             reverse("approve_follow", kwargs={"follow_id": str(follow.id)})
#         )
#         follow.refresh_from_db()
#         self.assertEqual(follow.status, "ACCEPTED")

#     def test_target_can_reject_follow_request(self):
#         follow = Follow.objects.create(actor=self.alice, target=self.bob, status="PENDING")
#         self.client.login(username="bob", password="testpass123")
#         self.client.post(
#             reverse("reject_follow", kwargs={"follow_id": str(follow.id)})
#         )
#         follow.refresh_from_db()
#         self.assertEqual(follow.status, "REJECTED")

#     def test_non_target_cannot_approve_follow_request(self):
#         """Alice cannot approve her own follow request."""
#         follow = Follow.objects.create(actor=self.alice, target=self.bob, status="PENDING")
#         self.client.login(username="alice", password="testpass123")
#         self.client.post(
#             reverse("approve_follow", kwargs={"follow_id": str(follow.id)})
#         )
#         follow.refresh_from_db()
#         self.assertEqual(follow.status, "PENDING")  # unchanged

#     # -- Follow requests list --

#     def test_follow_requests_page_shows_pending_requests(self):
#         Follow.objects.create(actor=self.alice, target=self.bob, status="PENDING")
#         self.client.login(username="bob", password="testpass123")
#         response = self.client.get(reverse("follow_requests"))
#         self.assertContains(response, self.alice.display_name)

#     def test_follow_requests_page_requires_login(self):
#         response = self.client.get(reverse("follow_requests"))
#         self.assertNotEqual(response.status_code, 200)

#     # -- Unfollowing --

#     def test_author_can_unfollow(self):
#         Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")
#         self.client.login(username="alice", password="testpass123")
#         self.client.post(
#             reverse("unfollow",
#                     kwargs={"author_serial": str(self.bob.serial)})
#         )
#         self.assertFalse(
#             Follow.objects.filter(actor=self.alice, target=self.bob).exists()
#         )

#     # -- is_following / is_friend service functions --

#     def test_is_following_true_when_accepted(self):
#         Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")
#         self.assertTrue(is_following(self.alice, self.bob))

#     def test_is_following_false_when_pending(self):
#         Follow.objects.create(actor=self.alice, target=self.bob, status="PENDING")
#         self.assertFalse(is_following(self.alice, self.bob))

#     def test_is_following_false_when_rejected(self):
#         Follow.objects.create(actor=self.alice, target=self.bob, status="REJECTED")
#         self.assertFalse(is_following(self.alice, self.bob))

#     def test_mutual_follow_means_friends(self):
#         Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")
#         Follow.objects.create(actor=self.bob, target=self.alice, status="ACCEPTED")
#         self.assertTrue(is_friend(self.alice, self.bob))
#         self.assertTrue(is_friend(self.bob, self.alice))

#     def test_one_way_follow_is_not_friendship(self):
#         Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")
#         self.assertFalse(is_friend(self.alice, self.bob))

#     def test_unfollowing_ends_friendship(self):
#         Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")
#         Follow.objects.create(actor=self.bob, target=self.alice, status="ACCEPTED")
#         self.assertTrue(is_friend(self.alice, self.bob))

#         # Alice unfollows Bob
#         Follow.objects.filter(actor=self.alice, target=self.bob).delete()
#         self.assertFalse(is_friend(self.alice, self.bob))
#         self.assertFalse(is_friend(self.bob, self.alice))

#     def test_friends_can_see_each_others_friends_only_entries(self):
#         """End-to-end: mutual friends see FRIENDS entries in their feed."""
#         Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")
#         Follow.objects.create(actor=self.bob, target=self.alice, status="ACCEPTED")

#         bob_entry = make_entry(self.bob, title="Friends Only", visibility="FRIENDS")
#         feed = get_entries_for(self.alice)
#         self.assertIn(bob_entry, feed)


# # ===========================================================================
# # COMMENTS TESTS
# # ===========================================================================

# class CommentTests(TestCase):
#     """
#     User story: Authors can comment on accessible entries.
#     User story: Friends-only entry comments visible only to friends.
#     """

#     def setUp(self):
#         self.client = Client()
#         self.user_a, self.alice = make_user_and_author("alice")
#         self.user_b, self.bob = make_user_and_author("bob")
#         self.user_c, self.carol = make_user_and_author("carol")

#     def _comment_url(self, entry):
#         return reverse("entry_comment", kwargs={"serial": str(entry.serial)})

#     def _detail_url(self, entry):
#         return reverse("entry_detail", kwargs={"serial": str(entry.serial)})

#     def test_author_can_comment_on_public_entry(self):
#         entry = make_entry(self.alice, visibility="PUBLIC")
#         self.client.login(username="bob", password="testpass123")
#         self.client.post(self._comment_url(entry), {"content": "Nice post!"})
#         self.assertTrue(Comment.objects.filter(entry=entry, author=self.bob).exists())

#     def test_comment_appears_on_entry_detail(self):
#         entry = make_entry(self.alice, visibility="PUBLIC")
#         Comment.objects.create(entry=entry, author=self.bob, content="Great!")
#         self.client.login(username="alice", password="testpass123")
#         response = self.client.get(self._detail_url(entry))
#         self.assertContains(response, "Great!")

#     def test_friends_entry_comments_not_visible_to_non_friend(self):
#         """
#         Carol is not friends with Alice; she cannot access the friends-only
#         entry at all, so comments are hidden from her.
#         """
#         entry = make_entry(self.alice, visibility="FRIENDS")
#         Comment.objects.create(entry=entry, author=self.bob, content="Secret comment")

#         self.client.login(username="carol", password="testpass123")
#         response = self.client.get(self._detail_url(entry))
#         self.assertEqual(response.status_code, 403)

#     def test_friends_entry_comments_visible_to_friend(self):
#         """
#         Bob is mutual friends with Alice; he can see the entry and its comments.
#         """
#         Follow.objects.create(actor=self.alice, target=self.bob, status="ACCEPTED")
#         Follow.objects.create(actor=self.bob, target=self.alice, status="ACCEPTED")

#         entry = make_entry(self.alice, visibility="FRIENDS")
#         Comment.objects.create(entry=entry, author=self.alice, content="Friends comment")

#         self.client.login(username="bob", password="testpass123")
#         response = self.client.get(self._detail_url(entry))
#         self.assertEqual(response.status_code, 200)
#         self.assertContains(response, "Friends comment")


# # ===========================================================================
# # LIKES TESTS
# # ===========================================================================

# class LikeTests(TestCase):
#     """
#     User story: Authors can like entries.
#     User story: Like count is visible on public entries.
#     User story: Liking again un-likes the entry (toggle).
#     """

#     def setUp(self):
#         self.client = Client()
#         self.user_a, self.alice = make_user_and_author("alice")
#         self.user_b, self.bob = make_user_and_author("bob")

#     def _like_url(self, entry):
#         return reverse("entry_like", kwargs={"serial": str(entry.serial)})

#     def _detail_url(self, entry):
#         return reverse("entry_detail", kwargs={"serial": str(entry.serial)})

#     def test_author_can_like_entry(self):
#         entry = make_entry(self.alice, visibility="PUBLIC")
#         self.client.login(username="bob", password="testpass123")
#         response = self.client.post(self._like_url(entry))
#         self.assertEqual(response.status_code, 200)
#         self.assertTrue(Like.objects.filter(entry=entry, author=self.bob).exists())

#     def test_like_response_contains_count(self):
#         entry = make_entry(self.alice, visibility="PUBLIC")
#         self.client.login(username="bob", password="testpass123")
#         response = self.client.post(self._like_url(entry))
#         data = response.json()
#         self.assertIn("count", data)
#         self.assertEqual(data["count"], 1)

#     def test_liking_twice_removes_like(self):
#         """Second POST to the like endpoint acts as an un-like."""
#         entry = make_entry(self.alice, visibility="PUBLIC")
#         self.client.login(username="bob", password="testpass123")
#         self.client.post(self._like_url(entry))   # like
#         response = self.client.post(self._like_url(entry))  # unlike
#         data = response.json()
#         self.assertFalse(data["liked"])
#         self.assertFalse(Like.objects.filter(entry=entry, author=self.bob).exists())

#     def test_like_count_visible_on_entry_detail(self):
#         entry = make_entry(self.alice, visibility="PUBLIC")
#         Like.objects.create(entry=entry, author=self.bob)
#         self.client.login(username="alice", password="testpass123")
#         response = self.client.get(self._detail_url(entry))
#         self.assertContains(response, "1")  # like count appears somewhere

#     def test_duplicate_like_not_created(self):
#         """Database-level unique_together prevents duplicate likes."""
#         entry = make_entry(self.alice, visibility="PUBLIC")
#         Like.objects.create(entry=entry, author=self.bob)
#         with self.assertRaises(Exception):
#             Like.objects.create(entry=entry, author=self.bob)

#     def test_unauthenticated_user_cannot_like(self):
#         entry = make_entry(self.alice, visibility="PUBLIC")
#         response = self.client.post(self._like_url(entry))
#         self.assertNotEqual(response.status_code, 200)


# # ===========================================================================
# # SIGNUP / ADMIN VERIFICATION TESTS
# # ===========================================================================

# class SignupTests(TestCase):
#     """
#     User story: New author accounts require admin verification before login.
#     User story: Node admin can verify/host multiple authors.
#     """

#     def _signup_url(self):
#         return reverse("authors:signup")

#     def test_signup_creates_user_and_author(self):
#         self.client.post(self._signup_url(), {
#             "username": "newuser",
#             "password1": "complexpass99!",
#             "password2": "complexpass99!",
#             "display_name": "New User",
#             "github": "",
#             "profile_image": "",
#             "description": "",
#         })
#         self.assertTrue(User.objects.filter(username="newuser").exists())
#         user = User.objects.get(username="newuser")
#         self.assertTrue(Author.objects.filter(user=user).exists())

#     def test_new_author_is_not_admin_verified(self):
#         self.client.post(self._signup_url(), {
#             "username": "newuser",
#             "password1": "complexpass99!",
#             "password2": "complexpass99!",
#             "display_name": "New User",
#             "github": "",
#             "profile_image": "",
#             "description": "",
#         })
#         user = User.objects.get(username="newuser")
#         author = Author.objects.get(user=user)
#         self.assertFalse(author.admin_verified)

#     def test_unverified_author_cannot_log_in(self):
#         self.client.post(self._signup_url(), {
#             "username": "newuser",
#             "password1": "complexpass99!",
#             "password2": "complexpass99!",
#             "display_name": "New User",
#             "github": "",
#             "profile_image": "",
#             "description": "",
#         })
#         login_url = reverse("login")
#         response = self.client.post(login_url, {
#             "username": "newuser",
#             "password": "complexpass99!",
#         })
#         # Should not redirect to a success page
#         self.assertFalse(response.wsgi_request.user.is_authenticated)

#     def test_verified_author_can_log_in(self):
#         user, author = make_user_and_author("verifieduser", verified=True)
#         login_url = reverse("login")
#         self.client.post(login_url, {
#             "username": "verifieduser",
#             "password": "testpass123",
#         })
#         # Just verify the login form itself won't raise for a verified user
#         self.assertTrue(Author.objects.get(user=user).admin_verified)


# # ===========================================================================
# # COMMENT LIKES TESTS
# # ===========================================================================

# class CommentLikeTests(TestCase):
#     """
#     User story: Authors can like comments.
#     User story: Liking a comment again un-likes it (toggle).
#     User story: Comment like count is visible on the entry detail page.
#     """

#     def setUp(self):
#         self.client = Client()
#         self.user_a, self.alice = make_user_and_author("alice")
#         self.user_b, self.bob = make_user_and_author("bob")
#         self.entry = make_entry(self.alice, visibility="PUBLIC")
#         self.comment = make_comment(self.entry, self.alice, content="Nice entry!")

#     def _like_url(self, comment=None):
#         c = comment or self.comment
#         return reverse("comment_like", kwargs={"serial": str(c.serial)})

#     def _detail_url(self, entry=None):
#         e = entry or self.entry
#         return reverse("entry_detail", kwargs={"serial": str(e.serial)})

#     # like is created in DB
#     def test_authenticated_user_can_like_comment(self):
#         self.client.login(username="bob", password="testpass123")
#         response = self.client.post(self._like_url())
#         self.assertEqual(response.status_code, 200)
#         self.assertTrue(
#             CommentLike.objects.filter(comment=self.comment, author=self.bob).exists()
#         )

#     # json response shape & values
#     def test_like_response_is_json_with_liked_and_count(self):
#         self.client.login(username="bob", password="testpass123")
#         response = self.client.post(self._like_url())
#         data = response.json()
#         self.assertIn("liked", data)
#         self.assertIn("count", data)
#         self.assertTrue(data["liked"])
#         self.assertEqual(data["count"], 1)

#     # toggle behaviour (unlike)
#     def test_liking_twice_removes_like(self):
#         """Second POST to the comment like endpoint acts as an un-like."""
#         self.client.login(username="bob", password="testpass123")
#         self.client.post(self._like_url())           # like
#         response = self.client.post(self._like_url())  # unlike
#         data = response.json()
#         self.assertFalse(data["liked"])
#         self.assertEqual(data["count"], 0)
#         self.assertFalse(
#             CommentLike.objects.filter(comment=self.comment, author=self.bob).exists()
#         )

#     # multiple distinct likes
#     def test_like_count_increments_per_unique_author(self):
#         """Each distinct author adds one to the count."""
#         CommentLike.objects.create(comment=self.comment, author=self.alice)
#         CommentLike.objects.create(comment=self.comment, author=self.bob)
#         self.assertEqual(self.comment.likes.count(), 2)

#     # unique_together DB constraint
#     def test_duplicate_like_not_created(self):
#         """unique_together prevents the same author liking a comment twice."""
#         CommentLike.objects.create(comment=self.comment, author=self.bob)
#         with self.assertRaises(Exception):
#             CommentLike.objects.create(comment=self.comment, author=self.bob)

#     # auth required to like
#     def test_unauthenticated_user_cannot_like_comment(self):
#         response = self.client.post(self._like_url())
#         self.assertNotEqual(response.status_code, 200)
#         self.assertFalse(CommentLike.objects.exists())

#     # post-only endpoint
#     def test_get_request_to_like_endpoint_is_rejected(self):
#         """Only POST is accepted; GET should return 403."""
#         self.client.login(username="bob", password="testpass123")
#         response = self.client.get(self._like_url())
#         self.assertEqual(response.status_code, 403)

#     # self-like allowed
#     def test_author_can_like_their_own_comment(self):
#         self.client.login(username="alice", password="testpass123")
#         response = self.client.post(self._like_url())
#         self.assertEqual(response.status_code, 200)
#         self.assertTrue(
#             CommentLike.objects.filter(comment=self.comment, author=self.alice).exists()
#         )

#     # count renders in template
#     def test_comment_like_count_visible_on_entry_detail(self):
#         """Like count renders on the entry detail page."""
#         CommentLike.objects.create(comment=self.comment, author=self.bob)
#         self.client.login(username="alice", password="testpass123")
#         response = self.client.get(self._detail_url())
#         self.assertContains(response, "1")

#     # cascade delete
#     def test_deleting_comment_removes_its_likes(self):
#         """CommentLike is cascade-deleted when the comment is deleted."""
#         CommentLike.objects.create(comment=self.comment, author=self.bob)
#         self.assertEqual(CommentLike.objects.count(), 1)
#         self.comment.delete()
#         self.assertEqual(CommentLike.objects.count(), 0)


# # ===========================================================================
# # GITHUB ACTIVITY TESTS
# # ===========================================================================

# class GithubEventToEntryTests(TestCase):
#     """Unit tests for _github_event_to_entry helper (no HTTP calls)."""

#     def test_push_event_with_commits(self):
#         event = _make_push_event(
#             commits=[{"message": "fix: typo"}, {"message": "feat: new thing"}]
#         )
#         title, content = _github_event_to_entry(event)
#         self.assertIn("2 commit", title)
#         self.assertIn("user/repo", title)
#         self.assertIn("fix: typo", content)

#     def test_push_event_without_commits_uses_branch(self):
#         event = _make_push_event(commits=[], ref="refs/heads/dev")
#         title, content = _github_event_to_entry(event)
#         self.assertIn("dev", title)
#         self.assertIn("user/repo", title)

#     def test_create_event(self):
#         payload = {"ref_type": "branch", "ref": "feature-x"}
#         event = _make_event("2", "CreateEvent", payload=payload)
#         title, content = _github_event_to_entry(event)
#         self.assertIn("branch", title)
#         self.assertIn("feature-x", title)

#     def test_pull_request_event(self):
#         payload = {
#             "action": "opened",
#             "pull_request": {"title": "My PR", "html_url": "https://github.com/pr/1", "number": 42},
#         }
#         event = _make_event("3", "PullRequestEvent", payload=payload)
#         title, _ = _github_event_to_entry(event)
#         self.assertIn("Opened", title)
#         self.assertIn("42", title)
#         self.assertIn("My PR", title)

#     def test_issues_event(self):
#         payload = {
#             "action": "closed",
#             "issue": {"title": "Bug report", "html_url": "https://github.com/issue/5", "number": 5},
#         }
#         event = _make_event("4", "IssuesEvent", payload=payload)
#         title, _ = _github_event_to_entry(event)
#         self.assertIn("Closed", title)
#         self.assertIn("5", title)

#     def test_watch_event(self):
#         event = _make_event("5", "WatchEvent", repo="someone/cool-lib")
#         title, _ = _github_event_to_entry(event)
#         self.assertIn("Starred", title)
#         self.assertIn("someone/cool-lib", title)

#     def test_fork_event(self):
#         payload = {"forkee": {"full_name": "me/cool-lib"}}
#         event = _make_event("6", "ForkEvent", repo="someone/cool-lib", payload=payload)
#         title, _ = _github_event_to_entry(event)
#         self.assertIn("Forked", title)
#         self.assertIn("me/cool-lib", title)

#     def test_release_event(self):
#         payload = {"release": {"tag_name": "v1.0.0", "html_url": "https://github.com/rel/1"}}
#         event = _make_event("7", "ReleaseEvent", payload=payload)
#         title, _ = _github_event_to_entry(event)
#         self.assertIn("v1.0.0", title)

#     def test_delete_event(self):
#         payload = {"ref_type": "branch", "ref": "old-branch"}
#         event = _make_event("8", "DeleteEvent", payload=payload)
#         title, _ = _github_event_to_entry(event)
#         self.assertIn("Deleted", title)
#         self.assertIn("old-branch", title)

#     def test_unknown_event_returns_empty(self):
#         event = _make_event("9", "SomeWeirdEvent")
#         title, content = _github_event_to_entry(event)
#         self.assertEqual(title, "")
#         self.assertEqual(content, "")

#     def test_returns_markdown_link_for_repo(self):
#         event = _make_event("10", "WatchEvent", repo="org/proj")
#         title, _ = _github_event_to_entry(event)
#         self.assertIn("https://github.com/org/proj", title)


# class SyncGithubActivityTests(TestCase):
#     """Integration-style tests for sync_github_activity (requests mocked)."""

#     def setUp(self):
#         self.user, self.author = make_user_and_author("gh_user")
#         self.author.github = "https://github.com/gh_user"
#         self.author.save()

#     def _mock_response(self, events):
#         mock_resp = MagicMock()
#         mock_resp.status_code = 200
#         mock_resp.json.return_value = events
#         return mock_resp

#     # @patch -> replaces requests.get inside entries/services.py with a MagicMock
#     # passes that mock in as the extra argument (mock_get)
#     # restores the real requests.get after the test finishes
#     @patch("entries.services.requests.get")
#     def test_creates_entry_for_new_push_event(self, mock_get):
#         events = [_make_push_event("evt1", commits=[{"message": "init commit"}])]
#         mock_get.return_value = self._mock_response(events)

#         sync_github_activity(self.author)

#         self.assertEqual(Entry.objects.filter(github_event_id="evt1").count(), 1)
#         entry = Entry.objects.get(github_event_id="evt1")
#         self.assertEqual(entry.visibility, "PUBLIC")
#         self.assertEqual(entry.content_type, "text/markdown")
#         self.assertEqual(entry.author, self.author)

#     @patch("entries.services.requests.get")
#     def test_does_not_duplicate_existing_event(self, mock_get):
#         Entry.objects.create(
#             author=self.author, title="old", content="old",
#             content_type="text/markdown", visibility="PUBLIC",
#             github_event_id="evt_dup",
#         )
#         events = [_make_push_event("evt_dup", commits=[{"message": "dup commit"}])]
#         mock_get.return_value = self._mock_response(events)

#         sync_github_activity(self.author)

#         self.assertEqual(Entry.objects.filter(github_event_id="evt_dup").count(), 1)

#     @patch("entries.services.requests.get")
#     def test_skips_author_with_no_github(self, mock_get):
#         self.author.github = ""
#         self.author.save()

#         sync_github_activity(self.author)

#         mock_get.assert_not_called()
#         self.assertFalse(Entry.objects.filter(github_event_id__gt="").exists())

#     @patch("entries.services.requests.get")
#     def test_handles_non_200_response_gracefully(self, mock_get):
#         mock_resp = MagicMock()
#         mock_resp.status_code = 403
#         mock_get.return_value = mock_resp

#         sync_github_activity(self.author)  # should not raise

#         self.assertFalse(Entry.objects.filter(github_event_id__gt="").exists())

#     @patch("entries.services.requests.get")
#     def test_handles_network_error_gracefully(self, mock_get):
#         mock_get.side_effect = Exception("network error")

#         sync_github_activity(self.author)  # should not raise

#         self.assertFalse(Entry.objects.filter(github_event_id__gt="").exists())

#     @patch("entries.services.requests.get")
#     def test_skips_unknown_event_type(self, mock_get):
#         events = [_make_event("evt_unk", "UnknownEvent")]
#         mock_get.return_value = self._mock_response(events)

#         sync_github_activity(self.author)

#         self.assertFalse(Entry.objects.filter(github_event_id="evt_unk").exists())

#     @patch("entries.services.requests.get")
#     def test_imports_multiple_events(self, mock_get):
#         events = [
#             _make_push_event("e1", commits=[{"message": "commit A"}]),
#             _make_event("e2", "WatchEvent", repo="other/repo"),
#             _make_event("e3", "CreateEvent", payload={"ref_type": "branch", "ref": "main"}),
#         ]
#         mock_get.return_value = self._mock_response(events)

#         sync_github_activity(self.author)

#         self.assertEqual(Entry.objects.filter(github_event_id__in=["e1", "e2", "e3"]).count(), 3)

#     @patch("entries.services.cache")
#     @patch("entries.services.requests.get")
#     def test_cache_throttle_prevents_second_sync(self, mock_get, mock_cache):
#         # Simulate cache hit on second call
#         mock_cache.get.return_value = True

#         sync_github_activity(self.author)

#         mock_get.assert_not_called()

#     @patch("entries.services.requests.get")
#     def test_username_extracted_from_github_url(self, mock_get):
#         self.author.github = "https://github.com/myusername/"
#         self.author.save()
#         mock_get.return_value = self._mock_response([])

#         sync_github_activity(self.author)

#         call_url = mock_get.call_args[0][0]
#         self.assertIn("myusername", call_url)

#     @patch("entries.services.requests.get")
#     def test_push_event_without_commits_still_creates_entry(self, mock_get):
#         events = [_make_push_event("evt_nc", commits=[], ref="refs/heads/feature")]
#         mock_get.return_value = self._mock_response(events)

#         sync_github_activity(self.author)

#         self.assertEqual(Entry.objects.filter(github_event_id="evt_nc").count(), 1)
#         entry = Entry.objects.get(github_event_id="evt_nc")
#         self.assertIn("feature", entry.title)
