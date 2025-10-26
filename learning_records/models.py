from django.db import models
from django.core.validators import MinValueValidator
from django.utils import timezone
import uuid


class LearningRecord(models.Model):
    """
    Model to store learning logs with word count and study time.
    Includes idempotence support and timezone handling.
    """
    
    # Primary key
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    # User identification
    user_id = models.CharField(max_length=255, db_index=True)
    
    # Learning metrics
    word_count = models.PositiveIntegerField(
        validators=[MinValueValidator(0)],
        help_text="Number of words studied"
    )
    study_time_minutes = models.PositiveIntegerField(
        validators=[MinValueValidator(0)],
        help_text="Study time in minutes"
    )
    
    # Timestamp handling
    timestamp = models.DateTimeField(
        default=timezone.now,
        db_index=True,
        help_text="When the learning session occurred"
    )
    timezone = models.CharField(
        max_length=50,
        default='UTC',
        help_text="Timezone of the learning session"
    )
    
    # Idempotence support
    idempotency_key = models.CharField(
        max_length=255,
        unique=True,
        null=True,
        blank=True,
        help_text="Unique key to prevent duplicate submissions"
    )
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'learning_records'
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['user_id', 'timestamp']),
            models.Index(fields=['timestamp']),
            models.Index(fields=['idempotency_key']),
        ]
        
    def __str__(self):
        return f"User {self.user_id}: {self.word_count} words, {self.study_time_minutes}min at {self.timestamp}"
    
    @property
    def study_time_hours(self):
        """Convert study time to hours for convenience."""
        return round(self.study_time_minutes / 60, 2)