import pytest
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from datetime import datetime, timedelta
import pytz
import json

from learning_records.models import LearningRecord
from learning_records.services import AggregationService


class LearningRecordModelTest(TestCase):
    """Test cases for LearningRecord model."""
    
    def setUp(self):
        self.user_id = "test_user_123"
        self.now = timezone.now()
    
    def test_create_learning_record(self):
        """Test creating a learning record."""
        record = LearningRecord.objects.create(
            user_id=self.user_id,
            word_count=100,
            study_time_minutes=30,
            timestamp=self.now
        )
        
        self.assertEqual(record.user_id, self.user_id)
        self.assertEqual(record.word_count, 100)
        self.assertEqual(record.study_time_minutes, 30)
        self.assertEqual(record.timezone, 'UTC')
        self.assertIsNotNone(record.id)
    
    def test_study_time_hours_property(self):
        """Test the study_time_hours property."""
        record = LearningRecord.objects.create(
            user_id=self.user_id,
            word_count=100,
            study_time_minutes=90  # 1.5 hours
        )
        
        self.assertEqual(record.study_time_hours, 1.5)
    
    def test_idempotency_key_uniqueness(self):
        """Test that idempotency keys are unique."""
        idempotency_key = "unique_key_123"
        
        # Create first record
        LearningRecord.objects.create(
            user_id=self.user_id,
            word_count=100,
            study_time_minutes=30,
            idempotency_key=idempotency_key
        )
        
        # Try to create second record with same key
        with self.assertRaises(Exception):  # IntegrityError
            LearningRecord.objects.create(
                user_id=self.user_id,
                word_count=200,
                study_time_minutes=60,
                idempotency_key=idempotency_key
            )


class LearningRecordAPITest(TestCase):
    """Test cases for Learning Record API endpoints."""
    
    def setUp(self):
        self.user_id = "test_user_123"
        self.create_record_url = reverse('create_learning_record')
        self.summary_url = reverse('get_user_summary', kwargs={'user_id': self.user_id})
        self.records_url = reverse('get_user_records', kwargs={'user_id': self.user_id})
        self.health_url = reverse('health_check')
    
    def test_create_learning_record_success(self):
        """Test successful creation of learning record."""
        data = {
            'user_id': self.user_id,
            'word_count': 100,
            'study_time_minutes': 30
        }
        
        response = self.client.post(
            self.create_record_url,
            data=json.dumps(data),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 201)
        response_data = response.json()
        self.assertEqual(response_data['user_id'], self.user_id)
        self.assertEqual(response_data['word_count'], 100)
        self.assertEqual(response_data['study_time_minutes'], 30)
        self.assertIsNotNone(response_data['id'])
    
    def test_create_learning_record_with_timestamp(self):
        """Test creating record with custom timestamp."""
        custom_time = timezone.now() - timedelta(hours=1)
        data = {
            'user_id': self.user_id,
            'word_count': 50,
            'study_time_minutes': 15,
            'timestamp': custom_time.isoformat()
        }
        
        response = self.client.post(
            self.create_record_url,
            data=json.dumps(data),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 201)
        response_data = response.json()
        self.assertEqual(response_data['word_count'], 50)
    
    def test_create_learning_record_idempotency(self):
        """Test idempotency functionality."""
        idempotency_key = "test_key_123"
        data = {
            'user_id': self.user_id,
            'word_count': 100,
            'study_time_minutes': 30,
            'idempotency_key': idempotency_key
        }
        
        # First request
        response1 = self.client.post(
            self.create_record_url,
            data=json.dumps(data),
            content_type='application/json'
        )
        
        # Second request with same idempotency key
        response2 = self.client.post(
            self.create_record_url,
            data=json.dumps(data),
            content_type='application/json'
        )
        
        self.assertEqual(response1.status_code, 201)
        self.assertEqual(response2.status_code, 200)  # Should return existing record
        self.assertEqual(response1.json()['id'], response2.json()['id'])
    
    def test_create_learning_record_validation_errors(self):
        """Test validation errors for invalid data."""
        # Test negative word count
        data = {
            'user_id': self.user_id,
            'word_count': -10,
            'study_time_minutes': 30
        }
        
        response = self.client.post(
            self.create_record_url,
            data=json.dumps(data),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 400)
        self.assertIn('word_count', response.json())
    
    def test_get_user_summary_success(self):
        """Test successful summary retrieval."""
        # Create some test data
        base_time = timezone.now() - timedelta(days=10)
        for i in range(5):
            LearningRecord.objects.create(
                user_id=self.user_id,
                word_count=100 + i * 10,
                study_time_minutes=30 + i * 5,
                timestamp=base_time + timedelta(days=i)
            )
        
        # Test summary request
        from_date = (base_time - timedelta(days=1)).isoformat()
        to_date = (base_time + timedelta(days=6)).isoformat()
        
        response = self.client.get(
            self.summary_url,
            {
                'from': from_date,
                'to': to_date,
                'granularity': 'day'
            }
        )
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['granularity'], 'day')
        self.assertGreater(data['total_word_count'], 0)
        self.assertGreater(data['total_study_time_minutes'], 0)
        self.assertIsInstance(data['buckets'], list)
    
    def test_get_user_summary_missing_parameters(self):
        """Test summary request with missing parameters."""
        response = self.client.get(self.summary_url)
        self.assertEqual(response.status_code, 400)
        self.assertIn('error', response.json())
    
    def test_get_user_summary_invalid_granularity(self):
        """Test summary request with invalid granularity."""
        from_date = timezone.now() - timedelta(days=1)
        to_date = timezone.now()
        
        response = self.client.get(
            self.summary_url,
            {
                'from': from_date.isoformat(),
                'to': to_date.isoformat(),
                'granularity': 'invalid'
            }
        )
        
        self.assertEqual(response.status_code, 400)
        self.assertIn('error', response.json())
    
    def test_get_user_records(self):
        """Test getting user records."""
        # Create test records
        for i in range(3):
            LearningRecord.objects.create(
                user_id=self.user_id,
                word_count=100,
                study_time_minutes=30,
                timestamp=timezone.now() - timedelta(hours=i)
            )
        
        response = self.client.get(self.records_url)
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data['records']), 3)
        self.assertEqual(data['total_count'], 3)
    
    def test_health_check(self):
        """Test health check endpoint."""
        response = self.client.get(self.health_url)
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['status'], 'healthy')
        self.assertIn('timestamp', data)


class AggregationServiceTest(TestCase):
    """Test cases for AggregationService."""
    
    def setUp(self):
        self.user_id = "test_user_123"
        self.now = timezone.now()
        self.user_tz = pytz.timezone('UTC')
    
    def test_get_summary_empty_data(self):
        """Test summary with no records."""
        from_date = self.now - timedelta(days=7)
        to_date = self.now
        
        summary = AggregationService.get_summary(
            user_id=self.user_id,
            from_date=from_date,
            to_date=to_date,
            granularity='day'
        )
        
        self.assertEqual(summary['total_word_count'], 0)
        self.assertEqual(summary['total_study_time_minutes'], 0)
        self.assertEqual(summary['record_count'], 0)
        self.assertEqual(len(summary['buckets']), 7)  # 7 days
    
    def test_get_summary_with_data(self):
        """Test summary with actual data."""
        # Create test records
        base_time = self.now - timedelta(days=10)
        for i in range(10):
            LearningRecord.objects.create(
                user_id=self.user_id,
                word_count=100,
                study_time_minutes=30,
                timestamp=base_time + timedelta(days=i)
            )
        
        from_date = base_time - timedelta(days=1)
        to_date = base_time + timedelta(days=11)
        
        summary = AggregationService.get_summary(
            user_id=self.user_id,
            from_date=from_date,
            to_date=to_date,
            granularity='day'
        )
        
        self.assertEqual(summary['total_word_count'], 1000)  # 10 * 100
        self.assertEqual(summary['total_study_time_minutes'], 300)  # 10 * 30
        self.assertEqual(summary['record_count'], 10)
        self.assertGreater(len(summary['buckets']), 0)
    
    def test_moving_average_calculation(self):
        """Test moving average calculation."""
        # Create enough records for moving average
        base_time = self.now - timedelta(days=20)
        for i in range(15):
            LearningRecord.objects.create(
                user_id=self.user_id,
                word_count=100 + i * 10,  # Increasing word count
                study_time_minutes=30 + i * 5,  # Increasing study time
                timestamp=base_time + timedelta(days=i)
            )
        
        from_date = base_time
        to_date = base_time + timedelta(days=15)
        
        summary = AggregationService.get_summary(
            user_id=self.user_id,
            from_date=from_date,
            to_date=to_date,
            granularity='day'
        )
        
        # Check that moving averages are calculated for later buckets
        buckets_with_ma = [b for b in summary['buckets'] if b['moving_average_word_count'] is not None]
        self.assertGreater(len(buckets_with_ma), 0)
        
        # Check overall moving averages
        if summary['moving_average_word_count'] is not None:
            self.assertGreater(summary['moving_average_word_count'], 0)
    
    def test_different_granularities(self):
        """Test different granularity options."""
        base_time = self.now - timedelta(hours=25)
        
        # Create hourly data
        for i in range(25):
            LearningRecord.objects.create(
                user_id=self.user_id,
                word_count=50,
                study_time_minutes=15,
                timestamp=base_time + timedelta(hours=i)
            )
        
        from_date = base_time
        to_date = base_time + timedelta(hours=25)
        
        # Test hourly granularity
        hourly_summary = AggregationService.get_summary(
            user_id=self.user_id,
            from_date=from_date,
            to_date=to_date,
            granularity='hour'
        )
        
        self.assertEqual(hourly_summary['granularity'], 'hour')
        self.assertEqual(hourly_summary['total_word_count'], 1250)  # 25 * 50
        
        # Test daily granularity
        daily_summary = AggregationService.get_summary(
            user_id=self.user_id,
            from_date=from_date,
            to_date=to_date,
            granularity='day'
        )
        
        self.assertEqual(daily_summary['granularity'], 'day')
        self.assertEqual(daily_summary['total_word_count'], 1250)  # Same total
    
    def test_timezone_handling(self):
        """Test timezone handling."""
        # Create record in UTC
        utc_time = timezone.now()
        LearningRecord.objects.create(
            user_id=self.user_id,
            word_count=100,
            study_time_minutes=30,
            timestamp=utc_time
        )
        
        # Test with different timezone
        from_date = utc_time - timedelta(hours=1)
        to_date = utc_time + timedelta(hours=1)
        
        summary = AggregationService.get_summary(
            user_id=self.user_id,
            from_date=from_date,
            to_date=to_date,
            granularity='hour',
            timezone_str='America/New_York'
        )
        
        self.assertEqual(summary['total_word_count'], 100)
        self.assertEqual(summary['record_count'], 1)


# Pytest fixtures for additional testing
@pytest.fixture
def sample_user_id():
    return "test_user_456"


@pytest.fixture
def sample_learning_record(sample_user_id):
    return LearningRecord.objects.create(
        user_id=sample_user_id,
        word_count=150,
        study_time_minutes=45,
        timestamp=timezone.now()
    )


@pytest.mark.django_db
def test_learning_record_creation(sample_learning_record):
    """Test learning record creation with pytest."""
    assert sample_learning_record.word_count == 150
    assert sample_learning_record.study_time_minutes == 45
    assert sample_learning_record.study_time_hours == 0.75


@pytest.mark.django_db
def test_aggregation_service_with_pytest(sample_user_id):
    """Test aggregation service with pytest."""
    # Create test data
    base_time = timezone.now() - timedelta(days=5)
    for i in range(5):
        LearningRecord.objects.create(
            user_id=sample_user_id,
            word_count=100,
            study_time_minutes=30,
            timestamp=base_time + timedelta(days=i)
        )
    
    from_date = base_time
    to_date = base_time + timedelta(days=5)
    
    summary = AggregationService.get_summary(
        user_id=sample_user_id,
        from_date=from_date,
        to_date=to_date,
        granularity='day'
    )
    
    assert summary['total_word_count'] == 500
    assert summary['total_study_time_minutes'] == 150
    assert summary['record_count'] == 5