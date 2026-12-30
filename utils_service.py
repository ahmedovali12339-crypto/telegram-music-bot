from urllib.parse import quote
import aiohttp


async def generate_qr(text: str) -> bytes:
    url = f"https://api.qrserver.com/v1/create-qr-code/?size=512x512&data={quote(text)}"
    async with aiohttp.ClientSession() as session:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as resp:
            resp.raise_for_status()
            return await resp.read()


async def get_cbu_rates() -> str:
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
    return "\n".join(lines)


async def get_weather(city: str) -> str:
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
    return (
        f"🌦 <b>{city.title()} ob-havosi:</b>\n\n"
        f"🌡 Harorat: <b>{temp}°C</b> (his qilinishi: {feels}°C)\n"
        f"☁️ Holat: <b>{desc}</b>\n"
        f"💧 Namlik: <b>{humidity}%</b>\n"
        f"💨 Shamol: <b>{wind} km/soat</b>"
    )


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
