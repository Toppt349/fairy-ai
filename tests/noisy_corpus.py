"""Real-looking slips in Thai and English requests, with what Fairy should still understand.

Each case is (what the user typed or the microphone heard, expected action, expected target).
The target is checked case-insensitively; None means any target is fine. Cases the old strict
patterns missed are the point: a request with a slip in it should still work.
"""

APPS = (
    ("Notepad", "Microsoft.WindowsNotepad"),
    ("Calculator", "Microsoft.WindowsCalculator"),
    ("Paint", "Microsoft.Paint"),
    ("Google Chrome", "chrome"),
    ("Spotify", "Spotify"),
    ("LINE", "LINE"),
)

CASES = [
    # --- already fine: the strict patterns must keep working ---
    ("เปิดโน้ตแพด", "launch", "Notepad"),
    ("เปิดเครื่องคิดเลข", "launch", "Calculator"),
    ("เปิดโครมให้หน่อย", "launch", "Google Chrome"),
    ("open spotify", "launch", "Spotify"),
    ("สลับไปที่โครม", "switch", "Google Chrome"),
    ("เปิดยูทูป", "website", "YouTube"),
    # --- missing or wrong tone marks and vowels ---
    ("เปดโน้ตแพด", "launch", "Notepad"),
    ("เปิดโนตแพด", "launch", "Notepad"),
    ("เปิดโน๊ตแพ็ด", "launch", "Notepad"),
    ("เปิดเครื่องคิดเลขหน่อยค้าบ", "launch", "Calculator"),
    ("เปิดเครื่องคิดเลขหนอยนะ", "launch", "Calculator"),
    ("เปดเครื่องคิดเลข", "launch", "Calculator"),
    ("เปิดยูทูบ", "website", "YouTube"),
    ("เปดยูทูป", "website", "YouTube"),
    # --- stretched or repeated letters ---
    ("เปิดดดดดโน้ตแพด", "launch", "Notepad"),
    ("เปิดโครมให้หน่อยยยย", "launch", "Google Chrome"),
    ("เปิดโครมหน่อยนะคร้าบบบ", "launch", "Google Chrome"),
    ("openn spotify", "launch", "Spotify"),
    # --- mis-heard or mis-typed letters ---
    ("เปิคโน้ตแพด", "launch", "Notepad"),
    ("เปิดแครคูเลเตอร์", "launch", "Calculator"),
    ("เปิดสปอติฟาย", "launch", "Spotify"),
    ("เปิดสปอตติฟาย", "launch", "Spotify"),
    ("เปิดไลน์ให้หน่อย", "launch", "LINE"),
    ("opne notepad", "launch", "Notepad"),
    ("oepn calculator", "launch", "Calculator"),
    ("lauch chrome", "launch", "Google Chrome"),
    # --- polite and spoken extras ---
    ("แฟรี่เปดเพนท์ให้หน่อยครับ", "launch", "Paint"),
    ("ช่วยเปดสปอติฟายหน่อยค่ะ", "launch", "Spotify"),
    ("ขอเปิดโนตแพดทีนะคะ", "launch", "Notepad"),
]

# Typed in English layout while meaning Thai; the Latin text is produced by the test from this
LAYOUT_CASES = [
    ("เปิดโน้ตแพด", "launch", "Notepad"),
    ("เปิดเครื่องคิดเลข", "launch", "Calculator"),
    ("เปิดโครม", "launch", "Google Chrome"),
    ("เปิดยูทูป", "website", "YouTube"),
]

# Ordinary conversation that must NOT become a command, even with the same verbs and slips
MUST_STAY_CHAT = [
    "วันนี้อากาศดีมากเลย",
    "ช่วยอธิบายเรื่อง API หน่อย",
    "เปลี่ยนโทรศัพท์ดีไหม",
    "เปิดใจรับฟังคนอื่นยังไงดี",
    "เปรียบเทียบ Python กับ Java",
    "ปลาทูตัวนี้สดไหม",
    "how do I open a bank account",
    "I opened my laptop yesterday",
]

# Memory commands with the same kinds of slips
MEMORY_CASES = [
    ("จำไว้ว่าฉันชอบกาแฟดำ", "remember", "ฉันชอบกาแฟดำ"),
    ("จําไว้ว่าฉันชอบกาแฟดำ", "remember", "ฉันชอบกาแฟดำ"),  # decomposed sara am
    ("จำไวว่าฉันชอบกาแฟดำ", "remember", "ฉันชอบกาแฟดำ"),
    ("จําไวฉันแพ้กุ้ง", "remember", "ฉันแพ้กุ้ง"),
    ("จำไว่ว่าฉันนอนดึก", "remember", "ฉันนอนดึก"),
    ("จดไว้ว่าฉันนอนดึกกก", "remember", "ฉันนอนดึก"),
    ("ลืมเรื่องกาแฟดำ", "forget", "กาแฟดำ"),
    ("ลืมเรื่องกาแฟดำหน่อย", "forget", "กาแฟดำ"),
    ("ลืมเรือ่งกุ้ง", "forget", "กุ้ง"),
    ("rember that my cat is Mo", "remember", "my cat is Mo"),
    ("remeber that I work nights", "remember", "I work nights"),
]

# A second set written after the first fixes, to see how well they carry over to new slips.
HELD_OUT = [
    ("เปิดแอปไลน์หน่อยสิ", "launch", "LINE"),
    ("เปิดโน้ตแพดดดดด", "launch", "Notepad"),
    ("เปดโปรแกรมวาดรูปหน่อยครับ", "launch", "Paint"),
    ("open calculater", "launch", "Calculator"),
    ("oen chrome", "launch", "Google Chrome"),
    ("เปิดกูเกิ้ลโครมให้หน่อยค่า", "launch", "Google Chrome"),
    ("สลับไปสปอติฟาย", "switch", "Spotify"),
    ("เปิดสปอติฟายหน่อยนะค้าบ", "launch", "Spotify"),
    ("เปิด chrome ให้หน่อย", "launch", "Google Chrome"),
    ("เปดแอพไลน์", "launch", "LINE"),
    ("ชวยเปิดโนตแพดที", "launch", "Notepad"),
    ("ช่วยเปิดเครื่องคิดเลขหน่อยเถอะ", "launch", "Calculator"),
    ("แฟรี่ๆ เปิดเพนท์ให้หน่อย", "launch", "Paint"),
    ("เปิดไลน์ ให้ที", "launch", "LINE"),
    ("เปิด notepad หน่อย", "launch", "Notepad"),
    ("เปิดดโครม", "launch", "Google Chrome"),
]
HELD_OUT_MEMORY = [
    ("จดจำไว้ว่าฉันชอบชา", "remember", "ฉันชอบชา"),
    ("แฟรี่จำไว้นะว่าฉันนอนไม่หลับ", "remember", "ฉันนอนไม่หลับ"),
    ("ลืมเรื่องรถเก่า", "forget", "รถเก่า"),
    ("forgt about the cat", "forget", "the cat"),
    ("remmeber that I like tea", "remember", "I like tea"),
    ("จำไว้วา ฉันแพ้ถั่ว", "remember", "ฉันแพ้ถั่ว"),
]
HELD_OUT_CHAT = [
    "เป็ดย่างร้านนี้อร่อยไหม",
    "เปิดตัวสินค้าใหม่เมื่อไหร่",
    "run a marathon next week",
    "start learning Python",
    "switch careers advice",
    "launch date of GTA 6",
    "เปิดบริษัทต้องทำยังไง",
    "จำไว้ไม่ได้เลยเรื่องนี้",
    "forgetting names is common",
    "ปิดเทอมนี้ไปเที่ยวไหนดี",
    "ผมชอบกินเป็ดพะโล้",
]
