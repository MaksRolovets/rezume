# TutorHub - Подробное объяснение кода

Этот документ объясняет, как работает каждая часть проекта. Используй его для подготовки к собеседованиям.

---

## 1. Структура проекта

```
app/
├── main.py              # Точка входа FastAPI приложения
├── config.py            # Конфигурация из .env файла
├── database.py          # Подключение к PostgreSQL
├── models/              # SQLAlchemy модели (таблицы БД)
├── schemas/             # Pydantic схемы (валидация данных)
├── api/                 # API endpoints (роуты)
├── core/                # Основная логика (security, cache, websocket)
└── tasks/               # Celery задачи (фоновые процессы)
```

---

## 2. Конфигурация (config.py)

### Что делает:
Загружает настройки из `.env` файла и валидирует их через Pydantic.

### Как работает:

```python
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    database_url: str  # Обязательное поле
    redis_url: str = "redis://localhost:6379/0"  # Значение по умолчанию
    secret_key: str = Field(..., min_length=32)  # Валидация: минимум 32 символа
    
    model_config = SettingsConfigDict(
        env_file=".env",  # Читать из .env файла
        case_sensitive=False  # DATABASE_URL = database_url
    )

settings = Settings()  # Создаем глобальный экземпляр
```

### Почему так:
- **Pydantic валидация**: Автоматически проверяет типы и ограничения
- **Type hints**: IDE подсказывает доступные настройки
- **Централизация**: Все настройки в одном месте
- **Безопасность**: Секреты не в коде, а в .env файле

---

## 3. База данных (database.py)

### Асинхронное подключение к PostgreSQL

```python
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession

# Создаем async engine
engine = create_async_engine(
    "postgresql+asyncpg://user:pass@localhost/db",  # asyncpg драйвер
    pool_size=20,  # 20 постоянных соединений
    max_overflow=10,  # +10 дополнительных при нагрузке
    pool_pre_ping=True  # Проверять соединение перед использованием
)
```

### Dependency для FastAPI

```python
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session  # Передаем сессию в endpoint
            await session.commit()  # Автоматический commit
        except Exception:
            await session.rollback()  # Откат при ошибке
            raise
        finally:
            await session.close()  # Всегда закрываем сессию
```

### Использование в endpoint:

```python
@app.get("/students")
async def get_students(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Student))
    return result.scalars().all()
```

### Почему async:
- **Неблокирующие операции**: Пока ждем БД, обрабатываем другие запросы
- **Высокая производительность**: 1000+ запросов в минуту на одном процессе
- **Масштабируемость**: Меньше потребление ресурсов

---

## 4. Модели (models/)

### SQLAlchemy 2.0 с Mapped типами

```python
from sqlalchemy.orm import Mapped, mapped_column

class User(Base):
    __tablename__ = "users"
    
    # Mapped[int] = NOT NULL INTEGER
    id: Mapped[int] = mapped_column(primary_key=True)
    
    # Mapped[str] = NOT NULL VARCHAR
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    
    # Mapped[Optional[int]] = NULL INTEGER
    age: Mapped[Optional[int]] = mapped_column(Integer)
    
    # Relationships
    students: Mapped[list["Student"]] = relationship(
        "Student",
        back_populates="tutor",
        cascade="all, delete-orphan"  # При удалении User удаляются все Student
    )
```

### Индексы для производительности:

```python
class Student(Base):
    __tablename__ = "students"
    __table_args__ = (
        Index('idx_tutor_created', 'tutor_id', 'created_at'),  # Составной индекс
    )
    
    tutor_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True  # Индекс на FK
    )
```

### Почему индексы важны:
- **Без индекса**: Full table scan (медленно для больших таблиц)
- **С индексом**: B-tree lookup (O(log n) вместо O(n))
- **Пример**: Поиск по tutor_id без индекса: 500ms → с индексом: 5ms

---

## 5. Схемы (schemas/)

### Pydantic для валидации

```python
from pydantic import BaseModel, EmailStr, Field

class UserCreate(BaseModel):
    email: EmailStr  # Автоматическая валидация email формата
    password: str = Field(min_length=8, max_length=100)  # Длина пароля
    full_name: str = Field(min_length=2, max_length=255)
```

### Что происходит при валидации:

```python
# Правильные данные
data = {"email": "user@example.com", "password": "12345678", "full_name": "John"}
user = UserCreate(**data)  # ✅ Успешно

# Неправильный email
data = {"email": "invalid-email", "password": "12345678", "full_name": "John"}
user = UserCreate(**data)  # ❌ ValidationError: invalid email format

# Короткий пароль
data = {"email": "user@example.com", "password": "123", "full_name": "John"}
user = UserCreate(**data)  # ❌ ValidationError: min_length 8
```

### Response схемы:

```python
class UserResponse(BaseModel):
    id: int
    email: str
    full_name: str
    # НЕТ hashed_password - не возвращаем пароль!
    
    model_config = ConfigDict(from_attributes=True)  # Из SQLAlchemy модели
```

### Почему Pydantic:
- **Автоматическая валидация**: Не нужно писать if/else проверки
- **Type safety**: IDE подсказывает поля
- **Документация**: Автоматически в Swagger UI
- **Безопасность**: Предотвращает SQL injection, XSS

---

## 6. Безопасность (core/security.py)

### JWT токены

```python
from jose import jwt
from datetime import datetime, timedelta

def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    
    # Добавляем время истечения
    expire = datetime.utcnow() + timedelta(minutes=30)
    to_encode.update({"exp": expire})
    
    # Кодируем с секретным ключом
    token = jwt.encode(to_encode, SECRET_KEY, algorithm="HS256")
    return token
```

### Структура JWT токена:

```
eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJ1c2VyQGV4YW1wbGUuY29tIiwidXNlcl9pZCI6MSwiZXhwIjoxNzA2NzAwMDAwfQ.signature
│                                      │                                                                                │
│         Header (алгоритм)            │                    Payload (данные)                                            │  Signature
```

### Проверка токена:

```python
def decode_token(token: str) -> TokenData:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        email = payload.get("sub")
        user_id = payload.get("user_id")
        
        if not email or not user_id:
            raise HTTPException(401, "Invalid token")
        
        return TokenData(email=email, user_id=user_id)
    except JWTError:
        raise HTTPException(401, "Could not validate credentials")
```

### Bcrypt хеширование паролей:

```python
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Хеширование при регистрации
hashed = pwd_context.hash("mypassword")
# Результат: $2b$12$KIXxLVq7...  (каждый раз разный из-за salt)

# Проверка при логине
is_valid = pwd_context.verify("mypassword", hashed)  # True
is_valid = pwd_context.verify("wrongpass", hashed)   # False
```

### Почему bcrypt:
- **Адаптивный**: Можно увеличивать rounds при росте мощности компьютеров
- **Salt**: Каждый пароль хешируется с уникальной солью
- **Медленный**: Специально медленный для защиты от brute-force
- **Проверенный**: Индустриальный стандарт

---

## 7. Кэширование (core/cache.py)

### Как работает Redis кэш:

```python
import redis.asyncio as redis
import json

async def get_cached(key: str) -> Optional[Any]:
    redis_client = await get_redis()
    value = await redis_client.get(key)
    
    if value:
        logger.info(f"Cache HIT: {key}")
        return json.loads(value)  # Десериализация из JSON
    
    logger.info(f"Cache MISS: {key}")
    return None

async def set_cached(key: str, value: Any, ttl: int = 300):
    redis_client = await get_redis()
    await redis_client.setex(
        key,
        ttl,  # Time To Live в секундах
        json.dumps(value, default=str)  # Сериализация в JSON
    )
```

### Декоратор для автоматического кэширования:

```python
def cached(prefix: str, ttl: int = 300):
    def decorator(func):
        async def wrapper(*args, **kwargs):
            # Генерируем уникальный ключ из аргументов
            cache_key = f"{prefix}:{hash(args)}:{hash(kwargs)}"
            
            # Пытаемся получить из кэша
            cached_value = await get_cached(cache_key)
            if cached_value is not None:
                return cached_value  # Cache HIT
            
            # Cache MISS: вызываем функцию
            result = await func(*args, **kwargs)
            
            # Сохраняем в кэш
            await set_cached(cache_key, result, ttl)
            
            return result
        return wrapper
    return decorator
```

### Использование:

```python
@cached(prefix="students", ttl=300)
async def get_students(user_id: int):
    # Эта функция вызывается только при cache miss
    result = await db.execute(select(Student).where(Student.tutor_id == user_id))
    return result.scalars().all()
```

### Инвалидация кэша:

```python
async def invalidate_cache(prefix: str):
    redis_client = await get_redis()
    
    # Находим все ключи с префиксом
    keys = await redis_client.keys(f"{prefix}:*")
    
    # Удаляем все найденные ключи
    if keys:
        await redis_client.delete(*keys)
        logger.info(f"Invalidated {len(keys)} cache entries")
```

### Когда инвалидировать:

```python
@app.post("/students")
async def create_student(student: StudentCreate, ...):
    # Создаем студента
    new_student = Student(**student.dict())
    db.add(new_student)
    await db.commit()
    
    # Инвалидируем кэш, чтобы новый студент появился в списке
    await invalidate_cache("students")
    
    return new_student
```

### Метрики производительности:

```
Запрос без кэша:
1. FastAPI получает запрос
2. Проверяет JWT токен (~5ms)
3. Запрашивает PostgreSQL (~240ms)  ← Самое медленное
4. Сериализует результат (~5ms)
5. Возвращает ответ
Итого: ~250ms

Запрос с кэшем:
1. FastAPI получает запрос
2. Проверяет JWT токен (~5ms)
3. Запрашивает Redis (~75ms)  ← Намного быстрее
4. Возвращает ответ
Итого: ~85ms

Улучшение: (250 - 85) / 250 = 66% быстрее!
```

---

## 8. WebSocket (core/websocket.py)

### ConnectionManager

```python
class ConnectionManager:
    def __init__(self):
        # Словарь: user_id → WebSocket соединение
        self.active_connections: Dict[int, WebSocket] = {}
    
    async def connect(self, user_id: int, websocket: WebSocket):
        await websocket.accept()  # Принимаем соединение
        self.active_connections[user_id] = websocket
        
        # Отправляем приветственное сообщение
        await self.send_personal_message(
            {"type": "connection", "message": "Connected!"},
            user_id
        )
    
    def disconnect(self, user_id: int):
        if user_id in self.active_connections:
            del self.active_connections[user_id]
    
    async def send_personal_message(self, message: dict, user_id: int):
        if user_id in self.active_connections:
            websocket = self.active_connections[user_id]
            await websocket.send_json(message)
```

### WebSocket endpoint:

```python
@app.websocket("/ws/{user_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    user_id: int,
    token: str = Query(...)  # JWT токен из query параметра
):
    # Валидируем токен
    token_data = decode_token(token)
    if token_data.user_id != user_id:
        await websocket.close(code=1008, reason="Unauthorized")
        return
    
    # Подключаем пользователя
    await manager.connect(user_id, websocket)
    
    try:
        while True:
            # Ждем сообщение от клиента
            data = await websocket.receive_text()
            message = json.loads(data)
            
            # Обрабатываем разные типы сообщений
            if message["type"] == "chat":
                await manager.send_chat_message(
                    from_user_id=user_id,
                    to_user_id=message["to_user_id"],
                    message_text=message["message"]
                )
    
    except WebSocketDisconnect:
        manager.disconnect(user_id)
```

### Клиентская часть (JavaScript):

```javascript
// Подключение
const ws = new WebSocket('ws://localhost:8000/ws/1?token=YOUR_JWT_TOKEN');

// Обработка входящих сообщений
ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    
    if (data.type === 'chat') {
        console.log(`Message from ${data.from_user_id}: ${data.message}`);
    } else if (data.type === 'lesson_notification') {
        console.log(`New lesson: ${data.lesson.topic}`);
    }
};

// Отправка сообщения
ws.send(JSON.stringify({
    type: 'chat',
    to_user_id: 2,
    message: 'Hello!'
}));
```

### Отправка уведомлений при создании занятия:

```python
@app.post("/lessons")
async def create_lesson(lesson: LessonCreate, current_user: User = Depends(...)):
    # Создаем занятие
    new_lesson = Lesson(**lesson.dict())
    db.add(new_lesson)
    await db.commit()
    
    # Отправляем WebSocket уведомление
    await manager.send_lesson_notification(
        user_id=current_user.id,
        lesson_data={
            "id": new_lesson.id,
            "topic": new_lesson.topic,
            "date": new_lesson.date.isoformat()
        }
    )
    
    return new_lesson
```

---

## 9. Celery задачи (tasks/)

### Конфигурация Celery:

```python
from celery import Celery

celery_app = Celery(
    "tutorhub",
    broker="redis://localhost:6379/1",  # Очередь задач
    backend="redis://localhost:6379/2"  # Результаты задач
)

# Периодические задачи
celery_app.conf.beat_schedule = {
    "send-reminders": {
        "task": "app.tasks.notifications.send_lesson_reminders",
        "schedule": crontab(hour=9, minute=0),  # Каждый день в 9:00
    },
}
```

### Создание задачи:

```python
@shared_task
def send_lesson_reminder(lesson_id: int, user_email: str, lesson_data: dict):
    # Эта функция выполняется в фоне
    logger.info(f"Sending reminder for lesson {lesson_id}")
    
    # Отправка email (пример)
    send_email(
        to=user_email,
        subject="Lesson Reminder",
        body=f"Reminder: {lesson_data['topic']} at {lesson_data['date']}"
    )
    
    return {"status": "sent", "lesson_id": lesson_id}
```

### Вызов задачи:

```python
# Синхронный вызов (блокирует)
result = send_lesson_reminder(1, "user@example.com", {...})

# Асинхронный вызов (не блокирует)
task = send_lesson_reminder.delay(1, "user@example.com", {...})

# Проверка статуса
if task.ready():
    result = task.result
```

### Запуск Celery worker:

```bash
# Worker для обработки задач
celery -A app.tasks.celery_app worker --loglevel=info

# Beat для периодических задач
celery -A app.tasks.celery_app beat --loglevel=info

# Flower для мониторинга
celery -A app.tasks.celery_app flower --port=5555
```

---

## 10. Docker

### Dockerfile (multi-stage build):

```dockerfile
# Stage 1: Builder
FROM python:3.11-slim as builder
WORKDIR /app
COPY requirements.txt .
RUN pip install --user -r requirements.txt

# Stage 2: Production
FROM python:3.11-slim
WORKDIR /app

# Копируем только установленные пакеты
COPY --from=builder /root/.local /root/.local

# Копируем код приложения
COPY ./app ./app

# Запускаем приложение
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Почему multi-stage:
- **Меньший размер**: Не включаем build dependencies в финальный образ
- **Безопасность**: Меньше attack surface
- **Быстрее**: Меньше времени на pull/push образа

### docker-compose.yml:

```yaml
services:
  app:
    build: .
    ports:
      - "8000:8000"
    depends_on:
      postgres:
        condition: service_healthy  # Ждем, пока PostgreSQL запустится
      redis:
        condition: service_healthy
    environment:
      - DATABASE_URL=postgresql+asyncpg://postgres:postgres@postgres:5432/tutorhub
      - REDIS_URL=redis://redis:6379/0
```

---

## 11. Kubernetes

### Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: tutorhub-app
spec:
  replicas: 3  # 3 копии приложения
  selector:
    matchLabels:
      app: tutorhub-app
  template:
    spec:
      containers:
      - name: tutorhub
        image: tutorhub:latest
        ports:
        - containerPort: 8000
        livenessProbe:  # Проверка, что pod жив
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:  # Проверка, что pod готов принимать трафик
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 10
          periodSeconds: 5
```

### Service (Load Balancer):

```yaml
apiVersion: v1
kind: Service
metadata:
  name: tutorhub-service
spec:
  selector:
    app: tutorhub-app
  ports:
  - port: 80
    targetPort: 8000
  type: LoadBalancer  # Распределяет трафик между pods
```

### HorizontalPodAutoscaler:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: tutorhub-hpa
spec:
  scaleTargetRef:
    kind: Deployment
    name: tutorhub-app
  minReplicas: 2
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70  # Масштабировать при CPU > 70%
```

### Как работает автомасштабирование:

```
CPU < 70%: 2 pods (минимум)
CPU = 70%: Добавляется 3-й pod
CPU = 80%: Добавляется 4-й pod
...
CPU > 90%: До 10 pods (максимум)

CPU падает: Постепенно удаляются pods до минимума
```

---

## 12. Тестирование

### Fixtures:

```python
@pytest.fixture
async def test_user(db_session):
    user = User(
        email="test@example.com",
        hashed_password=get_password_hash("testpass"),
        full_name="Test User"
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user

@pytest.fixture
async def auth_headers(client, test_user):
    response = await client.post("/api/auth/login", json={
        "email": "test@example.com",
        "password": "testpass"
    })
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
```

### Тест endpoint:

```python
@pytest.mark.asyncio
async def test_get_students(client, auth_headers, test_user):
    # Создаем тестового студента
    student = Student(tutor_id=test_user.id, name="Test Student", age=15)
    # ... сохраняем в БД
    
    # Делаем запрос
    response = await client.get("/api/students", headers=auth_headers)
    
    # Проверяем результат
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["name"] == "Test Student"
```

---

## Заключение

Этот проект демонстрирует:

1. **Современный Python**: Async/await, type hints, Pydantic
2. **Производительность**: Redis кэширование, connection pooling, индексы
3. **Масштабируемость**: Kubernetes, Docker, горизонтальное масштабирование
4. **Безопасность**: JWT, bcrypt, валидация, защита от инъекций
5. **Real-time**: WebSocket для мгновенных уведомлений
6. **Фоновые задачи**: Celery для асинхронной обработки
7. **Качество кода**: Тесты, документация, логирование

**Готов к собеседованию!** 🚀
