import time
from urllib.parse import quote
import aiohttp

_CACHE: dict[str, tuple[float, str]] = {}
_SESSION: aiohttp.ClientSession | None = None


def _get_session() -> aiohttp.ClientSession:
    global _SESSION
    if _SESSION is None or _SESSION.closed:
        connector = aiohttp.TCPConnector(limit=50, ttl_dns_cache=300)
        _SESSION = aiohttp.ClientSession(connector=connector)
    return _SESSION


async def generate_qr(text: str) -> bytes:
    url = f"https://api.qrserver.com/v1/create-qr-code/?size=512x512&data={quote(text)}"
    session = _get_session()
    async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as resp:
        resp.raise_for_status()
        return await resp.read()


async def get_cbu_rates() -> str:
    now = time.monotonic()
    cached = _CACHE.get("cbu")
    if cached and now - cached[0] < 300:
        return cached[1]
    url = "https://cbu.uz/uz/arkhiv-kursov-valyut/json/"
    async with aiohttp.ClientSession() as session:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
            resp.raise_for_status()
            data = await resp.json()
    wanted = {"USD", "EUR", "RUB"}
    lines = ["💱 <b>Markaziy Bank (CBU) valyuta kurslari:</b>\n"]
    for item in data:
        ccy = item.get("Ccy")
        if ccy in wanted:
            rate = item.get("Rate", "—")
            diff = item.get("Diff", "0")
            lines.append(f"• <b>1 {ccy}</b> = <code>{rate}</code> so‘m ({diff})")
    res = "\n".join(lines)
    _CACHE["cbu"] = (now, res)
    return res


async def get_weather(city: str) -> str:
    key = f"weather:{city.lower()}"
    now = time.monotonic()
    cached = _CACHE.get(key)
    if cached and now - cached[0] < 300:
        return cached[1]
    url = f"https://wttr.in/{quote(city)}?format=j1"
    async with aiohttp.ClientSession() as session:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
            resp.raise_for_status()
            data = await resp.json()
    cur = data["current_condition"][0]
    temp = cur["temp_C"]
    feels = cur["FeelsLikeC"]
    humidity = cur["humidity"]
    wind = cur["windspeedKmph"]
    desc = cur["weatherDesc"][0]["value"]
    res = (
        f"🌦 <b>{city.title()} ob-havosi:</b>\n\n"
        f"🌡 Harorat: <b>{temp}°C</b> (his qilinishi: {feels}°C)\n"
        f"☁️ Holat: <b>{desc}</b>\n"
        f"💧 Namlik: <b>{humidity}%</b>\n"
        f"💨 Shamol: <b>{wind} km/soat</b>"
    )
    _CACHE[key] = (now, res)
    return res


async def translate_text(text: str) -> str:
    prompt = (
        "Translate the following text into Uzbek (if it is in English or Russian), "
        "or into English (if it is in Uzbek). Return ONLY the translation:\n"
        f"{text}"
    )
    url = f"https://text.pollinations.ai/{quote(prompt)}"
    async with aiohttp.ClientSession() as session:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=20)) as resp:
            resp.raise_for_status()
            return (await resp.text()).strip()


async def wiki_summary(topic: str) -> str:
    url = f"https://uz.wikipedia.org/api/rest_v1/page/summary/{quote(topic.replace(' ', '_'))}"
    async with aiohttp.ClientSession() as session:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
            if resp.status == 404:
                return ""
            resp.raise_for_status()
            data = await resp.json()
    title = data.get("title", topic)
    extract = data.get("extract", "")
    page_url = data.get("content_urls", {}).get("desktop", {}).get("page", "")
    if not extract:
        return ""
    res = f"🧠 <b>{title}</b>\n\n{extract[:1500]}"
    if page_url:
        res += f"\n\n🔗 <a href='{page_url}'>Batafsil o‘qish</a>"
    return res


def extract_yt_id(url: str) -> str | None:
    import re
    m = re.search(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})", url)
    return m.group(1) if m else None
