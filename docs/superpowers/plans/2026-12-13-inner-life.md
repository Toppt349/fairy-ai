# Fairy's inner life (artificial person, not a claim of consciousness)

**Goal:** She follows up on what you told her, keeps tastes of her own, and adjusts from yesterday's complaints.

**Design:** `fairy/inner.py` — plain rules, one local file `inner.json`, no extra model call. Its lines join the chat model's instructions only when there is something to say.

- Follow-up: a sentence with a day (พรุ่งนี้, สัปดาห์หน้า, วันศุกร์ ...) and an event (สอบ, สัมภาษณ์, หาหมอ ...) is kept; from that day she asks once. Your words go to an online model only where memories may.
- Tastes: chosen once per install, told only when you ask about her.
- Reflection: "ยาวไป / ไม่เข้าใจ / ตอบผิด" changes how she answers on later days (up to 7).
- Honesty: asked about feelings, she says they are simulated. No guilt.
- Control: Mind window — switch, what she is holding (delete each), tastes, reflection. "Reset feelings" clears it too.

**Not now:** phone chat without full control; her opinions about specific topics; a model writing her diary.

**Test:** `tests/test_inner.py`.
