# from rest_framework.test import APITestCase
# from django.urls import reverse
# from authors.models import Author
# from social.models import Follow
# from django.contrib.auth.models import User


# class FollowAPITest(APITestCase):

#     def setUp(self):
#         self.user1 = User.objects.create_user(username="u1", password="pass")
#         self.user2 = User.objects.create_user(username="u2", password="pass")

#         self.author1 = Author.objects.create(user=self.user1, display_name="A1")
#         self.author2 = Author.objects.create(user=self.user2, display_name="A2")

#     def test_send_follow_request(self):
#         self.client.login(username="u1", password="pass")

#         url = reverse("social:toggle_follow", args=[self.author2.serial])
#         response = self.client.get(url)

#         self.assertEqual(response.status_code, 200)
#         self.assertEqual(Follow.objects.count(), 1)
#         self.assertEqual(Follow.objects.first().status, "PENDING")
        
#     def test_approve_follow(self):
#         Follow.objects.create(
#             actor=self.author1,
#             target=self.author2,
#             status="PENDING"
#         )

#         self.client.login(username="u2", password="pass")

#         follow = Follow.objects.first()
#         url = reverse("social:approve_follow", args=[follow.id])
#         response = self.client.get(url)

#         follow.refresh_from_db()

#         self.assertEqual(follow.status, "ACCEPTED")
    
#     def test_friendship_requires_mutual_follow(self):
#         Follow.objects.create(actor=self.author1, target=self.author2, status="ACCEPTED")

#         from social.services import is_friend

#         self.assertFalse(is_friend(self.author1, self.author2))

#         Follow.objects.create(actor=self.author2, target=self.author1, status="ACCEPTED")

#         self.assertTrue(is_friend(self.author1, self.author2))