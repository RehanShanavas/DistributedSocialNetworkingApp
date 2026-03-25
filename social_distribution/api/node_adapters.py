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

    # Default format (rehan team and others using same codebase)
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