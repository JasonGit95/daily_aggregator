from django.db import models
from django.db.models import Sum, Count, Avg
from django.utils import timezone
from datetime import datetime, timedelta
import pytz
from typing import List, Dict, Any, Optional
from collections import defaultdict


class AggregationService:
    """
    Service class to handle learning record aggregations and moving averages.
    """
    
    GRANULARITY_CHOICES = ['hour', 'day', 'month']
    
    @staticmethod
    def get_summary(
        user_id: str,
        from_date: datetime,
        to_date: datetime,
        granularity: str,
        timezone_str: str = 'UTC'
    ) -> Dict[str, Any]:
        """
        Get aggregated summary for a user within a date range.
        
        Args:
            user_id: User identifier
            from_date: Start date (inclusive)
            to_date: End date (exclusive)
            granularity: 'hour', 'day', or 'month'
            timezone_str: Timezone for the user
            
        Returns:
            Dictionary containing aggregated data and moving averages
        """
        if granularity not in AggregationService.GRANULARITY_CHOICES:
            raise ValueError(f"Invalid granularity. Must be one of {AggregationService.GRANULARITY_CHOICES}")
        
        # Convert timezone
        user_tz = pytz.timezone(timezone_str)
        
        # Ensure dates are timezone-aware
        if from_date.tzinfo is None:
            from_date = user_tz.localize(from_date)
        else:
            from_date = from_date.astimezone(user_tz)
            
        if to_date.tzinfo is None:
            to_date = user_tz.localize(to_date)
        else:
            to_date = to_date.astimezone(user_tz)
        
        # Get records for the user in the date range
        records = AggregationService._get_records_in_range(user_id, from_date, to_date)
        
        if not records.exists():
            return AggregationService._empty_summary(from_date, to_date, granularity)
        
        # Create time buckets based on granularity
        buckets = AggregationService._create_time_buckets(from_date, to_date, granularity, user_tz)
        
        # Aggregate data into buckets
        bucket_data = AggregationService._aggregate_into_buckets(records, buckets, granularity, user_tz)
        
        # Calculate moving averages
        moving_averages = AggregationService._calculate_moving_averages(bucket_data)
        
        # Calculate totals
        totals = AggregationService._calculate_totals(records)
        
        return {
            'period_start': from_date.isoformat(),
            'period_end': to_date.isoformat(),
            'granularity': granularity,
            'total_word_count': totals['word_count'],
            'total_study_time_minutes': totals['study_time_minutes'],
            'total_study_time_hours': round(totals['study_time_minutes'] / 60, 2),
            'record_count': totals['record_count'],
            'moving_average_word_count': moving_averages['word_count'],
            'moving_average_study_time_minutes': moving_averages['study_time_minutes'],
            'buckets': bucket_data
        }
    
    @staticmethod
    def _get_records_in_range(user_id: str, from_date: datetime, to_date: datetime):
        """Get learning records for a user within a date range."""
        from .models import LearningRecord
        
        return LearningRecord.objects.filter(
            user_id=user_id,
            timestamp__gte=from_date,
            timestamp__lt=to_date
        ).order_by('timestamp')
    
    @staticmethod
    def _create_time_buckets(from_date: datetime, to_date: datetime, granularity: str, user_tz: pytz.timezone) -> List[datetime]:
        """Create time buckets based on granularity."""
        buckets = []
        current = from_date
        
        if granularity == 'hour':
            delta = timedelta(hours=1)
        elif granularity == 'day':
            delta = timedelta(days=1)
        elif granularity == 'month':
            delta = timedelta(days=30)  # Approximate month
        
        while current < to_date:
            buckets.append(current)
            current += delta
        
        return buckets
    
    @staticmethod
    def _aggregate_into_buckets(records, buckets: List[datetime], granularity: str, user_tz: pytz.timezone) -> List[Dict[str, Any]]:
        """Aggregate records into time buckets."""
        bucket_data = []
        
        for i, bucket_start in enumerate(buckets):
            # Calculate bucket end time
            if granularity == 'hour':
                bucket_end = bucket_start + timedelta(hours=1)
            elif granularity == 'day':
                bucket_end = bucket_start + timedelta(days=1)
            elif granularity == 'month':
                bucket_end = bucket_start + timedelta(days=30)
            
            # Get records in this bucket
            bucket_records = records.filter(
                timestamp__gte=bucket_start,
                timestamp__lt=bucket_end
            )
            
            # Aggregate data
            word_count = bucket_records.aggregate(total=Sum('word_count'))['total'] or 0
            study_time = bucket_records.aggregate(total=Sum('study_time_minutes'))['total'] or 0
            record_count = bucket_records.count()
            
            bucket_data.append({
                'period_start': bucket_start.isoformat(),
                'period_end': bucket_end.isoformat(),
                'word_count': word_count,
                'study_time_minutes': study_time,
                'study_time_hours': round(study_time / 60, 2),
                'record_count': record_count,
                'moving_average_word_count': None,  # Will be calculated later
                'moving_average_study_time_minutes': None  # Will be calculated later
            })
        
        return bucket_data
    
    @staticmethod
    def _calculate_moving_averages(bucket_data: List[Dict[str, Any]], window_size: int = 7) -> Dict[str, Optional[float]]:
        """
        Calculate simple moving averages for the buckets.
        
        Args:
            bucket_data: List of bucket data dictionaries
            window_size: Number of periods to include in moving average
            
        Returns:
            Dictionary with overall moving averages
        """
        if len(bucket_data) < window_size:
            return {
                'word_count': None,
                'study_time_minutes': None
            }
        
        # Calculate moving averages for each bucket
        for i in range(len(bucket_data)):
            if i >= window_size - 1:
                # Calculate moving average for this bucket
                window_buckets = bucket_data[i - window_size + 1:i + 1]
                
                word_avg = sum(bucket['word_count'] for bucket in window_buckets) / window_size
                time_avg = sum(bucket['study_time_minutes'] for bucket in window_buckets) / window_size
                
                bucket_data[i]['moving_average_word_count'] = round(word_avg, 2)
                bucket_data[i]['moving_average_study_time_minutes'] = round(time_avg, 2)
        
        # Calculate overall moving averages (using the last window)
        if len(bucket_data) >= window_size:
            last_window = bucket_data[-window_size:]
            overall_word_avg = sum(bucket['word_count'] for bucket in last_window) / window_size
            overall_time_avg = sum(bucket['study_time_minutes'] for bucket in last_window) / window_size
            
            return {
                'word_count': round(overall_word_avg, 2),
                'study_time_minutes': round(overall_time_avg, 2)
            }
        
        return {
            'word_count': None,
            'study_time_minutes': None
        }
    
    @staticmethod
    def _calculate_totals(records) -> Dict[str, int]:
        """Calculate total metrics for all records."""
        totals = records.aggregate(
            word_count=Sum('word_count'),
            study_time_minutes=Sum('study_time_minutes'),
            record_count=Count('id')
        )
        
        return {
            'word_count': totals['word_count'] or 0,
            'study_time_minutes': totals['study_time_minutes'] or 0,
            'record_count': totals['record_count'] or 0
        }
    
    @staticmethod
    def _empty_summary(from_date: datetime, to_date: datetime, granularity: str) -> Dict[str, Any]:
        """Return empty summary when no records exist."""
        # Create empty buckets for the period
        user_tz = pytz.timezone('UTC')
        buckets = AggregationService._create_time_buckets(from_date, to_date, granularity, user_tz)
        
        # Create empty bucket data
        bucket_data = []
        for bucket_start in buckets:
            if granularity == 'hour':
                bucket_end = bucket_start + timedelta(hours=1)
            elif granularity == 'day':
                bucket_end = bucket_start + timedelta(days=1)
            elif granularity == 'month':
                bucket_end = bucket_start + timedelta(days=30)
            
            bucket_data.append({
                'period_start': bucket_start.isoformat(),
                'period_end': bucket_end.isoformat(),
                'word_count': 0,
                'study_time_minutes': 0,
                'study_time_hours': 0.0,
                'record_count': 0,
                'moving_average_word_count': None,
                'moving_average_study_time_minutes': None
            })
        
        return {
            'period_start': from_date.isoformat(),
            'period_end': to_date.isoformat(),
            'granularity': granularity,
            'total_word_count': 0,
            'total_study_time_minutes': 0,
            'total_study_time_hours': 0.0,
            'record_count': 0,
            'moving_average_word_count': None,
            'moving_average_study_time_minutes': None,
            'buckets': bucket_data
        }
