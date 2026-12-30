from pathlib import Path
from urllib.parse import quote
import aiohttp
from shazamio import Shazam


async def generate_image(prompt: str) -> bytes:
    url = f"https://image.pollinations.ai/prompt/{quote(prompt)}?nologo=true&width=1024&height=1024"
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
