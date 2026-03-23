from authors.models import Author
from entries.models import Comment, CommentLike, Entry, Like
from rest_framework import serializers
from social.models import Follow


class AuthorSerializer(serializers.ModelSerializer):
    # Serializes an Author model into API format.
    # Includes author metadata such as FQID, GitHub, profile image,
    # description, and display name.
    # Adds a fixed "type" field for federation compatibility.
    type = serializers.CharField(default="author")
    host = serializers.SerializerMethodField()
    displayName = serializers.CharField(source="display_name")
    profileImage = serializers.URLField(source="profile_image", 
                                        required=False, 
                                        allow_blank=True)
    web = serializers.SerializerMethodField()
    # Ideally we'd just change fqid to id
    # id = serializers.CharField(source="fqid")

    def get_web(self, author):
        if (type(author) == dict):
            return author.get("fqid").replace("api/", "")
        return author.fqid.replace("api/", "")

    def get_host(self, author):
        if (type(author) == dict):
            return author.get("fqid")[:author.get("fqid").find("api/")]
        return author.fqid[:author.fqid.find("api/")]

    class Meta:
        model = Author
        fields = ["type", "web", "host", "fqid", "github", 
                  "profileImage", "description", "displayName"]

class LikeSerializer(serializers.ModelSerializer):
    # Serializes a Like object.
    # Includes:
    # - type ("like")
    # - generated fqid (API endpoint for the like)
    # - published timestamp
    # - object (FQID of liked entry)
    # Embeds the author serializer for federation compatibility.
    type = serializers.CharField(default="like", read_only=True)
    author = AuthorSerializer()
    object = serializers.CharField(source="entry.fqid")
    # Ideally we change fqid to id
    # id = serializers.CharField(source="fqid")
    published = serializers.DateTimeField(read_only=False)

    class Meta:
        model = Like
        fields = ["author", "type", "fqid", "published", "object"]

class LikesSerializer(serializers.Serializer):
    # Wrapper serializer for paginated likes.
    # Includes:
    # - list of Like objects
    # - entry ID
    # - API endpoint ID
    # - pagination metadata (page number, size, total count)
    type = serializers.CharField(default="likes", read_only=True)
    src = LikeSerializer(many=True)
    web = serializers.CharField()
    id = serializers.CharField()
    page_number = serializers.IntegerField(min_value=0)
    size = serializers.IntegerField(min_value=0)
    count = serializers.IntegerField(min_value=0)

class CommentLikeSerializer(serializers.ModelSerializer):
    # Serializes a CommentLike Object
    # Includes:
    # - type ("like")
    # - generated fqid (API endpoint for the like)
    # - embedded author
    # - datetime published
    # - fqid of the object that published it (object)

    type = serializers.CharField(default="like", read_only=True)
    author = AuthorSerializer()
    published = serializers.DateTimeField(read_only=False)

    class Meta:
        model = CommentLike
        fields = ["type", "author", "published", "fqid", "object"]

class CommentLikesSerializer(serializers.Serializer):
    # Wrapper serializer for paginated comment likes
    # Includes:
    # - type ("likes")
    # - collection of "like" objects (src)
    # - the web address to see all the likes
    # - the fqid of these likes (listed as id)
    # - pagination meta data (page number, size, total count)
    type = serializers.CharField(default="likes", read_only=True)
    src = CommentLikeSerializer(many=True)
    web = serializers.CharField()
    id = serializers.CharField()
    page_number = serializers.IntegerField(min_value=0)
    size = serializers.IntegerField(min_value=0)
    count = serializers.IntegerField(min_value=0)

class GeneralLikesSerializer(serializers.Serializer):
    # Wrapper Serializer for likes of all types
    # Includes:
    # - type ("likes")
    # - collection of "like" objects (src)
    # - the (potential) web address to see all of ONE type of like
    #   (e.g. all Comment likes or all Entry likes)
    # - The fqid of these likes (listed as id)
    # - pagination meta data (page number, size, total count)
    type = serializers.CharField(default="likes", read_only=True)
    src = serializers.ListField(child=serializers.DictField())
    web = serializers.CharField(required=False)
    id = serializers.CharField()
    page_number = serializers.IntegerField(min_value=0)
    size = serializers.IntegerField(min_value=0)
    count = serializers.IntegerField(min_value=0)

class CommentSerializer(serializers.ModelSerializer):
    # Serializes a Comment object.
    # Includes:
    # - type ("comment")
    # - generated fqid (API endpoint for the comment)
    # - embedded author
    # - content and published timestamp
    # - object (FQID of the associated entry)
    type = serializers.CharField(default="comment", read_only=True)
    author = AuthorSerializer()
    entry = serializers.CharField(source="entry.fqid")
    # Ideally we just replace fqid with id
    # id = serializers.CharField(source="fqid")
    comment = serializers.CharField(source="content")
    src = CommentLikeSerializer(many=True)
    published = serializers.DateTimeField(read_only=False)

    class Meta:
        model = Comment
        fields = ["type", "fqid", "author", "comment", "published", "entry",
                  "src"]

class CommentsSerializer(serializers.Serializer):
    # Wrapper serializer for paginated comments.
    # Includes:
    # - list of Comment objects
    # - entry ID
    # - API endpoint ID
    # - pagination metadata (page number, size, total count)
    type = serializers.CharField(default="comments", read_only=True)
    src = CommentSerializer(many=True)
    web = serializers.CharField()
    id = serializers.CharField()
    page_number = serializers.IntegerField(min_value=0)
    size = serializers.IntegerField(min_value=0)
    count = serializers.IntegerField(min_value=0)

class EntrySerializer(serializers.ModelSerializer):
    # Serializes an Entry object.
    # Includes:
    # - FQID and serial identifiers
    # - embedded author
    # - title, description, content
    # - visibility and timestamps
    # Adds fixed "type" field for federation compliance.
    type = serializers.CharField(default="entry")
    author = AuthorSerializer()
    likes = LikesSerializer(required=False)
    comments = CommentsSerializer(required=False)
    id = serializers.CharField(source="fqid")
    web = serializers.CharField()
    contentType = serializers.CharField(source="content_type")
    published = serializers.DateTimeField(read_only=False)
    updated = serializers.DateTimeField(read_only=False)

    class Meta:
        model = Entry
        fields = ["id", "title", "description", "content", "author",
                  "contentType", "visibility", "published",
                  "updated", "type", "likes", "comments", "web"]

class EntriesSerializer(serializers.Serializer):
    # Wrapper serializer for paginated entries.
    # Includes:
    # - list of Entry objects
    # - pagination metadata (page number, size, total count)
    type = serializers.CharField(default="entries")
    src = EntrySerializer(many=True)
    page_number = serializers.IntegerField(min_value=0)
    size = serializers.IntegerField(min_value=0)
    count = serializers.IntegerField(min_value=0)

class FollowSerializer(serializers.ModelSerializer):
    # Serializes a Follow relationship.
    # Includes:
    # - type ("follow")
    # - actor (follower)
    # - target (followed author)
    type = serializers.CharField(default="follow", read_only=True)
    actor = AuthorSerializer(read_only=True)
    object = AuthorSerializer(source="target", read_only=True)
    state = serializers.CharField(source="status")

    class Meta:
        model = Follow
        fields = ["type", "actor", "object", "state"]


