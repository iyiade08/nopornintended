from rest_framework import serializers

from videos.duration import duration_seconds
from videos.models import Category, Performer, Video


class AdminLoginSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        style={"input_type": "password"},
    )


class AdminVideoUploadSerializer(serializers.ModelSerializer):
    category = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.filter(is_active=True),
        required=False,
        allow_null=True,
    )
    performer = serializers.PrimaryKeyRelatedField(
        queryset=Performer.objects.all(),
        required=False,
        allow_null=True,
    )
    video_file = serializers.FileField(
        required=False,
        allow_null=True,
        allow_empty_file=False,
    )
    video_url = serializers.URLField(required=False, allow_blank=True)
    thumbnail = serializers.ImageField(required=False, allow_null=True)

    class Meta:
        model = Video
        fields = [
            "id",
            "title",
            "description",
            "category",
            "performer",
            "video_file",
            "video_url",
            "thumbnail",
            "duration",
            "is_published",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate_duration(self, value):
        if value and duration_seconds(value) is None:
            raise serializers.ValidationError("Use a duration such as 4:30 or 1:20:00.")
        return value

    def validate(self, attrs):
        video_file = attrs.get("video_file")
        video_url = attrs.get("video_url", "").strip()
        if bool(video_file) == bool(video_url):
            raise serializers.ValidationError(
                {"video_file": "Provide either a video file or a hosted video URL, not both."}
            )
        attrs["video_url"] = video_url
        return attrs


class AdminVideoSummarySerializer(serializers.ModelSerializer):
    category = serializers.CharField(
        source="category.name",
        read_only=True,
        allow_null=True,
    )
    performer = serializers.CharField(
        source="performer.name",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = Video
        fields = [
            "id",
            "title",
            "category",
            "performer",
            "duration",
            "is_published",
            "created_at",
        ]
