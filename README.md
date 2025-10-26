# Daily Aggregator API

A Django REST API that aggregates learning logs and returns moving averages for language learning applications.

## Overview

The Daily Aggregator API stores learning logs (word count, study time) sent by language learning apps in chronological order and provides aggregated summaries with moving averages for any time period in hourly, daily, or monthly granularity.

## Features

- **Log Registration**: Store learning records with idempotence support
- **Time-based Aggregation**: Aggregate data by hour, day, or month
- **Moving Averages**: Calculate Simple Moving Averages (SMA) for trends
- **Multi-timezone Support**: Handle users across different timezones
- **Idempotence**: Prevent duplicate submissions using idempotency keys
- **Comprehensive Testing**: Full test coverage with pytest

## Technology Stack

- **Python 3.12+**
- **Django 4.2+**
- **Django REST Framework 3.14+**
- **PostgreSQL 15+**
- **pytest** for testing

## Quick Start

### Prerequisites

- Python 3.12+
- PostgreSQL 15+
- pip

### Installation

1. **Clone and setup the project:**
   ```bash
   cd /home/geze/Documents/Work/Django
   source venv/bin/activate
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Setup PostgreSQL database:**
   ```bash
   sudo -u postgres createdb daily_aggregator
   sudo -u postgres psql -c "CREATE USER postgres WITH PASSWORD 'postgres';"
   sudo -u postgres psql -c "GRANT ALL PRIVILEGES ON DATABASE daily_aggregator TO postgres;"
   ```

4. **Run migrations:**
   ```bash
   python manage.py makemigrations
   python manage.py migrate
   ```

5. **Start the development server:**
   ```bash
   python manage.py runserver
   ```

The API will be available at `http://localhost:8000/api/`

## API Documentation

### Base URL
```
http://localhost:8000/api/
```

### Endpoints

#### 1. Create Learning Record
**POST** `/records`

Create a new learning record with idempotence support.

**Request Body:**
```json
{
    "user_id": "user123",
    "word_count": 100,
    "study_time_minutes": 30,
    "timestamp": "2024-01-15T10:30:00Z",  // Optional, defaults to server time
    "timezone": "UTC",  // Optional, defaults to UTC
    "idempotency_key": "unique_key_123"  // Optional, prevents duplicates
}
```

**Response (201 Created):**
```json
{
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "user_id": "user123",
    "word_count": 100,
    "study_time_minutes": 30,
    "study_time_hours": 0.5,
    "timestamp": "2024-01-15T10:30:00Z",
    "timezone": "UTC",
    "created_at": "2024-01-15T10:30:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
}
```

**Idempotency Response (200 OK):**
If the same `idempotency_key` is used, returns the existing record.

#### 2. Get User Summary
**GET** `/users/{user_id}/summary`

Get aggregated summary with moving averages for a user.

**Query Parameters:**
- `from` (required): Start date in ISO-8601 format
- `to` (required): End date in ISO-8601 format  
- `granularity` (required): `hour`, `day`, or `month`
- `timezone` (optional): User's timezone (defaults to UTC)

**Example Request:**
```
GET /api/users/user123/summary?from=2024-01-01T00:00:00Z&to=2024-01-31T23:59:59Z&granularity=day&timezone=America/New_York
```

**Response (200 OK):**
```json
{
    "period_start": "2024-01-01T00:00:00Z",
    "period_end": "2024-01-31T23:59:59Z",
    "granularity": "day",
    "total_word_count": 5000,
    "total_study_time_minutes": 1500,
    "total_study_time_hours": 25.0,
    "record_count": 30,
    "moving_average_word_count": 166.67,
    "moving_average_study_time_minutes": 50.0,
    "buckets": [
        {
            "period_start": "2024-01-01T00:00:00Z",
            "period_end": "2024-01-02T00:00:00Z",
            "word_count": 200,
            "study_time_minutes": 60,
            "study_time_hours": 1.0,
            "record_count": 2,
            "moving_average_word_count": null,
            "moving_average_study_time_minutes": null
        },
        {
            "period_start": "2024-01-02T00:00:00Z",
            "period_end": "2024-01-03T00:00:00Z",
            "word_count": 150,
            "study_time_minutes": 45,
            "study_time_hours": 0.75,
            "record_count": 1,
            "moving_average_word_count": 175.0,
            "moving_average_study_time_minutes": 52.5
        }
    ]
}
```

#### 3. Get User Records
**GET** `/users/{user_id}/records`

Get all learning records for a user (for debugging/testing).

**Query Parameters:**
- `page` (optional): Page number (default: 1)
- `page_size` (optional): Records per page (default: 50)

**Response (200 OK):**
```json
{
    "records": [
        {
            "id": "550e8400-e29b-41d4-a716-446655440000",
            "user_id": "user123",
            "word_count": 100,
            "study_time_minutes": 30,
            "study_time_hours": 0.5,
            "timestamp": "2024-01-15T10:30:00Z",
            "timezone": "UTC",
            "created_at": "2024-01-15T10:30:00Z",
            "updated_at": "2024-01-15T10:30:00Z"
        }
    ],
    "total_count": 1,
    "page": 1,
    "page_size": 50
}
```

#### 4. Health Check
**GET** `/health`

Check API health status.

**Response (200 OK):**
```json
{
    "status": "healthy",
    "timestamp": "2024-01-15T10:30:00Z"
}
```

## Algorithm Explanation

### Moving Average Calculation

The API implements a **Simple Moving Average (SMA)** algorithm with the following approach:

#### 1. Time Bucket Creation
```
For each granularity level:
- Hour: 1-hour buckets
- Day: 24-hour buckets  
- Month: 30-day buckets (approximate)
```

#### 2. Data Aggregation
```
For each time bucket:
- Sum word_count for all records in bucket
- Sum study_time_minutes for all records in bucket
- Count number of records in bucket
```

#### 3. Moving Average Calculation
```
SMA Formula: SMA = (Sum of values in window) / Window Size

Default window size: 7 periods

For each bucket i where i >= window_size - 1:
    moving_average[i] = sum(buckets[i-window_size+1:i+1]) / window_size

For buckets with insufficient data (i < window_size - 1):
    moving_average[i] = null
```

#### 4. Overall Moving Average
```
overall_moving_average = average of last window_size buckets
```

### Timezone Handling

1. **Input Processing**: All timestamps are converted to the user's specified timezone
2. **Bucket Creation**: Time buckets are created in the user's timezone
3. **Aggregation**: Records are matched to buckets based on timezone-aware timestamps
4. **Output**: Results are returned in ISO-8601 format with timezone information

### Idempotence Implementation

1. **Key Generation**: Clients provide unique `idempotency_key` for each request
2. **Duplicate Detection**: Database constraint prevents duplicate keys
3. **Response Handling**: 
   - First request: Creates new record, returns 201
   - Duplicate request: Returns existing record, returns 200

## Database Schema

### LearningRecord Table

| Field | Type | Description |
|-------|------|-------------|
| id | UUID | Primary key |
| user_id | VARCHAR(255) | User identifier |
| word_count | INTEGER | Number of words studied |
| study_time_minutes | INTEGER | Study time in minutes |
| timestamp | TIMESTAMP | When learning occurred |
| timezone | VARCHAR(50) | Timezone of the session |
| idempotency_key | VARCHAR(255) | Unique key for idempotence |
| created_at | TIMESTAMP | Record creation time |
| updated_at | TIMESTAMP | Record update time |

### Indexes
- `user_id + timestamp` (composite)
- `timestamp` (single)
- `idempotency_key` (unique)

## Testing

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=learning_records

# Run specific test file
pytest learning_records/tests.py

# Run specific test class
pytest learning_records/tests.py::LearningRecordAPITest
```

### Test Coverage

The test suite covers:
- Model creation and validation
- API endpoint functionality
- Idempotence behavior
- Aggregation service logic
- Moving average calculations
- Timezone handling
- Error cases and edge conditions

## Performance Considerations

### Database Optimization
- **Indexes**: Optimized for user_id + timestamp queries
- **Partitioning**: Consider partitioning by date for large datasets
- **Connection Pooling**: Use connection pooling for production

### API Performance
- **Pagination**: Implemented for record listing
- **Caching**: Consider Redis caching for frequently accessed summaries
- **Async Processing**: Consider Celery for heavy aggregation tasks

### Scalability Improvements
1. **Database Sharding**: Partition by user_id for horizontal scaling
2. **Read Replicas**: Use read replicas for summary queries
3. **Materialized Views**: Pre-compute common aggregations
4. **CDN**: Cache static API responses

## Future Accuracy Improvements

### 1. Weighted Moving Averages
Instead of simple averages, implement weighted moving averages where recent data points have higher weights:

```python
def weighted_moving_average(values, weights):
    return sum(v * w for v, w in zip(values, weights)) / sum(weights)
```

### 2. Exponential Smoothing
Implement exponential smoothing for better trend detection:

```python
def exponential_smoothing(values, alpha=0.3):
    smoothed = [values[0]]
    for i in range(1, len(values)):
        smoothed.append(alpha * values[i] + (1 - alpha) * smoothed[i-1])
    return smoothed
```

### 3. Seasonal Decomposition
Add seasonal pattern detection for better long-term predictions:

```python
def seasonal_decomposition(data, period=7):
    # Decompose into trend, seasonal, and residual components
    # Useful for detecting weekly/monthly patterns
    pass
```

## Docker Setup

### Dockerfile
```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
EXPOSE 8000

CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
```

### docker-compose.yml
```yaml
version: '3.8'
services:
  db:
    image: postgres:15
    environment:
      POSTGRES_DB: daily_aggregator
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: postgres
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data

  web:
    build: .
    ports:
      - "8000:8000"
    depends_on:
      - db
    environment:
      - DB_HOST=db
      - DB_NAME=daily_aggregator
      - DB_USER=postgres
      - DB_PASSWORD=postgres

volumes:
  postgres_data:
```

### Running with Docker
```bash
docker-compose up --build
```

## Production Deployment

### Environment Variables
```bash
# Database
DB_NAME=daily_aggregator_prod
DB_USER=daily_aggregator_user
DB_PASSWORD=secure_password
DB_HOST=your-db-host
DB_PORT=5432

# Django
SECRET_KEY=your-production-secret-key
DEBUG=False
ALLOWED_HOSTS=your-domain.com,api.your-domain.com

# Security
CORS_ALLOWED_ORIGINS=https://your-frontend.com
```

### Security Considerations
- Use HTTPS in production
- Implement rate limiting
- Add authentication/authorization
- Use environment variables for secrets
- Regular security updates

## Contributing

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Ensure all tests pass
5. Submit a pull request

## License

This project is licensed under the MIT License.
