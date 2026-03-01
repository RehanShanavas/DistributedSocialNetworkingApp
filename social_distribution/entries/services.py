from django.db.models import Q
from social.services import get_followers, get_followings, get_friends_using

from .models import Entry


def get_entries_for(a):
    following = set(get_followings(a).values_list('target', flat=True))
    followers = set(get_followers(a).values_list('actor', flat=True))
    friends = get_friends_using(followers, following)

    return Entry.objects.filter(
                                Q(visibility="PUBLIC") |
                                Q(visibility="UNLISTED",
                                  author__in=following) |
                                Q(visibility="UNLISTED",
                                  author=a) |
                                Q(visibility="FRIENDS",
                                  author__in=friends) |
                                Q(visibility="FRIENDS",
                                  author=a)
                                ).order_by("-published")
