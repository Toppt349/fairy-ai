"""Make a reply ready to be read aloud by the local Thai voice.

The voice only knows Thai letters. Digits other than 0, 1, 2 and 4, symbols, links and code would be
skipped in silence, so before synthesis the text is cleaned and rewritten the way a person would read
it: numbers as Thai words, common English words and acronyms as their Thai reading, and the rest cut
into short pieces at sentence ends, each with the pause a speaker would take. English words that have
no Thai reading are kept and left to an English voice.
"""

import re

THAI_DIGITS = "ศูนย์ หนึ่ง สอง สาม สี่ ห้า หก เจ็ด แปด เก้า".split()
PLACES = ["", "สิบ", "ร้อย", "พัน", "หมื่น", "แสน"]
LETTERS = {
    "a": "เอ", "b": "บี", "c": "ซี", "d": "ดี", "e": "อี", "f": "เอฟ", "g": "จี", "h": "เอช",
    "i": "ไอ", "j": "เจ", "k": "เค", "l": "แอล", "m": "เอ็ม", "n": "เอ็น", "o": "โอ", "p": "พี",
    "q": "คิว", "r": "อาร์", "s": "เอส", "t": "ที", "u": "ยู", "v": "วี", "w": "ดับเบิลยู",
    "x": "เอ็กซ์", "y": "วาย", "z": "แซด",
}  # fmt: skip
# Words that turn up in replies, with how a Thai speaker says them.
WORDS = {
    "fairy": "แฟรี่", "ai": "เอไอ", "api": "เอพีไอ", "gpu": "จีพียู", "cpu": "ซีพียู", "ram": "แรม",
    "pc": "พีซี", "usb": "ยูเอสบี", "wifi": "ไวไฟ", "url": "ยูอาร์แอล", "http": "เอชทีทีพี",
    "https": "เอชทีทีพีเอส", "html": "เอชทีเอ็มแอล", "css": "ซีเอสเอส", "json": "เจสัน",
    "sql": "เอสคิวแอล", "pdf": "พีดีเอฟ", "ok": "โอเค", "okay": "โอเค", "windows": "วินโดวส์",
    "roblox": "โรบล็อกซ์", "freefall": "ฟรีฟอล", "chatgpt": "แชตจีพีที", "gemini": "เจมิไน",
    "chrome": "โครม", "edge": "เอดจ์", "firefox": "ไฟร์ฟอกซ์", "google": "กูเกิล",
    "youtube": "ยูทูบ", "gmail": "จีเมล", "github": "กิตฮับ", "line": "ไลน์", "discord": "ดิสคอร์ด",
    "spotify": "สปอติฟาย", "notepad": "โน้ตแพด", "paint": "เพนต์", "python": "ไพทอน", "java": "จาวา",
    "javascript": "จาวาสคริปต์", "code": "โค้ด", "file": "ไฟล์", "folder": "โฟลเดอร์", "app": "แอป",
    "application": "แอปพลิเคชัน", "email": "อีเมล", "internet": "อินเทอร์เน็ต", "online": "ออนไลน์",
    "offline": "ออฟไลน์", "server": "เซิร์ฟเวอร์", "model": "โมเดล", "microphone": "ไมโครโฟน",
    "mic": "ไมค์", "screen": "สกรีน", "setting": "เซ็ตติ้ง", "settings": "เซ็ตติ้ง", "error": "เออเรอร์",
    "lm": "แอลเอ็ม", "studio": "สตูดิโอ", "ollama": "โอลามา", "gemma": "เจมมา", "qwen": "ควีน",
    "claude": "คล็อด", "gpt": "จีพีที", "openai": "โอเพนเอไอ", "nvidia": "เอ็นวิเดีย",
    "mb": "เมกะไบต์", "gb": "กิกะไบต์", "kb": "กิโลไบต์", "tb": "เทระไบต์", "ms": "มิลลิวินาที",
    "hz": "เฮิรตซ์", "km": "กิโลเมตร", "kg": "กิโลกรัม", "cm": "เซนติเมตร", "mm": "มิลลิเมตร",
}  # fmt: skip
SYMBOLS = {
    "%": " เปอร์เซ็นต์ ", "&": " และ ", "+": " บวก ", "=": " เท่ากับ ", "@": " แอท ",
    "฿": " บาท ", "$": " ดอลลาร์ ", "€": " ยูโร ", "£": " ปอนด์ ", "°": " องศา ", "×": " คูณ ",
    "÷": " หาร ", "→": " ไปที่ ", "–": ", ", "—": ", ", "…": ", ", "/": " ", "\\": " ", "|": ", ",
    "_": " ",
}  # fmt: skip
THAI = "฀-๿"
LINK = re.compile(r"https?://\S+|www\.\S+|\b[\w.-]+@[\w.-]+\.\w+\b")
CODE_BLOCK = re.compile(r"```.*?```|`[^`\n]*`", re.S)
MARKDOWN = re.compile(
    r"(?m)^\s{0,3}(?:#{1,6}|[-*+>]|\d+[.)])\s+|[*_~]{1,3}(?=\S)|(?<=\S)[*_~]{1,3}"
)
CALLOUT = re.compile(r"\[!(?:NOTE|TIP|WARNING|IMPORTANT|CAUTION)\]", re.I)
TABLE_RULE = re.compile(r"(?m)^[ \t]*\|?[ \t]*:?-+:?[ \t]*(?:\|[ \t]*:?-+:?[ \t]*)*\|?[ \t]*$")
TABLE_ROW = re.compile(r"(?m)^[ \t]*\|(.*?)\|?[ \t]*$")
EMOJI = re.compile("[\U0001f000-\U0001faff☀-➿️‍]")
NUMBER = re.compile(r"(?<![\d.,])(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?")
CLOCK = re.compile(
    r"(?<!\d)([01]?\d|2[0-3]):([0-5]\d)(?!\d)(?:\s*(?:นาฬิกา|น\.))?"
)  # A written unit is not said twice
SENTENCE = re.compile(r"[^.!?。\n]+[.!?。]*|\n+")
RUN = re.compile(f"[{THAI}][{THAI} ]*|[A-Za-z][A-Za-z '’-]*")
MAX_PIECE = 90  # Characters per synthesis call: short enough that stopping is quick

# Seconds of quiet after a piece, by the mark it ended with
PAUSES = {".": 0.28, "!": 0.28, "?": 0.3, "\n": 0.34, ",": 0.12, ";": 0.18, ":": 0.15, "": 0.18}


def read_integer(digits: str) -> str:
    """A whole number in Thai words: 2026 is สองพันยี่สิบหก."""
    digits = digits.lstrip("0") or "0"
    if digits == "0":
        return THAI_DIGITS[0]
    if len(digits) > 12:
        return " ".join(THAI_DIGITS[int(d)] for d in digits)  # Too big to be a quantity
    millions, rest = digits[:-6], digits[-6:]
    words = (read_integer(millions) + "ล้าน") if millions else ""
    rest = rest.lstrip("0")
    parts = []
    for index, char in enumerate(rest):
        value, place = int(char), len(rest) - index - 1
        if value == 0:
            continue
        if place == 0:
            parts.append("เอ็ด" if value == 1 and (len(rest) > 1 or words) else THAI_DIGITS[value])
        elif place == 1:
            parts.append(("" if value == 1 else "ยี่" if value == 2 else THAI_DIGITS[value]) + "สิบ")
        else:
            parts.append(THAI_DIGITS[value] + PLACES[place])
    return words + "".join(parts)


def read_number(match: re.Match) -> str:
    text = "".join(str(int(c)) if c.isdigit() else c for c in match.group(1).replace(",", ""))
    if text.startswith("0") and len(text) > 1 and not match.group(2):
        return " ".join(THAI_DIGITS[int(d)] for d in text)  # A phone number or code: digit by digit
    whole = read_integer(text)
    if match.group(2):
        return whole + " จุด " + " ".join(THAI_DIGITS[int(d)] for d in match.group(2))
    return whole


def read_clock(match: re.Match) -> str:
    hour, minute = int(match.group(1)), int(match.group(2))
    spoken = read_integer(str(hour)) + "นาฬิกา"
    return spoken if minute == 0 else f"{spoken} {read_integer(str(minute))}นาที"


def spell(word: str) -> str:
    return " ".join(LETTERS[c] for c in word.lower() if c in LETTERS)


def read_english(match: re.Match) -> str:
    word = match.group(0)
    found = WORDS.get(word.lower())
    if found:
        return found
    if (word.isupper() and 2 <= len(word) <= 5) or word == "I":
        return spell(word)  # An acronym: say its letters
    return word  # Any other English word is left for an English voice


def prepare(text: str) -> str:
    """The text as it should be said: Thai letters, English words left for an English voice."""
    text = CODE_BLOCK.sub(" ", text)
    text = LINK.sub(" ", text)
    text = CALLOUT.sub("", text)  # [!TIP] and the like are marks, not words
    text = TABLE_RULE.sub("", text)  # The line under a table's header, and a horizontal rule
    text = TABLE_ROW.sub(
        lambda row: ", ".join(c.strip() for c in row.group(1).split("|") if c.strip()) + ".", text
    )  # A row, said as a list
    text = EMOJI.sub(" ", text)
    text = MARKDOWN.sub("", text)
    text = re.sub(r"(?i)wi-fi", "ไวไฟ", text)
    text = CLOCK.sub(read_clock, text)
    text = NUMBER.sub(read_number, text)
    text = re.sub("[๐-๙]", lambda m: THAI_DIGITS[ord(m.group(0)) - 0x0E50], text)
    text = re.sub(r"[A-Za-z]+", read_english, text)
    for mark, spoken in SYMBOLS.items():
        text = text.replace(mark, spoken)
    # Keep the marks that become pauses and drop what no voice can say.
    text = re.sub(f"[^{THAI}A-Za-z .,!?;:\n。'’-]", " ", text)
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\s*\n\s*", "\n", text).strip()


def cut(body: str) -> list[str]:
    """A run of words cut into pieces of at most MAX_PIECE characters, at spaces where possible."""
    out = []
    while body:
        if len(body) <= MAX_PIECE:
            out.append(body)
            break
        at = body.rfind(" ", 0, MAX_PIECE)
        if at <= MAX_PIECE // 2:
            endings = re.finditer(r"ค่ะ|ครับ|คะ", body[:MAX_PIECE])
            at = max((m.end() for m in endings if m.end() > MAX_PIECE // 2), default=MAX_PIECE)
        # Never cut in front of a vowel sign or tone mark, which belongs to the letter before it.
        while at > 1 and (body[at - 1] in "เแโใไ" or body[at] in "ัาำิีึืฺุู็่้๊๋์ํ๎"):
            at -= 1
        out.append(body[:at].strip())
        body = body[at:].strip()
    return [piece for piece in out if piece]


def pieces(text: str) -> list[tuple[str, float, str]]:
    """(text, seconds of quiet after it, "th" or "en") for a prepared text, in the order it is said."""
    out: list[tuple[str, float, str]] = []
    for sentence in SENTENCE.findall(text):
        if not sentence.strip():
            if out:
                out[-1] = (out[-1][0], max(out[-1][1], PAUSES["\n"]), out[-1][2])
            continue
        marks = [c for c in sentence.strip() if c in ".!?。;,:"]
        end = marks[-1] if marks and sentence.strip()[-1] in ".!?。;,:" else ""
        runs = []
        for part in re.split(r"[.!?。;:,]+", sentence):
            runs += [
                (m.group(0).strip(), "th" if re.match(f"[{THAI}]", m.group(0)) else "en")
                for m in RUN.finditer(part)
            ]
        for index, (run, language) in enumerate(runs):
            chunks = cut(run)
            for position, chunk in enumerate(chunks):
                last = index == len(runs) - 1 and position == len(chunks) - 1
                out.append((chunk, PAUSES.get(end, PAUSES[""]) if last else 0.05, language))
    return out


def phrases(text: str) -> list[tuple[str, float]]:
    """(phrase, seconds of quiet after it) for a voice that says Thai and English words and reads the marks itself."""
    out: list[tuple[str, float]] = []
    for sentence in SENTENCE.findall(text):
        if re.search(f"[{THAI}A-Za-z]", sentence):
            chunks = cut(sentence.strip())
            out += [(chunk, 0.0) for chunk in chunks[:-1]]
            out.append((chunks[-1], PAUSES.get(chunks[-1][-1], PAUSES[""])))
        elif out and "\n" in sentence:
            out[-1] = (out[-1][0], max(out[-1][1], PAUSES["\n"]))
    return out


def timing(style: str) -> float:
    """How much the pauses between pieces are stretched for a speaking style."""
    return {"calm": 1.25, "fairy": 1.1, "bright": 0.8}.get(style, 1.0)
