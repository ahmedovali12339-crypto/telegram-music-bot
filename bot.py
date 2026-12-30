import asyncio
import logging
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import CommandStart, Command
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    FSInputFile,
    BufferedInputFile,
    InlineQuery,
    InlineQueryResultArticle,
    InputTextMessageContent,
)
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties

from config import BOT_TOKEN, DOWNLOAD_DIR
from database import (
    init_db,
    upsert_user,
    log_download,
    toggle_favorite,
    get_favorites,
    get_top_tracks,
    get_stats,
    get_all_user_ids,
)
from music_service import (
    search_tracks,
    download_track,
    format_duration,
    download_video,
    apply_audio_effect,
    cut_ringtone,
)
from ai_service import (
    generate_image,
    generate_lyrics,
    recognize_audio,
    ask_ai,
    text_to_speech,
)
from utils_service import (
    generate_qr,
    get_cbu_rates,
    get_weather,
    translate_text,
    wiki_summary,
    extract_yt_id,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

router = Router()

# In-memory cache for track metadata during callbacks
TRACK_CACHE: dict[str, tuple[str, str, int]] = {}


def main_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🔥 Top Musiqalar", callback_data="menu:top"),
                InlineKeyboardButton(text="❤️ Sevimlilar", callback_data="menu:favs"),
            ],
            [
                InlineKeyboardButton(text="🎨 Rasm yaratish", callback_data="menu:image"),
                InlineKeyboardButton(text="✍️ Qo‘shiq matni", callback_data="menu:lyrics"),
            ],
            [
                InlineKeyboardButton(text="💱 Valyuta kursi", callback_data="quick:kurs"),
                InlineKeyboardButton(text="🌦 Ob-havo (Toshkent)", callback_data="quick:weather"),
            ],
            [
                InlineKeyboardButton(text="🎮 O‘yin (/game)", callback_data="quick:game"),
                InlineKeyboardButton(text="📊 Statistika", callback_data="menu:stats"),
            ],
        ]
    )


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    user = message.from_user
    if user:
        await upsert_user(user.id, user.username, user.full_name)
    text = (
        "🎵 <b>Ultra Professional Music Bot</b>ga xush kelibsiz!\n\n"
        "Menga istalgan <b>qo‘shiq nomi</b>, <b>ijrochi</b> yoki <b>YouTube havola</b> yuboring — "
        "men uni topib, yuqori sifatli MP3 formatida yuklab beraman.\n\n"
        "🔍 <i>Masalan:</i> <code>Xcho - Ты и я</code> yoki <code>The Weeknd Blinding Lights</code>"
    )
    await message.answer(text, reply_markup=main_menu_keyboard())


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    text = (
        "🚀 <b>Botning barcha funksiyalari (sinash uchun tugmani bosing):</b>\n\n"
        "🎵 <b>Musiqa:</b> Qo‘shiq nomini yozing yoki 🎙 ovozli xabar yuboring\n"
        "🎨 <b>Rasm:</b> <code>/image</code> yoki <i>“oyning rasmini chizib ber”</i>\n"
        "✍️ <b>Qo‘shiq matni:</b> <code>/lyrics mavzu</code>\n"
        "🤖 <b>AI Suhbat:</b> <code>/ai savol</code> | 🔊 <b>Ovoz:</b> <code>/tts matn</code>\n"
        "📱 <b>QR:</b> <code>/qr matn</code> | 💱 <b>Kurs:</b> <code>/kurs</code>\n"
        "🌦 <b>Ob-havo:</b> <code>/weather Tashkent</code> | 🌐 <code>/translate matn</code>\n"
        "🧠 <b>Wiki:</b> <code>/wiki Samarqand</code> | ⏱ <code>/remind 5m matn</code>\n"
        "📸 <b>YT Muqova:</b> <code>/thumb link</code> | 🎮 <code>/game</code>"
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🔥 Top Musiqalar", callback_data="menu:top"),
                InlineKeyboardButton(text="❤️ Sevimlilar", callback_data="menu:favs"),
            ],
            [
                InlineKeyboardButton(text="🎨 Rasm yaratish", callback_data="menu:image"),
                InlineKeyboardButton(text="✍️ Qo‘shiq matni", callback_data="menu:lyrics"),
            ],
            [
                InlineKeyboardButton(text="💱 Valyuta kursi", callback_data="quick:kurs"),
                InlineKeyboardButton(text="🌦 Ob-havo (Toshkent)", callback_data="quick:weather"),
            ],
            [
                InlineKeyboardButton(text="🎮 O‘yin (/game)", callback_data="quick:game"),
                InlineKeyboardButton(text="📊 Statistika", callback_data="menu:stats"),
            ],
        ]
    )
    await message.answer(text, reply_markup=kb)


@router.message(Command("top"))
async def cmd_top(message: Message) -> None:
    await send_top_tracks(message)


@router.message(Command("favorites"))
async def cmd_favorites(message: Message) -> None:
    if message.from_user:
        await send_favorites(message, message.from_user.id)


@router.message(Command("stats"))
async def cmd_stats(message: Message) -> None:
    if message.from_user:
        await send_stats(message, message.from_user.id)


async def send_top_tracks(target: Message | CallbackQuery) -> None:
    tracks = await get_top_tracks(10)
    if not tracks:
        msg = "🔥 Hozircha top musiqalar ro‘yxati bo‘sh. Birinchi bo‘lib musiqa yuklab oling!"
        if isinstance(target, CallbackQuery):
            await target.message.answer(msg)
            await target.answer()
        else:
            await target.answer(msg)
        return

    buttons = []
    for idx, (vid, title, uploader, duration, cnt) in enumerate(tracks, 1):
        TRACK_CACHE[vid] = (title, uploader, duration)
        dur_str = format_duration(duration)
        buttons.append(
            [
                InlineKeyboardButton(
                    text=f"{idx}. {title[:38]} ({dur_str}) • {cnt}x",
                    callback_data=f"dl:{vid}",
                )
            ]
        )
    kb = InlineKeyboardMarkup(inline_keyboard=buttons)
    text = "🔥 <b>Eng ko‘p yuklangan musiqalar:</b>"
    if isinstance(target, CallbackQuery):
        await target.message.answer(text, reply_markup=kb)
        await target.answer()
    else:
        await target.answer(text, reply_markup=kb)


async def send_favorites(target: Message | CallbackQuery, user_id: int) -> None:
    favs = await get_favorites(user_id, 10)
    if not favs:
        msg = "❤️ Sevimlilar ro‘yxatingiz bo‘sh. Musiqa yuklaganingizdan so‘ng ❤️ tugmasini bosing!"
        if isinstance(target, CallbackQuery):
            await target.message.answer(msg)
            await target.answer()
        else:
            await target.answer(msg)
        return

    buttons = []
    for idx, (vid, title, uploader, duration) in enumerate(favs, 1):
        TRACK_CACHE[vid] = (title, uploader, duration)
        dur_str = format_duration(duration)
        buttons.append(
            [
                InlineKeyboardButton(
                    text=f"{idx}. {title[:42]} ({dur_str})",
                    callback_data=f"dl:{vid}",
                )
            ]
        )
    kb = InlineKeyboardMarkup(inline_keyboard=buttons)
    text = "❤️ <b>Sizning sevimli musiqalaringiz:</b>"
    if isinstance(target, CallbackQuery):
        await target.message.answer(text, reply_markup=kb)
        await target.answer()
    else:
        await target.answer(text, reply_markup=kb)


async def send_stats(target: Message | CallbackQuery, user_id: int) -> None:
    total_users, total_dl, user_dl = await get_stats(user_id)
    text = (
        "📊 <b>Bot statistikasi:</b>\n\n"
        f"👥 Jami foydalanuvchilar: <b>{total_users}</b>\n"
        f"🎵 Jami yuklangan musiqalar: <b>{total_dl}</b>\n"
        f"🎧 Siz yuklagan musiqalar: <b>{user_dl}</b>"
    )
    if isinstance(target, CallbackQuery):
        await target.message.answer(text)
        await target.answer()
    else:
        await target.answer(text)


@router.callback_query(F.data.startswith("menu:"))
async def handle_menu_callback(callback: CallbackQuery) -> None:
    action = callback.data.split(":", 1)[1]
    if action == "top":
        await send_top_tracks(callback)
    elif action == "favs":
        await send_favorites(callback, callback.from_user.id)
    elif action == "stats":
        await send_stats(callback, callback.from_user.id)
    elif action == "image":
        await callback.message.answer(
            "🎨 <b>Rasm yaratish uchun:</b>\n<code>/image</code> dan keyin tavsif yozing.\n"
            "<i>Masalan:</i> <code>/image neon cyberpunk city at night</code>"
        )
        await callback.answer()
    elif action == "lyrics":
        await callback.message.answer(
            "✍️ <b>Qo‘shiq matni yozish uchun:</b>\n<code>/lyrics</code> dan keyin mavzu yozing.\n"
            "<i>Masalan:</i> <code>/lyrics sevgi va yomg‘ir haqida</code>"
        )
        await callback.answer()
    elif action == "help":
        await cmd_help(callback.message)
        await callback.answer()


@router.message(Command("image"))
async def cmd_image(message: Message) -> None:
    prompt = (message.text or "").replace("/image", "", 1).strip()
    if not prompt:
        await message.answer("🎨 Iltimos, rasm tavsifini yozing.\n<i>Masalan:</i> <code>/image futuristic space car</code>")
        return
    status_msg = await message.answer("🎨 <b>Rasm yaratilmoqda, biroz kuting...</b>")
    try:
        img_bytes = await generate_image(prompt)
        photo = BufferedInputFile(img_bytes, filename="generated.png")
        await message.answer_photo(photo=photo, caption=f"🎨 <b>Prompt:</b> <i>{prompt}</i>")
        await status_msg.delete()
    except Exception as e:
        logger.exception("Image generation error: %s", e)
        await status_msg.edit_text("❌ Rasm yaratishda xatolik yuz berdi. Qayta urinib ko‘ring.")


@router.message(Command("lyrics"))
async def cmd_lyrics(message: Message) -> None:
    topic = (message.text or "").replace("/lyrics", "", 1).strip()
    if not topic:
        await message.answer("✍️ Iltimos, qo‘shiq mavzusini yozing.\n<i>Masalan:</i> <code>/lyrics bahor va do‘stlik haqida</code>")
        return
    status_msg = await message.answer("✍️ <b>Qo‘shiq matni yozilmoqda...</b>")
    try:
        lyrics = await generate_lyrics(topic)
        await status_msg.edit_text(f"🎵 <b>Mavzu:</b> <i>{topic}</i>\n\n{lyrics[:3800]}")
    except Exception as e:
        logger.exception("Lyrics generation error: %s", e)
        await status_msg.edit_text("❌ Matn yozishda xatolik yuz berdi. Qayta urinib ko‘ring.")


@router.message(F.voice | F.audio)
async def handle_voice_or_audio(message: Message, bot: Bot) -> None:
    media = message.voice or message.audio
    if not media:
        return
    status_msg = await message.answer("🎙 <b>Ovoz tahlil qilinmoqda (Shazam)...</b>")
    temp_path = DOWNLOAD_DIR / f"rec_{media.file_unique_id}.ogg"
    try:
        await bot.download(media, destination=temp_path)
        result = await recognize_audio(temp_path)
        if not result:
            await status_msg.edit_text("😔 Afsuski, bu ovozdan qo‘shiqni aniqlab bo‘lmadi.")
            return
        title = result["title"]
        artist = result["artist"]
        await status_msg.edit_text(
            f"🎵 <b>Topildi!</b>\n\n"
            f"🎶 <b>Nomi:</b> {title}\n"
            f"👤 <b>Ijrochi:</b> {artist}\n\n"
            f"💡 <i>Yuklab olish uchun shu nomni menga yozib yuboring!</i>"
        )
    except Exception as e:
        logger.exception("Recognition error: %s", e)
        await status_msg.edit_text("❌ Ovozni aniqlashda xatolik yuz berdi.")
    finally:
        temp_path.unlink(missing_ok=True)


@router.message(Command("ai"))
async def cmd_ai(message: Message) -> None:
    q = (message.text or "").replace("/ai", "", 1).strip()
    if not q:
        await message.answer("🤖 Savolingizni yozing.\n<i>Masalan:</i> <code>/ai O‘zbekiston poytaxti haqida qisqacha ayt</code>")
        return
    status_msg = await message.answer("🤖 <b>O‘ylamoqdaman...</b>")
    try:
        ans = await ask_ai(q)
        await status_msg.edit_text(ans[:4000])
    except Exception as e:
        logger.exception("AI error: %s", e)
        await status_msg.edit_text("❌ AI javob berishda xatolik yuz berdi.")


@router.message(Command("tts"))
async def cmd_tts(message: Message) -> None:
    text = (message.text or "").replace("/tts", "", 1).strip()
    if not text:
        await message.answer("🔊 Ovozga aylantirish uchun matn yozing.\n<i>Masalan:</i> <code>/tts Salom, yaxshimisiz?</code>")
        return
    status_msg = await message.answer("🔊 <b>Ovoz tayyorlanmoqda...</b>")
    out_path = DOWNLOAD_DIR / f"tts_{message.message_id}.mp3"
    try:
        await text_to_speech(text, out_path)
        await message.answer_voice(voice=FSInputFile(out_path), caption="🔊 <b>Matndan ovoz</b>")
        await status_msg.delete()
    except Exception as e:
        logger.exception("TTS error: %s", e)
        await status_msg.edit_text("❌ Ovoz yaratishda xatolik yuz berdi.")
    finally:
        out_path.unlink(missing_ok=True)


@router.message(Command("admin"))
async def cmd_admin(message: Message) -> None:
    total_users, total_dl, _ = await get_stats(message.from_user.id)
    await message.answer(
        f"👑 <b>Admin Panel</b>\n\n"
        f"👥 Jami foydalanuvchilar: <b>{total_users}</b>\n"
        f"🎵 Jami yuklashlar: <b>{total_dl}</b>\n\n"
        f"📢 Hammaga xabar yuborish: <code>/broadcast Xabar matni</code>"
    )


@router.message(Command("broadcast"))
async def cmd_broadcast(message: Message, bot: Bot) -> None:
    text = (message.text or "").replace("/broadcast", "", 1).strip()
    if not text:
        await message.answer("📢 Foydalanish: <code>/broadcast Xabar matni</code>")
        return
    user_ids = await get_all_user_ids()
    sent = 0
    for uid in user_ids:
        try:
            await bot.send_message(uid, f"📢 <b>E’lon:</b>\n\n{text}")
            sent += 1
        except Exception:
            pass
    await message.answer(f"✅ Xabar <b>{sent}</b> ta foydalanuvchiga yuborildi.")


@router.inline_query()
async def inline_search(inline_query: InlineQuery) -> None:
    q = inline_query.query.strip()
    if len(q) < 2:
        return
    tracks = await search_tracks(q, limit=5)
    results = []
    for t in tracks:
        TRACK_CACHE[t.video_id] = (t.title, t.uploader, t.duration)
        results.append(
            InlineQueryResultArticle(
                id=t.video_id,
                title=t.title,
                description=f"{t.uploader} • {format_duration(t.duration)}",
                input_message_content=InputTextMessageContent(
                    message_text=f"🎵 <b>{t.title}</b>\n👤 {t.uploader}\n🔗 {t.url}"
                ),
            )
        )
    await inline_query.answer(results, cache_time=30)


@router.message(Command("qr"))
async def cmd_qr(message: Message) -> None:
    text = (message.text or "").replace("/qr", "", 1).strip()
    if not text:
        await message.answer("📱 QR-kod uchun matn yoki havola yozing.\n<i>Masalan:</i> <code>/qr https://t.me/myneeewmusic_bot</code>")
        return
    try:
        qr_bytes = await generate_qr(text)
        photo = BufferedInputFile(qr_bytes, filename="qr.png")
        await message.answer_photo(photo=photo, caption=f"📱 <b>QR-kod:</b> <code>{text[:100]}</code>")
    except Exception as e:
        logger.exception("QR error: %s", e)
        await message.answer("❌ QR-kod yaratishda xatolik yuz berdi.")


@router.message(Command("kurs"))
async def cmd_kurs(message: Message) -> None:
    try:
        rates = await get_cbu_rates()
        await message.answer(rates)
    except Exception as e:
        logger.exception("CBU rates error: %s", e)
        await message.answer("❌ Valyuta kursini olishda xatolik yuz berdi.")


@router.message(Command("weather"))
async def cmd_weather(message: Message) -> None:
    city = (message.text or "").replace("/weather", "", 1).strip() or "Tashkent"
    try:
        info = await get_weather(city)
        await message.answer(info)
    except Exception as e:
        logger.exception("Weather error: %s", e)
        await message.answer("❌ Ob-havo ma’lumotini olishda xatolik yuz berdi.")


@router.message(Command("translate"))
async def cmd_translate(message: Message) -> None:
    text = (message.text or "").replace("/translate", "", 1).strip()
    if not text:
        await message.answer("🌐 Tarjima uchun matn yozing.\n<i>Masalan:</i> <code>/translate Hello, how are you?</code>")
        return
    try:
        translated = await translate_text(text)
        await message.answer(f"🌐 <b>Tarjima:</b>\n\n{translated}")
    except Exception as e:
        logger.exception("Translate error: %s", e)
        await message.answer("❌ Tarjima qilishda xatolik yuz berdi.")


@router.message(Command("wiki"))
async def cmd_wiki(message: Message) -> None:
    topic = (message.text or "").replace("/wiki", "", 1).strip()
    if not topic:
        await message.answer("🧠 Mavzu yozing.\n<i>Masalan:</i> <code>/wiki Samarqand</code>")
        return
    try:
        res = await wiki_summary(topic)
        if not res:
            await message.answer("😔 Wikipedia’da bu mavzu bo‘yicha ma’lumot topilmadi.")
            return
        await message.answer(res)
    except Exception as e:
        logger.exception("Wiki error: %s", e)
        await message.answer("❌ Wikipedia’dan ma’lumot olishda xatolik yuz berdi.")


@router.message(Command("remind"))
async def cmd_remind(message: Message, bot: Bot) -> None:
    args = (message.text or "").replace("/remind", "", 1).strip().split(maxsplit=1)
    if len(args) < 2:
        await message.answer("⏱ Foydalanish: <code>/remind 5m Choy ichish</code>\n(<code>s</code> = soniya, <code>m</code> = daqiqa, <code>h</code> = soat)")
        return
    time_str, note = args[0].lower(), args[1]
    unit = time_str[-1]
    try:
        val = int(time_str[:-1])
        mult = {"s": 1, "m": 60, "h": 3600}[unit]
        seconds = val * mult
        if seconds <= 0 or seconds > 86400:
            raise ValueError
    except Exception:
        await message.answer("❌ Vaqtni to‘g‘ri kiriting: <code>10s</code>, <code>5m</code> yoki <code>1h</code>.")
        return

    await message.answer(f"⏱ Eslatma o‘rnatildi! <b>{time_str}</b> dan keyin eslataman: <i>{note}</i>")

    async def _timer() -> None:
        await asyncio.sleep(seconds)
        await bot.send_message(message.chat.id, f"🔔 <b>Eslatma:</b> {note}")

    asyncio.create_task(_timer())


@router.message(Command("thumb"))
async def cmd_thumb(message: Message) -> None:
    url = (message.text or "").replace("/thumb", "", 1).strip()
    vid = extract_yt_id(url)
    if not vid:
        await message.answer("📸 YouTube havola yuboring.\n<i>Masalan:</i> <code>/thumb https://youtu.be/...</code>")
        return
    thumb_url = f"https://img.youtube.com/vi/{vid}/maxresdefault.jpg"
    await message.answer_photo(photo=thumb_url, caption="📸 <b>YouTube HD Muqova</b>")


@router.message(Command("game"))
async def cmd_game(message: Message) -> None:
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🪨 Tosh", callback_data="rps:tosh"),
                InlineKeyboardButton(text="✂️ Qaychi", callback_data="rps:qaychi"),
                InlineKeyboardButton(text="📄 Qog‘oz", callback_data="rps:qogoz"),
            ]
        ]
    )
    await message.answer("🎮 <b>Tosh, Qaychi, Qog‘oz!</b> Tanlang:", reply_markup=kb)


@router.callback_query(F.data.startswith("rps:"))
async def handle_rps(callback: CallbackQuery) -> None:
    import random
    user_choice = callback.data.split(":", 1)[1]
    choices = {"tosh": "🪨 Tosh", "qaychi": "✂️ Qaychi", "qogoz": "📄 Qog‘oz"}
    bot_choice = random.choice(list(choices.keys()))
    if user_choice == bot_choice:
        res = "🤝 Durrang!"
    elif (
        (user_choice == "tosh" and bot_choice == "qaychi")
        or (user_choice == "qaychi" and bot_choice == "qogoz")
        or (user_choice == "qogoz" and bot_choice == "tosh")
    ):
        res = "🎉 Siz yutdingiz!"
    else:
        res = "🤖 Men yutdim!"
    await callback.message.edit_text(
        f"Siz: {choices[user_choice]}\nMen: {choices[bot_choice]}\n\n<b>{res}</b>"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("quick:"))
async def handle_quick_callback(callback: CallbackQuery) -> None:
    action = callback.data.split(":", 1)[1]
    await callback.answer()
    if action == "kurs":
        await cmd_kurs(callback.message)
    elif action == "weather":
        info = await get_weather("Tashkent")
        await callback.message.answer(info)
    elif action == "game":
        await cmd_game(callback.message)


@router.message(F.text & ~F.text.startswith("/"))
async def handle_search(message: Message) -> None:
    query = message.text.strip()
    if len(query) < 2:
        await message.answer("🔍 Iltimos, kamida 2 ta belgi kiriting.")
        return

    lower_q = query.lower()
    if any(w in lower_q for w in ("funksiya", "funksia", "nima qila", "imkoniyat")):
        await cmd_help(message)
        return
    if any(w in lower_q for w in ("rasm", "surat", "chiz", "chqb ber", "chizib")):
        status_msg = await message.answer("🎨 <b>Rasm yaratilmoqda, biroz kuting...</b>")
        try:
            img_bytes = await generate_image(query)
            photo = BufferedInputFile(img_bytes, filename="generated.png")
            await message.answer_photo(photo=photo, caption=f"🎨 <b>So‘rov:</b> <i>{query}</i>")
            await status_msg.delete()
        except Exception as e:
            logger.exception("Image generation error: %s", e)
            await status_msg.edit_text("❌ Rasm yaratishda xatolik yuz berdi. Qayta urinib ko‘ring.")
        return

    status_msg = await message.answer(f"🔎 <b>Qidirilmoqda:</b> <i>{query}</i>...")
    try:
        results = await search_tracks(query)
    except Exception as e:
        logger.exception("Search error: %s", e)
        await status_msg.edit_text("❌ Qidirishda xatolik yuz berdi. Birozdan so‘ng qayta urinib ko‘ring.")
        return

    if not results:
        await status_msg.edit_text("😔 Afsuski, bu so‘rov bo‘yicha musiqa topilmadi.")
        return

    buttons = []
    for idx, track in enumerate(results, 1):
        TRACK_CACHE[track.video_id] = (track.title, track.uploader, track.duration)
        dur_str = format_duration(track.duration)
        buttons.append(
            [
                InlineKeyboardButton(
                    text=f"{idx}. {track.title[:40]} ({dur_str})",
                    callback_data=f"dl:{track.video_id}",
                )
            ]
        )

    kb = InlineKeyboardMarkup(inline_keyboard=buttons)
    await status_msg.edit_text(
        f"🎶 <b>Natijalar:</b> <i>{query}</i>\nKerakli musiqani tanlang:",
        reply_markup=kb,
    )


@router.callback_query(F.data.startswith("dl:"))
async def handle_download(callback: CallbackQuery) -> None:
    video_id = callback.data.split(":", 1)[1]
    await callback.answer("⏳ Yuklanmoqda...")
    status_msg = await callback.message.answer("⏬ <b>Musiqa yuklanmoqda, biroz kuting...</b>")

    try:
        mp3_path, track = await download_track(video_id)
        if not mp3_path.exists():
            await status_msg.edit_text("❌ Faylni yuklab bo‘lmadi.")
            return

        TRACK_CACHE[video_id] = (track.title, track.uploader, track.duration)
        await log_download(
            callback.from_user.id,
            track.video_id,
            track.title,
            track.uploader,
            track.duration,
        )

        audio_file = FSInputFile(mp3_path)
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="❤️ Sevimlilarga qo‘shish",
                        callback_data=f"fav:{track.video_id}",
                    )
                ]
            ]
        )
        await callback.message.answer_audio(
            audio=audio_file,
            title=track.title,
            performer=track.uploader,
            duration=track.duration,
            caption=f"🎵 <b>{track.title}</b>\n👤 {track.uploader}",
            reply_markup=kb,
        )
        await status_msg.delete()

        # Clean up downloaded file to save disk space
        try:
            mp3_path.unlink(missing_ok=True)
        except Exception:
            pass

    except Exception as e:
        logger.exception("Download error: %s", e)
        await status_msg.edit_text("❌ Yuklashda xatolik yuz berdi. Boshqa natijani tanlab ko‘ring.")


@router.callback_query(F.data.startswith("fav:"))
async def handle_favorite(callback: CallbackQuery) -> None:
    video_id = callback.data.split(":", 1)[1]
    title, uploader, duration = TRACK_CACHE.get(
        video_id, ("Unknown Track", "Unknown", 0)
    )
    added = await toggle_favorite(
        callback.from_user.id, video_id, title, uploader, duration
    )
    if added:
        await callback.answer("❤️ Sevimlilarga qo‘shildi!", show_alert=False)
    else:
        await callback.answer("💔 Sevimlilardan olib tashlandi.", show_alert=False)


async def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN environment variable is not set!")

    import ssl
    import aiogram.client.bot as _bot_mod
    from aiogram.client.session.aiohttp import AiohttpSession

    _bot_mod.validate_token = lambda _t: None
    ssl_ctx = ssl.create_default_context(cafile="/etc/ssl/certs/ca-certificates.crt")
    session = AiohttpSession()
    session._connector_init["ssl"] = ssl_ctx

    await init_db()
    bot = Bot(
        token=BOT_TOKEN,
        session=session,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()
    dp.include_router(router)

    me = await bot.get_me()
    logger.info("Bot started as @%s (%s)", me.username, me.full_name)

    from aiogram.types import BotCommand
    await bot.set_my_commands([
        BotCommand(command="start", description="Asosiy menyu"),
        BotCommand(command="help", description="Barcha funksiyalar"),
        BotCommand(command="top", description="Top musiqalar"),
        BotCommand(command="favorites", description="Sevimli musiqalar"),
        BotCommand(command="image", description="AI rasm yaratish"),
        BotCommand(command="lyrics", description="Qo‘shiq matni yozish"),
        BotCommand(command="ai", description="AI suhbatdosh"),
        BotCommand(command="tts", description="Matndan ovoz"),
        BotCommand(command="kurs", description="Valyuta kurslari"),
        BotCommand(command="weather", description="Ob-havo"),
        BotCommand(command="wiki", description="Wikipedia qidiruv"),
        BotCommand(command="game", description="Tosh-qaychi-qog‘oz"),
        BotCommand(command="admin", description="Admin panel"),
    ])

    import os
    from aiohttp import web

    async def health(_request: web.Request) -> web.Response:
        return web.Response(text="OK")

    port = int(os.environ.get("PORT", 10000))
    app = web.Application()
    app.router.add_get("/", health)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    logger.info("Health-check server listening on port %s", port)

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
