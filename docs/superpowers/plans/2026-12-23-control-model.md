# แผน: ผู้ช่วยสดเป็นโหมดคุมจอ พร้อมโมเดลของตัวเอง

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** กดผู้ช่วยสดแล้วเข้าโหมดคุมจอด้วยโมเดลคุมจอ กดปิดแล้วกลับมาโหมดคุยกับโมเดลแชตเดิม

**Architecture:** ใช้โหมด `MainWindow.control_only` (ปุ่ม คุย / คุมจอ) ที่มีอยู่ โมเดลคุมจอเก็บเป็นค่า `control_model` ค่าเดียว และ `self.profile` ถูกเลือกใหม่ทุกครั้งที่สลับโหมด โค้ดส่วนอื่นที่อ่าน `self.profile` จึงไม่ต้องแก้ ไม่เปลี่ยนตารางฐานข้อมูล

**Tech Stack:** Python 3.12, PySide6, unittest

**Spec:** ข้อตกลงในแชตวันที่ 2026-12-23 (ไม่มีเอกสารแยก)

## Approaches

- **เลือก:** ต่อยอด `control_only` เพราะมีการแยกคำสั่งและขออนุญาตครบแล้ว
- **ไม่เลือก:** แอปหรือหน้าต่างแยก เพราะต้องทำไมค์ สิทธิ์ และ Island ซ้ำ
- **ไม่เลือก:** รัน Gemma และ Holo พร้อมกัน เพราะการ์ดจอมี 4 GB

## Global Constraints

- ห้ามเขียนทับโมเดลแชต (`provider` และตาราง `profiles`) เมื่อเลือกโมเดลคุมจอ
- ภาพหน้าจอขึ้นคลาวด์เมื่อผู้ใช้เลือกโมเดลคลาวด์และตอบอนุญาต `agent_cloud_title` แล้วเท่านั้น
- ไม่เปิดสิทธิ์ `desktop_control` ให้เอง ถ้าสิทธิ์ปิดอยู่ ผู้ช่วยสดทำงานในโหมดคุยเหมือนเดิม
- ข้อความบนจอมีไทยและอังกฤษ
- โฟลเดอร์นี้ไม่มี Git ให้สำรองไฟล์ที่จะแก้ไว้ใน scratchpad ก่อน และไม่มีขั้น commit

## Review Focus

1. ลบโมเดลคุมจอที่เลือกไว้ → ใช้ Holo ตัวอื่นที่มี ถ้าไม่มีใช้โมเดลแชต
2. เปิดตั้งค่าหรือหน้าเลือกโมเดลระหว่างคุมจอ → โมเดลแชตไม่ถูกเขียนทับ
3. แก้ตั้งค่าอื่นระหว่างคุมจอ → ไม่เด้งกลับไปโมเดลแชต
4. กดคุยหรือปิดผู้ช่วยสดกลางงาน → งานหยุดและโมเดลกลับ
5. เข้าคุมจอด้วยปุ่มคุมจอก่อนแล้วจึงเปิด/ปิดผู้ช่วยสด → ยังอยู่ในโหมดคุมจอ

---

### Task 1: เลือกโมเดลตามโหมด

**Files:**
- Create: `fairy/control_model.py`
- Modify: `fairy/window.py` (`load_preferences`, `select_input_mode`, `open_settings`), `fairy/model_browser.py` (`choose`)
- Test: `tests/test_control_model.py`

**Interfaces (Produces):**
- `control_model.choices(store, library) -> list[tuple[str, str]]` คืน (ค่า, ชื่อที่แสดง) ของโมเดลในเครื่องที่มีตัวอ่านภาพ และผู้ให้บริการคลาวด์ที่ตั้งโมเดลไว้
- `control_model.resolve(store, library, chat: Profile) -> Profile`
- ค่า `control_model`: `auto` (เริ่มต้น), `same`, `Fairy|<ชื่อโมเดล>`, หรือชื่อผู้ให้บริการคลาวด์

- [ ] เขียนเทสต์ให้ตกก่อน: `auto` เลือก Holo 4B ก่อน 9B; `auto` ที่ไม่มี Holo ได้โมเดลแชต; `same` ได้โมเดลแชต; โมเดลที่ถูกลบตกไปใช้กฎ `auto`; ค่าคลาวด์ได้โปรไฟล์ของผู้ให้บริการนั้น; ค่าที่อ่านไม่ออกไม่ทำให้โปรแกรมล้ม
- [ ] เขียน `control_model.py`
- [ ] `load_preferences` เลือก `self.profile` จากโหมดปัจจุบัน และ `select_input_mode` เลือกใหม่ เรียก `load_local_model()` แล้ว `refresh_controls()`
- [ ] `open_settings` เปิดด้วยผู้ให้บริการของแชตเสมอ ส่วน `ModelBrowser.choose` ระหว่างคุมจอบันทึกลง `control_model`
- [ ] เทสต์หน้าต่างจริง: คุย → คุมจอ → คุย ได้โมเดล A → B → A และ `provider`/`profiles` ในฐานข้อมูลไม่เปลี่ยน
- [ ] รัน `.venv\Scripts\python.exe -m unittest tests.test_control_model tests.test_input_modes` ต้องได้ `OK`

### Task 2: ผู้ช่วยสดเข้าโหมดคุมจอ

**Files:**
- Modify: `fairy/window_tools.py` (`toggle_live_session`), `fairy/window.py` (`select_input_mode`), `fairy/strings.py`
- Test: `tests/test_input_modes.py`, `tests/test_gemini_live.py`, `tests/test_copilot_guide.py`

**Interfaces:**
- Consumes: `select_input_mode(control: bool)` จาก Task 1
- Produces: `toggle_live_session(window, *, start_mic=True, control=None)`; `None` = คุมจอเมื่อเปิดสิทธิ์ไว้, `False` = คุยสด

- [ ] เขียนเทสต์ให้ตกก่อน: เปิดผู้ช่วยสด → `control_only` จริงและใช้โมเดลคุมจอ; ปิด → กลับโหมดที่อยู่ก่อนเปิด; ไม่มีสิทธิ์ `desktop_control` → อยู่โหมดคุย
- [ ] ระหว่างผู้ช่วยสดเปิดอยู่ กด **คุย** = เปลี่ยนเป็นคุยสด ไมค์ยังฟังต่อ (รักษาการคุยเสียงและ Gemini Live เดิม) กด **คุมจอ** = กลับมาคุมจอ
- [ ] แก้เทสต์เดิมที่ถือว่าผู้ช่วยสดเริ่มในโหมดคุย ให้ส่ง `control=False` โดยไม่ลดสิ่งที่ตรวจ
- [ ] ข้อความตอนเปิดบอกชื่อโมเดลที่ใช้คุมจอ
- [ ] รัน `tests.test_input_modes tests.test_gemini_live tests.test_copilot_guide tests.test_duplex tests.test_freefall_brain` ต้องได้ `OK`

### Task 3: ช่องเลือกในหน้าตั้งค่า

**Files:**
- Modify: `fairy/settings.py` (หมวดควบคุม Windows และ `choices`), `fairy/strings.py`
- Test: `tests/test_control_model.py`

- [ ] เทสต์: ช่อง "โมเดลสำหรับคุมจอ" มี อัตโนมัติ (Holo), เหมือนแชต, โมเดลในเครื่อง, คลาวด์ที่ตั้งไว้; เปลี่ยนแล้วบันทึกเฉพาะ `control_model`
- [ ] เพิ่มช่องด้วย `desktop_choice` และคำอธิบายว่าโมเดลคลาวด์จะได้รับภาพหน้าจอ
- [ ] ถ่ายภาพหน้าตั้งค่าด้วย `tools/ui_snapshots.py` แล้วดูว่าไม่ล้นที่ 1366×768

### Task 4: ตรวจรวมและบันทึก

- [ ] วัดเวลาสลับ Gemma → Holo → Gemma กับเครื่องยนต์จริง และดูว่าไม่มี `llama-server` ค้าง
- [ ] รันเทสต์ที่เกี่ยวข้อง 7 โมดูลเดิม รวมกับโมดูลข้างบน และ Ruff ต้องไม่มีข้อผิดพลาดเพิ่มจาก 33 รายการเดิม
- [ ] อัปเดต `PROJECT_STATE.md`, `CHANGELOG.md`, `ROADMAP.md`, `README.md`
- [ ] งานทดสอบจริงถัดไป: ผู้ใช้กดผู้ช่วยสด พูด "เปิด Notepad แล้วพิมพ์สวัสดี" แล้วกดปิด โมเดลต้องกลับเป็น Gemma

## ไม่ทำรอบนี้

- Gemini Live คุมจอแบบเสียงและภาพในเซสชันเดียว (Gemini ในโหมดคุมจอใช้ทาง Freefall ปกติ)
- ใช้สองโมเดลพร้อมกัน, ดาวน์โหลดโมเดลหรือตัวอ่านภาษาไทยเพิ่ม, อัปขึ้น GitHub
