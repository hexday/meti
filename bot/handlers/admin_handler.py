"""
MeTi Admin Panel  v2
======================
Full Telegram-based admin interface with:
  - Statistics (users, active, messages)
  - Broadcast messaging
  - Advertisement management
  - Forced channel management
  - Model configuration
  - Feature toggles
  - Memory statistics
  - Personality hot-reload
"""

import logging
from datetime import datetime, timezone, timedelta

from aiogram import Router, Bot
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from bot.filters import AdminFilter
from bot.keyboards import get_admin_keyboard
from config import settings
from core.personality import personality_engine
from core.social_learning import social_learner
from database.models import AdType
from database.session import get_session
from database.repositories import UserRepository, AdRepository, MemoryRepository

logger = logging.getLogger("meti.handlers.admin")
router = Router(name="admin")


# ── FSM States ──

class BroadcastStates(StatesGroup):
    waiting_for_message = State()


class AdStates(StatesGroup):
    waiting_for_content = State()
    waiting_for_button_text = State()
    waiting_for_button_url = State()


class ChannelStates(StatesGroup):
    waiting_for_channel_id = State()
    waiting_for_channel_username = State()
    waiting_for_channel_title = State()


# ── Admin Panel Entry ──

@router.message(Command("admin"), AdminFilter())
async def cmd_admin(message: Message, **kwargs):
    await message.answer(
        "🔐 <b>پنل ادمین مِتی v2</b>\n\nچیکار میخوای بکنی؟",
        reply_markup=get_admin_keyboard(),
    )


# ── Statistics ──

@router.callback_query(lambda c: c.data == "admin_stats", AdminFilter())
async def cb_admin_stats(callback: CallbackQuery, **kwargs):
    async with get_session() as session:
        repo = UserRepository(session)
        total = await repo.count_total()
        active_24h = await repo.count_active(since=datetime.utcnow() - timedelta(hours=24))
        active_7d = await repo.count_active(since=datetime.utcnow() - timedelta(days=7))

    patterns = social_learner.count()
    tags = len(social_learner.get_all_tags())

    # API Pool stats
    pool_info = ""
    try:
        from core.brain import _get_pool
        pool = _get_pool()
        stats = pool.get_stats()
        pool_info = f"\n\n🔑 <b>API Keys ({len(stats)}):</b>\n"
        for s in stats:
            st = "✅" if s["available"] else ("💀" if s["dead"] else "⏳")
            pool_info += f"  {st} {s['key']} | {s['calls']} calls | {s['failures']} fails\n"
    except Exception:
        pool_info = "\n\n🔑 API Pool: not initialized"

    features = []
    for name, val in [
        ("حافظه", settings.FEATURE_MEMORY), ("تسک", settings.FEATURE_TASKS),
        ("رفاقت", settings.FEATURE_FRIENDSHIP), ("گروه", settings.FEATURE_GROUP_ENGINE),
        ("حضور", settings.FEATURE_PRESENCE), ("یادگیری", settings.FEATURE_SOCIAL_LEARNING),
        ("تبلیغات", settings.FEATURE_ADS), ("دو ایجنت", settings.FEATURE_DUAL_AGENT),
    ]:
        features.append(f"{'✅' if val else '❌'} {name}")

    text = (
        f"📊 <b>آمار مِتی</b>\n\n"
        f"👥 کل کاربران: <b>{total}</b>\n"
        f"🟢 فعال ۲۴ ساعت: <b>{active_24h}</b>\n"
        f"📈 فعال ۷ روز: <b>{active_7d}</b>\n\n"
        f"🤖 Thinker: <code>{settings.THINKER_MODEL}</code>\n"
        f"🤖 Responder: <code>{settings.RESPONDER_MODELS[0]}</code>\n"
        f"🌡 Temperature: <code>{settings.AI_TEMPERATURE}</code>\n\n"
        f"🧠 الگوهای اجتماعی: {patterns} ({tags} تگ)"
        f"{pool_info}\n\n"
        f"⚙️ <b>فیچرها:</b>\n" + "\n".join(features)
    )
    await callback.message.edit_text(text, reply_markup=get_admin_keyboard())
    await callback.answer()


@router.callback_query(lambda c: c.data == "admin_panel", AdminFilter())
async def cb_admin_panel(callback: CallbackQuery, **kwargs):
    await callback.message.edit_text(
        "🔐 <b>پنل ادمین مِتی v2</b>\n\nچیکار میخوای بکنی؟",
        reply_markup=get_admin_keyboard(),
    )
    await callback.answer()


# ── Feature Toggles ──

@router.callback_query(lambda c: c.data == "admin_features", AdminFilter())
async def cb_admin_features(callback: CallbackQuery, **kwargs):
    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

    toggles = [
        ("FEATURE_MEMORY", "🧠 حافظه", settings.FEATURE_MEMORY),
        ("FEATURE_TASKS", "📝 تسک", settings.FEATURE_TASKS),
        ("FEATURE_FRIENDSHIP", "❤️ رفاقت", settings.FEATURE_FRIENDSHIP),
        ("FEATURE_GROUP_ENGINE", "👥 موتور گروه", settings.FEATURE_GROUP_ENGINE),
        ("FEATURE_PRESENCE", "👋 حضور", settings.FEATURE_PRESENCE),
        ("FEATURE_SOCIAL_LEARNING", "📚 یادگیری", settings.FEATURE_SOCIAL_LEARNING),
        ("FEATURE_ADS", "📢 تبلیغات", settings.FEATURE_ADS),
    ]

    buttons = []
    for key, label, val in toggles:
        status = "✅" if val else "❌"
        buttons.append([InlineKeyboardButton(
            text=f"{status} {label}",
            callback_data=f"toggle:{key}",
        )])
    buttons.append([InlineKeyboardButton(text="🔙 برگشت", callback_data="admin_panel")])

    await callback.message.edit_text(
        "⚙️ <b>تنظیمات فیچرها</b>\n\nبرای فعال/غیرفعال کردن کلیک کنید:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await callback.answer()


@router.callback_query(lambda c: c.data and c.data.startswith("toggle:"), AdminFilter())
async def cb_toggle_feature(callback: CallbackQuery, **kwargs):
    key = callback.data.split(":")[1]
    if hasattr(settings, key):
        current = getattr(settings, key)
        setattr(settings, key, not current)
        status = "فعال ✅" if not current else "غیرفعال ❌"
        await callback.answer(f"{key} → {status}", show_alert=True)
        # Refresh the toggles view
        await cb_admin_features(callback, **kwargs)
    else:
        await callback.answer("فیچر نامعتبر!", show_alert=True)


# ── Memory Stats ──

@router.callback_query(lambda c: c.data == "admin_memory", AdminFilter())
async def cb_admin_memory(callback: CallbackQuery, **kwargs):
    top_patterns = social_learner.get_top_patterns(15)

    text = "🧠 <b>آمار حافظه و یادگیری</b>\n\n"
    text += f"📊 کل الگوها: {social_learner.count()}\n"
    text += f"🏷 تگ‌ها: {', '.join(social_learner.get_all_tags()[:15])}\n\n"

    if top_patterns:
        text += "<b>پر استفاده‌ترین:</b>\n"
        for p in top_patterns[:10]:
            text += f"  • <code>{p['phrase']}</code> [{p.get('tag', '?')}] w={p.get('weight', 1):.1f}\n"

    await callback.message.edit_text(text, reply_markup=get_admin_keyboard())
    await callback.answer()


# ── Broadcast ──

@router.callback_query(lambda c: c.data == "admin_broadcast", AdminFilter())
async def cb_broadcast_start(callback: CallbackQuery, state: FSMContext, **kwargs):
    await callback.message.edit_text(
        "📨 <b>ارسال همگانی</b>\n\nپیامت رو بفرست:\n(برای لغو: /cancel)"
    )
    await state.set_state(BroadcastStates.waiting_for_message)
    await callback.answer()


@router.message(BroadcastStates.waiting_for_message, AdminFilter())
async def broadcast_receive(message: Message, state: FSMContext, **kwargs):
    if message.text == "/cancel":
        await state.clear()
        await message.answer("لغو شد ✅", reply_markup=get_admin_keyboard())
        return

    async with get_session() as session:
        repo = UserRepository(session)
        user_ids = await repo.get_all_ids()

    sent, failed = 0, 0
    bot: Bot = message.bot  # type: ignore
    status_msg = await message.answer(f"📤 ارسال به {len(user_ids)} کاربر...")

    for uid in user_ids:
        try:
            await bot.send_message(chat_id=uid, text=message.text)
            sent += 1
        except Exception:
            failed += 1
        if (sent + failed) % 50 == 0:
            try:
                await status_msg.edit_text(f"📤 ارسال... ({sent + failed}/{len(user_ids)})")
            except Exception:
                pass

    await status_msg.edit_text(
        f"✅ <b>ارسال تمام شد</b>\n\n✅ موفق: {sent}\n❌ ناموفق: {failed}\n📊 کل: {len(user_ids)}"
    )
    await state.clear()


# ── Ads ──

@router.callback_query(lambda c: c.data == "admin_ads", AdminFilter())
async def cb_admin_ads(callback: CallbackQuery, **kwargs):
    async with get_session() as session:
        repo = AdRepository(session)
        ads = await repo.get_all_ads()

    if not ads:
        text = "📢 تبلیغی نیست.\n/newad برای ساختن"
    else:
        text = "📢 <b>تبلیغات:</b>\n\n"
        for ad in ads[:10]:
            st = "✅" if ad.is_active else "❌"
            text += f"• [{ad.id}] {ad.ad_type.upper()} {st} | 👁{ad.impressions} 🖱{ad.clicks}\n"

    await callback.message.edit_text(text, reply_markup=get_admin_keyboard())
    await callback.answer()


# ── Channels ──

@router.callback_query(lambda c: c.data == "admin_channels", AdminFilter())
async def cb_admin_channels(callback: CallbackQuery, **kwargs):
    async with get_session() as session:
        repo = AdRepository(session)
        channels = await repo.get_active_channels()

    if not channels:
        text = "🔗 کانالی نیست.\n/addchannel برای اضافه کردن"
    else:
        text = "🔗 <b>کانال‌های اجباری:</b>\n\n"
        for ch in channels:
            text += f"• @{ch.channel_username} ({ch.channel_title})\n"

    await callback.message.edit_text(text, reply_markup=get_admin_keyboard())
    await callback.answer()


# ── Model Config ──

@router.callback_query(lambda c: c.data == "admin_model", AdminFilter())
async def cb_admin_model(callback: CallbackQuery, **kwargs):
    models = settings.effective_responder_models
    text = (
        f"🤖 <b>تنظیمات مدل</b>\n\n"
        f"🧠 Thinker: <code>{settings.THINKER_MODEL}</code>\n"
        f"💬 Responder: <code>{models[0] if models else '?'}</code>\n"
        f"🌡 Temperature: <code>{settings.AI_TEMPERATURE}</code>\n"
        f"📝 Max Tokens: <code>{settings.AI_MAX_TOKENS}</code>\n\n"
        f"مدل‌های جایگزین:\n"
    )
    for m in models[1:]:
        text += f"  • <code>{m}</code>\n"

    await callback.message.edit_text(text, reply_markup=get_admin_keyboard())
    await callback.answer()


# ── Reload ──

@router.callback_query(lambda c: c.data == "admin_reload", AdminFilter())
async def cb_admin_reload(callback: CallbackQuery, **kwargs):
    personality_engine.reload()
    await callback.answer("✅ همه فایل‌های شخصیت ریلود شد!", show_alert=True)


# ── Admin Commands ──

@router.message(Command("newad"), AdminFilter())
async def cmd_new_ad(message: Message, state: FSMContext, **kwargs):
    await message.answer("📢 <b>تبلیغ جدید</b>\n\nمتن رو بفرست (/cancel برای لغو):")
    await state.set_state(AdStates.waiting_for_content)


@router.message(AdStates.waiting_for_content, AdminFilter())
async def ad_content(message: Message, state: FSMContext, **kwargs):
    if message.text == "/cancel":
        await state.clear()
        await message.answer("لغو شد ✅")
        return
    await state.update_data(ad_content=message.text)
    await message.answer("متن دکمه (/skip برای بدون دکمه):")
    await state.set_state(AdStates.waiting_for_button_text)


@router.message(AdStates.waiting_for_button_text, AdminFilter())
async def ad_btn_text(message: Message, state: FSMContext, **kwargs):
    if message.text in ("/skip", "/cancel"):
        if message.text == "/cancel":
            await state.clear()
            await message.answer("لغو شد ✅")
            return
        data = await state.get_data()
        async with get_session() as session:
            repo = AdRepository(session)
            ad = await repo.create_ad(ad_type=AdType.SPONSORED, content=data["ad_content"])
        await message.answer(f"✅ تبلیغ #{ad.id} ساخته شد!")
        await state.clear()
        return
    await state.update_data(button_text=message.text)
    await message.answer("لینک دکمه:")
    await state.set_state(AdStates.waiting_for_button_url)


@router.message(AdStates.waiting_for_button_url, AdminFilter())
async def ad_btn_url(message: Message, state: FSMContext, **kwargs):
    if message.text == "/cancel":
        await state.clear()
        await message.answer("لغو شد ✅")
        return
    data = await state.get_data()
    async with get_session() as session:
        repo = AdRepository(session)
        ad = await repo.create_ad(
            ad_type=AdType.SPONSORED, content=data["ad_content"],
            button_text=data.get("button_text"), button_url=message.text,
        )
    await message.answer(f"✅ تبلیغ #{ad.id} با دکمه ساخته شد!")
    await state.clear()


@router.message(Command("addchannel"), AdminFilter())
async def cmd_add_channel(message: Message, state: FSMContext, **kwargs):
    await message.answer("🔗 آیدی عددی کانال (مثال: -1001234567890):\n(/cancel برای لغو)")
    await state.set_state(ChannelStates.waiting_for_channel_id)


@router.message(ChannelStates.waiting_for_channel_id, AdminFilter())
async def ch_id(message: Message, state: FSMContext, **kwargs):
    if message.text == "/cancel":
        await state.clear()
        await message.answer("لغو شد ✅")
        return
    try:
        channel_id = int(message.text.strip())
    except ValueError:
        await message.answer("آیدی عدد باشه!")
        return
    await state.update_data(channel_id=channel_id)
    await message.answer("یوزرنیم (بدون @):")
    await state.set_state(ChannelStates.waiting_for_channel_username)


@router.message(ChannelStates.waiting_for_channel_username, AdminFilter())
async def ch_username(message: Message, state: FSMContext, **kwargs):
    if message.text == "/cancel":
        await state.clear()
        await message.answer("لغو شد ✅")
        return
    await state.update_data(channel_username=message.text.replace("@", "").strip())
    await message.answer("عنوان کانال:")
    await state.set_state(ChannelStates.waiting_for_channel_title)


@router.message(ChannelStates.waiting_for_channel_title, AdminFilter())
async def ch_title(message: Message, state: FSMContext, **kwargs):
    if message.text == "/cancel":
        await state.clear()
        await message.answer("لغو شد ✅")
        return
    data = await state.get_data()
    async with get_session() as session:
        repo = AdRepository(session)
        await repo.add_forced_channel(
            channel_id=data["channel_id"],
            channel_username=data["channel_username"],
            channel_title=message.text.strip(),
        )
    await message.answer(f"✅ @{data['channel_username']} اضافه شد!")
    await state.clear()


@router.message(Command("setmodel"), AdminFilter())
async def cmd_set_model(message: Message, **kwargs):
    args = message.text.split(maxsplit=1) if message.text else []
    if len(args) < 2:
        models = settings.effective_responder_models
        await message.answer(f"استفاده: /setmodel model_name\nفعلی: <code>{models[0] if models else '?'}</code>")
        return
    new_model = args[1].strip()
    # Set as primary AI model (prepends to responder list)
    settings.AI_MODEL = new_model
    await message.answer(f"✅ مدل اصلی: <code>{new_model}</code>")
