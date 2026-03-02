from .models import Follow


def is_following(a, b):
    # Return True if author "a" is following author "b"
    # (only counts ACCEPTED follow relationships).
    return Follow.objects.filter(actor=a, target=b, status="ACCEPTED").exists()


def is_friend(a, b):
    # Return True if both authors follow each other.
    # Friendship is mutual following.
    return (
        is_following(a, b) and
        is_following(b, a)
    )


def get_follow_requests(a):
    # Return all pending follow requests where "a" is the target.
    return Follow.objects.filter(target=a, status="PENDING")

def get_followings(a):
    # Return all authors that "a" is currently following
    # (only ACCEPTED relationships).
    return Follow.objects.filter(actor=a, status="ACCEPTED")

def get_followers(a):
    # Return all authors who are following "a"
    # (only ACCEPTED relationships).
    return Follow.objects.filter(target=a, status="ACCEPTED")

def get_friends_of(a):
    # Return a set of authors who are mutual followers of "a".
    # These are authors that "a" follows AND who follow "a" back.
    following = set(get_followings(a).values_list('target', flat=True))
    followers = set(get_followers(a).values_list('actor', flat=True))

    return following.intersection(followers)

def get_friends_using(followers: set, following: set):
    # Return the intersection of two sets:
    # authors who are both followers and following (mutual).
    return followers.intersection(following)
