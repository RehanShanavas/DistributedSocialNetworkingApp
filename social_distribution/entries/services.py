import requests
from django.core.cache import cache
from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.db.models import Q
from social.services import get_followers, get_followings, get_friends_using

from .models import Entry


def get_entries_for(a):
    # Return all entries visible to author "a".
    # Includes:
    # - All PUBLIC entries
    # - UNLISTED entries from authors "a" follows
    # - "a"'s own UNLISTED entries
    # - FRIENDS entries from mutual followers (friends)
    # - "a"'s own FRIENDS entries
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
    # Return paginated PUBLIC entries written by author "a".
    # Returns (page_data, total_count).
    # If the page number is invalid, returns (None, None).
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
    # Return paginated PUBLIC and UNLISTED entries written by author "a".
    # Used when the viewer has follower-level access.
    # Returns (page_data, total_count).
    unlisted = Entry.objects.filter(
                                    Q(visibility="PUBLIC", author=a) |
                                    Q(visibility="UNLISTED", author=a)
                                   ).order_by("-published")

    paginator = Paginator(unlisted, size)

    try:
        data = paginator.get_page(page_num)
    except (PageNotAnInteger, EmptyPage):
        return (None, None)

    return (data, unlisted.count())

def get_friends_author_access(a, page_num, size):
    # Return paginated PUBLIC, UNLISTED, and FRIENDS entries
    # written by author "a".
    # Used when the viewer is a friend of the author.
    # Returns (page_data, total_count).
    friends = Entry.objects.filter(
                                   Q(visibility="PUBLIC", author=a) |
                                   Q(visibility="UNLISTED", author=a) |
                                   Q(visibility="FRIENDS", author=a)
                                  ).order_by("-published")

    paginator = Paginator(friends, size)

    try:
        data = paginator.get_page(page_num)
    except (PageNotAnInteger, EmptyPage):
        return (None, None)

    return (data, friends.count())

#github activity
def sync_github_activity(author):
    if not author.github:
        return
    cache_key = f'github_sync_{author.id}'
    if cache.get(cache_key):
        return
    cache.set(cache_key, True, 60 * 0)  # throttle: 15 minutes

    username = author.github.rstrip('/').split('/')[-1]
    try:
        resp = requests.get(
            f'https://api.github.com/users/{username}/events/public',
            timeout=5,
            headers={'Accept': 'application/vnd.github+json'},
        )
        if resp.status_code != 200:
            return
        events = resp.json()
    except Exception:
        return

    for event in events:
        event_id = str(event.get('id', ''))
        if not event_id:
            continue
        if Entry.objects.filter(github_event_id=event_id).exists():
            continue
        title, content = _github_event_to_entry(event)
        if not title:
            continue
        Entry.objects.create(
            author=author,
            title=title,
            content=content,
            content_type='text/markdown',
            visibility='PUBLIC',
            github_event_id=event_id,
        )


def _github_event_to_entry(event):
    etype = event.get('type', '')
    repo = event.get('repo', {}).get('name', 'unknown/repo')
    repo_url = f'https://github.com/{repo}'
    payload = event.get('payload', {})

    if etype == 'PushEvent':
        branch = payload.get('ref', '').replace('refs/heads/', '') or 'main'
        commits = payload.get('commits', [])
        if commits:
            messages = '\n'.join(
                f'- {c["message"].splitlines()[0]}' for c in commits[:5]
            )
            title = f'Pushed {len(commits)} commit(s) to [{repo}]({repo_url})'
            content = f'**Pushed to [{repo}]({repo_url})**\n\n{messages}'
        else:
            title = f'Pushed to `{branch}` on [{repo}]({repo_url})'
            content = title

    elif etype == 'CreateEvent':
        ref_type = payload.get('ref_type', 'repository')
        ref = payload.get('ref') or repo
        title = f'Created {ref_type} `{ref}` in [{repo}]({repo_url})'
        content = title

    elif etype == 'PullRequestEvent':
        action = payload.get('action', 'updated')
        pr = payload.get('pull_request', {})
        pr_title = pr.get('title', 'a pull request')
        pr_url = pr.get('html_url', repo_url)
        number = pr.get('number', '')
        title = f'{action.capitalize()} PR #{number}: [{pr_title}]({pr_url})'
        content = title

    elif etype == 'IssuesEvent':
        action = payload.get('action', 'updated')
        issue = payload.get('issue', {})
        issue_title = issue.get('title', 'an issue')
        issue_url = issue.get('html_url', repo_url)
        number = issue.get('number', '')
        title = f'{action.capitalize()} issue #{number}: [{issue_title}]({issue_url})'
        content = title

    elif etype == 'WatchEvent':
        title = f'Starred [{repo}]({repo_url})'
        content = title

    elif etype == 'ForkEvent':
        forkee = payload.get('forkee', {}).get('full_name', repo)
        title = f'Forked [{repo}]({repo_url}) → `{forkee}`'
        content = title

    elif etype == 'ReleaseEvent':
        release = payload.get('release', {})
        tag = release.get('tag_name', 'a release')
        release_url = release.get('html_url', repo_url)
        title = f'Released [{tag}]({release_url}) on [{repo}]({repo_url})'
        content = title

    elif etype == 'DeleteEvent':
        ref_type = payload.get('ref_type', 'ref')
        ref = payload.get('ref', '')
        title = f'Deleted {ref_type} `{ref}` in [{repo}]({repo_url})'
        content = title

    else:
        return '', ''

    return title, content
