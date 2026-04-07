def format_fqid(fqid):
    return fqid.rstrip("/")

def _ma_author_object(author):
    """
    Build a mediumaquamarine-compatible nested Author dict.
    Their schema requires "id" (not "fqid") as the FQID field.
    host is derived from fqid the same way AuthorSerializer does it.
    """
    fqid = author.fqid.rstrip("/")
    host = fqid[:fqid.find("api/")] if "api/" in fqid else fqid + "/"
    return {
        "type": "author",
        "id": fqid,
        "host": host,
        "displayName": getattr(author, "display_name", "") or "",
        "description": getattr(author, "description", "") or "",
        "github": getattr(author, "github", "") or "",
        "profileImage": getattr(author, "profile_image", "") or "",
        "web": fqid.replace("api/", ""),
    }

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
    # mediumaquamarine: nested Author objects + summary required
    if "lmyaremk" in target_fqid:
        return {
            "type": "Follow",
            "summary": f"{actor.display_name} wants to follow {target.display_name}",
            "actor": _ma_author_object(actor),
            "object": _ma_author_object(target),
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

    # mediumaquamarine: nested Author objects in Accept
    if "lmyaremk" in actor_fqid:
        return {
            "type": "follow-response",
            "status": "accept",
            "actor": follow.actor.fqid.rstrip("/"),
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
    # mediumaquamarine: nested Author objects in Reject
    if "lmyaremk" in follow_actor_fqid or "lmyaremk" in follow_target_fqid:
        # Determine if this is an unfollow (actor == follow.actor) or a reject (actor == follow.target)
        is_unfollow = (actor.fqid.rstrip("/") == follow_actor_fqid.rstrip("/"))
        return {
            "type": "follow-response",
            "status": "delete" if is_unfollow else "reject",
            "actor": follow_actor_fqid.rstrip("/"),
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
        author_fqid = author_fqid.rstrip("/")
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
                author_fqid
                if author_fqid
                else (default_data.get("author") or "")
            ),
            "images": flat_images,
        }

    # We can't know the recipient fqid here without it being passed in,
    # so expose a helper that _push_entry_to_authors can call per-recipient.
    return _snow_payload  # returns the builder; see usage below

def get_like_payload(like, recipient_fqid: str) -> dict:
    from api.serializers import LikeSerializer
    default_data = LikeSerializer(like).data
    if "cmput404-snow" in recipient_fqid or "dionsnow" in recipient_fqid:
        author_fqid = (like.author.fqid if like.author else "").rstrip("/")
        entry_fqid  = (like.entry.fqid  if like.entry  else "").rstrip("/")
        return {
            "type":   "like",
            "actor":  author_fqid,
            "object": entry_fqid,
        }
    # mediumaquamarine: nested author with "id", "object" as flat entry FQID,
    # "id" for the like fqid
    if "lmyaremk" in recipient_fqid:
        return {
            "type": "like",
            "id": default_data.get("fqid", ""),
            "author": _ma_author_object(like.author) if like.author else {},
            "published": str(default_data.get("published", "")),
            "object": (like.entry.fqid if like.entry else "").rstrip("/"),
        }
    return dict(default_data)

def get_comment_like_payload(like, recipient_fqid: str) -> dict:
    from api.serializers import CommentLikeSerializer
    default_data = CommentLikeSerializer(like).data     
    if "cmput404-snow" in recipient_fqid or "dionsnow" in recipient_fqid:
        author_fqid  = (like.author.fqid if like.author else "").rstrip("/")
        comment_fqid = (like.comment.fqid if hasattr(like.comment, "fqid") else "").rstrip("/")
        print("TESTING COMMENT LIKE PAYLOAD")
        print(like)
        return {
            "type":   "like-cmt",
            "actor":  author_fqid,
            "object": comment_fqid,
        }
    # mediumaquamarine: same Like schema, "object" = comment FQID
    if "lmyaremk" in recipient_fqid:
        comment_fqid = (like.comment.fqid if hasattr(like.comment, "fqid") else "").rstrip("/")
        return {
            "type": "like",
            "id": default_data.get("fqid", ""),
            "author": _ma_author_object(like.author) if like.author else {},
            "published": str(default_data.get("published", "")),
            "object": comment_fqid,
        }
    return dict(default_data)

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
        # Snow's inbox expects a "create" activity wrapper (lowercase type),
        # with the entry nested under "object.content", matching their own
        # outgoing payload format in views.py create_entry().
        from datetime import datetime

        author_fqid = (entry.author.fqid if entry.author else (default_data.get("author") or "")).rstrip("/")
        content_type = (
            default_data.get("content_type")
            or default_data.get("contentType")
            or "text/plain"
        )

        if content_type == "image/png;base64":
            content_type = "image"

        if default_data.get("visibility", "PUBLIC") == "DELETED":
            return {
                "type": "delete",
                "actor": author_fqid + "/",
                "object": default_data.get("id", ""),
            }
        
        published = default_data.get("published", "")
        updated = default_data.get("updated", "")

        def parse_iso(ts):
            return datetime.fromisoformat(ts.replace("Z", "+00:00")) if ts else None
        published_dt = parse_iso(published)
        updated_dt = parse_iso(updated)

        is_update = False
        if published_dt and updated_dt:
            delta = abs((updated_dt - published_dt).total_seconds())
            is_update = delta > 0.5  # treat <= 0.5s as "same event"

        if is_update:
            return {
            "type": "update",
            "object": {
                "id": default_data.get("id", ""),
                "content": {
                    "title": default_data.get("title", ""),
                    "description": default_data.get("description", "") or "",
                    "content": default_data.get("content", ""),
                    "content_type": content_type,
                    "visibility": default_data.get("visibility", "PUBLIC"),
                },
            },
        }


        return {
            "type": "create",
            "actor": author_fqid,
            "object": {
                "id": default_data.get("id", ""),
                "content": {
                    "title": default_data.get("title", ""),
                    "description": default_data.get("description", "") or "",
                    "content": default_data.get("content", ""),
                    "content_type": content_type,
                    "visibility": default_data.get("visibility", "PUBLIC"),
                },
            },
            "summary": f"{entry.author.display_name} created a post",
        }
    # mediumaquamarine: standard Entry shape, "id" for entry fqid,
    # nested author with "id", camelCase contentType, type "entry"
    if "lmyaremk" in recipient_fqid:
        author_obj = _ma_author_object(entry.author) if entry.author else {}
        content_type = (
            default_data.get("contentType")
            or default_data.get("content_type")
            or "text/plain"
        )
        if default_data.get("visibility") == "DELETED":
            return {
                "type": "entry",
                "id": default_data.get("id", ""),
                "title": default_data.get("title", ""),
                "description": default_data.get("description", "") or "",
                "content": default_data.get("content", ""),
                "contentType": default_data.get("contentType") or default_data.get("content_type") or "text/plain",
                "visibility": "DELETED",
                "published": str(default_data.get("published", "")),
                "author": author_obj,
            }
        return {
            "type": "entry",
            "id": default_data.get("id", ""),
            "title": default_data.get("title", ""),
            "description": default_data.get("description", "") or "",
            "content": default_data.get("content", ""),
            "contentType": content_type,
            "visibility": default_data.get("visibility", "PUBLIC"),
            "published": str(default_data.get("published", "")),
            "author": author_obj,
        }
    # Default: send your serializer's output as-is
    return default_data

def get_comment_payload_for(comment, default_data: dict, recipient_fqid: str) -> dict:
    """
    Similar to get_entry_payload_for but for comments. Snow expects a "comment"
    type with the comment nested under "object.content", matching their own
    outgoing format in views.py create_comment().
    """
    print("TESTING COMMENT PAYLOAD FUNCTION")
    if "cmput404-snow" in recipient_fqid or "dionsnow" in recipient_fqid:
        author_fqid = (comment.author.fqid if comment.author else (default_data.get("author") or "")).rstrip("/")
        print("TESTING COMMENT PAYLOAD")
        print({
            "type": "comment",
            "author": author_fqid,
            "entry": default_data.get("entry", ""),
            "comment": default_data.get("comment", ""),
            "id": default_data.get("fqid", ""),
        })
        return {
            "type": "comment",
            "author": author_fqid,
            "entry": default_data.get("entry", ""),
            "comment": default_data.get("comment", ""),
            "id": default_data.get("fqid", ""),
        }
    # mediumaquamarine: nested author with "id", "comment" body field,
    # "contentType" camelCase, "entry" as flat FQID string
    if "lmyaremk" in recipient_fqid:
        author_obj = _ma_author_object(comment.author) if comment.author else {}
        return {
            "type": "comment",
            "id": default_data.get("fqid", ""),
            "author": author_obj,
            "comment": default_data.get("comment", ""),
            "contentType": default_data.get("contentType") or default_data.get("content_type") or "text/plain",
            "published": str(default_data.get("published", "")),
            "entry": default_data.get("entry", ""),
        }
    # Default: send your serializer's output as-is
    return default_data

def should_send_notification(actor_fqid, notification_type):
    """
    Returns True if we should send this notification type to the given node.
    """
    return True
