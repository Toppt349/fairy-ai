"""Where a presentation's facts, numbers and pictures come from, using only sources that allow it.

- The ordinary web research Fairy already does (public pages only, `robots.txt` obeyed, no redirects, no private
  addresses, size limits).
- **Wikipedia** (articles under CC BY-SA, through its public API) and **Wikimedia Commons** pictures, only those under
  a free licence (CC BY, CC BY-SA, CC0, public domain), with the author and licence kept for the credit line.
- **World Bank Open Data** (CC BY 4.0) for real numbers behind charts: population, GDP, life expectancy, internet use...
- **OpenAlex** (CC0) for scholarly works when the topic is research.

Everything is fetched over HTTPS from a fixed list of hosts. Nothing here runs unless the user allowed web search.
"""

import asyncio
import re
from dataclasses import dataclass, field, replace

import httpx
from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QImage

from .research import (
    Research,
    client_options,
    get_json,
    public_url,
    wikimedia_bytes,
    wikimedia_json,
)

ALLOWED_HOSTS = {
    "th.wikipedia.org", "en.wikipedia.org", "commons.wikimedia.org", "upload.wikimedia.org",
    "api.worldbank.org", "api.openalex.org",
}  # fmt: skip
MAX_IMAGE_BYTES = 6_000_000
FREE_LICENSE = re.compile(
    r"^(?:CC0|CC[ -]BY(?:[ -]SA)?(?:[ -][\d.]+)?(?: \w+)?|Public domain|PD[ -]|Attribution)", re.I
)
NOT_FREE = re.compile(
    r"\bNC\b|\bND\b|non-?commercial|no ?deriv|fair use|non-?free|copyrighted|all rights", re.I
)
ACADEMIC = re.compile(
    r"วิจัย|งานวิจัย|วิชาการ|วิทยาศาสตร์|\bpaper\b|\bresearch\b|\bstudy\b|\bscientific\b|\bclinical\b|\bsurvey\b",
    re.I,
)

COUNTRIES = {
    "ไทย": "THA", "ประเทศไทย": "THA", "thailand": "THA", "จีน": "CHN", "china": "CHN", "ญี่ปุ่น": "JPN", "japan": "JPN",
    "สหรัฐ": "USA", "อเมริกา": "USA", "usa": "USA", "united states": "USA", "อินเดีย": "IND", "india": "IND",
    "เวียดนาม": "VNM", "vietnam": "VNM", "สิงคโปร์": "SGP", "singapore": "SGP", "มาเลเซีย": "MYS", "malaysia": "MYS",
    "อินโดนีเซีย": "IDN", "indonesia": "IDN", "ฟิลิปปินส์": "PHL", "philippines": "PHL", "เกาหลีใต้": "KOR", "เกาหลี": "KOR",
    "korea": "KOR", "อังกฤษ": "GBR", "สหราชอาณาจักร": "GBR", "uk": "GBR", "เยอรมนี": "DEU", "germany": "DEU",
    "ฝรั่งเศส": "FRA", "france": "FRA", "ออสเตรเลีย": "AUS", "australia": "AUS", "บราซิล": "BRA", "brazil": "BRA",
    "รัสเซีย": "RUS", "russia": "RUS", "แคนาดา": "CAN", "canada": "CAN", "เม็กซิโก": "MEX", "ลาว": "LAO", "กัมพูชา": "KHM",
    "เมียนมา": "MMR", "พม่า": "MMR", "โลก": "WLD", "world": "WLD", "global": "WLD",
}  # fmt: skip
INDICATORS = (
    (r"ประชากร|population", "SP.POP.TOTL", "คน", "ประชากร"),
    (r"gdp|ผลิตภัณฑ์มวลรวม|เศรษฐกิจ", "NY.GDP.MKTP.CD", "ดอลลาร์สหรัฐ", "GDP"),
    (r"อายุขัย|life expectancy", "SP.DYN.LE00.IN", "ปี", "อายุขัยเฉลี่ย"),
    (r"อินเทอร์เน็ต|internet", "IT.NET.USER.ZS", "% ของประชากร", "ผู้ใช้อินเทอร์เน็ต"),
    (r"co2|คาร์บอน|ปล่อยก๊าซ|เรือนกระจก", "EN.ATM.CO2E.PC", "ตันต่อคน", "การปล่อย CO2 ต่อคน"),
    (r"ว่างงาน|unemployment", "SL.UEM.TOTL.ZS", "% ของแรงงาน", "อัตราการว่างงาน"),
    (r"เงินเฟ้อ|inflation", "FP.CPI.TOTL.ZG", "% ต่อปี", "อัตราเงินเฟ้อ"),
    (r"พลังงานหมุนเวียน|renewable", "EG.FEC.RNEW.ZS", "% ของพลังงาน", "สัดส่วนพลังงานหมุนเวียน"),
    (r"ไฟฟ้า|electricity", "EG.ELC.ACCS.ZS", "% ของประชากร", "การเข้าถึงไฟฟ้า"),
    (r"รู้หนังสือ|literacy", "SE.ADT.LITR.ZS", "% ของผู้ใหญ่", "อัตราการรู้หนังสือ"),
    (r"นักท่องเที่ยว|tourism|tourist", "ST.INT.ARVL", "คน", "นักท่องเที่ยวต่างชาติ"),
)  # fmt: skip


@dataclass(frozen=True)
class Reference:
    """One source the deck may use and cite."""

    title: str
    url: str
    text: str
    license: str = ""
    kind: str = "web"  # "web", "wikipedia", "data", "paper"


@dataclass(frozen=True)
class Dataset:
    title: str
    unit: str
    labels: tuple[str, ...]
    values: tuple[float, ...]
    reference: Reference


@dataclass(frozen=True)
class Photo:
    data: bytes
    credit: str
    reference: Reference


@dataclass
class Evidence:
    references: list[Reference] = field(default_factory=list)
    datasets: list[Dataset] = field(default_factory=list)
    photos: list[Photo] = field(default_factory=list)

    def numbers_text(self) -> str:
        """Every number that real evidence contains, for checking that a chart's numbers are not invented."""
        parts = [r.text for r in self.references]
        for dataset in self.datasets:
            parts.append(
                " ".join(
                    f"{v:g} {v:,.0f} {v:,.1f} {v / 1e6:.1f} {v / 1e9:.1f}" for v in dataset.values
                )
            )
        return " ".join(parts)


def plain_html(text: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", text or "").replace("&nbsp;", " ").split())


def free_license(name: str) -> bool:
    name = plain_html(name)
    return bool(name) and bool(FREE_LICENSE.search(name)) and not NOT_FREE.search(name)


# -- Wikipedia and Commons ---------------------------------------------------------------------------------


COMMON_WORDS = re.compile(r"ประเทศไทย|ไทย|ประเทศ|ของ|ใน|และ|\b(?:of|in|the|and|thailand|thai)\b")


async def wikipedia_pages(client, query: str, *, limit=2) -> list[tuple[Reference, str]]:
    """Articles that match the query, each with the file name of its main picture (or "")."""
    lang = "th" if re.search(r"[ก-๙]", query) else "en"
    host = f"{lang}.wikipedia.org"
    data = await wikimedia_json(
        f"https://{host}/w/api.php",
        {
            "action": "query",
            "generator": "search",
            "gsrsearch": query,
            "gsrlimit": limit + 4,
            "prop": "extracts|info|pageimages",
            "inprop": "url",
            "explaintext": 1,
            "exlimit": limit + 4,
            "exintro": 1,  # With whole articles the service gives text to only one of them
            "piprop": "name",
            "format": "json",
            "formatversion": 2,
        },
    )

    def pairs(text: str) -> set:
        # A country's name is in thousands of titles: what the topic is about must match instead.
        text = COMMON_WORDS.sub(" ", text.casefold())
        return {
            part[i : i + 2]
            for part in ("".join(c for c in word if c.isalnum()) for word in text.split())
            for i in range(len(part) - 1)
        }

    wanted = pairs(query)

    def shared(page) -> float:
        have = pairs(str(page.get("title", "")))
        return len(wanted & have) / max(1, len(wanted | have))

    def rank(page):
        listing = str(page.get("title", "")).startswith(("รายชื่อ", "List of"))
        return listing, -shared(page), page.get("index", 999)

    pages = data.get("query", {}).get("pages", [])
    # When some titles speak of the subject, the ones that share nothing with it are left out.
    if any(shared(page) >= 0.2 for page in pages):
        pages = [page for page in pages if shared(page) >= 0.2]
    found = []
    for item in sorted(pages, key=rank):
        url = public_url(item.get("fullurl"))
        if url and url.host == host and item.get("extract"):
            found.append(
                (
                    Reference(
                        item["title"] + " — Wikipedia",
                        str(url),
                        item["extract"][:4500],
                        "CC BY-SA 4.0",
                        "wikipedia",
                    ),
                    item.get("pageimage") or "",
                )
            )
        if len(found) >= limit:
            break
    return [(await _whole_article(host, ref), image) for ref, image in found]


async def _whole_article(host: str, ref: Reference) -> Reference:
    """The article beyond its introduction; the introduction stays if that cannot be read."""
    try:
        data = await wikimedia_json(
            f"https://{host}/w/api.php",
            {
                "action": "query",
                "titles": ref.title.removesuffix(" — Wikipedia"),
                "prop": "extracts",
                "explaintext": 1,
                "exchars": 4500,
                "format": "json",
                "formatversion": 2,
            },
        )
        text = data["query"]["pages"][0]["extract"][:4500]
    except (httpx.HTTPError, OSError, ValueError, KeyError, IndexError, TypeError):
        return ref
    return replace(ref, text=text) if len(text) > len(ref.text) else ref


async def commons_info(client, file_name: str):
    """(thumbnail URL, credit line, licence, page URL) for a Commons file when its licence is free, else None."""
    data = await wikimedia_json(
        "https://commons.wikimedia.org/w/api.php",
        {
            "action": "query",
            "titles": "File:" + file_name,
            "prop": "imageinfo",
            "iiprop": "url|extmetadata|mime|size",
            "iiurlwidth": 1600,
            "format": "json",
            "formatversion": 2,
        },
    )
    pages = data.get("query", {}).get("pages", [])
    info = (pages[0].get("imageinfo") or [None])[0] if pages else None
    if not info or info.get("mime") not in {"image/jpeg", "image/png", "image/webp"}:
        return None
    meta = info.get("extmetadata", {})
    licence = plain_html(meta.get("LicenseShortName", {}).get("value", ""))
    if not free_license(licence) or str(meta.get("NonFree", {}).get("value", "")).lower() == "true":
        return None
    thumb = info.get("thumburl") or info.get("url")
    url = public_url(thumb)
    if url is None or url.host != "upload.wikimedia.org":
        return None
    author = plain_html(meta.get("Artist", {}).get("value", ""))[:60] or "Wikimedia Commons"
    return (
        str(url),
        f"{author} / {licence}",
        licence,
        str(public_url(info.get("descriptionurl")) or ""),
    )


def shrink_to_jpeg(data: bytes, longest=1600) -> bytes | None:
    image = QImage.fromData(data)
    if image.isNull():
        return None
    if max(image.width(), image.height()) > longest:
        image = image.scaled(
            longest,
            longest,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.convertToFormat(QImage.Format.Format_RGB32).save(buffer, "JPEG", 85)
    return bytes(buffer.data())


async def fetch_photo(client, url: str) -> bytes | None:
    """The picture's bytes from upload.wikimedia.org, size-limited, as a JPEG."""
    data = await asyncio.to_thread(
        wikimedia_bytes, url, {"image/jpeg", "image/png", "image/webp"}, MAX_IMAGE_BYTES
    )
    return shrink_to_jpeg(data)


async def wikipedia_photo(client, reference: Reference, file_name: str) -> Photo | None:
    if not file_name:
        return None
    info = await commons_info(client, file_name)
    if info is None:
        return None
    url, credit, licence, page = info
    data = await fetch_photo(client, url)
    if data is None:
        return None
    return Photo(
        data,
        credit,
        Reference(
            f"Wikimedia Commons: {file_name}"[:90], page or reference.url, credit, licence, "photo"
        ),
    )


# -- World Bank and OpenAlex -------------------------------------------------------------------------------


def wanted_datasets(prompt: str):
    """(country code, indicator row) pairs the request points at: a country named and a measure named."""
    low = prompt.casefold()
    countries = []
    for name, code in COUNTRIES.items():
        if name in low and code not in [c for c in countries]:
            countries.append(code)
    indicators = [row for row in INDICATORS if re.search(row[0], low)]
    return [(c, row) for c in countries[:2] for row in indicators[:2]]


async def world_bank(client, country: str, row, years=10) -> Dataset | None:
    code, unit, name = row[1], row[2], row[3]
    data = await get_json(
        client, "GET", f"https://api.worldbank.org/v2/country/{country}/indicator/{code}",
        params={"format": "json", "per_page": 30, "mrnev": years},
    )  # fmt: skip
    rows = [
        r
        for r in (data[1] if isinstance(data, list) and len(data) > 1 else [])
        if r.get("value") is not None
    ]
    rows = sorted(rows, key=lambda r: r["date"])[-years:]
    if len(rows) < 3:
        return None
    title = f"{name} ({rows[0]['country']['value']})"
    page = f"https://data.worldbank.org/indicator/{code}?locations={country[:2]}"
    ref = Reference(
        f"World Bank Open Data: {name}",
        page,
        f"{title}: " + ", ".join(f"{r['date']} = {r['value']:,.2f}" for r in rows),
        "CC BY 4.0",
        "data",
    )
    return Dataset(
        title, unit, tuple(r["date"] for r in rows), tuple(float(r["value"]) for r in rows), ref
    )


def abstract_of(index) -> str:
    """Text from OpenAlex's inverted index of an abstract."""
    if not isinstance(index, dict):
        return ""
    words = {}
    for word, places in index.items():
        for place in places if isinstance(places, list) else ():
            words[place] = word
    return " ".join(words[i] for i in sorted(words))[:1200]


async def openalex(client, query: str, limit=3) -> list[Reference]:
    data = await get_json(
        client, "GET", "https://api.openalex.org/works",
        params={"search": query, "per-page": limit, "select": "title,publication_year,cited_by_count,doi,abstract_inverted_index"},
    )  # fmt: skip
    found = []
    for work in data.get("results", []):
        doi = public_url(work.get("doi"))
        text = abstract_of(work.get("abstract_inverted_index"))
        if doi is not None and work.get("title") and text:
            found.append(
                Reference(
                    f"{work['title'][:100]} ({work.get('publication_year')})",
                    str(doi),
                    f"{work['title']}. {text} Cited by {work.get('cited_by_count', 0)} works.",
                    "OpenAlex CC0",
                    "paper",
                )
            )
    return found


# -- putting it together -----------------------------------------------------------------------------------


async def gather(
    topic: str,
    queries,
    research: Research | None,
    notify,
    *,
    mode="verify",
    budget=20,
    want_photos=True,
) -> Evidence:
    """Everything allowed that is useful for the topic. Failures of one source never stop the others."""
    evidence = Evidence()
    seen = set()
    terms = [topic, *[q for q in queries if q.casefold() != topic.casefold()]][:4]
    asked = " ".join(terms)

    def add(ref: Reference) -> None:
        if ref.url not in seen:
            seen.add(ref.url)
            evidence.references.append(ref)

    async def quietly(call):
        try:
            return await call
        except (
            httpx.HTTPError,
            OSError,
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
            IndexError,
        ):
            return None

    options = {
        **client_options(),
        "timeout": httpx.Timeout(14, connect=6),
    }  # These APIs can be slow
    async with httpx.AsyncClient(**options) as client:
        notify("deck_research", "")
        article_jobs = [
            quietly(wikipedia_pages(client, term, limit=1 if index else 2))
            for index, term in enumerate(terms)
        ]
        paper_job = (
            quietly(openalex(client, re.sub(ACADEMIC, "", topic).strip() or topic))
            if ACADEMIC.search(asked)
            else None
        )
        data_jobs = [
            quietly(world_bank(client, country, row)) for country, row in wanted_datasets(asked)
        ]
        results = await asyncio.gather(
            *article_jobs, *([paper_job] if paper_job else []), *data_jobs
        )
        pages = []
        for found in results[: len(article_jobs)]:
            for ref, image in found or []:
                if ref.url not in seen:
                    pages.append((ref, image))
                add(ref)
        rest = results[len(article_jobs) :]
        if paper_job:
            for ref in rest[0] or []:
                add(ref)
            rest = rest[1:]
        for dataset in rest:
            if dataset is not None:
                evidence.datasets.append(dataset)
                add(dataset.reference)
        if research is not None:
            try:
                for source in await research.run(topic, mode, lambda _: None, budget):
                    add(Reference(source.title[:100], source.url, source.text, "", "web"))
            except (OSError, ValueError, httpx.HTTPError):
                pass
        if want_photos:
            notify("deck_pictures", "")
            for ref, file_name in pages[:3]:
                if len(evidence.photos) >= 2:
                    break
                photo = await quietly(wikipedia_photo(client, ref, file_name))
                if photo is not None:
                    evidence.photos.append(photo)
                    add(photo.reference)
    return evidence
