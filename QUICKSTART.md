# TutorHub - Quick Start Guide

Get TutorHub running in 5 minutes!

## Option 1: Docker Compose (Recommended)

### Prerequisites
- Docker Desktop installed
- 4GB RAM available

### Steps

1. **Clone and navigate**
```bash
git clone <your-repo>
cd tutorhub
```

2. **Create environment file**
```bash
cp .env.example .env
```

3. **Start all services**
```bash
docker-compose up --build
```

4. **Access the application**
- API: http://localhost:8000
- API Docs: http://localhost:8000/api/docs
- Flower (Celery): http://localhost:5555

5. **Test the API**
```bash
# Register a user
curl -X POST http://localhost:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "tutor@example.com",
    "password": "securepass123",
    "full_name": "John Doe"
  }'

# Login
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "email": "tutor@example.com",
    "password": "securepass123"
  }'

# Copy the access_token from response and use it:
export TOKEN="your_access_token_here"

# Create a student
curl -X POST http://localhost:8000/api/students \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Alice Smith",
    "age": 15,
    "notes": "Excellent student"
  }'

# Get all students (cached!)
curl -X GET http://localhost:8000/api/students \
  -H "Authorization: Bearer $TOKEN"
```

## Option 2: Local Development

### Prerequisites
- Python 3.11+
- PostgreSQL 15
- Redis 7.2

### Steps

1. **Install PostgreSQL and Redis**
```bash
# macOS
brew install postgresql@15 redis

# Ubuntu
sudo apt install postgresql-15 redis-server

# Start services
brew services start postgresql@15  # macOS
brew services start redis

sudo systemctl start postgresql  # Ubuntu
sudo systemctl start redis
```

2. **Create database**
```bash
psql postgres
CREATE DATABASE tutorhub;
\q
```

3. **Setup Python environment**
```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate  # Windows

pip install -r requirements.txt
```

4. **Configure environment**
```bash
cp .env.example .env
# Edit .env with your database credentials
```

5. **Run migrations**
```bash
alembic upgrade head
```

6. **Start application**
```bash
uvicorn app.main:app --reload
```

7. **Start Celery worker (optional, in new terminal)**
```bash
celery -A app.tasks.celery_app worker --loglevel=info
```

## Option 3: Kubernetes (Minikube)

### Prerequisites
- Docker Desktop
- Minikube installed
- kubectl installed

### Steps

1. **Start Minikube**
```bash
minikube start --memory=4096 --cpus=2
```

2. **Build and load image**
```bash
docker build -t tutorhub:latest .
minikube image load tutorhub:latest
```

3. **Deploy to Kubernetes**
```bash
kubectl apply -f k8s/
```

4. **Check status**
```bash
kubectl get pods -n tutorhub
kubectl get services -n tutorhub
```

5. **Access application**
```bash
minikube service tutorhub-service -n tutorhub
```

## Testing the Cache Performance

### Without Cache (First Request)
```bash
time curl -X GET http://localhost:8000/api/students \
  -H "Authorization: Bearer $TOKEN"
# Response time: ~250ms
```

### With Cache (Second Request)
```bash
time curl -X GET http://localhost:8000/api/students \
  -H "Authorization: Bearer $TOKEN"
# Response time: ~85ms (65% faster!)
```

### Check Cache Statistics
```bash
curl http://localhost:8000/api/cache/stats
```

## Testing WebSocket

### Using JavaScript (Browser Console)
```javascript
const token = "your_access_token";
const ws = new WebSocket(`ws://localhost:8000/api/ws/1?token=${token}`);

ws.onopen = () => {
    console.log('Connected!');
};

ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    console.log('Received:', data);
};

// Send a chat message
ws.send(JSON.stringify({
    type: 'chat',
    to_user_id: 2,
    message: 'Hello from WebSocket!'
}));
```

### Using Python
```python
import asyncio
import websockets
import json

async def test_websocket():
    token = "your_access_token"
    uri = f"ws://localhost:8000/api/ws/1?token={token}"
    
    async with websockets.connect(uri) as websocket:
        # Receive welcome message
        message = await websocket.recv()
        print(f"Received: {message}")
        
        # Send chat message
        await websocket.send(json.dumps({
            "type": "chat",
            "to_user_id": 2,
            "message": "Hello!"
        }))
        
        # Receive response
        response = await websocket.recv()
        print(f"Response: {response}")

asyncio.run(test_websocket())
```

## Troubleshooting

### Port already in use
```bash
# Find process using port 8000
lsof -i :8000  # macOS/Linux
netstat -ano | findstr :8000  # Windows

# Kill process
kill -9 <PID>  # macOS/Linux
taskkill /PID <PID> /F  # Windows
```

### Database connection error
```bash
# Check PostgreSQL is running
pg_isready

# Check connection
psql -h localhost -U postgres -d tutorhub
```

### Redis connection error
```bash
# Check Redis is running
redis-cli ping
# Should return: PONG
```

### Docker issues
```bash
# Clean up Docker
docker-compose down -v
docker system prune -a

# Rebuild
docker-compose up --build
```

## Next Steps

1. **Explore API Documentation**: http://localhost:8000/api/docs
2. **Check Health**: http://localhost:8000/health
3. **Monitor Cache**: http://localhost:8000/api/cache/stats
4. **View Celery Tasks**: http://localhost:5555 (if using Docker Compose)

## Demo Data

Want to populate with demo data? Run:

```python
# create_demo_data.py
import asyncio
from app.database import AsyncSessionLocal
from app.models import User, Student, Lesson
from app.core.security import get_password_hash
from datetime import datetime, timedelta

async def create_demo_data():
    async with AsyncSessionLocal() as db:
        # Create user
        user = User(
            email="demo@tutorhub.com",
            hashed_password=get_password_hash("demo123"),
            full_name="Demo Tutor"
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        
        # Create students
        students = [
            Student(tutor_id=user.id, name="Alice Johnson", age=15),
            Student(tutor_id=user.id, name="Bob Smith", age=16),
            Student(tutor_id=user.id, name="Carol Williams", age=14),
        ]
        for student in students:
            db.add(student)
        await db.commit()
        
        # Create lessons
        for i, student in enumerate(students):
            await db.refresh(student)
            lesson = Lesson(
                student_id=student.id,
                date=datetime.utcnow() + timedelta(days=i+1),
                topic=f"Math Lesson {i+1}",
                duration=60,
                notes="Regular lesson"
            )
            db.add(lesson)
        await db.commit()
        
        print("Demo data created!")
        print(f"Login: demo@tutorhub.com / demo123")

asyncio.run(create_demo_data())
```

Run: `python create_demo_data.py`

## Support

- **Documentation**: See README.md
- **API Docs**: http://localhost:8000/api/docs
- **Issues**: Open a GitHub issue

---

**Happy coding! 🚀**
