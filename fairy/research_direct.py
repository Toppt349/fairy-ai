"""Direct keyless public API sources and Thai-aware tokenization for web research.

Independent of Qt and model tooling. All network fetches are read-only, bounded,
HTTPS-only, never follow redirects, and never raise to callers.
"""

from __future__ import annotations

import json
import math
import re
from typing import TYPE_CHECKING

import httpx

if TYPE_CHECKING:
    from .research import Source

URL_RE = re.compile(r"https?://\S+", re.I)
THAI_RUN = re.compile(r"[\u0e00-\u0e7f]+")
TECH_TOKEN = re.compile(r"[a-z0-9]+(?:[._+-][a-z0-9]+)*", re.I)
ISO_DATE = re.compile(r"\d{4}-\d\d-\d\d")

# Multi-syllable Thai filler phrases stripped before ICU segmentation so
# compounds like "วันนี้" don't split into stray fragments, while short words
# like "หา" are only filtered after segmentation (preserving "หาดใหญ่").
THAI_FILLER_PHRASES = (
    "อยากทราบว่า",
    "อยากรู้ว่า",
    "ขอข้อมูลเรื่อง",
    "ข้อมูลเกี่ยวกับ",
    "ข้อมูลเรื่อง",
    "ช่วยค้นหา",
    "เป็นอย่างไร",
    "อยากทราบ",
    "อยากรู้",
    "ช่วยบอก",
    "ช่วยหา",
    "ให้หน่อย",
    "หน่อยนะ",
    "เป็นยังไง",
    "เท่าไหร่",
    "เท่าไร",
    "คืออะไร",
    "เมื่อไหร่",
    "เมื่อไร",
    "ที่ไหน",
    "พรุ่งนี้",
    "เมื่อวาน",
    "กี่บาท",
    "นะครับ",
    "นะคะ",
    "ตอนนี้",
    "ล่าสุด",
    "วันนี้",
    "ปีนี้",
    "ยังไง",
    "เป็นไง",
    "กรุณา",
    "รบกวน",
    "หน่อย",
    "ค้นหา",
    "เสิร์ช",
    "ข้อมูล",
    "เกี่ยวกับ",
)

STOP_WORDS = {
    # Thai fillers / particles / function words
    "ช่วย",
    "หน่อย",
    "ข้อมูล",
    "เรื่อง",
    "หา",
    "ค้นหา",
    "คือ",
    "อะไร",
    "ที",
    "ให้",
    "ของ",
    "ใน",
    "และ",
    "หรือ",
    "ได้",
    "ไหม",
    "มั้ย",
    "นะ",
    "นะคะ",
    "นะครับ",
    "ค่ะ",
    "ครับ",
    "บ้าง",
    "เท่าไหร่",
    "เท่าไร",
    "ตอนนี้",
    "ล่าสุด",
    "วันนี้",
    "พรุ่งนี้",
    "เมื่อวาน",
    "ปีนี้",
    "วัน",
    "นี้",
    "ใคร",
    "เป็น",
    "เท่า",
    "ไหร่",
    "คืออะไร",
    "กี่",
    "ยังไง",
    "เป็นไง",
    "บอก",
    "ด้วย",
    "ที่",
    "จะ",
    "มี",
    "อยู่",
    "ไป",
    "มา",
    "กับ",
    "จาก",
    "ถึง",
    "แบบ",
    "ไหน",
    "ทำไม",
    "อยาก",
    "รู้",
    "ทราบ",
    "ขอ",
    "ว่า",
    "แล้ว",
    "ก็",
    "มาก",
    "เลย",
    # English stop words
    "the",
    "a",
    "an",
    "of",
    "is",
    "are",
    "was",
    "were",
    "be",
    "in",
    "on",
    "at",
    "to",
    "for",
    "with",
    "what",
    "how",
    "who",
    "when",
    "where",
    "which",
    "please",
    "me",
    "about",
    "latest",
    "current",
    "today",
    "tell",
    "can",
    "you",
    "do",
    "does",
    "this",
    "that",
    "it",
}

# Known Thai domain/compound stems used to split unspaced Thai compounds
# (both when ICU is unavailable and when ICU leaves a compound glued together).
THAI_KNOWN_STEMS = tuple(
    sorted(
        {
            "นครศรีธรรมราช",
            "พระนครศรีอยุธยา",
            "ดอลลาร์สิงคโปร์",
            "ดอลลาร์ออสเตรเลีย",
            "กรุงเทพมหานคร",
            "สุราษฎร์ธานี",
            "อัตราแลกเปลี่ยน",
            "พยากรณ์อากาศ",
            "สมุทรปราการ",
            "นครราชสีมา",
            "สภาพอากาศ",
            "แลกเปลี่ยน",
            "เชียงใหม่",
            "เชียงราย",
            "ขอนแก่น",
            "หาดใหญ่",
            "อุดรธานี",
            "นนทบุรี",
            "เวอร์ชัน",
            "ดอลลาร์",
            "กรุงเทพ",
            "อยุธยา",
            "หัวหิน",
            "ชลบุรี",
            "สงขลา",
            "พัทยา",
            "ภูเก็ต",
            "โคราช",
            "กระบี่",
            "ระยอง",
            "โตเกียว",
            "สิงคโปร์",
            "ลอนดอน",
            "นิวยอร์ก",
            "อากาศ",
            "อุณหภูมิ",
            "ทองคำ",
            "น้ำมัน",
            "เปิดตัว",
            "วางขาย",
            "ผลบอล",
            "ราคา",
            "แท่ง",
            "ปอนด์",
            "ยูโร",
            "หยวน",
            "สเปก",
            "สลาก",
            "บาท",
            "เยน",
            "วอน",
            "หวย",
            "หุ้น",
            "ทอง",
            "ฝน",
        },
        key=len,
        reverse=True,
    )
)


THAI_KNOWN_STEMS_SET = frozenset(THAI_KNOWN_STEMS)


def _split_thai_compound(token: str) -> list[str]:
    """Split a long Thai token on known domain stems when ICU leaves it unsplit."""
    if len(token) < 5 or token in THAI_KNOWN_STEMS_SET:
        return [token]
    out: list[str] = []
    pos = 0
    matched_any = False
    while pos < len(token):
        hit = None
        for stem in THAI_KNOWN_STEMS:
            if token.startswith(stem, pos) and len(stem) < len(token):
                hit = stem
                break
        if hit:
            out.append(hit)
            pos += len(hit)
            matched_any = True
        else:
            # Advance to next known stem or end of token.
            next_pos = len(token)
            for stem in THAI_KNOWN_STEMS:
                idx = token.find(stem, pos + 1)
                if idx != -1 and idx < next_pos:
                    next_pos = idx
            out.append(token[pos:next_pos])
            pos = next_pos
    return out if matched_any else [token]


def thai_tokens(text: str) -> list[str]:
    """Extract meaningful lowercase tokens from Thai & English text.

    Uses Windows ICU word boundaries via ``fairy.thai_text`` when available,
    strips Thai fillers/particles, splits unspaced Thai compounds, and preserves
    numbers and English technical tokens (e.g. ``rtx``, ``5070``, ``3.12``,
    ``llama.cpp``). Never returns empty strings or 1-char noise.
    """
    if not text or not isinstance(text, str):
        return []

    cleaned = URL_RE.sub(" ", text).casefold()
    for phrase in THAI_FILLER_PHRASES:
        cleaned = cleaned.replace(phrase, " ")

    zwsp = "\u200b"
    segmented = cleaned
    try:
        from .thai_text import ZWSP, word_breaks

        zwsp = ZWSP
        segmented = word_breaks(cleaned)
    except Exception:
        segmented = cleaned

    raw_tokens: list[str] = []
    # Walk segments in order, preserving English technical tokens (3.12, llama.cpp)
    # and splitting Thai runs on ICU boundaries + known compound stems.
    piece_re = re.compile(
        rf"[\u0e00-\u0e7f{re.escape(zwsp)}]+|[a-z0-9]+(?:[._+-][a-z0-9]+)*"
    )
    for match in piece_re.finditer(segmented):
        chunk = match.group()
        if THAI_RUN.search(chunk):
            for part in chunk.split(zwsp):
                part = part.strip()
                if not part:
                    continue
                subparts = _split_thai_compound(part)
                raw_tokens.extend(subparts)
        else:
            raw_tokens.append(chunk)

    result: list[str] = []
    seen: set[str] = set()
    for tok in raw_tokens:
        tok = tok.strip("._+-")
        if len(tok) < 2 or tok in STOP_WORDS or tok in seen:
            continue
        seen.add(tok)
        result.append(tok)
    return result


# ---------------------------------------------------------------------------
# Keyless public API helpers
# ---------------------------------------------------------------------------

THAI_CITIES: dict[str, str] = {
    "กรุงเทพมหานคร": "Bangkok",
    "กรุงเทพฯ": "Bangkok",
    "กรุงเทพ": "Bangkok",
    "กทม": "Bangkok",
    "เชียงใหม่": "Chiang Mai",
    "ภูเก็ต": "Phuket",
    "ขอนแก่น": "Khon Kaen",
    "พัทยา": "Pattaya",
    "หาดใหญ่": "Hat Yai",
    "ชลบุรี": "Chonburi",
    "นครราชสีมา": "Nakhon Ratchasima",
    "โคราช": "Nakhon Ratchasima",
    "เชียงราย": "Chiang Rai",
    "พระนครศรีอยุธยา": "Ayutthaya",
    "อยุธยา": "Ayutthaya",
    "หัวหิน": "Hua Hin",
    "นนทบุรี": "Nonthaburi",
    "สมุทรปราการ": "Samut Prakan",
    "อุดรธานี": "Udon Thani",
    "สงขลา": "Songkhla",
    "สุราษฎร์ธานี": "Surat Thani",
    "นครศรีธรรมราช": "Nakhon Si Thammarat",
    "กระบี่": "Krabi",
    "ระยอง": "Rayong",
    "โตเกียว": "Tokyo",
    "โซล": "Seoul",
    "สิงคโปร์": "Singapore",
    "ลอนดอน": "London",
    "ปารีส": "Paris",
    "นิวยอร์ก": "New York",
}
THAI_CITY_KEYS = tuple(sorted(THAI_CITIES, key=len, reverse=True))

WEATHER_TRIGGER = re.compile(
    r"สภาพอากาศ|พยากรณ์อากาศ|อากาศ|อุณหภูมิ|ฝนจะตก|ฝนตก|"
    r"\b(?:weather|forecast|temperature)\b",
    re.I,
)
WEATHER_FALSE_POSITIVE = re.compile(
    r"เครื่องฟอกอากาศ|เครื่องปรับอากาศ|อากาศยาน|สายการบิน|มลพิษทางอากาศ",
    re.I,
)
EN_CITY_AFTER = re.compile(
    r"(?:weather|forecast|temperature)\s+(?:in|for|at|of)\s+([A-Za-z][A-Za-z\s.-]{1,40})",
    re.I,
)
EN_CITY_BEFORE = re.compile(
    r"\b([A-Za-z][A-Za-z\s.-]{1,40}?)\s+(?:weather|forecast|temperature)\b",
    re.I,
)
THAI_WEATHER_EN_CITY = re.compile(
    r"(?:สภาพอากาศ|พยากรณ์อากาศ|อากาศ|อุณหภูมิ)\s*(?:ที่|ใน)?\s*([A-Za-z][A-Za-z\s.-]{1,40})",
    re.I,
)
EN_CITY_TRAILING = re.compile(
    r"\b(?:today|now|tomorrow|tonight|this\s+week|right\s+now|please|forecast|weather|temperature)\b",
    re.I,
)

WMO_CODES: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    71: "Slight snow",
    73: "Moderate snow",
    75: "Heavy snow",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}

THAI_CURRENCIES: dict[str, str] = {
    "ดอลลาร์สิงคโปร์": "SGD",
    "ดอลลาร์ออสเตรเลีย": "AUD",
    "ดอลลาร์ฮ่องกง": "HKD",
    "ดอลลาร์": "USD",
    "ดอลล่า": "USD",
    "เหรียญ": "USD",
    "บาท": "THB",
    "เงินไทย": "THB",
    "เยน": "JPY",
    "ยูโร": "EUR",
    "ปอนด์": "GBP",
    "หยวน": "CNY",
    "วอน": "KRW",
}
ISO_CURRENCIES = {
    "USD",
    "THB",
    "JPY",
    "EUR",
    "GBP",
    "CNY",
    "KRW",
    "SGD",
    "AUD",
    "HKD",
    "CHF",
    "CAD",
    "MYR",
    "IDR",
    "INR",
    "PHP",
    "NZD",
    "SEK",
    "NOK",
    "DKK",
}
CURRENCY_TOKEN_RE = re.compile(
    "|".join(
        [re.escape(k) for k in sorted(THAI_CURRENCIES, key=len, reverse=True)]
        + [r"\b(?:" + "|".join(sorted(ISO_CURRENCIES)) + r")\b"]
    ),
    re.I,
)
CURRENCY_INTENT = re.compile(
    r"อัตราแลกเปลี่ยน|ค่าเงิน|กี่บาท|แลกเงิน|แปลงเงิน|เป็น|"
    r"\b(?:exchange\s+rate|currency|convert|to|in|vs)\b",
    re.I,
)
AMOUNT_BEFORE = re.compile(r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*$")

PACKAGE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,60}$")
PACKAGE_TRIGGER = re.compile(
    r"เวอร์ชัน|รุ่นล่าสุด|รุ่นใหม่|\b(?:version|release|latest|newest)\b",
    re.I,
)
NPM_HINT = re.compile(
    r"\b(?:npm|npmjs|node|nodejs|js|javascript|typescript)\b",
    re.I,
)
EXCLUDED_PACKAGES = {
    "ollama",
    "llama.cpp",
    "python",
    "latest",
    "newest",
    "current",
    "version",
    "release",
    "npm",
    "pypi",
    "pip",
    "node",
    "nodejs",
    "js",
    "javascript",
    "typescript",
    "package",
    "library",
    "the",
    "of",
    "for",
    "in",
    "on",
    "is",
    "are",
    "what",
}
PACKAGE_PATTERNS = (
    re.compile(r"\bnpm\s+(?:package\s+)?(\S+)", re.I),
    re.compile(
        r"\b(?:latest|newest|current)\s+(?:version|release)\s+(?:of\s+)?(\S+)",
        re.I,
    ),
    re.compile(
        r"\b(?:version|release)\s+(?:of\s+)?(\S+)",
        re.I,
    ),
    re.compile(
        r"(\S+)\s+(?:latest|newest|current)?\s*(?:version|release)\b",
        re.I,
    ),
    re.compile(
        r"(\S+?)\s*(?:เวอร์ชัน|รุ่น)(?:ล่าสุด|ใหม่)?",
        re.I,
    ),
    re.compile(
        r"(?:เวอร์ชัน|รุ่น)(?:ล่าสุด|ใหม่)?\s*(?:ของ\s*)?(\S+)",
        re.I,
    ),
)

MAX_JSON_BYTES = 1_024_000
REQUEST_TIMEOUT = 5.0


async def _fetch_json(
    client: httpx.AsyncClient,
    url: str,
    *,
    params: dict | None = None,
    limit: int = MAX_JSON_BYTES,
) -> dict | None:
    """Bounded, non-redirecting HTTPS JSON GET. Returns None on any error."""
    from .research import public_url

    checked = public_url(url)
    if checked is None:
        return None
    try:
        async with client.stream(
            "GET",
            str(checked),
            params=params,
            follow_redirects=False,
            timeout=httpx.Timeout(REQUEST_TIMEOUT),
        ) as response:
            if response.status_code != 200:
                return None
            kind = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
            if kind and kind != "application/json" and not kind.endswith("+json"):
                return None
            buf = bytearray()
            async for chunk in response.aiter_bytes():
                if len(buf) + len(chunk) > limit:
                    return None
                buf.extend(chunk)
        parsed = json.loads(buf.decode("utf-8", errors="replace"))
        return parsed if isinstance(parsed, dict) else None
    except (httpx.HTTPError, OSError, ValueError, TypeError, KeyError, AttributeError):
        return None


def _extract_weather_city(prompt: str) -> str | None:
    if not WEATHER_TRIGGER.search(prompt) or WEATHER_FALSE_POSITIVE.search(prompt):
        return None
    for key in THAI_CITY_KEYS:
        if key in prompt:
            return THAI_CITIES[key]
    for pattern in (EN_CITY_AFTER, THAI_WEATHER_EN_CITY, EN_CITY_BEFORE):
        match = pattern.search(prompt)
        if not match:
            continue
        candidate = EN_CITY_TRAILING.sub(" ", match.group(1))
        candidate = " ".join(candidate.strip(" ?!.,:-").split())
        if len(candidate) >= 2 and candidate.lower() not in {"the", "what", "how", "is"}:
            return candidate
    return None


async def _weather_source(client: httpx.AsyncClient, prompt: str) -> Source | None:
    from .research import Source, public_url

    city = _extract_weather_city(prompt)
    if not city:
        return None

    geo = await _fetch_json(
        client,
        "https://geocoding-api.open-meteo.com/v1/search",
        params={"name": city, "count": 1, "language": "en", "format": "json"},
        limit=128_000,
    )
    results = geo.get("results") if isinstance(geo, dict) else None
    if not isinstance(results, list) or not results or not isinstance(results[0], dict):
        return None
    place = results[0]
    lat = place.get("latitude")
    lon = place.get("longitude")
    if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
        return None
    if not (math.isfinite(lat) and math.isfinite(lon)):
        return None

    forecast = await _fetch_json(
        client,
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": lat,
            "longitude": lon,
            "current": (
                "temperature_2m,relative_humidity_2m,apparent_temperature,"
                "precipitation,weather_code,wind_speed_10m"
            ),
            "daily": (
                "temperature_2m_max,temperature_2m_min,"
                "precipitation_probability_max,weather_code"
            ),
            "timezone": "auto",
            "forecast_days": 2,
        },
        limit=256_000,
    )
    if not isinstance(forecast, dict):
        return None

    current = forecast.get("current") if isinstance(forecast.get("current"), dict) else {}
    daily = forecast.get("daily") if isinstance(forecast.get("daily"), dict) else {}
    temp = current.get("temperature_2m")
    if temp is None:
        return None

    loc_name = str(place.get("name") or city).strip()
    country = str(place.get("country") or "").strip()
    label = f"{loc_name}, {country}" if country else loc_name

    parts = [f"Weather for {label}:"]
    code = current.get("weather_code")
    if isinstance(code, int) and code in WMO_CODES:
        parts.append(f"Condition: {WMO_CODES[code]}.")
    parts.append(f"Current temperature: {temp}°C.")
    feels = current.get("apparent_temperature")
    if feels is not None:
        parts.append(f"Feels like: {feels}°C.")
    humidity = current.get("relative_humidity_2m")
    if humidity is not None:
        parts.append(f"Humidity: {humidity}%.")
    wind = current.get("wind_speed_10m")
    if wind is not None:
        parts.append(f"Wind: {wind} km/h.")

    t_min_list = daily.get("temperature_2m_min")
    t_max_list = daily.get("temperature_2m_max")
    if (
        isinstance(t_min_list, list)
        and isinstance(t_max_list, list)
        and t_min_list
        and t_max_list
        and t_min_list[0] is not None
        and t_max_list[0] is not None
    ):
        parts.append(f"Today's range: {t_min_list[0]}°C to {t_max_list[0]}°C.")

    rain_list = daily.get("precipitation_probability_max")
    if isinstance(rain_list, list) and rain_list and rain_list[0] is not None:
        parts.append(f"Rain probability: {rain_list[0]}%.")

    obs_date = ""
    raw_time = current.get("time")
    if isinstance(raw_time, str) and ISO_DATE.match(raw_time[:10]):
        obs_date = raw_time[:10]
    else:
        dates = daily.get("time")
        if isinstance(dates, list) and dates and isinstance(dates[0], str) and ISO_DATE.match(dates[0][:10]):
            obs_date = dates[0][:10]

    source_url = public_url(
        f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
    )
    if source_url is None:
        return None
    return Source(
        title=f"Open-Meteo Weather · {label}",
        url=str(source_url),
        text=" ".join(parts),
        date=obs_date,
        date_kind="published",
    )


def _extract_currency_pair(prompt: str) -> tuple[float, str, str] | None:
    matches: list[tuple[int, str]] = []
    for m in CURRENCY_TOKEN_RE.finditer(prompt):
        raw = m.group()
        code = THAI_CURRENCIES.get(raw) or raw.upper()
        if not matches or matches[-1][1] != code:
            matches.append((m.start(), code))

    if not matches:
        return None

    first_pos, base = matches[0]
    target: str | None = None
    for _, code in matches[1:]:
        if code != base:
            target = code
            break

    if target is None:
        # Single non-THB currency with explicit exchange-rate phrasing defaults to THB.
        if base != "THB" and re.search(r"อัตราแลกเปลี่ยน|ค่าเงิน", prompt):
            target = "THB"
        else:
            return None
    elif not CURRENCY_INTENT.search(prompt) and len(matches) < 2:
        return None

    # Require currency conversion intent when matching 2 currencies so unrelated
    # sentences don't accidentally fire.
    if not CURRENCY_INTENT.search(prompt) and not re.search(
        r"\b(?:USD|THB|JPY|EUR|GBP|CNY|KRW|SGD)\s+(?:USD|THB|JPY|EUR|GBP|CNY|KRW|SGD)\b",
        prompt,
        re.I,
    ):
        return None

    amount = 1.0
    prefix = prompt[:first_pos]
    amt_match = AMOUNT_BEFORE.search(prefix)
    if amt_match:
        try:
            parsed = float(amt_match.group(1).replace(",", ""))
            if math.isfinite(parsed) and parsed > 0:
                amount = parsed
        except ValueError:
            pass

    return amount, base, target


async def _exchange_rate_source(client: httpx.AsyncClient, prompt: str) -> Source | None:
    from .research import Source, public_url

    parsed = _extract_currency_pair(prompt)
    if parsed is None:
        return None
    amount, base, target = parsed

    data = await _fetch_json(
        client,
        "https://api.frankfurter.dev/v1/latest",
        params={"base": base, "symbols": target},
        limit=64_000,
    )
    if not isinstance(data, dict):
        return None
    rates = data.get("rates")
    if not isinstance(rates, dict) or target not in rates:
        return None
    rate = rates[target]
    if not isinstance(rate, (int, float)) or not math.isfinite(rate) or rate <= 0:
        return None

    rate_date = ""
    raw_date = data.get("date")
    if isinstance(raw_date, str) and ISO_DATE.fullmatch(raw_date[:10]):
        rate_date = raw_date[:10]

    converted = amount * rate
    amt_str = f"{int(amount)}" if amount.is_integer() else f"{amount:g}"
    if amount == 1.0:
        summary = f"Exchange rate ({rate_date or 'latest'}): 1 {base} = {rate:.4f} {target}."
    else:
        summary = (
            f"Exchange rate ({rate_date or 'latest'}): "
            f"{amt_str} {base} = {converted:.2f} {target} "
            f"(1 {base} = {rate:.4f} {target})."
        )

    source_url = public_url(f"https://api.frankfurter.dev/v1/latest?base={base}&symbols={target}")
    if source_url is None:
        return None
    return Source(
        title=f"Exchange Rate · {base}/{target}",
        url=str(source_url),
        text=summary,
        date=rate_date,
        date_kind="published",
    )


def _extract_package(prompt: str) -> tuple[str, str] | None:
    if not PACKAGE_TRIGGER.search(prompt):
        return None
    # Skip if prompt is clearly about an official GitHub-tracked project.
    if re.search(r"\b(?:ollama|llama\.cpp|python)\b", prompt, re.I):
        return None

    registry = "npm" if NPM_HINT.search(prompt) else "pypi"
    for pattern in PACKAGE_PATTERNS:
        for match in pattern.finditer(prompt):
            raw = match.group(1).lstrip("`'\"([").rstrip("`'\".,?!():;]")
            if not raw:
                continue
            low = raw.lower()
            if low in EXCLUDED_PACKAGES:
                continue
            # Thai prose preceding/following "เวอร์ชัน" is not a package name; try next pattern.
            if THAI_RUN.search(raw):
                continue
            # Reject invalid or unsafe ASCII package names (e.g. ../, slashes, queries).
            if not PACKAGE_NAME_RE.fullmatch(raw):
                return None
            # Reject pure numbers / version strings like 3.12 or 2026.
            if re.fullmatch(r"[\d.]+", raw):
                continue
            return registry, raw
    return None


async def _package_source(client: httpx.AsyncClient, prompt: str) -> Source | None:
    from .research import Source, public_url

    extracted = _extract_package(prompt)
    if extracted is None:
        return None
    registry, pkg = extracted

    if registry == "npm":
        data = await _fetch_json(
            client,
            f"https://registry.npmjs.org/{pkg}/latest",
            limit=256_000,
        )
        if not isinstance(data, dict):
            return None
        name = data.get("name")
        version = data.get("version")
        if (
            not isinstance(name, str)
            or not PACKAGE_NAME_RE.fullmatch(name)
            or not isinstance(version, str)
            or not version.strip()
        ):
            return None
        desc = str(data.get("description") or "").strip()[:300]
        source_url = public_url(f"https://www.npmjs.com/package/{name}")
        if source_url is None:
            return None
        summary = f"Latest npm release of {name}: {version}."
        if desc:
            summary = f"{summary} {desc}"
        return Source(
            title=f"npm · {name} {version}",
            url=str(source_url),
            text=summary,
            date="",
            date_kind="release",
        )

    data = await _fetch_json(
        client,
        f"https://pypi.org/pypi/{pkg}/json",
        limit=MAX_JSON_BYTES,
    )
    if not isinstance(data, dict):
        return None
    info = data.get("info")
    if not isinstance(info, dict):
        return None
    name = info.get("name")
    version = info.get("version")
    if (
        not isinstance(name, str)
        or not PACKAGE_NAME_RE.fullmatch(name)
        or not isinstance(version, str)
        or not version.strip()
    ):
        return None

    rel_date = ""
    urls_meta = data.get("urls")
    if isinstance(urls_meta, list):
        for item in urls_meta:
            if isinstance(item, dict):
                ts = item.get("upload_time_iso_8601") or item.get("upload_time") or ""
                if isinstance(ts, str) and ISO_DATE.match(ts[:10]):
                    rel_date = ts[:10]
                    break
    if not rel_date:
        releases = data.get("releases")
        if isinstance(releases, dict) and isinstance(releases.get(version), list):
            for item in releases[version]:
                if isinstance(item, dict):
                    ts = item.get("upload_time_iso_8601") or item.get("upload_time") or ""
                    if isinstance(ts, str) and ISO_DATE.match(ts[:10]):
                        rel_date = ts[:10]
                        break

    desc = str(info.get("summary") or "").strip()[:300]
    source_url = public_url(f"https://pypi.org/project/{name}/")
    if source_url is None:
        return None
    summary = f"Latest PyPI release of {name}: {version}" + (f" (released {rel_date})." if rel_date else ".")
    if desc:
        summary = f"{summary} {desc}"
    return Source(
        title=f"PyPI · {name} {version}",
        url=str(source_url),
        text=summary,
        date=rel_date,
        date_kind="release",
    )


async def direct_sources(client: httpx.AsyncClient, prompt: str) -> list[Source]:
    """Return 0..2 verified Source objects from keyless public APIs.

    Never raises: returns ``[]`` on non-matching prompts, timeouts, or HTTP/parse errors.
    """
    if not prompt or not isinstance(prompt, str):
        return []
    sources: list[Source] = []
    for handler in (_weather_source, _exchange_rate_source, _package_source):
        if len(sources) >= 2:
            break
        try:
            item = await handler(client, prompt)
        except Exception:
            item = None
        if item is not None:
            sources.append(item)
    return sources[:2]
