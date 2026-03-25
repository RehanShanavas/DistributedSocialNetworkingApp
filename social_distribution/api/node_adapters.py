def get_follow_payload(actor, target):
    """
    Build a follow payload based on the target node's expected format.
    """
    target_fqid = target.fqid

    # Snow team expects "followrequest" type with fqid strings
    if "cmput404-snow" in target_fqid:
    # Snow team stores fqids without /api/ prefix
        actor_fqid = actor.fqid.rstrip("/").replace("/api/authors/", "/authors/")
        object_fqid = target_fqid.rstrip("/").replace("/api/authors/", "/authors/")
        return {
            "type": "followrequest",
            "actor": actor_fqid,
            "object": object_fqid,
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