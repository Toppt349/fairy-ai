"""Live, accurate self-knowledge of Fairy AI's features and current PC settings.

Qt-free. Used both to inform the chat model on capability questions (so even small 2B-4B
models answer accurately in Fairy's voice) and as a local fallback when no model is configured.
"""

from __future__ import annotations

import re

# Self-directed or direct questions asking what Fairy can do / what features Fairy has.
_SELF_REF = (
    r"(?:fairy|แฟรี่|แฟรี|เฟรี่|เธอ|คุณ|นาย|น้อง|ai\s*(?:ตัวนี้|ของ(?:เรา|ฉัน))|"
    r"โปรแกรม(?:นี้)?|แอป(?:นี้)?|แอพ(?:นี้)?|you|your|yourself)"
)
_FEATURE_ASK = re.compile(
    rf"^(?:(?:{_SELF_REF}|ช่วย|บอก|ลอง|อยากรู้ว่า|ตอนนี้)\s*)*"
    r"(?:มี(?:ฟีเจอร์|ความสามารถ|เครื่องมือ|ฟังก์ชัน|ลูกเล่น)(?:ใหม่|ล่าสุด|ทั้งหมด)*(?:อะไรบ้าง|อะไร|ไหม|มั้ย|บ้าง)|"
    r"(?:ฟีเจอร์|ความสามารถ|เครื่องมือ|ฟังก์ชัน)(?:ทั้งหมด|ใหม่|ล่าสุด)*(?:ของ(?:เธอ|คุณ|แฟรี่|fairy))?"
    r"(?:คืออะไร|มีอะไรบ้าง|มีอะไร|อะไรบ้าง)|"
    r"ทำ(?:อะไร|ไร)ได้บ้าง|ช่วย(?:ทำ)?(?:อะไร|ไร)ได้บ้าง|"
    r"what\s+(?:features?|tools?|capabilities?|things?)\s+(?:do\s+you\s+have|are\s+available|can\s+you\s+do)|"
    r"what\s+can\s+you\s+do|"
    r"(?:list|show|tell\s+me)\s+(?:all\s+)?(?:your\s+)?(?:features?|capabilities?|tools?))"
    r"(?:\s*(?:บ้าง|เหรอ|หรอ|คะ|ค่ะ|ครับ|นะ|หน่อย|ให้หน่อย|ทั้งหมด|ตอนนี้|please))*[?？!！.\s]*$",
    re.I,
)


def asks_about_features(text: str) -> bool:
    """True when the user is asking what features/capabilities Fairy itself has."""
    clean = " ".join((text or "").split())
    if not clean or len(clean) > 120:
        return False
    return bool(_FEATURE_ASK.match(clean))


def _flag(store, key: str, default: str = "0") -> bool:
    if store is None:
        return default == "1"
    return store.preference(key, default) == "1"


def _status_tag(on: bool, en: bool) -> str:
    if en:
        return "ON" if on else "OFF"
    return "เปิดอยู่" if on else "ปิดอยู่"


def guide_markdown(store=None, language: str = "th") -> str:
    """Structured Markdown overview of Fairy's real features and live setting states."""
    en = language == "en"
    control_on = _flag(store, "desktop_control", "0")
    launch_on = _flag(store, "desktop_launch", "0")
    web_mode = store.preference("web_mode", "auto") if store is not None else "auto"
    web_consent = _flag(store, "web_consent", "0")
    web_on = web_mode != "offline" and web_consent
    memory_on = _flag(store, "memory_on", "1")
    browser_on = _flag(store, "browser_on", "0")
    image_on = bool(store.preference("imagegen_backend", "") if store is not None else "")
    orb_on = _flag(store, "orb", "0")
    copilot_on = _flag(store, "copilot_mode", "0")
    duplex_on = _flag(store, "voice_duplex", "0")

    if en:
        return "\n".join(
            (
                "## What Fairy AI can do",
                "",
                "### 1. Chat & Local / Online Models",
                "- Chat in Thai and English with a built-in local GGUF engine (`llama.cpp`), LM Studio, Ollama, OpenAI, Claude, NVIDIA, or Gemini.",
                "- Search and download GGUF models from Hugging Face inside **Local Models**.",
                "- **Fairy Island** floating pill at the top of the screen, plus optional floating eye **Orb** "
                f"(`{_status_tag(orb_on, True)}`).",
                "",
                "### 2. Windows Screen Control & Fairy's Browser",
                f"- **Open apps & websites** (`{_status_tag(launch_on or control_on, True)}`): e.g. `open YouTube`, `open Spotify`, `play lo-fi on YouTube`.",
                f"- **Step-by-step screen control** (`{_status_tag(control_on, True)}`): click, type, scroll, switch windows via direct UI Automation / Freefall, plus instant 0-model shortcuts (`new tab`, `close tab`, `refresh`, `minimize window`). Stop anytime with `Ctrl+Alt+X`.",
                f"- **Fairy Live Co-Pilot** (`{_status_tag(copilot_on, True)}`): click-through on-screen target rings & step callout badges, guide-only pointing (`where is Save?` without clicking), mid-task steering (`switch to ...` or `never mind`), and instant physical mouse takeover. Toggle from `More` on Fairy Island, `+` or `Ctrl+K`.",
                f"- **Fairy's built-in browser** (`{_status_tag(browser_on, True)}`): browse and interact with web pages inside Fairy's own sandboxed window.",
                "",
                "### 3. Web Research & Instant Answers",
                f"- **Web search** (`{_status_tag(web_on, True)}`, mode: `{web_mode}`): DuckDuckGo, Bing, Wikipedia, GitHub, Stack Overflow, OpenAlex, plus optional Brave/Tavily/Serper/Exa/Jina/SearXNG, with safe redirects and snippet fallback.",
                "- **Instant direct sources**: weather (Open-Meteo), exchange rates (Frankfurter), and PyPI/npm/GitHub latest versions.",
                "",
                "### 4. Coding, Live Canvas & Documents",
                "- **Code page** (`/plan`, `/diff`, `/undo`, `/init`, `/commit`, `/compact`, `Ctrl+V` paste screenshot, gated web search).",
                "- **Fairy Live Canvas**: preview HTML/SVG replies live in a sandboxed window (`+` → Live Canvas or `Ctrl+K`).",
                "- **Files & Drop-to-Island Magic**: drag PDF, Word, Excel, PowerPoint, audio (MP3/WAV/M4A), video (MP4/MOV/MKV), whole folders, code, or images onto chat/Island for 1-click actions (including local audio transcription & easy-to-understand summaries).",
                "- **PowerPoint slides & charts**: ask `Make a presentation about ...` or ask for charts/flowcharts.",
                "- **Screen OCR translation**: ask `Translate this screen to English/Thai`.",
                f"- **AI image generation** (`{_status_tag(image_on, True)}`): connect ComfyUI, Automatic1111/Forge, or OpenAI Images (`Generate an image of ...`).",
                "",
                "### 5. Memory, Daily Briefing & Shortcuts",
                f"- **Long-term memory & 3D Brain** (`{_status_tag(memory_on, True)}`): `Remember that ...`, `Forget ...`, plus taught shortcuts and automatic rolling context retention for long chats & short follow-ups.",
                "- **Daily Briefing**: type `daily briefing` (or `+` → Daily Briefing) for today's reminders, upcoming events, project notes, and diary.",
                "- **Command Palette (`Ctrl+K`)** & **`+` Quick Tools** menu for 1-click access to all tools.",
                "",
                "### 6. Voice, Vision, Phone, Smart Home & MCP",
                f"- **Voice & Live Full-Duplex** (`{_status_tag(duplex_on, True)}`): wake word (`Fairy`), fast local dictation (Qwen3-ASR / Whisper), continuous talk, instant barge-in over AI speech, streaming sentence-by-sentence TTS, and hands-free Co-Pilot voice steering.",
                "- **Camera, Hand Control, AR & Hologram**: object/hand detection, webcam mouse control, AR control pointing, translating text held up to the camera (`translate through the camera`), and hologram window cards.",
                "- **Phone chat & remote** over home Wi-Fi (HTTPS + QR), **Home Assistant** sensor/light status, **Minecraft** bot/mod, and **External MCP Servers** (`+` → Manage external MCP servers).",
            )
        )

    return "\n".join(
        (
            "## ฟีเจอร์ทั้งหมดของ Fairy AI",
            "",
            "### 1. แชต โมเดลในเครื่อง และ Fairy Island",
            "- คุยไทย-อังกฤษได้ทั้ง **โมเดลในเครื่อง (GGUF / `llama.cpp`)**, LM Studio, Ollama, OpenAI, Claude, NVIDIA และ Gemini",
            "- ค้นหาและดาวน์โหลดโมเดล GGUF จาก Hugging Face ได้ที่ **ตั้งค่า > โมเดล AI > หาโมเดลใหม่**",
            "- **Fairy Island** แถบลอยด้านบนจอพร้อมดวงตาตอบสนองสถานะ/เพลง/วันพิเศษ และโหมดดวงตาลอยจอ **Orb** "
            f"(`{_status_tag(orb_on, False)}`)",
            "",
            "### 2. ควบคุมหน้าจอ Windows และเบราว์เซอร์ของ Fairy",
            f"- **เปิดแอปและเว็บไซต์** (`{_status_tag(launch_on or control_on, False)}`): เช่น `เปิดยูทูป`, `เปิด Spotify`, `เปิดเพลง lo-fi`",
            f"- **ควบคุมหน้าจอทีละขั้น** (`{_status_tag(control_on, False)}`): คลิก พิมพ์ เลื่อน สลับหน้าต่างผ่าน UI Automation ตรง / Freefall พร้อมคำสั่งลัดด่วนไม่ต้องรอโมเดล (`เปิดแท็บใหม่`, `ปิดแท็บ`, `รีเฟรช`, `ย่อหน้าต่าง`) กด `Ctrl+Alt+X` หยุดได้ทันที",
            f"- **โหมดผู้ช่วยสด Fairy Live Co-Pilot** (`{_status_tag(copilot_on, False)}`): วงแหวนชี้เป้าและป้ายบอกเลขขั้นแบบคลิกทะลุบนจอ, ชี้สอนปุ่มโดยไม่คลิกแทน (`ปุ่มบันทึกอยู่ตรงไหน`), เปลี่ยนใจ/ยกเลิกกลางทาง และขยับเมาส์จริงเพื่อหยุดคืนเมาส์ทันที (เปิด/ปิดจาก `เพิ่มเติม` บน Fairy Island, `+` หรือ `Ctrl+K`)",
            f"- **เบราว์เซอร์ในตัวของ Fairy** (`{_status_tag(browser_on, False)}`): เปิดและสั่งงานหน้าเว็บในหน้าต่างแยกของ Fairy เอง",
            "",
            "### 3. ค้นข้อมูลออนไลน์และทางด่วนข้อมูลสด",
            f"- **ค้นเว็บ** (`{_status_tag(web_on, False)}`, โหมด `{web_mode}`): ค้นผ่าน DuckDuckGo, Bing, Wikipedia, GitHub, Stack Overflow, OpenAlex และบริการใส่คีย์ (Brave/Tavily/Serper/Exa/Jina/SearXNG) พร้อมระบบตาม redirect ปลอดภัยและ snippet สำรอง",
            "- **ทางด่วนข้อมูลสด (ไม่ใช้คีย์):** สภาพอากาศ (Open-Meteo), อัตราแลกเปลี่ยนเงินตรา (Frankfurter), และเวอร์ชันล่าสุดจาก PyPI / npm / GitHub",
            "",
            "### 4. เขียนโค้ด, Live Canvas, ไฟล์, สไลด์, แปลจอ และวาดรูป",
            "- **หน้าเขียนโค้ด (Code Page):** อ่าน `FAIRY.md`, เสนอ diff ให้กดอนุมัติ, รันเทสต์, `/plan`, `/diff`, `/undo`, `/init`, `/commit`, `/compact`, วางรูป `Ctrl+V` และค้นเว็บได้",
            "- **Fairy Live Canvas:** ดูตัวอย่างสดโค้ด HTML/SVG ข้างแชตได้ทันที (กด `+` → ดูตัวอย่างสด หรือ `Ctrl+K`)",
            "- **แนบไฟล์ & Drop-to-Island Magic:** ลาก PDF, Word, Excel, PowerPoint, **ไฟล์เสียง (MP3/WAV/M4A)**, **วิดีโอ (MP4/MOV/MKV)**, **ทั้งโฟลเดอร์**, โค้ด หรือรูปภาพมาวาง จะมีชิปคำสั่งคลิกเดียวเด้งขึ้น (รวมถอดเสียงในเครื่องและสรุปไฟล์เสียงให้เข้าใจง่าย)",
            "- **สร้างสไลด์ PowerPoint (`.pptx`) และกราฟ/แผนผัง:** สั่ง `ทำสไลด์เรื่อง ...` หรือขอสร้างกราฟได้เลย",
            "- **ดูหน้าจอและแปลภาษาทับหน้าจอ (OCR):** กด `Ctrl+Alt+S` ถามจากจอ หรือสั่ง `ช่วยแปลหน้าจอนี้เป็นไทย`",
            f"- **วาดรูปด้วย AI** (`{_status_tag(image_on, False)}`): เชื่อม ComfyUI, Automatic1111/Forge หรือ OpenAI Images (`วาดรูป ...`)",
            "",
            "### 5. ความจำ สรุปประจำวัน และทางลัด",
            f"- **ความจำระยะยาว + สมอง 3 มิติ + ระบบจำบริบทอัตโนมัติ** (`{_status_tag(memory_on, False)}`): `จำไว้ว่า ...`, `ลืมเรื่อง ...`, สอนคำเฉพาะ, สรุปบริบทต้นแชตเมื่อคุยยาว และปักหมุดคำถามต่อยอดสั้น ๆ (`อันนั้น`, `ทำต่อ`)",
            "- **สรุปประจำวัน (Daily Briefing):** พิมพ์ `สรุปวันนี้` (หรือกด `+` → สรุปประจำวัน) เพื่อดูนัดหมาย งานค้างโปรเจกต์ และบันทึกกิจกรรมในเครื่อง",
            "- **เตือนความจำ & รูทีนอัตโนมัติ** พร้อม **Command Palette (`Ctrl+K`)** และปุ่มเครื่องมือด่วน **`+`** ข้างช่องแชต",
            "",
            "### 6. เสียง กล้อง AR/โฮโลแกรม มือถือ สมาร์ตโฮม และ MCP",
            f"- **เสียง & คุยสดพูดแทรกทันที Full-Duplex** (`{_status_tag(duplex_on, False)}`): เรียกคำปลุก `แฟรี่` / `Fairy`, แปลงเสียงเป็นข้อความไวในเครื่อง (Qwen3-ASR / Whisper), คุยต่อเนื่อง, พูดสวนทับเสียง AI ได้ทันที, พูดไปพร้อมคิดตั้งแต่ประโยคแรก และสั่งเปลี่ยนใจกลางงาน Co-Pilot ด้วยเสียง",
            "- **กล้องและการมองเห็น:** ตรวจจับมือ/วัตถุ/มองภาพในเครื่อง, คุมเมาส์ด้วยมือ, ชี้ปุ่ม AR บนจอ, แปลข้อความที่ยกให้กล้องดู (`แปลผ่านกล้อง`) และโหมดโฮโลแกรม",
            "- **เชื่อมต่อภายนอก:** แชต/คุมคอมจากมือถือผ่าน Wi-Fi (HTTPS + QR), อ่านสถานะ Home Assistant, บอท/ม็อด Minecraft และ **MCP Server ภายนอก** (`+` → จัดการ MCP Server ภายนอก)",
        )
    )


def context_note(prompt: str, store=None, language: str = "th") -> str:
    """Extra system-context note injected ONLY when the user asks what features Fairy has."""
    if not asks_about_features(prompt):
        return ""
    guide = guide_markdown(store, language)
    return (
        "The user is asking about Fairy AI's real features and capabilities. "
        "Answer clearly, concisely, and accurately in Fairy's own voice using ONLY the verified "
        "feature list and live ON/OFF states below (do not invent features not listed here, and "
        "mention handy shortcuts like Ctrl+K or the + Quick Tools button where helpful):\n\n"
        f"{guide}"
    )
