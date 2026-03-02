from .models import Follow


def is_following(a, b):
    return Follow.objects.filter(actor=a, target=b, status="ACCEPTED").exists()


def is_friend(a, b):
    return (
        is_following(a, b) and
        is_following(b, a)
    )


def get_follow_requests(a):
    return Follow.objects.filter(target=a, status="PENDING")

def get_followings(a):
    return Follow.objects.filter(actor=a, status="ACCEPTED")

def get_followers(a):
    return Follow.objects.filter(target=a, status="ACCEPTED")

def get_friends_of(a):
    following = set(get_followings(a).values_list('target', flat=True))
    followers = set(get_followers(a).values_list('actor', flat=True))

    return following.intersection(followers)

def get_friends_using(followers: set, following: set):
    return followers.intersection(following)
