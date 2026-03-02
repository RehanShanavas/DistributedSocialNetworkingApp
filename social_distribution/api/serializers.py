from authors.models import Author
from entries.models import Comment, Entry, Like
from rest_framework import serializers
from social.models import Follow


class AuthorSerializer(serializers.ModelSerializer):
    type = serializers.CharField(default="author", read_only=True)

    class Meta:
        model = Author
        fields = ["type", "fqid", "serial", "user", "github", "profile_image",
                  "description", "display_name"]

class LikeSerializer(serializers.ModelSerializer):
    type = serializers.CharField(default="like", read_only=True)
    author = AuthorSerializer(read_only=True)
    object = serializers.CharField(source="entry.fqid")
    fqid = serializers.SerializerMethodField()

    def get_fqid(self, obj):
        return f"http://localhost:8000/api/authors/{obj.author.serial}/liked/{obj.id}"

    class Meta:
        model = Like
        fields = ["type", "fqid", "published", "object"]

class LikesSerializer(serializers.Serializer):
    type = serializers.CharField(default="likes", read_only=True)
    likes = LikeSerializer(many=True, read_only=True)
    entry_id = serializers.CharField()
    id = serializers.CharField()
    page_number = serializers.IntegerField(min_value=0)
    size = serializers.IntegerField(min_value=0)
    count = serializers.IntegerField(min_value=0)

class CommentSerializer(serializers.ModelSerializer):
    type = serializers.CharField(default="comment", read_only=True)
    author = AuthorSerializer(read_only=True)
    object = serializers.CharField(source="entry.fqid")
    fqid = serializers.SerializerMethodField()

    def get_fqid(self, obj):
        return f"http://localhost:8000/api/authors/{obj.author.serial}/commented/{obj.id}"

    class Meta:
        model = Comment
        fields = ["type", "fqid", "author", "content", "published", "object"]

class CommentsSerializer(serializers.Serializer):
    type = serializers.CharField(default="comments", read_only=True)
    comments = CommentSerializer(many=True, read_only=True)
    entry_id = serializers.CharField()
    id = serializers.CharField()
    page_number = serializers.IntegerField(min_value=0)
    size = serializers.IntegerField(min_value=0)
    count = serializers.IntegerField(min_value=0)

class EntrySerializer(serializers.ModelSerializer):
    type = serializers.CharField(default="entry", read_only=True)
    author = AuthorSerializer(read_only=True)
    # likes = LikesSerializer()
    # comments = CommentsSerializer()

    class Meta:
        model = Entry
        fields = ["fqid", "serial", "author", "title", "description",
                  "content_type", "content", "visibility", "published",
                  "updated", "type"]

class EntriesSerializer(serializers.Serializer):
    type = serializers.CharField(default="entries", read_only=True)
    entries = EntrySerializer(many=True, read_only=True)
    page_number = serializers.IntegerField(min_value=0)
    size = serializers.IntegerField(min_value=0)
    count = serializers.IntegerField(min_value=0)

class FollowSerializer(serializers.ModelSerializer):
    type = serializers.CharField(default="follow", read_only=True)
    actor = AuthorSerializer(read_only=True)
    target = AuthorSerializer(read_only=True)

    class Meta:
        model = Follow


