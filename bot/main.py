"""
TGArb Bot — автоворонки и прелендинг.
Бот квалифицирует лидов перед отправкой на оффер.
"""
import asyncio
import os
from loguru import logger

from aiogram import Bot, Dispatcher, Router, F
from aiogram.types import (
    Message, CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
)
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.utils.keyboard import InlineKeyboardBuilder


BOT_TOKEN = os.getenv("BOT_TOKEN", "")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
API_URL   = os.getenv("API_URL", "http://localhost:8000")

bot = Bot(token=BOT_TOKEN)
storage = RedisStorage.from_url(REDIS_URL)
dp = Dispatcher(storage=storage)
router = Router()


# ══════════════════════════════════════════════════════════
#  ВОРОНКА — Состояния
# ══════════════════════════════════════════════════════════

class FunnelState(StatesGroup):
    step_1 = State()  # Опыт
    step_2 = State()  # Бюджет
    step_3 = State()  # Интерес
    step_4 = State()  # Контакт


# ══════════════════════════════════════════════════════════
#  КЛАВИАТУРЫ
# ══════════════════════════════════════════════════════════

def kb_yes_no() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Да", callback_data="yes")
    builder.button(text="❌ Нет", callback_data="no")
    return builder.as_markup()

def kb_experience() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="🟢 Есть опыт", callback_data="exp_yes")
    builder.button(text="🔵 Новичок", callback_data="exp_no")
    builder.adjust(2)
    return builder.as_markup()

def kb_budget() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="💰 До $100", callback_data="budget_low")
    builder.button(text="💰 $100-500", callback_data="budget_mid")
    builder.button(text="💎 $500+", callback_data="budget_high")
    builder.adjust(3)
    return builder.as_markup()

def kb_interest() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="₿ Крипта", callback_data="int_crypto")
    builder.button(text="🎰 Беттинг", callback_data="int_bet")
    builder.button(text="📈 Трейдинг", callback_data="int_trade")
    builder.button(text="💸 Всё сразу", callback_data="int_all")
    builder.adjust(2)
    return builder.as_markup()


# ══════════════════════════════════════════════════════════
#  HANDLERS
# ══════════════════════════════════════════════════════════

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    """Начало воронки."""
    await state.clear()
    
    # Регистрируем старт в API
    import httpx
    try:
        async with httpx.AsyncClient() as client:
            await client.post(f"{API_URL}/api/funnels/1/start", json={"tg_user_id": message.from_user.id})
    except Exception:
        pass  # Если API недоступен — продолжаем

    await message.answer(
        f"👋 Привет, <b>{message.from_user.first_name}</b>!\n\n"
        "Ты попал в закрытый клуб арбитражников. "
        "Ответь на пару вопросов — подберём для тебя лучший оффер 🎯\n\n"
        "<b>У тебя есть опыт в арбитраже?</b>",
        parse_mode="HTML",
        reply_markup=kb_experience()
    )
    await state.set_state(FunnelState.step_1)


@router.callback_query(FunnelState.step_1)
async def funnel_step1(call: CallbackQuery, state: FSMContext):
    """Шаг 1 — Опыт."""
    await call.answer()
    
    exp_text = "Отлично, значит ты знаешь что делаешь! 💪" if call.data == "exp_yes" \
               else "Не проблема, мы всему научим! 🎓"
    
    await state.update_data(experience=call.data)
    
    await call.message.edit_text(
        f"{exp_text}\n\n"
        "<b>Какой у тебя стартовый бюджет?</b>",
        parse_mode="HTML",
        reply_markup=kb_budget()
    )
    await state.set_state(FunnelState.step_2)


@router.callback_query(FunnelState.step_2)
async def funnel_step2(call: CallbackQuery, state: FSMContext):
    """Шаг 2 — Бюджет."""
    await call.answer()
    await state.update_data(budget=call.data)
    
    await call.message.edit_text(
        "Понял! Теперь скажи — <b>что тебя интересует больше всего?</b>",
        parse_mode="HTML",
        reply_markup=kb_interest()
    )
    await state.set_state(FunnelState.step_3)


@router.callback_query(FunnelState.step_3)
async def funnel_step3(call: CallbackQuery, state: FSMContext):
    """Шаг 3 — Интересы."""
    await call.answer()
    
    data = await state.get_data()
    await state.update_data(interest=call.data)

    # Подбираем оффер по данным пользователя
    offer_url = _pick_offer(data.get('budget', ''), call.data)
    await state.update_data(offer_url=offer_url)

    await call.message.edit_text(
        "🔥 <b>Есть идеальный вариант для тебя!</b>\n\n"
        "Специально подобрали оффер под твои параметры. "
        "Регистрация занимает 2 минуты, бонус уже внутри.\n\n"
        "Готов получить свой оффер?",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🚀 Получить оффер!", callback_data="get_offer")],
            [InlineKeyboardButton(text="📞 Сначала поговорить", callback_data="contact")],
        ])
    )
    await state.set_state(FunnelState.step_4)


@router.callback_query(FunnelState.step_4, F.data == "get_offer")
async def funnel_offer(call: CallbackQuery, state: FSMContext):
    """Финал воронки — отправляем на оффер."""
    await call.answer()
    
    data = await state.get_data()
    offer_url = data.get('offer_url', 'https://example.com')

    # Трекинг завершения
    import httpx
    try:
        async with httpx.AsyncClient() as client:
            await client.post(f"{API_URL}/api/funnels/1/complete", json={
                "tg_user_id": call.from_user.id,
                "data": data,
            })
    except Exception:
        pass

    await call.message.edit_text(
        f"🎉 <b>Твой персональный оффер готов!</b>\n\n"
        f"👉 <a href='{offer_url}'>Нажми сюда для получения</a>\n\n"
        f"⏰ Предложение действует 24 часа. Не упусти!",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="💎 Перейти к офферу", url=offer_url)],
        ])
    )
    await state.clear()


@router.callback_query(FunnelState.step_4, F.data == "contact")
async def funnel_contact(call: CallbackQuery, state: FSMContext):
    """Пользователь хочет поговорить."""
    await call.answer()
    await call.message.edit_text(
        "👤 Наш менеджер свяжется с тобой в ближайшее время.\n\n"
        "Или напиши сам: @manager_username",
        parse_mode="HTML",
    )
    await state.clear()


def _pick_offer(budget: str, interest: str) -> str:
    """Простая логика подбора оффера."""
    # Здесь подключаем реальные офферы из БД
    offers = {
        "int_crypto": "https://your-tracker.com/r/crypto01",
        "int_bet": "https://your-tracker.com/r/bet01",
        "int_trade": "https://your-tracker.com/r/trade01",
        "int_all": "https://your-tracker.com/r/best01",
    }
    return offers.get(interest, "https://your-tracker.com/r/default")


# ══════════════════════════════════════════════════════════
#  КОМАНДЫ АДМИНИСТРАТОРА
# ══════════════════════════════════════════════════════════

ADMIN_ID = int(os.getenv("ADMIN_TG_ID", "0"))

@router.message(Command("stats"))
async def cmd_stats(message: Message):
    if message.from_user.id != ADMIN_ID:
        return
    
    import httpx
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{API_URL}/api/analytics/dashboard")
            stats = resp.json()
    except Exception as e:
        await message.answer(f"❌ API недоступен: {e}")
        return

    await message.answer(
        f"📊 <b>Статистика TGArb</b>\n\n"
        f"📡 Каналов: <b>{stats.get('channels', 0)}</b>\n"
        f"👤 Аккаунтов: <b>{stats.get('accounts', 0)}</b>\n"
        f"✉️ Отправлено: <b>{stats.get('total_sent', 0)}</b>\n"
        f"👥 Спаршено юзеров: <b>{stats.get('parsed_users', 0)}</b>\n\n"
        f"🔗 Кликов: <b>{stats.get('clicks', 0)}</b>\n"
        f"💰 Лидов: <b>{stats.get('leads', 0)}</b>\n"
        f"💵 Доход: <b>${stats.get('revenue', 0):.2f}</b>\n"
        f"📈 CR: <b>{stats.get('cr', 0):.2f}%</b>",
        parse_mode="HTML"
    )


@router.message(Command("broadcast"))
async def cmd_broadcast(message: Message):
    """Быстрый запуск рассылки из бота."""
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer(
        "Для запуска рассылки используй веб-панель: /api/campaigns",
        parse_mode="HTML"
    )


# ══════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════

async def main():
    dp.include_router(router)
    logger.info("🤖 Bot starting...")
    await dp.start_polling(bot, allowed_updates=["message", "callback_query"])


if __name__ == "__main__":
    asyncio.run(main())
