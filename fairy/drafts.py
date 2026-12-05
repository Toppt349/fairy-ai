"""A message Fairy wrote for the user to send: shown with buttons to copy it or open it in the mail program.

There is deliberately no way to send from here. The model is asked to put the message in a ```draft block with `to:` and
`subject:` lines; this module reads that block and builds the `mailto:` link the user's own mail program opens.
"""

import re
from dataclasses import dataclass
from urllib.parse import quote

BLOCK = re.compile(r"```draft[ \t]*\r?\n(.*?)```", re.S)
ADDRESS = re.compile(r"[\w.%+\-]+@[\w\-]+(?:\.[\w\-]+)*\.\w{2,}")
LINK = re.compile(r"https?://[^\s)>\]\"']+", re.I)
WANTS = re.compile(
    r"(?:ร่าง|เขียน|ช่วยเขียน|แต่ง)\s*(?:อีเมล|อีเมลล์|เมล|จดหมาย|ข้อความ(?:ถึง|ส่ง))"
    r"|\b(?:draft|write|compose)\s+(?:an?\s+)?(?:e-?mail|letter|message)\b",
    re.I,
)
BODY_MAX = 1500  # A longer body does not fit in a mailto link every mail program accepts

INSTRUCTION = (
    "เมื่อผู้ใช้ขอให้ร่างหรือเขียนอีเมลหรือข้อความที่จะส่งให้ใคร ให้เขียนด้วยบล็อก ```draft โดยบรรทัดแรกเป็น to: อีเมลผู้รับ (ถ้าไม่ทราบให้เว้นว่าง) "
    "บรรทัดที่สองเป็น subject: หัวข้อ แล้วเว้นหนึ่งบรรทัดและตามด้วยเนื้อความ ห้ามบอกว่าส่งแล้ว เพราะคุณส่งเองไม่ได้ ผู้ใช้เป็นคนกดส่งเอง"
)


@dataclass(frozen=True)
class Draft:
    to: str
    subject: str
    body: str


def wanted(prompt: str) -> bool:
    return bool(WANTS.search(prompt or ""))


def parse(reply: str) -> Draft | None:
    """The first draft block of a reply, or None."""
    found = BLOCK.search(reply or "")
    if not found:
        return None
    lines = found[1].replace("\r\n", "\n").split("\n")
    fields = {}
    while lines:
        name, colon, value = lines[0].partition(":")
        if not (colon and name.strip().lower() in {"to", "subject"}):
            break
        fields[name.strip().lower()] = value.strip()
        lines.pop(0)
    if fields and lines and not lines[0].strip():
        lines.pop(0)  # The blank line between the headers and the text
    return Draft(fields.get("to", ""), fields.get("subject", ""), "\n".join(lines).strip("\n"))


def recipient_ok(address: str) -> bool:
    return bool(address) and bool(ADDRESS.fullmatch(address)) and "\n" not in address


def warnings(draft: Draft, user_text: str = "") -> list[str]:
    """Things the user should look at before sending: an odd recipient, a link they did not mention."""
    found = []
    if draft.to and not recipient_ok(draft.to):
        found.append("recipient")
    mentioned = {m.lower().rstrip(".,") for m in LINK.findall(user_text)}
    if any(link.lower().rstrip(".,") not in mentioned for link in LINK.findall(draft.body)):
        found.append("link")
    if len(draft.body) > BODY_MAX:
        found.append("long")
    return found


def mailto(draft: Draft) -> str:
    """A mailto: link for the user's mail program. An address that is not a plain address is left out, not passed on."""
    to = draft.to if recipient_ok(draft.to) else ""
    body = draft.body[:BODY_MAX].replace("\r\n", "\n").replace("\n", "\r\n")
    return f"mailto:{quote(to, safe='@')}?subject={quote(draft.subject, safe='')}&body={quote(body, safe='')}"
