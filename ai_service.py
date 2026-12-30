from pathlib import Path
from urllib.parse import quote
import aiohttp
from shazamio import Shazam


async def translate_to_english(text: str) -> str:
    prompt = (
        "Translate the following image description to concise, vivid English for an AI image generator. "
        "Return ONLY the English translation, nothing else: "
        f"{text}"
    )
    url = f"https://text.pollinations.ai/{quote(prompt)}"
    async with aiohttp.ClientSession() as session:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=20)) as resp:
            if resp.status == 200:
                translated = (await resp.text()).strip()
                if translated:
                    return translated
    return text


async def generate_image(prompt: str) -> bytes:
    import random
    en_prompt = await translate_to_english(prompt)
    seed = random.randint(1, 9999999)
    url = f"https://image.pollinations.ai/prompt/{quote(en_prompt)}?nologo=true&width=1024&height=1024&seed={seed}"
    async with aiohttp.ClientSession() as session:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=60)) as resp:
            resp.raise_for_status()
            return await resp.read()


async def generate_lyrics(topic: str) -> str:
    prompt = (
        f"Write a creative, emotional song lyrics about: {topic}. "
        "Include [Verse 1], [Chorus], [Verse 2], [Chorus], [Outro]. "
        "Write in the same language as the topic (Uzbek if Uzbek, Russian if Russian, English if English)."
    )
    url = f"https://text.pollinations.ai/{quote(prompt)}"
    async with aiohttp.ClientSession() as session:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=45)) as resp:
            resp.raise_for_status()
            return await resp.text()


async def recognize_audio(file_path: Path) -> dict | None:
    shazam = Shazam()
    out = await shazam.recognize(str(file_path))
    track = out.get("track")
    if not track:
        return None
    return {
        "title": track.get("title", "Unknown"),
        "artist": track.get("subtitle", "Unknown"),
        "url": track.get("url", ""),
    }


async def ask_ai(question: str) -> str:
    prompt = (
        "You are a helpful, friendly AI assistant in a Telegram bot. "
        "Answer in the same language as the user (Uzbek if Uzbek, Russian if Russian, English if English). "
        f"User question: {question}"
    )
    url = f"https://text.pollinations.ai/{quote(prompt)}"
    async with aiohttp.ClientSession() as session:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=45)) as resp:
            resp.raise_for_status()
            return (await resp.text()).strip()


def _tts_sync(text: str, out_path: Path, lang: str = "tr") -> Path:
    from gtts import gTTS
    # gTTS doesn't have 'uz', 'tr' or 'ru' or 'en' works well; use 'en' for Latin or 'ru' for Cyrillic
    if any("\u0400" <= ch <= "\u04FF" for ch in text):
        lang = "ru"
    else:
        lang = "tr"
    tts = gTTS(text=text[:500], lang=lang)
    tts.save(str(out_path))
    return out_path


async def text_to_speech(text: str, out_path: Path) -> Path:
    import asyncio
    return await asyncio.to_thread(_tts_sync, text, out_path)
