from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from django.utils import timezone
from datetime import datetime
import pytz

from .models import LearningRecord
from .serializers import (
    LearningRecordSerializer, 
    LearningRecordResponseSerializer, 
    SummarySerializer
)
from .services import AggregationService


@api_view(['POST'])
@permission_classes([AllowAny])
def create_learning_record(request):
    """
    POST /records
    Create a new learning record with idempotence support.
    """
    # Handle idempotence first
    idempotency_key = request.data.get('idempotency_key')
    if idempotency_key:
        existing_record = LearningRecord.objects.filter(
            idempotency_key=idempotency_key
        ).first()
        
        if existing_record:
            # Return existing record
            response_serializer = LearningRecordResponseSerializer(existing_record)
            return Response(response_serializer.data, status=status.HTTP_200_OK)
    
    serializer = LearningRecordSerializer(data=request.data)
    
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    # Set default timestamp if not provided
    if not serializer.validated_data.get('timestamp'):
        serializer.validated_data['timestamp'] = timezone.now()
    
    # Set default timezone if not provided
    if not serializer.validated_data.get('timezone'):
        serializer.validated_data['timezone'] = 'UTC'
    
    # Create the record
    record = serializer.save()
    
    response_serializer = LearningRecordResponseSerializer(record)
    return Response(response_serializer.data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@permission_classes([AllowAny])
def get_user_summary(request, user_id):
    """
    GET /users/{id}/summary
    Get aggregated summary for a user with moving averages.
    
    Query parameters:
    - from: ISO-8601 datetime (required)
    - to: ISO-8601 datetime (required)
    - granularity: 'hour', 'day', or 'month' (required)
    - timezone: User's timezone (optional, defaults to UTC)
    """
    # Validate required parameters
    from_param = request.GET.get('from')
    to_param = request.GET.get('to')
    granularity = request.GET.get('granularity')
    timezone_str = request.GET.get('timezone', 'UTC')
    
    if not all([from_param, to_param, granularity]):
        return Response({
            'error': 'Missing required parameters: from, to, granularity'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # Validate granularity
    if granularity not in AggregationService.GRANULARITY_CHOICES:
        return Response({
            'error': f'Invalid granularity. Must be one of {AggregationService.GRANULARITY_CHOICES}'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    try:
        # Parse datetime parameters
        from_date = datetime.fromisoformat(from_param.replace('Z', '+00:00'))
        to_date = datetime.fromisoformat(to_param.replace('Z', '+00:00'))
        
        # Validate timezone
        try:
            pytz.timezone(timezone_str)
        except pytz.exceptions.UnknownTimeZoneError:
            return Response({
                'error': 'Invalid timezone'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Validate date range
        if from_date >= to_date:
            return Response({
                'error': 'from date must be before to date'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Get summary using aggregation service
        summary = AggregationService.get_summary(
            user_id=user_id,
            from_date=from_date,
            to_date=to_date,
            granularity=granularity,
            timezone_str=timezone_str
        )
        
        return Response(summary, status=status.HTTP_200_OK)
        
    except ValueError as e:
        return Response({
            'error': f'Invalid datetime format: {str(e)}'
        }, status=status.HTTP_400_BAD_REQUEST)
    except Exception as e:
        return Response({
            'error': f'Internal server error: {str(e)}'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
@permission_classes([AllowAny])
def get_user_records(request, user_id):
    """
    GET /users/{id}/records
    Get all learning records for a user (for debugging/testing).
    """
    records = LearningRecord.objects.filter(user_id=user_id).order_by('-timestamp')
    
    # Optional pagination
    page_size = int(request.GET.get('page_size', 50))
    page = int(request.GET.get('page', 1))
    
    start = (page - 1) * page_size
    end = start + page_size
    
    paginated_records = records[start:end]
    serializer = LearningRecordResponseSerializer(paginated_records, many=True)
    
    return Response({
        'records': serializer.data,
        'total_count': records.count(),
        'page': page,
        'page_size': page_size
    }, status=status.HTTP_200_OK)


@api_view(['GET'])
@permission_classes([AllowAny])
def health_check(request):
    """
    GET /health
    Health check endpoint.
    """
    return Response({
        'status': 'healthy',
        'timestamp': timezone.now().isoformat()
    }, status=status.HTTP_200_OK)