from .core import Failure

STRINGS = {
    "island_thinking": ("กำลังคิด…", "Thinking…"),
    "island_latest_reply": ("คำตอบล่าสุดของ Fairy", "Fairy's latest reply"),
    "island_send": ("ส่ง", "Send"),
    "recent_files": ("ไฟล์ที่แนบล่าสุด", "Recent attachment"),
    "none_files": ("เลือกไฟล์ข้อความเพื่อร่างคำถาม", "Choose a text file for your draft"),
    "model_count": ("พบ {count} โมเดล", "{count} models found"),
    "seen": ("ได้รับการตอบกลับในการเปิดแอปครั้งนี้", "Responded in this session"),
    "unverified": ("ยังไม่ได้ยืนยันการเชื่อมต่อครั้งนี้", "Connection not verified this session"),
    "appearance": ("หน้าตาและภาษา", "Appearance and language"),
    "models": ("โมเดลที่ใช้งานได้", "Available models"),
    "model_search": ("ค้นหาชื่อโมเดล", "Search model names"),
    "activity": ("กิจกรรมของ Fairy", "Fairy activity"),
    "empty_activity": ("ยังไม่มีกิจกรรมในการเปิดแอปครั้งนี้", "No activity in this session"),
    "session": ("การเปิดแอปครั้งนี้", "Current session"),
    "island_size": ("ขนาด Island", "Island size"),
    "hide_full": ("ซ่อน Island เมื่อใช้แอปเต็มจอ", "Hide Island for fullscreen applications"),
    "home": ("หน้าแรก", "Dashboard"),
    "sections": ("สำรวจพื้นที่ทำงาน", "Explore workspace"),
    "planned": ("ตามแผน", "Planned"),
    "hardware": ("ทรัพยากรเครื่อง", "Hardware"),
    "refresh": ("วัดอีกครั้ง", "Refresh readings"),
    "gpu_unavailable": ("GPU · ยังไม่มีค่าที่อ่านได้", "GPU · Reading unavailable"),
    "recent": ("บทสนทนาล่าสุด", "Recent conversation"),
    "none_yet": ("ยังไม่มีบทสนทนา", "No conversations yet"),
    "attach": ("แนบข้อความ", "Attach text"),
    "copy": ("คัดลอก", "Copy"),
    "file_error": (
        "เลือกไฟล์ข้อความ UTF-8 ที่มีขนาดพอดีกับข้อความ 8,000 ตัวอักษร",
        "Choose a UTF-8 text file that fits the 8,000-character prompt limit.",
    ),
    "performance": ("โหมดการแสดงผล", "Visual quality"),
    "opacity": ("ความทึบแผงกระจก", "Glass opacity"),
    "pin": ("ให้ Island อยู่ด้านบน", "Keep Island on top"),
    "position": ("ตำแหน่ง Island", "Island position"),
    "reset_ui": ("คืนค่าเริ่มต้นของหน้าตา", "Restore appearance defaults"),
    "idle": ("พร้อมสนทนา", "Ready to chat"),
    "complete": ("ได้รับคำตอบแล้ว", "Response ready"),
    "toggle_island": (
        "เปิดหรือซ่อน Fairy Island (Ctrl+Shift+I)",
        "Show or hide Fairy Island (Ctrl+Shift+I)",
    ),
    "motion": ("การเคลื่อนไหว", "Motion"),
    "animate": ("เปิดแอนิเมชัน", "Enable animations"),
    "workspace": ("พื้นที่ทำงาน", "Workspace"),
    "chat": ("แชตกับ Fairy", "Chat with Fairy"),
    "new": ("แชตใหม่", "New chat"),
    "history": ("บทสนทนา", "Conversations"),
    "search": ("ค้นหาบทสนทนา", "Search conversations"),
    "settings": ("ตั้งค่าโมเดลและแอป", "Model and app settings"),
    "connect": ("ตั้งค่าโมเดล", "Set up a model"),
    "unconfigured": ("ยังไม่ได้เลือกโมเดล", "No model selected"),
    "local": ("ในเครื่อง", "On this device"),
    "cloud": ("ออนไลน์", "Cloud"),
    "welcome": ("วันนี้อยากให้ Fairy\nช่วยอะไรบ้าง?", "What can Fairy\nhelp you with today?"),
    "intro": (
        "คุยกับ AI ในเครื่องหรือออนไลน์ แล้วกลับมาอ่าน\nบทสนทนาของคุณได้ทุกเมื่อ",
        "Chat with AI on this device or online and pick\nup your conversations whenever you like.",
    ),
    "draft": ("ร่างข้อความ", "Draft a message"),
    "explain": ("อธิบายเรื่องยาก", "Explain a topic"),
    "ideas": ("ระดมไอเดีย", "Brainstorm ideas"),
    "draft_prompt": ("ช่วยร่างข้อความสำหรับ ", "Help me draft a message for "),
    "explain_prompt": ("ช่วยอธิบายแบบเข้าใจง่ายเรื่อง ", "Explain this in simple terms: "),
    "ideas_prompt": ("ช่วยระดมไอเดียสำหรับ ", "Help me brainstorm ideas for "),
    "prompt": ("พิมพ์ข้อความถึง Fairy…", "Message Fairy…"),
    "send": ("ส่งข้อความ", "Send"),
    "stop": ("หยุดตอบ", "Stop response"),
    "shortcut": (
        "Enter เพื่อส่ง · Shift+Enter เพื่อขึ้นบรรทัดใหม่",
        "Enter to send · Shift+Enter for a new line",
    ),
    "waiting": ("กำลังรอคำตอบจากโมเดล…", "Waiting for the model…"),
    "streaming": ("กำลังรับคำตอบ…", "Receiving the response…"),
    "cancelled": ("หยุดการตอบแล้ว", "Response stopped"),
    "interrupted": ("คำตอบถูกขัดจังหวะ", "Response interrupted"),
    "error": ("ตอบไม่สำเร็จ", "Response failed"),
    "limit": ("ข้อความยาวเกิน 8,000 ตัวอักษร", "Message exceeds 8,000 characters"),
    "you": ("คุณ", "You"),
    "delete": ("ลบบทสนทนา", "Delete conversation"),
    "delete_question": (
        "ลบบทสนทนานี้และข้อความทั้งหมดในเครื่องหรือไม่?",
        "Delete this conversation and its messages from this device?",
    ),
    "cancel": ("ยกเลิก", "Cancel"),
    "save": ("บันทึกและใช้โมเดลนี้", "Save and use this model"),
    "provider": ("ผู้ให้บริการ", "Provider"),
    "endpoint": ("ที่อยู่ API", "API address"),
    "model": ("โมเดล", "Model"),
    "model_hint": ("เลือกจากรายการ หรือพิมพ์รหัสโมเดล", "Choose or enter a model ID"),
    "key": ("API key", "API key"),
    "key_hint": ("เว้นว่างเพื่อใช้คีย์ที่บันทึกไว้", "Leave blank to use the saved key"),
    "clear_key": ("ลบคีย์ที่บันทึกไว้สำหรับที่อยู่นี้", "Remove the saved key for this address"),
    "key_removed": ("ลบคีย์ที่บันทึกไว้แล้ว", "Saved key removed."),
    "fetch": ("เชื่อมต่อและค้นหาโมเดล", "Connect and find models"),
    "fetching": ("กำลังเชื่อมต่อ…", "Connecting…"),
    "fetched": (
        "พบ {count} โมเดล เลือกหรือพิมพ์รหัสโมเดลได้เลย",
        "{count} model(s) found. Choose or enter an ID.",
    ),
    "no_models": ("เชื่อมต่อได้ แต่ไม่มีโมเดลในรายการ", "Connected. This server listed no models."),
    "local_setup": (
        "เปิดเซิร์ฟเวอร์ในแอปโมเดล แล้วกดเชื่อมต่อและค้นหาโมเดล",
        "Start the server in your model app, then connect to find models.",
    ),
    "cloud_setup": (
        "ใช้ API key จากผู้ให้บริการ บัญชีสมาชิกแชตอาจไม่รวมสิทธิ์ API",
        "Use a provider API key. A chat subscription may not include API access.",
    ),
    "compatible_setup": (
        "กรอกที่อยู่ API ที่รองรับ OpenAI เช่น http://127.0.0.1:8080/v1",
        "Enter an OpenAI-compatible API address, such as http://127.0.0.1:8080/v1.",
    ),
    "language": ("ภาษา", "Language"),
    "theme": ("ธีม", "Theme"),
    "dark": ("มืด", "Dark"),
    "light": ("สว่าง", "Light"),
    "allow_title": ("ส่งข้อมูลไปยังผู้ให้บริการออนไลน์", "Send to a cloud provider"),
    "allow_body": (
        "อนุญาตให้ส่งข้อความใหม่และบริบทจากบทสนทนานี้ไปยัง {host} จนกว่าจะปิด Fairy หรือไม่?",
        "Allow Fairy to send messages and context from this conversation to {host} until the app closes?",
    ),
    "allow": ("อนุญาตและส่ง", "Allow and send"),
    "minimize": ("ย่อหน้าต่าง", "Minimize"),
    "maximize": ("ขยายหรือคืนขนาดหน้าต่าง", "Maximize or restore"),
    "close": ("ปิด", "Close"),
    "loading": ("กำลังเปิด Fairy", "Opening Fairy"),
    "already_running": ("Fairy เปิดอยู่แล้ว", "Fairy is already running"),
}

ERRORS = {
    Failure.ENDPOINT: (
        "ตรวจสอบที่อยู่ API โมเดลในเครื่องใช้ loopback ส่วนเซิร์ฟเวอร์ออนไลน์ต้องใช้ HTTPS",
        "Check the API address. Local servers use loopback and cloud servers require HTTPS.",
    ),
    Failure.KEY: (
        "โปรดตรวจสอบ API key หรือการเข้าถึง Windows Credential Manager",
        "Check the API key or access to Windows Credential Manager.",
    ),
    Failure.AUTH: ("ผู้ให้บริการปฏิเสธการเข้าถึง ตรวจสอบ API key", "Access denied. Check the API key."),
    Failure.UNAVAILABLE: (
        "เชื่อมต่อหรือรับคำตอบจากเซิร์ฟเวอร์ไม่ได้ ตรวจสอบว่าเซิร์ฟเวอร์และโมเดลพร้อมใช้งาน",
        "The server could not respond. Check that the server and model are available.",
    ),
    Failure.TIMEOUT: ("เซิร์ฟเวอร์ใช้เวลาตอบนานเกินไป", "The server took too long to respond."),
    Failure.RATE_LIMIT: (
        "ถึงขีดจำกัดของผู้ให้บริการแล้ว ลองอีกครั้งภายหลัง",
        "Provider limit reached. Try again later.",
    ),
    Failure.MODEL: (
        "ตรวจสอบรหัสโมเดลและที่อยู่ API ในหน้าตั้งค่า",
        "Check the model ID and API address in settings.",
    ),
    Failure.PROTOCOL: (
        "เซิร์ฟเวอร์ส่งข้อมูลในรูปแบบที่ไม่รองรับ",
        "The server returned an unsupported format.",
    ),
    Failure.INCOMPLETE: (
        "การเชื่อมต่อสิ้นสุดก่อนรับคำตอบครบ",
        "The connection ended before the response finished.",
    ),
    Failure.EMPTY: ("โมเดลไม่ได้ส่งข้อความกลับมา", "The model returned no text."),
    Failure.STORAGE: ("เปิดหรือบันทึกข้อมูลในเครื่องไม่ได้", "Local data could not be opened or saved."),
}


class Strings:
    def __init__(self, language: str = "th") -> None:
        self.language = language

    def __call__(self, key: str, **values: object) -> str:
        return STRINGS[key][self.language == "en"].format(**values)

    def error(self, failure: Failure) -> str:
        return ERRORS[failure][self.language == "en"]
