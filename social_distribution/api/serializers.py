from authors.models import Author
from entries.models import Comment, Entry, Like
from rest_framework import serializers
from social.models import Follow


class AuthorSerializer(serializers.ModelSerializer):
    # Serializes an Author model into API format.
    # Includes author metadata such as FQID, GitHub, profile image,
    # description, and display name.
    # Adds a fixed "type" field for federation compatibility.
    type = serializers.CharField(default="author", read_only=True)
    host = serializers.SerializerMethodField()
    displayName = serializers.CharField(source="display_name")
    profileImage = serializers.URLField(source="profile_image")
    web = serializers.SerializerMethodField()
    id = serializers.CharField(source="fqid")

    def get_web(self, author):
        return author.fqid.replace("api/", "")

    def get_host(self, author):
        return author.fqid[:author.fqid.find("api/")]

    class Meta:
        model = Author
        fields = ["type", "web", "host", "id", "user", "github", 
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
    author = AuthorSerializer(read_only=True)
    object = serializers.CharField(source="entry.fqid")
    id = serializers.SerializerMethodField()

    def get_id(self, obj):
        return f"http://localhost:8000/api/authors/{obj.author.serial}/liked/{obj.id}"

    class Meta:
        model = Like
        fields = ["author", "type", "id", "published", "object"]

class LikesSerializer(serializers.Serializer):
    # Wrapper serializer for paginated likes.
    # Includes:
    # - list of Like objects
    # - entry ID
    # - API endpoint ID
    # - pagination metadata (page number, size, total count)
    type = serializers.CharField(default="likes", read_only=True)
    src = LikeSerializer(many=True, read_only=True)
    entry_id = serializers.CharField()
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
    author = AuthorSerializer(read_only=True)
    entry = serializers.CharField(source="entry.fqid")
    id = serializers.SerializerMethodField()
    comment = serializers.CharField(source="content")
    # likes = LikeSerializer(many=True, read_only=True)

    def get_id(self, obj):
        return f"http://localhost:8000/api/authors/{obj.author.serial}/commented/{obj.id}"

    class Meta:
        model = Comment
        fields = ["type", "id", "author", "comment", "published", "entry"]

class CommentsSerializer(serializers.Serializer):
    # Wrapper serializer for paginated comments.
    # Includes:
    # - list of Comment objects
    # - entry ID
    # - API endpoint ID
    # - pagination metadata (page number, size, total count)
    type = serializers.CharField(default="comments", read_only=True)
    src = CommentSerializer(many=True, read_only=True)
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
    type = serializers.CharField(default="entry", read_only=True)
    author = AuthorSerializer(read_only=True)
    likes = LikesSerializer(many=True, read_only=True)
    comments = CommentsSerializer(many=True, read_only=True)
    id = serializers.CharField(source="fqid", read_only=True)
    web = serializers.CharField(default="", read_only=True)
    contentType = serializers.CharField(source="content_type")

    class Meta:
        model = Entry
        fields = ["id", "serial", "author", "title", "description",
                  "contentType", "content", "visibility", "published",
                  "updated", "type"]

class EntriesSerializer(serializers.Serializer):
    # Wrapper serializer for paginated entries.
    # Includes:
    # - list of Entry objects
    # - pagination metadata (page number, size, total count)
    type = serializers.CharField(default="entries", read_only=True)
    src = EntrySerializer(many=True, read_only=True)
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
    object = AuthorSerializer(read_only=True)
    state = serializers.CharField(source="status")

    class Meta:
        model = Follow
        fields = ["type", "actor", "object", "state"]


