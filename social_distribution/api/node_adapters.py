def get_follow_payload(actor, target):
    """
    Build a follow payload based on the target node's expected format.
    """
    target_fqid = target.fqid

    # Snow team expects "followrequest" type with fqid strings
    if "cmput404-snow" in target_fqid:
        return {
            "type": "followrequest",
            "actor": actor.fqid.rstrip("/"),
            "object": target_fqid.rstrip("/"),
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
    if "cmput404-snow" in actor_fqid:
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


def get_reject_payload(target_author, follow):
    """
    Build a reject payload based on the actor's node format.
    """
    actor_fqid = follow.actor.fqid

    # Snow team expects "followreject" type
    if "cmput404-snow" in actor_fqid:
        return {
            "type": "followreject",
            "actor": actor_fqid.rstrip("/"),
            "object": target_author.fqid.rstrip("/"),
        }

    # Default format
    return {
        "type": "Reject",
        "actor": target_author.fqid,
        "object": {
            "type": "Follow",
            "actor": actor_fqid,
            "object": target_author.fqid,
        }
    }


def should_send_notification(actor_fqid, notification_type):
    """
    Returns True if we should send this notification type to the given node.
    """
    return True