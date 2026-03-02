from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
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

def get_public_author_access(a, page_num, size):
    public =  Entry.objects.filter(
                                   visibility="PUBLIC",
                                   author=a
                                   ).order_by("-published")

    paginator = Paginator(public, size)

    try:
        data = paginator.get_page(page_num)
    except (PageNotAnInteger, EmptyPage):
        return (None, None)

    return (data, public.count())

def get_unlisted_author_access(a, page_num, size):
    unlisted = Entry.objects.filter(
                                    Q(visibility="PUBLIC", author=a) |
                                    Q(visiblity="UNLISTED", author=a)
                                   ).order_by("-published")

    paginator = Paginator(unlisted, size)

    try:
        data = paginator.get_page(page_num)
    except (PageNotAnInteger, EmptyPage):
        return (None, None)

    return (data, unlisted.count())

def get_friends_author_access(a, page_num, size):
    friends = Entry.objects.filter(
                                   Q(visibility="PUBLIC", author=a) |
                                   Q(visibility="UNLISTED", author=a) |
                                   Q(visibility="FREINDS", author=a)
                                  ).order_by("-published")

    paginator = Paginator(friends, size)

    try:
        data = paginator.get_page(page_num)
    except (PageNotAnInteger, EmptyPage):
        return (None, None)

    return (data, friends.count())
