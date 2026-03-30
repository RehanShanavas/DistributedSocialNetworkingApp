def format_fqid(fqid):
    return fqid.rstrip("/")

def get_follow_payload(actor, target):
    """
    Build a follow payload based on the target node's expected format.
    """
    target_fqid = target.fqid

    # Snow team expects "followrequest" type with fqid strings
    if "cmput404-snow" in target_fqid or "dionsnow" in target_fqid:
        return {
            "type": "followrequest",
            "actor": actor.fqid.rstrip("/"),
            "object": target_fqid.rstrip("/"),
        }
    if "mintcream" in target_fqid:
        from datetime import datetime

        from api.serializers import AuthorSerializer
        return {
            "type": "follow",
            "follower": AuthorSerializer(actor).data,
            "following": AuthorSerializer(target).data,
            "summary": f"{actor.display_name} wants to follow {target.display_name}",
            "accepted": False,
            "created_at": datetime.now().isoformat()
    }

    # Default format
    from api.serializers import FollowSerializer
    from social.models import Follow
    follow = Follow.objects.filter(actor=actor, target=target).first()
    if follow:
        return FollowSerializer(follow).data
    return {
        "type": "Follow",
        "actor": actor.fqid,
        "object": target_fqid,
    }


def get_accept_payload(target_author, follow):
    """
    Build an accept payload based on the actor's node format.
    target_author = the local author who is accepting (follow.target)
    follow = the Follow object
    """
    actor_fqid = follow.actor.fqid

    # Snow team expects "followaccept" type
    if "cmput404-snow" in actor_fqid or "dionsnow" in actor_fqid:
        return {
            "type": "followaccept",
            "actor": actor_fqid.rstrip("/"),
            "object": target_author.fqid.rstrip("/"),
        }

    # Default format
    return {
        "type": "Accept",
        "actor": target_author.fqid,
        "object": {
            "type": "Follow",
            "actor": actor_fqid,
            "object": target_author.fqid,
        }
    }


def get_reject_payload(actor, follow):
    """
    Build a reject/unfollow payload based on the target node's expected format.

    actor  = the author sending the Reject or Unfollow
               - for reject_follow:  this is follow.target (the person who received and is rejecting)
               - for unfollow:       this is follow.actor  (the person who originally followed)
    follow = the Follow object (actor=requester, target=recipient)
    """
    # Who originally sent the follow request, and who received it
    follow_actor_fqid  = follow.actor.fqid   # the requester
    follow_target_fqid = follow.target.fqid  # the recipient

    # Snow team: check whichever side belongs to their node
    if "cmput404-snow" in follow_actor_fqid or "cmput404-snow" in follow_target_fqid or "dionsnow" in follow_actor_fqid or "dionsnow" in follow_target_fqid:
        return {
            "type": "followdeny",
            "actor": follow_actor_fqid.rstrip("/"),   # Snow — who sent the follow
            "object": follow_target_fqid.rstrip("/"),
        }

    # Default ActivityPub-style Reject:
    # actor  = whoever is sending the Reject (rejecter or unfollower)
    # object = the original Follow activity being rejected
    return {
        "type": "Reject",
        "actor": actor.fqid,
        "object": {
            "type": "Follow",
            "actor": follow_actor_fqid,   # who sent the follow
            "object": follow_target_fqid, # who received it
        }
    }


def get_entry_payload(entry, default_data: dict, request=None) -> dict:
    """
    Return the inbox payload for an entry, adapted to the recipient node's format.

    entry        = the Entry model instance being sent
    default_data = the already-serialized dict your EntrySerializer produced
    request      = optional Django request (used to build absolute image URLs)

    Call this in _push_entry_to_authors instead of sending default_data directly:

        payload = get_entry_payload(entry, data, request=None)
        send_post_request(inbox_url, payload)
    """
    recipient_fqid = ""  # populated per-call; see _push_entry_to_authors usage note below

    # Snow team expects a flat "post" object — no nested author object,
    # snake_case content_type, and no likes/comments wrappers.
    # Check the entry author's fqid or pass recipient_fqid from the call site.
    author_fqid = entry.author.fqid if entry.author else ""

    def _snow_payload():
        _author_fqid = author_fqid.rstrip("/")
        images = default_data.get("images") or []
        # If images are nested objects (e.g. from your serializer), flatten to URL strings
        flat_images = []
        for img in images:
            if isinstance(img, str):
                flat_images.append(img)
            elif isinstance(img, dict):
                flat_images.append(img.get("id") or img.get("url") or "")

        return {
            "type": "post",
            "id": default_data.get("id", ""),
            "title": default_data.get("title", ""),
            "description": default_data.get("description", ""),
            "content": default_data.get("content", ""),
            # Snow uses snake_case; your serializer outputs "contentType"
            "content_type": (
                default_data.get("content_type")
                or default_data.get("contentType")
                or "text/plain"
            ),
            "published": str(default_data.get("published", "")),
            "updated": str(default_data.get("updated", default_data.get("published", ""))),
            "visibility": default_data.get("visibility", "PUBLIC"),
            # Snow expects author as a flat FQID string, not a nested object
            "author": (
                _author_fqid
                if _author_fqid
                else (default_data.get("author") or "")
            ),
            "images": flat_images,
        }

    # We can't know the recipient fqid here without it being passed in,
    # so expose a helper that _push_entry_to_authors can call per-recipient.
    return _snow_payload  # returns the builder; see usage below


def _snow_author_object(author):
    """
    Build the nested author object Snow's Royal Blue branch expects.
    fqid has a trailing slash; host is the base URL without /api/.
    """
    fqid = (author.fqid or "").rstrip("/")
    host = fqid[:fqid.find("api/")] if "api/" in fqid else ""
    return {
        "type": "author",
        "fqid": fqid + "/",
        "displayName": author.display_name or "",
        "github": author.github or "",
        "profileImage": author.profile_image or "",
        "host": host,
        "web": fqid.replace("/api/", "/"),
        "description": author.description or "",
    }


def get_like_payload(like, recipient_fqid: str) -> dict:
    from api.serializers import LikeSerializer
    default_data = LikeSerializer(like).data
    if "cmput404-snow" in recipient_fqid or "dionsnow" in recipient_fqid:
        author = like.author
        author_fqid = (author.fqid or "").rstrip("/")
        # Snow Royal Blue branch expects: fqid (not actor), nested author object
        # with trailing slash, and object as the entry fqid
        like_serial = like.fqid.rstrip("/").split("/")[-1] if like.fqid else str(like.serial)
        entry_fqid = (like.entry.fqid or "").rstrip("/") if like.entry else ""
        return {
            "type": "like",
            "fqid": f"{author_fqid}/liked/{like_serial}",
            "author": _snow_author_object(author),
            "object": entry_fqid,
            "published": str(like.published) if hasattr(like, "published") else "",
        }
    return dict(default_data)


def get_comment_like_payload(like, recipient_fqid: str) -> dict:
    from api.serializers import CommentLikeSerializer
    default_data = CommentLikeSerializer(like).data
    if "cmput404-snow" in recipient_fqid or "dionsnow" in recipient_fqid:
        author = like.author
        comment = like.comment
        comment_fqid = (comment.fqid or "").rstrip("/") if hasattr(comment, "fqid") else ""
        # Snow expects type "like-cmt", author object, object = entry fqid, cmt-id = comment fqid
        entry_fqid = (comment.entry.fqid or "").rstrip("/") if comment and comment.entry else ""
        like_serial = like.fqid.rstrip("/").split("/")[-1] if like.fqid else str(like.serial)
        return {
            "type": "like-cmt",
            "author": _snow_author_object(author),
            "published": str(like.published) if hasattr(like, "published") else "",
            "id": f"{(author.fqid or '').rstrip('/')}/liked/{like_serial}",
            "object": entry_fqid,
            "cmt-id": comment_fqid,
        }
    return dict(default_data)


def get_comment_payload_for(comment, recipient_fqid: str) -> dict:
    """
    Build a comment inbox payload adapted to the recipient node's format.

    comment        = Comment model instance
    recipient_fqid = the inbox owner's fqid

    Call this instead of sending your CommentSerializer output directly when
    posting a comment to a Snow node's inbox.
    """
    if "cmput404-snow" in recipient_fqid or "dionsnow" in recipient_fqid:
        author = comment.author
        comment_fqid = (comment.fqid or "").rstrip("/")
        entry_fqid = (comment.entry.fqid or "").rstrip("/") if comment.entry else ""
        # Snow Royal Blue branch: author with fqid (no trailing slash),
        # id = comment fqid, entry = entry fqid, contentType = text/plain
        author_fqid = (author.fqid or "").rstrip("/")
        return {
            "type": "comment",
            "author": {
                "type": "author",
                "fqid": author_fqid,
                "displayName": author.display_name or "",
                "github": author.github or "",
                "profileImage": author.profile_image or "",
                "host": author_fqid[:author_fqid.find("api/")] if "api/" in author_fqid else "",
                "web": author_fqid.replace("/api/", "/"),
                "description": author.description or "",
            },
            "comment": comment.content or "",
            "contentType": "text/plain",
            "published": comment.created.isoformat() if hasattr(comment, "created") else "",
            "id": comment_fqid,
            "entry": entry_fqid,
        }

    # Default: your standard CommentSerializer output
    from api.serializers import CommentSerializer
    return CommentSerializer(comment).data


def get_entry_payload_for(entry, default_data: dict, recipient_fqid: str) -> dict:
    """
    Return the inbox payload for an entry adapted to a specific recipient node.

    entry            = Entry model instance
    default_data     = serialized dict from your EntrySerializer
    recipient_fqid   = the inbox owner's fqid (used to detect which node format to use)

    Usage in _push_entry_to_authors:

        for author in authors:
            inbox_url = author.fqid.rstrip("/") + "/inbox/"
            payload = get_entry_payload_for(entry, data, author.fqid)
            send_post_request(inbox_url, payload)
    """
    if "cmput404-snow" in recipient_fqid or "dionsnow" in recipient_fqid:
        # actor fqid with trailing slash — Snow matches this against their stored author record
        author_fqid = (entry.author.fqid if entry.author else (default_data.get("author") or "")).rstrip("/") + "/"
        content_type = (
            default_data.get("content_type")
            or default_data.get("contentType")
            or "text/plain"
        )

        if content_type == "image/png;base64":
            content_type = "image"

        visibility = default_data.get("visibility", "PUBLIC")

        # Deleted entries → "delete" activity
        if visibility == "DELETED":
            return {
                "type": "delete",
                "actor": author_fqid,
                "object": {
                    "id": default_data.get("id", ""),
                },
                "summary": f"{entry.author.display_name} deleted a post",
            }

        # Distinguish create vs update by comparing published and updated timestamps
        published = default_data.get("published", "")
        updated = default_data.get("updated", "")
        is_update = updated and updated != published

        activity_type = "update" if is_update else "create"

        return {
            "type": activity_type,
            "actor": author_fqid,
            "object": {
                "id": default_data.get("id", ""),
                "content": {
                    "title": default_data.get("title", ""),
                    "description": default_data.get("description", "") or "",
                    "content": default_data.get("content", ""),
                    "content_type": content_type,
                    "visibility": visibility,
                },
            },
            "summary": f"{entry.author.display_name} {'updated' if is_update else 'created'} a post",
        }

    # Default: send your serializer's output as-is
    return default_data


def should_send_notification(actor_fqid, notification_type):
    """
    Returns True if we should send this notification type to the given node.
    """
    return True