from .models import Follow

def is_following(a, b):
    return Follow.objects.filter(actor=a, target=b, status="ACCEPTED").exists()


def is_friend(a, b):
    return (
        is_following(a, b) and
        is_following(b, a)
    )
