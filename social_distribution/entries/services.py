import requests
from django.core.cache import cache
from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.db.models import Q

from social.models import Follow
from social.services import get_followers, get_followings, get_friends_using

from .models import Comment, CommentLike, Entry, Like

# ---------------------------------------------------------------------------
# Stream / feed helpers
# ---------------------------------------------------------------------------

def get_entries_for(a):
    """
    Return all entries visible to author "a", ordered most-recent-first.

    Includes:
    - All PUBLIC entries (from any author known to this node)
    - UNLISTED entries from authors "a" follows (or "a" themselves)
    - FRIENDS entries from mutual followers of "a" (or "a" themselves)

    Excludes DELETED entries.
    """
    following = set(get_followings(a).values_list("target", flat=True))
    followers = set(get_followers(a).values_list("actor", flat=True))
    friends = get_friends_using(followers, following)

    return Entry.objects.filter(
        Q(visibility="PUBLIC") |
        Q(visibility="UNLISTED", author__in=following) |
        Q(visibility="UNLISTED", author=a) |
        Q(visibility="FRIENDS", author__in=friends) |
        Q(visibility="FRIENDS", author=a)
    ).exclude(visibility="DELETED").order_by("-published")


def get_public_author_access(a, page_num, size):
    """
    Return paginated PUBLIC entries written by author "a".
    Returns (page_data, total_count) or (None, None) on bad page number.
    """
    public = Entry.objects.filter(
        visibility="PUBLIC",
        author=a,
    ).order_by("-published")

    paginator = Paginator(public, size)
    try:
        data = paginator.page(page_num)
    except (PageNotAnInteger, EmptyPage):
        return None, None

    return data, public.count()


def get_unlisted_author_access(a, page_num, size):
    """
    Return paginated PUBLIC and UNLISTED entries written by author "a".
    Used when the viewer has follower-level access.
    Returns (page_data, total_count) or (None, None) on bad page number.
    """
    qs = Entry.objects.filter(
        Q(visibility="PUBLIC", author=a) |
        Q(visibility="UNLISTED", author=a)
    ).order_by("-published")

    paginator = Paginator(qs, size)
    try:
        data = paginator.page(page_num)
    except (PageNotAnInteger, EmptyPage):
        return None, None

    return data, qs.count()


def get_friends_author_access(a, page_num, size):
    """
    Return paginated PUBLIC, UNLISTED, and FRIENDS entries written by author "a".
    Used when the viewer is a friend of the author.
    Returns (page_data, total_count) or (None, None) on bad page number.
    """
    qs = Entry.objects.filter(
        Q(visibility="PUBLIC", author=a) |
        Q(visibility="UNLISTED", author=a) |
        Q(visibility="FRIENDS", author=a)
    ).order_by("-published")

    paginator = Paginator(qs, size)
    try:
        data = paginator.page(page_num)
    except (PageNotAnInteger, EmptyPage):
        return None, None

    return data, qs.count()


# ---------------------------------------------------------------------------
# Distribution / fanout
# ---------------------------------------------------------------------------

def fanout_comment(comment: Comment) -> None:
    """
    Push a comment to every remote inbox that should receive it.
    """
    author = comment.entry.author
    entry = comment.entry

    print("FANOUT_COMMENT")

    if entry.visibility in ("PUBLIC", "UNLISTED", "DELETED"):
        # Everyone who follows this author should receive the entry
        recipient_follows = Follow.objects.filter(
            target=author,
            status="ACCEPTED",
        ).select_related("actor")

    elif entry.visibility == "FRIENDS":
        # Only mutual followers (friends) receive friends-only entries
        follower_ids = Follow.objects.filter(
            target=author,
            status="ACCEPTED",
        ).values_list("actor_id", flat=True)

        recipient_follows = Follow.objects.filter(
            actor=author,
            status="ACCEPTED",
            target_id__in=follower_ids,
        ).select_related("target")

        # recipient_follows here are the *outgoing* follows from author → friend.
        # We need the friend Author objects, which are in follow.target.
        remote_friends = [f.target for f in recipient_follows if f.target.is_remote]
        _push_comment_to_authors(comment, remote_friends)
        return

    else:
        return

    remote_recipients = [f.actor for f in recipient_follows if f.actor.is_remote]
    _push_comment_to_authors(comment, remote_recipients)

def fanout_like(like: Like) -> None:
    """
    Push a like to every remote inbox that should receive it.
    """
    author = like.entry.author
    entry = like.entry

    if entry.visibility in ("PUBLIC", "UNLISTED", "DELETED"):
        # Everyone who follows this author should receive the entry
        recipient_follows = Follow.objects.filter(
            target=author,
            status="ACCEPTED",
        ).select_related("actor")

    elif entry.visibility == "FRIENDS":
        # Only mutual followers (friends) receive friends-only entries
        follower_ids = Follow.objects.filter(
            target=author,
            status="ACCEPTED",
        ).values_list("actor_id", flat=True)

        recipient_follows = Follow.objects.filter(
            actor=author,
            status="ACCEPTED",
            target_id__in=follower_ids,
        ).select_related("target")

        # recipient_follows here are the *outgoing* follows from author → friend.
        # We need the friend Author objects, which are in follow.target.
        remote_friends = [f.target for f in recipient_follows if f.target.is_remote]
        _push_like_to_authors(like, remote_friends)
        return

    else:
        return

    remote_recipients = [f.actor for f in recipient_follows if f.actor.is_remote]
    _push_like_to_authors(like, remote_recipients)

def fanout_comment_like(like: CommentLike) -> None:
    """
    Push a comment like to every remote inbox that should receive it.
    """
    author = like.comment.entry.author
    entry = like.comment.entry

    if entry.visibility in ("PUBLIC", "UNLISTED", "DELETED"):
        # Everyone who follows this author should receive the entry
        recipient_follows = Follow.objects.filter(
            target=author,
            status="ACCEPTED",
        ).select_related("actor")

    elif entry.visibility == "FRIENDS":
        # Only mutual followers (friends) receive friends-only entries
        follower_ids = Follow.objects.filter(
            target=author,
            status="ACCEPTED",
        ).values_list("actor_id", flat=True)

        recipient_follows = Follow.objects.filter(
            actor=author,
            status="ACCEPTED",
            target_id__in=follower_ids,
        ).select_related("target")

        # recipient_follows here are the *outgoing* follows from author → friend.
        # We need the friend Author objects, which are in follow.target.
        remote_friends = [f.target for f in recipient_follows if f.target.is_remote]
        _push_comment_like_to_authors(like, remote_friends)
        return

    else:
        return

    remote_recipients = [f.actor for f in recipient_follows if f.actor.is_remote]
    _push_comment_like_to_authors(like, remote_recipients)

def fanout_entry(entry: Entry) -> None:
    """
    Push an entry to every remote inbox that should receive it.

    Visibility rules:
    - PUBLIC    → all accepted followers (remote only; local authors see it via stream)
    - UNLISTED  → all accepted followers (same as PUBLIC)
    - FRIENDS   → only mutual followers (friends)
    - DELETED   → all accepted followers (so remote nodes can remove it from stream)

    Import is deferred to avoid circular imports between entries ↔ api.
    """
    # Deferred imports to avoid circular dependency
    from api.serializers import AuthorSerializer, EntrySerializer
    from api.services import send_post_request

    author = entry.author

    if entry.visibility in ("PUBLIC", "UNLISTED", "DELETED"):
        # Everyone who follows this author should receive the entry
        recipient_follows = Follow.objects.filter(
            target=author,
            status="ACCEPTED",
        ).select_related("actor")

    elif entry.visibility == "FRIENDS":
        # Only mutual followers (friends) receive friends-only entries
        follower_ids = Follow.objects.filter(
            target=author,
            status="ACCEPTED",
        ).values_list("actor_id", flat=True)

        recipient_follows = Follow.objects.filter(
            actor=author,
            status="ACCEPTED",
            target_id__in=follower_ids,
        ).select_related("target")

        # recipient_follows here are the *outgoing* follows from author → friend.
        # We need the friend Author objects, which are in follow.target.
        remote_friends = [f.target for f in recipient_follows if f.target.is_remote]
        _push_entry_to_authors(entry, remote_friends)
        return

    else:
        return

    remote_recipients = [f.actor for f in recipient_follows if f.actor.is_remote]
    _push_entry_to_authors(entry, remote_recipients)


def _push_comment_to_authors(comment: Comment, authors) -> None:
    from api.services import make_comment_serializer, send_post_request
    from api.node_adapters import get_comment_payload_for

    serializer = make_comment_serializer(comment)
    if serializer is None or not serializer.is_valid():
        print(f"fanout_comment: serializer invalid for {comment.serial}")
        if serializer is not None:
            print(f"fanout_comment: serializer errors: {serializer.errors}")
        return

    data = serializer.data
    for author in authors:
        inbox_url = author.fqid.rstrip("/") + "/inbox/"
        payload = get_comment_payload_for(comment, dict(data), author.fqid)
        try:
            send_post_request(inbox_url, payload)
        except Exception as exc:
            print(f"fanout_comment: failed to push to {inbox_url}: {exc}")

def _push_like_to_authors(like: Like, authors) -> None:
    from api.serializers import LikeSerializer
    from api.services import send_post_request
    from api.node_adapters import get_like_payload

    serializer = LikeSerializer(like)
    data = serializer.data

    for author in authors:
        inbox_url = author.fqid.rstrip("/") + "/inbox/"
        payload = get_like_payload(like, author.fqid)
        try:
            send_post_request(inbox_url, payload)
        except Exception as exc:
            print(f"fanout_like: failed to push to {inbox_url}: {exc}")

def _push_comment_like_to_authors(comment_like: CommentLike, authors) -> None:
    from api.serializers import CommentLikeSerializer
    from api.services import send_post_request
    from api.node_adapters import get_comment_like_payload

    serializer = CommentLikeSerializer(comment_like)
    data = serializer.data

    for author in authors:
        inbox_url = author.fqid.rstrip("/") + "/inbox/"
        payload = get_comment_like_payload(comment_like, author.fqid)
        try:
            send_post_request(inbox_url, payload)
        except Exception as exc:
            print(f"fanout_comment_like: failed to push to {inbox_url}: {exc}")

def _push_entry_to_authors(entry: Entry, authors) -> None:
    from api.node_adapters import get_entry_payload_for
    from api.services import make_entry_serializer, send_post_request

    serializer = make_entry_serializer(entry.author, entry)
    if serializer is None or not serializer.is_valid():
        print(f"fanout_entry: serializer invalid for {entry.serial}")
        if serializer is not None:
            print(f"fanout_entry: serializer errors: {serializer.errors}")
        return

    data = serializer.data

    for author in authors:
        inbox_url = author.fqid.rstrip("/") + "/inbox/"
        # Adapt the payload to whatever format this recipient node expects
        payload = get_entry_payload_for(entry, data, author.fqid)
        try:
            send_post_request(inbox_url, payload)
        except Exception as exc:
            print(f"fanout_entry: failed to push to {inbox_url}: {exc}")


# ---------------------------------------------------------------------------
# GitHub activity sync
# ---------------------------------------------------------------------------

def sync_github_activity(author) -> None:
    """
    Fetch the author's recent public GitHub events and create Entry objects
    for any events not yet recorded (de-duplicated by github_event_id).

    Throttled to once per session via Django cache (cache timeout = 0 means
    the cache entry expires immediately — change to e.g. 60*15 for 15 minutes).
    """
    if not author.github:
        return

    cache_key = f"github_sync_{author.id}"
    if cache.get(cache_key):
        return
    # Set to a short non-zero value so repeated page loads don't hammer GitHub.
    cache.set(cache_key, True, 60 * 15)

    username = author.github.rstrip("/").split("/")[-1]
    try:
        resp = requests.get(
            f"https://api.github.com/users/{username}/events/public",
            timeout=5,
            headers={"Accept": "application/vnd.github+json"},
        )
        if resp.status_code != 200:
            return
        events = resp.json()
    except Exception:
        return

    for event in events:
        event_id = str(event.get("id", ""))
        if not event_id:
            continue
        if Entry.objects.filter(github_event_id=event_id).exists():
            continue

        title, content = _github_event_to_entry(event)
        if not title:
            continue

        entry = Entry.objects.create(
            author=author,
            title=title,
            content=content,
            content_type="text/markdown",
            visibility="PUBLIC",
            github_event_id=event_id,
        )

        # Push new GitHub entries to remote followers immediately
        try:
            fanout_entry(entry)
        except Exception as exc:
            print(f"sync_github_activity: fanout failed for event {event_id}: {exc}")


def _github_event_to_entry(event: dict) -> tuple[str, str]:
    """
    Convert a GitHub API event dict into (title, content) strings.
    Returns ('', '') for unhandled event types.
    """
    etype = event.get("type", "")
    repo = event.get("repo", {}).get("name", "unknown/repo")
    repo_url = f"https://github.com/{repo}"
    payload = event.get("payload", {})

    if etype == "PushEvent":
        branch = payload.get("ref", "").replace("refs/heads/", "") or "main"
        commits = payload.get("commits", [])
        if commits:
            messages = "\n".join(
                f"- {c['message'].splitlines()[0]}" for c in commits[:5]
            )
            title = f"Pushed {len(commits)} commit(s) to [{repo}]({repo_url})"
            content = f"**Pushed to [{repo}]({repo_url})**\n\n{messages}"
        else:
            title = f"Pushed to `{branch}` on [{repo}]({repo_url})"
            content = title

    elif etype == "CreateEvent":
        ref_type = payload.get("ref_type", "repository")
        ref = payload.get("ref") or repo
        title = f"Created {ref_type} `{ref}` in [{repo}]({repo_url})"
        content = title

    elif etype == "PullRequestEvent":
        action = payload.get("action", "updated")
        pr = payload.get("pull_request", {})
        pr_title = pr.get("title", "a pull request")
        pr_url = pr.get("html_url", repo_url)
        number = pr.get("number", "")
        title = f"{action.capitalize()} PR #{number}: [{pr_title}]({pr_url})"
        content = title

    elif etype == "IssuesEvent":
        action = payload.get("action", "updated")
        issue = payload.get("issue", {})
        issue_title = issue.get("title", "an issue")
        issue_url = issue.get("html_url", repo_url)
        number = issue.get("number", "")
        title = f"{action.capitalize()} issue #{number}: [{issue_title}]({issue_url})"
        content = title

    elif etype == "WatchEvent":
        title = f"Starred [{repo}]({repo_url})"
        content = title

    elif etype == "ForkEvent":
        forkee = payload.get("forkee", {}).get("full_name", repo)
        title = f"Forked [{repo}]({repo_url}) → `{forkee}`"
        content = title

    elif etype == "ReleaseEvent":
        release = payload.get("release", {})
        tag = release.get("tag_name", "a release")
        release_url = release.get("html_url", repo_url)
        title = f"Released [{tag}]({release_url}) on [{repo}]({repo_url})"
        content = title

    elif etype == "DeleteEvent":
        ref_type = payload.get("ref_type", "ref")
        ref = payload.get("ref", "")
        title = f"Deleted {ref_type} `{ref}` in [{repo}]({repo_url})"
        content = title

    else:
        return "", ""

    return title, content
