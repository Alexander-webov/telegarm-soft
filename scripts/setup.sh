#!/bin/bash
# ════════════════════════════════════════════════════════════
#  TGArb — Скрипт первоначальной настройки
# ════════════════════════════════════════════════════════════

set -e

echo "═══════════════════════════════════════"
echo "  TGArb Platform — Setup"
echo "═══════════════════════════════════════"

# 1. Проверка зависимостей
command -v docker >/dev/null 2>&1 || { echo "❌ Docker не установлен"; exit 1; }
command -v docker-compose >/dev/null 2>&1 || { echo "❌ docker-compose не установлен"; exit 1; }

# 2. Создаём .env если нет
if [ ! -f .env ]; then
    cp .env.example .env
    echo "✅ Создан .env — заполни TG_API_ID, TG_API_HASH, BOT_TOKEN"
    echo "   Открой: nano .env"
    exit 0
fi

# 3. Создаём папки
mkdir -p backend/sessions
mkdir -p frontend/dist

# 4. Запуск
echo "🚀 Запуск сервисов..."
docker-compose up -d --build

# 5. Ждём готовности
echo "⏳ Ожидаем запуска базы данных..."
sleep 10

# 6. Применяем миграции
echo "📦 Применяем миграции..."
docker-compose exec api alembic upgrade head 2>/dev/null || \
docker-compose exec api python -c "
import asyncio
from app.core.database import init_db
asyncio.run(init_db())
print('Tables created!')
"

echo ""
echo "═══════════════════════════════════════"
echo "  ✅ TGArb запущен!"
echo "═══════════════════════════════════════"
echo ""
echo "  📚 API Docs:   http://localhost:8000/api/docs"
echo "  📊 Flower:     http://localhost:5555"
echo "  🔧 Swagger:    http://localhost:8000/api/redoc"
echo ""
echo "  Следующие шаги:"
echo "  1. Загрузи session-файлы аккаунтов"
echo "  2. Добавь прокси"
echo "  3. Синхронизируй офферы: POST /api/cpa/sync"
echo ""
