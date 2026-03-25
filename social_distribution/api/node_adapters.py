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
    if "cmput404-snow" in follow_actor_fqid or "cmput404-snow" in follow_target_fqid:
        return {
            "type": "followdeny",
            "actor": actor.fqid.rstrip("/"),
            # object is always the original requester so the remote node
            # knows whose follow request is being denied/cancelled
            "object": follow_actor_fqid.rstrip("/"),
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


def should_send_notification(actor_fqid, notification_type):
    """
    Returns True if we should send this notification type to the given node.
    """
    return True