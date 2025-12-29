# AI Agent Backend

Минимально рабочий AI-Agent backend с фокусом на сбор данных, память и копирование стиля владельца.

## Стек

- Python 3.11+
- FastAPI
- PostgreSQL
- Redis
- Qdrant (Vector DB)
- Telethon
- OpenAI или совместимый LLM

## Структура проекта

```
ai-agent/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI приложение
│   │   ├── config.py            # Конфигурация
│   │   ├── db/                  # Модели БД и сессии
│   │   ├── collectors/          # Telegram collector
│   │   ├── memory/              # Работа с Qdrant и анализ стиля
│   │   ├── agents/              # AI-агент
│   │   ├── llm/                 # LLM клиент
│   │   └── api/                  # API endpoints
│   └── requirements.txt
├── docker-compose.yml
└── README.md
```

## Установка и запуск

### 1. Запуск инфраструктуры

```bash
docker compose up -d
```

Запускает:
- PostgreSQL на `localhost:5432`
- Redis на `localhost:6379`
- Qdrant на `localhost:6333`

### 2. Установка зависимостей

```bash
cd backend
pip install -r requirements.txt
```

### 3. Настройка переменных окружения

Создайте файл `.env` в корне проекта или установите переменные окружения:

```bash
# Telegram (получить на https://my.telegram.org/apps)
TELEGRAM_API_ID=your_api_id
TELEGRAM_API_HASH=your_api_hash
TELEGRAM_SESSION_NAME=telegram_session

# OpenAI или совместимый LLM
OPENAI_API_KEY=your_api_key
OPENAI_MODEL=gpt-4o-mini
OPENAI_BASE_URL=https://api.openai.com/v1  # Для Ollama: http://localhost:11434/v1

# БД (опционально, есть дефолты)
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_DB=ai_agent
POSTGRES_HOST=localhost
POSTGRES_PORT=5432

REDIS_HOST=localhost
REDIS_PORT=6379

QDRANT_HOST=localhost
QDRANT_PORT=6333
```

### 4. Инициализация БД

```bash
cd backend
python -c "from app.db.session import engine; from app.db.models import Base; import asyncio; asyncio.run(Base.metadata.create_all(engine))"
```

Или используйте скрипт:

```bash
cd backend
python scripts/init_db.py
```

### 5. Запуск FastAPI

```bash
cd backend
uvicorn app.main:app --reload
```

Сервис доступен на `http://127.0.0.1:8000`

## Использование

### ЭТАП 1: Сбор данных из Telegram

**ВАЖНО**: При первом запуске потребуется авторизация в Telegram (код из SMS).

```bash
cd backend
python -m app.collectors.telegram_collector
```

Collector:
- Подключается к Telegram
- Собирает всю историю сообщений из всех диалогов
- Сохраняет в PostgreSQL
- Логирует прогресс в консоль

### ЭТАП 2: Проверка результата

**ВАЖНО**: После сбора данных проверьте результат.

#### Способ 1: Через скрипт (рекомендуется)

```bash
cd backend
python scripts/check_data.py
```

Скрипт автоматически проверит:
- Общее количество сообщений
- Количество уникальных чатов
- Корректность `sender_type`
- Покажет примеры сообщений

#### Способ 2: Через SQL

```bash
# Подключитесь к PostgreSQL
docker exec -it ai-agent-postgres psql -U postgres -d ai_agent

# Проверьте количество сообщений
SELECT COUNT(*) FROM messages;

# Проверьте разные chat_id
SELECT chat_id, COUNT(*) as count FROM messages GROUP BY chat_id ORDER BY count DESC;

# Проверьте корректность sender_type
SELECT sender_type, COUNT(*) as count FROM messages GROUP BY sender_type;

# Проверьте примеры сообщений
SELECT chat_id, sender_type, sender_name, LEFT(message_text, 50) as preview, timestamp 
FROM messages 
ORDER BY timestamp DESC 
LIMIT 10;
```

**Ожидаемый результат:**
- ✅ Тысячи сообщений в таблице `messages`
- ✅ Разные `chat_id` (разные диалоги)
- ✅ `sender_type` = "owner" или "contact"

### ЭТАП 3: Анализ стиля

```bash
cd backend
python -m app.memory.analyze_style
```

Анализатор:
- Находит пары сообщений (contact → owner)
- Анализирует стиль через LLM
- Сохраняет описания стиля в Qdrant

### ЭТАП 4: Генерация ответа через API

```bash
curl -X POST "http://localhost:8000/api/agent/generate" \
  -H "Content-Type: application/json" \
  -d '{
    "chat_id": "123456789",
    "incoming_message": "Привет, как дела?"
  }'
```

Агент:
- Получает последние сообщения из Redis
- Получает стиль из Qdrant
- Генерирует ответ через LLM
- **НЕ отправляет автоматически** - только возвращает текст

### ЭТАП 5: Сохранение ответов

Сгенерированные ответы автоматически сохраняются в БД с `sender_type = "owner"` для самообучения.

## API Endpoints

- `GET /health` - проверка работоспособности
- `POST /api/agent/generate` - генерация ответа

## Важные замечания

### Ручные шаги (невозможно автоматизировать)

1. **Получение Telegram API ключей**:
   - Перейдите на https://my.telegram.org/apps
   - Создайте приложение
   - Скопируйте `api_id` и `api_hash`
   - Установите в переменные окружения: `TELEGRAM_API_ID` и `TELEGRAM_API_HASH`

2. **Авторизация в Telegram** (при первом запуске collector):
   - При первом запуске `telegram_collector.py` потребуется ввести номер телефона
   - Telegram отправит код в SMS или через приложение
   - Введите код для завершения авторизации
   - Сессия сохранится в файл `telegram_session.session`

3. **Получение OpenAI API ключа**:
   - Зарегистрируйтесь на https://platform.openai.com
   - Создайте API ключ
   - Установите в переменную окружения: `OPENAI_API_KEY`
   - Или используйте совместимый API (например, Ollama)

### Технические ограничения

1. **Векторизация**: В текущей версии используется упрощенная векторизация на основе хеша. Для продакшена рекомендуется использовать sentence-transformers или OpenAI embeddings
2. **Автоответ запрещен**: Агент только генерирует ответы, но не отправляет их автоматически
3. **Redis**: Сейчас Redis используется только для новых сообщений. Для работы с историей нужно предварительно заполнить Redis из БД

## TODO / Ограничения

- [ ] Реальная embedding модель для векторизации (сейчас используется упрощенная версия на основе хеша)
- [ ] Заполнение Redis при сборе данных (сейчас Redis используется только для новых сообщений)
- [ ] Обработка медиа-файлов в сообщениях
- [ ] Поддержка других платформ (кроме Telegram)
- [ ] Улучшение проверки дубликатов сообщений (добавить message_id в таблицу)



