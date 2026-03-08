# TGArb Platform 🚀

Полноценный арбитражный сервис для Telegram.

## Архитектура

```
tgarb/
├── backend/          # FastAPI + Celery воркеры
│   ├── app/
│   │   ├── api/      # REST эндпоинты
│   │   ├── core/     # Config, Database
│   │   ├── models/   # SQLAlchemy модели
│   │   ├── services/ # Telegram, Tracker
│   │   └── workers/  # Celery задачи
├── bot/              # aiogram 3 бот (воронки)
├── nginx/            # Reverse proxy
└── docker-compose.yml
```

## Быстрый старт

### 1. Клонируй и настрой окружение
```bash
git clone ...
cd tgarb
cp .env.example .env
nano .env  # заполни TG_API_ID, TG_API_HASH, BOT_TOKEN
```

### 2. Получи Telegram API credentials
- Перейди на https://my.telegram.org/apps
- Создай приложение
- Скопируй `api_id` и `api_hash` в `.env`

### 3. Создай бота
- Напиши @BotFather → /newbot
- Скопируй токен в `.env` как `BOT_TOKEN`

### 4. Запусти
```bash
docker-compose up -d
```

### 5. Открой панель
- **API Docs**: http://localhost:8000/api/docs
- **Flower** (мониторинг задач): http://localhost:5555

---

## API Endpoints

### Аккаунты
```
GET    /api/accounts/              — список аккаунтов
POST   /api/accounts/              — добавить аккаунт
POST   /api/accounts/{id}/upload-session  — загрузить .session файл
POST   /api/accounts/{id}/connect  — подключить аккаунт
```

### Каналы
```
GET    /api/channels/              — список каналов
POST   /api/channels/              — добавить канал
POST   /api/channels/{id}/parse    — парсить посты
POST   /api/channels/{id}/parse-members  — парсить участников
GET    /api/channels/keywords      — ключевые слова
POST   /api/channels/keywords      — добавить ключевое слово
```

### Рассылки
```
GET    /api/campaigns/             — список кампаний
POST   /api/campaigns/             — создать кампанию
POST   /api/campaigns/{id}/start   — запустить
POST   /api/campaigns/{id}/pause   — поставить на паузу
```

### Трекинг
```
POST   /api/tracker/links          — создать UTM-ссылку
GET    /api/tracker/links          — список ссылок
GET    /api/tracker/stats          — общая статистика
GET    /r/{slug}                   — редирект + трекинг клика
GET    /postback?sub_id=X&event=lead&payout=15  — постбэк от CPA
```

### Аналитика
```
GET    /api/analytics/dashboard    — главная статистика
GET    /api/analytics/campaigns/{id}  — статистика кампании
```

### Прокси
```
GET    /api/proxies/               — список прокси
POST   /api/proxies/               — добавить прокси
POST   /api/proxies/check-all      — проверить все прокси
```

---

## Добавление аккаунта

1. Создай session-файл через Telethon:
```python
from telethon.sync import TelegramClient
client = TelegramClient('myaccount', API_ID, API_HASH)
client.start(phone='+79991234567')
# После авторизации появится myaccount.session
```

2. Добавь аккаунт через API:
```bash
curl -X POST http://localhost:8000/api/accounts/ \
  -H "Content-Type: application/json" \
  -d '{"phone": "+79991234567", "daily_limit": 50}'
```

3. Загрузи session-файл:
```bash
curl -X POST http://localhost:8000/api/accounts/1/upload-session \
  -F "file=@myaccount.session"
```

---

## Запуск рассылки

```bash
# 1. Добавь канал
curl -X POST http://localhost:8000/api/channels/ \
  -d '{"username": "cryptowhales"}'

# 2. Спарси участников
curl -X POST "http://localhost:8000/api/channels/1/parse-members?account_id=1&limit=5000"

# 3. Создай кампанию
curl -X POST http://localhost:8000/api/campaigns/ \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Крипта оффер #1",
    "campaign_type": "dm",
    "message_text": "🔥 Горячий оффер! ...",
    "target_channels": ["cryptowhales"],
    "max_recipients": 100,
    "offer_url": "https://your-offer.com"
  }'

# 4. Запусти
curl -X POST http://localhost:8000/api/campaigns/1/start
```

---

## Постбэк от CPA

Добавь в партнёрке постбэк URL:
```
https://yourdomain.com/postback?sub_id={sub_id}&event=lead&payout={payout}
```

---

## ⚠️ Важно

- Массовые рассылки нарушают ToS Telegram
- Используй выделенные аккаунты, не основные
- Соблюдай лимиты: 50-100 сообщений/день с одного аккаунта
- Прогревай новые аккаунты 3-7 дней перед рассылкой
- Используй разные прокси для разных аккаунтов
