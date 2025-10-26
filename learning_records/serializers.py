from rest_framework import serializers
from .models import LearningRecord
from django.utils import timezone
import pytz


class LearningRecordSerializer(serializers.ModelSerializer):
    """Serializer for creating learning records."""
    
    class Meta:
        model = LearningRecord
        fields = [
            'user_id', 'word_count', 'study_time_minutes', 
            'timestamp', 'timezone', 'idempotency_key'
        ]
        extra_kwargs = {
            'timestamp': {'required': False},
            'timezone': {'required': False},
            'idempotency_key': {'required': False},
        }
    
    def validate_timestamp(self, value):
        """Validate timestamp is not in the future."""
        if value and value > timezone.now():
            raise serializers.ValidationError("Timestamp cannot be in the future.")
        return value
    
    def validate_timezone(self, value):
        """Validate timezone is a valid timezone."""
        if value:
            try:
                pytz.timezone(value)
            except pytz.exceptions.UnknownTimeZoneError:
                raise serializers.ValidationError("Invalid timezone.")
        return value
    
    def validate_word_count(self, value):
        """Validate word count is reasonable."""
        if value < 0:
            raise serializers.ValidationError("Word count cannot be negative.")
        if value > 10000:  # Reasonable upper limit
            raise serializers.ValidationError("Word count seems unreasonably high.")
        return value
    
    def validate_study_time_minutes(self, value):
        """Validate study time is reasonable."""
        if value < 0:
            raise serializers.ValidationError("Study time cannot be negative.")
        if value > 1440:  # 24 hours in minutes
            raise serializers.ValidationError("Study time cannot exceed 24 hours.")
        return value


class LearningRecordResponseSerializer(serializers.ModelSerializer):
    """Serializer for returning learning records."""
    
    study_time_hours = serializers.ReadOnlyField()
    
    class Meta:
        model = LearningRecord
        fields = [
            'id', 'user_id', 'word_count', 'study_time_minutes', 
            'study_time_hours', 'timestamp', 'timezone', 
            'created_at', 'updated_at'
        ]


class SummarySerializer(serializers.Serializer):
    """Serializer for summary API responses."""
    
    period_start = serializers.DateTimeField()
    period_end = serializers.DateTimeField()
    granularity = serializers.CharField()
    total_word_count = serializers.IntegerField()
    total_study_time_minutes = serializers.IntegerField()
    total_study_time_hours = serializers.FloatField()
    record_count = serializers.IntegerField()
    moving_average_word_count = serializers.FloatField(allow_null=True)
    moving_average_study_time_minutes = serializers.FloatField(allow_null=True)
    buckets = serializers.ListField(child=serializers.DictField())
