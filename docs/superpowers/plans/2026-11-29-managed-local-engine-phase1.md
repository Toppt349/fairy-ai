# Managed Local Engine (ช่วงที่ 1) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** เปิด Fairy → ยืนยันดาวน์โหลด (หรือเลือก GGUF ที่มี) → แชตกับโมเดลในเครื่องได้ โดยไม่ต้องมี LM Studio หรือ Ollama

**Architecture:** `model_files.py` ดูแลแคตตาล็อก ที่เก็บ และการดาวน์โหลด; `local_llm.py` เปิดและปิด `llama-server`; ทั้งสองไม่พึ่ง Qt `ChatProvider` ขอ URL และคีย์จากเอนจินตอนส่งคำขอ หน้าต่างติดตั้งอยู่ใน `local_llm_ui.py`

**Tech Stack:** Python 3.12, PySide6, httpx, stdlib (`zipfile`, `hashlib`, `subprocess`, `unittest`) ไม่เพิ่ม dependency

**Spec:** `docs/superpowers/specs/2026-11-29-managed-local-engine-design.md` (ช่วงที่ 2 คือค้นหา ติดตั้งจาก Hugging Face ลบโมเดล และเปลี่ยนโฟลเดอร์ ไม่อยู่ในแผนนี้)

## Global Constraints

- ห้ามมีรหัสโมเดลในโค้ด Python ค่าทั้งหมดอยู่ใน `fairy/assets/local_engine.json`
- ไม่มีคำขอเครือข่ายก่อนผู้ใช้กด **ดาวน์โหลด**; โหมดเว็บ `offline` ปิดการดาวน์โหลด
- โฮสต์ที่ยอมรับทุกช่วง redirect: `github.com`, `*.githubusercontent.com`, `huggingface.co`, `*.hf.co`; HTTPS เท่านั้น
- ที่เก็บ: `%LOCALAPPDATA%\Fairy AI\engine\b12774-vulkan\`, `%LOCALAPPDATA%\Fairy AI\models\<repo>\<revision>\<file>` ไม่มีไฟล์เข้า checkout
- เอนจินฟังเฉพาะ `127.0.0.1` พอร์ตสุ่ม คีย์ใหม่ทุกครั้งผ่าน env `LLAMA_API_KEY` ไม่อยู่ใน argv, log, ข้อความผิดพลาด หรือฐานข้อมูล
- ไม่เปลี่ยน provider หรือโมเดลที่ผู้ใช้บันทึกไว้ เว้นแต่ผู้ใช้กด; LM Studio, Ollama, คลาวด์ ทำงานเหมือนเดิม
- ข้อความ UI ใส่ `fairy/strings.py` ทั้งไทยและอังกฤษ
- การทดสอบใช้ข้อมูลควบคุม ห้ามดาวน์โหลดจริง การทดสอบจริง (Task 7) ต้องถามผู้ใช้ก่อน
- **งานค้างใน checkout:** `core.py`, `window.py`, `strings.py`, `tool_check.py`, `local_asr.py` และเอกสารหลักมีงานเสียง/Minecraft ที่ยังไม่ commit ก่อนเริ่มรัน `git status` ถ้ายังค้าง ให้ถามผู้ใช้ให้ commit งานนั้นก่อน ห้าม stash, reset หรือ commit งานของคนอื่นรวมไป (Task 1–3 แตะแต่ไฟล์ใหม่และ `pyproject.toml` จึง commit ได้) worktree ใหม่จาก HEAD จะไม่มีงานค้างเหล่านี้

## Review Focus

1. ไฟล์ `.part` ค้างที่ใหญ่เกินหรือเนื้อหาผิด → เริ่มใหม่หรือแจ้ง hash ผิด ไม่ติดวนถาวร (Task 2)
2. กดหยุดระหว่างโหลดโมเดล → ไม่มี `llama-server` ค้าง และส่งครั้งต่อไปได้ (Task 3, 4)
3. เอนจินดับกลางคัน → คำขอต่อไปเปิดใหม่เอง (Task 3)
4. GGUF ของผู้ใช้ถูกย้ายหรือลบ → บอกว่าไม่พบโมเดล ไม่ล้ม (Task 3)
5. เส้นทางมีช่องว่างหรืออักษรไทย → ส่งเข้าเอนจินครบ (Task 3 ตรวจ argv, Task 7 ตรวจจริง)

---

### Task 1: แคตตาล็อกและคลังไฟล์

**Files:** Create `fairy/assets/local_engine.json`, `fairy/model_files.py`, `tests/test_model_files.py`; Modify `pyproject.toml` (package-data เพิ่ม `"assets/*.json"`)

**Interfaces — Produces:**
- `RemoteFile(name: str, url: str, bytes: int, sha256: str)`, `Engine(build: str, variant: str, license: str, file: RemoteFile)`, `Model(repo: str, revision: str, license: str, file: RemoteFile, mmproj: RemoteFile | None)` (frozen dataclasses)
- `Catalog(engine: Engine, models: tuple[Model, ...])`; `load_catalog(path: Path = CATALOG) -> Catalog`
- `Installed(name: str, path: Path, mmproj: Path | None, owned: bool)`; `name` = ชื่อไฟล์ไม่รวม `.gguf` ซ้ำให้ต่อ ` (2)`
- `Library(root: Path | None = None)` ค่าเริ่ม `%LOCALAPPDATA%\Fairy AI` (ไม่มี env ใช้ `Path.home()`)
  - `engine_dir(engine) -> Path`, `engine_exe(engine) -> Path | None` (หา `llama-server.exe` ด้วย `rglob`)
  - `target(model, item) -> Path`
  - `models() -> list[Installed]` (เฉพาะที่ไฟล์ยังอยู่), `find(name) -> Installed | None`
  - `record(model, vision: bool) -> Installed`, `add_existing(path: Path, mmproj: Path | None = None) -> Installed` (หัวไฟล์ไม่ใช่ `b"GGUF"` → `ValueError`)
  - ทะเบียน: `root/models/installed.json` เขียนผ่านไฟล์ชั่วคราวแล้ว `replace`; อ่านไม่ได้ = ว่าง และเก็บไฟล์เสียเป็น `.bad`

- [ ] **Step 1: สร้าง `local_engine.json`** ค่าตามตารางในเอกสารออกแบบ:
  - engine: build `b12774`, variant `vulkan`, license `MIT`, name `llama-b12774-bin-win-vulkan-x64.zip`, url `https://github.com/ggml-org/llama.cpp/releases/download/b12774/llama-b12774-bin-win-vulkan-x64.zip`, bytes `39160850`, sha256 `d29a16265d26ef7598209caaf1a544cbfa6abe2858c24b0ce4ae6bff87a76f22`
  - models[0]: repo `google/gemma-4-E2B-it-qat-q4_0-gguf`, revision `675cff42a74c774d6cb76f76d8eacb49b48c9b93`, license `Apache-2.0`; file `gemma-4-E2B_q4_0-it.gguf` / `3349516256` / `fa401b55b07ee70a54c6dae3903c783a6e65064312529ea57175cb5f8dec6634`; mmproj `gemma-4-E2B-it-mmproj.gguf` / `986833664` / `021059cce659fe7f9170d5599761d7bbaf644b798dab9503aca30dc43e6beb14`; url รูปแบบ `https://huggingface.co/<repo>/resolve/<revision>/<name>`
- [ ] **Step 2: เขียนเทสต์ที่ล้มก่อน**
  - `test_catalog_is_pinned`: ทุก `sha256` ยาว 64 hex, `bytes > 0`, url ขึ้นต้น `https://` และมี `revision` หรือ `build` อยู่ใน url; ผลรวม engine+file == `3388677106`
  - `test_add_existing_keeps_the_file_in_place`: ไฟล์ `GGUF...` ในโฟลเดอร์ `โมเดล ของฉัน` → `find(name).path` เท่าเดิม, `owned is False`, ไฟล์ไม่ถูกคัดลอก
  - `test_rejects_a_file_that_is_not_gguf`: `ValueError`
  - `test_same_name_twice_gets_a_number`, `test_missing_file_is_not_listed`, `test_broken_registry_reads_empty_and_is_kept`
- [ ] **Step 3:** `.\.venv\Scripts\python.exe -m unittest tests.test_model_files -v` → FAIL (`No module named 'fairy.model_files'`)
- [ ] **Step 4: เขียน `model_files.py` ตาม Interfaces**
- [ ] **Step 5:** รันซ้ำ → PASS
- [ ] **Step 6:** commit เฉพาะสี่ไฟล์: `Add the pinned local engine catalogue and model library`

### Task 2: ดาวน์โหลด ตรวจ และแตกไฟล์

**Files:** Modify `fairy/model_files.py`, `tests/test_model_files.py`

**Interfaces — Produces:**
- `DownloadError(Exception)` มี `.code` ∈ `{"space","host","size","hash","network","cancelled","archive"}`
- `download(item: RemoteFile, target: Path, progress: Callable[[int, int], None] | None = None, cancelled: Callable[[], bool] = lambda: False, transport: httpx.BaseTransport | None = None) -> Path`
- `unpack_engine(archive: Path, folder: Path) -> Path` (คืนเส้นทาง exe)
- `missing(library, catalog, vision: bool) -> list[tuple[RemoteFile, Path]]` (zip ของเอนจินเก็บที่ `root/engine/<name>`; ไม่รวมถ้ามี exe แล้ว)
- `install(library, catalog, vision, progress=None, cancelled=..., transport=None, existing: Path | None = None, mmproj: Path | None = None, free=shutil.disk_usage) -> Installed` ถ้ามี `existing` โหลดเฉพาะเอนจินแล้ว `add_existing`; `progress` รับ (ไบต์รวมที่ได้, ไบต์รวมที่ต้อง); ลบ zip หลังแตกสำเร็จ
- `discard_partials(library) -> int`

กติกา `download`: เขียนลง `<target>.part`; มีของเดิมส่ง `Range: bytes=N-`; รับ 206 เฉพาะเมื่อ `Content-Range` เริ่มที่ N มิฉะนั้นเริ่มใหม่ (200 หรือ 416 ก็เริ่มใหม่หนึ่งครั้ง); `.part` ที่ ≥ ขนาดจริงให้ตรวจ hash ก่อน; ตาม redirect เองไม่เกิน 5 ช่วง ตรวจโฮสต์ทุกช่วง; ได้เกินขนาด → `size`; ได้ไม่ครบ → `network` เก็บ `.part`; hash ผิด → ลบ `.part`; `trust_env=False`
ก่อนโหลด `install` ต้องการพื้นที่ว่าง ≥ ไบต์ที่ยังขาด + 500 MB สำหรับแตกไฟล์

- [ ] **Step 1: เทสต์** (ใช้ `httpx.MockTransport` และข้อมูลไม่กี่ไบต์)
  - `test_resumes_with_range`: part 4 ไบต์ → header `bytes=4-`, ผลตรงทั้งไฟล์
  - `test_server_ignoring_range_restarts`
  - `test_cancel_keeps_the_part`: `.code == "cancelled"`, `.part` ยังอยู่, target ไม่มี
  - `test_wrong_hash_is_deleted`: `"hash"`, ไม่มีทั้ง part และ target
  - `test_oversized_stale_part_starts_over` และครั้งที่สองสำเร็จ
  - `test_redirect_outside_the_list_is_refused`: redirect ไป `https://example.com/x` → `"host"` และไม่มีคำขอไปถึง example.com; `http://` ก็ `"host"`
  - `test_no_space_sends_no_request`: `"space"`, transport ไม่ถูกเรียก
  - `test_unsafe_zip_is_refused`: สมาชิก `../evil.exe` หรือเส้นทางสัมบูรณ์ → `"archive"`, ไม่มีโฟลเดอร์ปลายทาง; zip ไม่มี `llama-server.exe` → `"archive"`
  - `test_install_with_own_file_fetches_only_the_engine`
- [ ] **Step 2:** รัน → FAIL
- [ ] **Step 3: เขียนฟังก์ชัน** แตก zip ลงโฟลเดอร์ `<folder>.new` แล้ว `os.replace`
- [ ] **Step 4:** รัน → PASS
- [ ] **Step 5:** commit: `Download the local engine and model with resume and checksums`

### Task 3: ตัวจัดการเอนจิน

**Files:** Create `fairy/local_llm.py`, `tests/test_local_llm.py`

**Interfaces**
- Consumes: `Library`, `Catalog`, `Installed` (Task 1); `ProcessJob` จาก `fairy.local_asr`
- Produces:
  - `EngineError(Exception)` `.code` ∈ `{"engine","model","start","cancelled"}`
  - `Running(url: str, key: str, device: str)`; `url` ลงท้าย `/v1`, `device` = ชื่อการ์ดจอ หรือ `"CPU"`
  - `pick_device(listing: str) -> str | None` คืนรหัสของบรรทัดแรกที่มี `NVIDIA`
  - `server_args(exe: Path, model: Installed, port: int, device: str | None, cpu: bool) -> list[str]`
  - `LocalEngine(library, catalog, spawn=subprocess.Popen, run=subprocess.run, transport=None, job=ProcessJob)`: `ensure(name: str, cancel: threading.Event | None = None) -> Running`, `running(name: str) -> bool`, `status() -> Running | None`, `close() -> None`
  - `shared() -> LocalEngine` (สร้างครั้งเดียว ลงทะเบียน `atexit`)

argv: `-m <path>` [`--mmproj <path>`] `-a <name> --host 127.0.0.1 --port <p> -np 1 -c 12288 --jinja --reasoning off --no-ui --offline --sleep-idle-seconds 600`; มี device → `--device <id>`; cpu → `--device none -ngl 0 --no-mmproj-offload`
env: คัดลอกของเดิม ตัดตัวที่ขึ้นต้น `LLAMA_` ออก แล้วใส่ `LLAMA_API_KEY`
ลำดับ `ensure` (ใต้ `threading.Lock`): โมเดลเดิมและ process ยังอยู่ → คืนค่าเดิม; อื่น ๆ ปิดก่อน; อ่าน `--list-devices`; เปิดแบบการ์ดจอ รอ `GET /health` สำเร็จ (503 = กำลังโหลด) สูงสุด 120 วินาที ตรวจ `cancel` ทุก 0.1 วินาที; ล้มเหลวลอง CPU หนึ่งครั้ง; ยกเลิกหรือล้มทุกกรณีต้อง `close()` Popen ใช้ `CREATE_NO_WINDOW | BELOW_NORMAL_PRIORITY_CLASS`, stdio `DEVNULL`

- [ ] **Step 1: เทสต์** (process, job, run ปลอม)
  - `test_picks_the_nvidia_card`: ข้อความ `"Available devices:\n  Vulkan0: AMD Radeon(TM) Graphics (8151 MiB, 7743 MiB free)\n  Vulkan1: NVIDIA GeForce RTX 3050 Laptop GPU (3962 MiB, 2846 MiB free)\n"` → `"Vulkan1"`; ไม่มี NVIDIA → `None`
  - `test_key_travels_only_in_the_environment`: คีย์อยู่ใน env ไม่อยู่ใน argv; `str(EngineError)` ไม่มีคีย์; `LLAMA_ARG_HOST` ที่ตั้งไว้ไม่ถูกส่งต่อ
  - `test_thai_path_with_spaces_is_one_argument`
  - `test_falls_back_to_cpu_once`: ตัวแรกจบทันที ตัวที่สอง argv มี `--device none`, `device == "CPU"`; ล้มสองตัว → `"start"`
  - `test_cancel_kills_the_process_and_next_call_works`
  - `test_restarts_after_the_engine_dies`, `test_same_model_is_reused`, `test_other_model_closes_the_first`
  - `test_missing_engine_and_missing_model`: `"engine"` / `"model"` (รวมกรณีไฟล์ของผู้ใช้ถูกลบ) และไม่ spawn
- [ ] **Step 2:** `.\.venv\Scripts\python.exe -m unittest tests.test_local_llm -v` → FAIL
- [ ] **Step 3: เขียน `local_llm.py`** ตามรูปแบบ `LocalASR.start`
- [ ] **Step 4:** รัน → PASS
- [ ] **Step 5:** commit: `Run a managed llama-server for local chat`

### Task 4: ผู้ให้บริการ Fairy

**Files:** Modify `fairy/core.py`, `fairy/providers.py`, `fairy/strings.py`, `fairy/settings.py` (`load_profile`), `tests/test_providers.py`

**Interfaces**
- Consumes: `shared()`, `ensure`, `Library.find/models`, `EngineError`
- Produces: `Provider.FAIRY = "Fairy"`; `DEFAULT_ENDPOINTS[Provider.FAIRY] = "http://127.0.0.1"` (บังคับ loopback ใน `Profile.checked`); `Failure.ENGINE`, `Failure.VISION`; `ChatProvider(..., engine=None)` keyword

พฤติกรรม: `models()` คืนชื่อจากคลังโดยไม่เปิดเอนจิน; `stream`/`act` เรียก `await self._ready(messages)` ซึ่งรัน `ensure` ใน `asyncio.to_thread` เมื่อ `CancelledError` ให้ set event แล้วโยนต่อ จากนั้น `client()` ใช้ url และคีย์ที่ได้; `EngineError` `"model"` → `Failure.MODEL`, อื่น → `Failure.ENGINE`; โมเดลไม่มี mmproj → `can_see = False` และคำขอที่มีภาพ → `Failure.VISION` ก่อนเปิดเอนจิน (`agent.py` มีทางลองใหม่แบบข้อความอยู่แล้ว ตรวจว่าจับข้อผิดพลาดนี้); `_effort()` คืน `""`; ใน settings ช่อง endpoint อ่านอย่างเดียว ช่องคีย์ปิด

ข้อความ: ENGINE = `("เปิดโมเดลในเครื่องไม่สำเร็จ ลองปิดโปรแกรมที่กินแรม เช่น LM Studio หรือเกม แล้วลองใหม่", "The local model could not start. Close memory-heavy apps such as LM Studio or games, then try again.")`; VISION = `("โมเดลนี้ยังดูภาพไม่ได้ ต้องเพิ่มไฟล์ดูภาพ (mmproj)", "This model cannot see images. Add its vision (mmproj) file.")`; `fairy_setup` = `("Fairy เปิดโมเดลในเครื่องเอง ติดตั้งโมเดลได้จากปุ่มใช้โมเดลในเครื่อง", "Fairy runs the model on this PC. Install one with the local model button.")`

- [ ] **Step 1: เทสต์** (engine ปลอม + `MockTransport`)
  - `test_fairy_models_do_not_start_the_engine`
  - `test_fairy_stream_uses_the_engine_url_and_key`: host, port, `Authorization` ตรง `Running`; payload ไม่มี `reasoning_effort` แม้ `effort = "high"`
  - `test_stop_while_loading_sets_cancel`: cancel task ระหว่าง `ensure` รออยู่ → event ถูก set
  - `test_engine_errors_become_fairy_errors`, `test_image_without_mmproj_is_refused`
  - `test_fairy_must_be_loopback`: `Profile.checked(Provider.FAIRY, "https://example.com")` → `ENDPOINT`
- [ ] **Step 2:** `.\.venv\Scripts\python.exe -m unittest tests.test_providers -v` → FAIL
- [ ] **Step 3: ลงมือตามพฤติกรรมข้างบน**
- [ ] **Step 4:** รัน `tests.test_providers`, `tests.test_core`, `tests.test_agent` → PASS
- [ ] **Step 5:** commit (ดูข้อจำกัดงานค้าง): `Add the Fairy local provider`

### Task 5: หน้าต่างติดตั้ง

**Files:** Create `fairy/local_llm_ui.py`, `tests/test_local_llm_ui.py`; Modify `fairy/strings.py`

**Interfaces**
- Consumes: `load_catalog`, `Library`, `missing`, `install`, `discard_partials`, `DownloadError`
- Produces: `LocalSetupDialog(main, library=None, installer=install)`; `exec()` สำเร็จเมื่อบันทึก `Profile.checked(Provider.FAIRY, DEFAULT_ENDPOINTS[Provider.FAIRY], installed.name)` แล้ว

หน้าตาใช้ `dialog_header`, `label`, `button` แบบ `ModelBrowser`: ตารางชื่อไฟล์ / ขนาด / แหล่ง / สัญญา, โฟลเดอร์ปลายทาง, พื้นที่ว่าง, ยอดรวม, ช่อง "ดูภาพได้" (ไม่ติ๊ก), ปุ่ม ดาวน์โหลด / ใช้ไฟล์ที่มีอยู่ / ลบไฟล์ค้าง / ยกเลิก, แถบความคืบหน้า งานรันใน `QThread` ยกเลิกด้วย flag และ `done()` รอเธรดจบ "ใช้ไฟล์ที่มีอยู่" เลือก GGUF แล้วถามไฟล์ mmproj (ข้ามได้) ขึ้นข้อความ "ไฟล์ของคุณ ยังไม่ได้ตรวจสอบแหล่งที่มา ใช้ไฟล์จากแหล่งที่เชื่อถือได้เท่านั้น" ถ้าต้องโหลดเอนจินให้แสดงยอด 39 MB และกดยืนยันก่อน ข้อความผิดพลาดหนึ่งข้อความต่อ `DownloadError.code` ทุกคอนโทรลมี accessible name

- [ ] **Step 1: เทสต์** (offscreen, installer ปลอม)
  - `test_opening_and_closing_downloads_nothing`
  - `test_total_shows_before_download`: `3.39 GB`; ติ๊กดูภาพ → `4.38 GB`
  - `test_offline_mode_disables_download` (ใช้ไฟล์ที่มีอยู่ยังได้เมื่อมีเอนจินแล้ว)
  - `test_success_selects_the_fairy_provider`; `test_failure_and_cancel_keep_the_old_provider`
- [ ] **Step 2:** `.\.venv\Scripts\python.exe -m unittest tests.test_local_llm_ui -v` → FAIL
- [ ] **Step 3: เขียนหน้าต่างและข้อความไทย/อังกฤษ**
- [ ] **Step 4:** รัน → PASS
- [ ] **Step 5:** commit: `Ask before installing the local model`

### Task 6: เชื่อมเข้าแอป

**Files:** Modify `fairy/window.py`, `fairy/model_browser.py`, `fairy/tool_check.py`, `fairy/strings.py`, `tests/test_desktop.py`, `tests/test_tool_check.py`

**Interfaces — Consumes:** `LocalSetupDialog`, `shared()`, `Provider.FAIRY`

- หน้าแรก (ใน `hero`) ปุ่ม `ใช้โมเดลในเครื่อง` แสดงเมื่อ profile ยังไม่มีโมเดล หรือคำตอบล่าสุดจากผู้ให้บริการในเครื่องล้มด้วย `UNAVAILABLE`; ปุ่มปิดระหว่างมีคำขอ (`refresh_controls`); กดแล้วเปิด dialog สำเร็จจึง `load_preferences`, `refresh_language`, `refresh_controls` แบบทาง `models`
- `ModelBrowser` มีปุ่มเดียวกันที่ท้ายหน้าต่าง ใช้ได้ทุก provider
- ก่อนเริ่ม `ChatWorker`: provider เป็น FAIRY และ `not shared().running(model)` → แสดง "กำลังโหลดโมเดล" ที่สถานะเดิมของคำตอบ
- `closeEvent`: หลังหยุด worker เรียก `shared().close()`
- `model_check`: FAIRY และไม่มีเอนจินหรือโมเดล → WARN พร้อมวิธีแก้ "กดใช้โมเดลในเครื่อง"; ผ่าน → ต่อท้าย `GPU`/`CPU` จาก `status()` เมื่อเอนจินเปิดอยู่

- [ ] **Step 1: เทสต์** `test_local_button_shows_only_when_needed` (profile มีโมเดล → ซ่อน), `test_closing_the_window_closes_the_engine`, `test_fairy_without_engine_warns` ใน `test_tool_check`
- [ ] **Step 2:** รันเฉพาะเทสต์ใหม่ → FAIL
- [ ] **Step 3: ลงมือ**
- [ ] **Step 4:** `.\.venv\Scripts\python.exe -m unittest discover -s tests -v` และ `.\.venv\Scripts\python.exe -m ruff check .` → ผ่าน บันทึกข้อผิดพลาดเดิมที่ไม่ใช่ของงานนี้แยกไว้
- [ ] **Step 5:** ตรวจหน้าจอจริงที่ 1366×768 และ 1920×1080 ที่ 100% และ 150% (ยังไม่กดดาวน์โหลด)
- [ ] **Step 6:** commit: `Offer the local model inside Fairy`

### Task 7: เอกสารและการตรวจรับจริง

**Files:** Modify `THIRD_PARTY_NOTICES.md`, `README.md`, `ARCHITECTURE.md`, `PROJECT_STATE.md`, `CHANGELOG.md`, `ROADMAP.md`

- [ ] **Step 1:** เปิดอ่านสัญญา Gemma 4 ของ Google และ README ของที่เก็บโมเดล บันทึกลง notices: llama.cpp MIT "Copyright (c) 2023-2026 The ggml authors" + LLVM OpenMP, โมเดลและสัญญา, แก้แถว llama.cpp เดิม ถ้าสัญญาไม่ตรง Apache-2.0 หยุดและถามผู้ใช้
- [ ] **Step 2: ถามผู้ใช้** ก่อนดาวน์โหลดเอนจิน (`llama-b12774-bin-win-vulkan-x64.zip`, 39.2 MB, GitHub)
- [ ] **Step 3: ทดสอบด้วยไฟล์เดิม** `D:\LmStudio\lmstudio-community\gemma-4-E2B-it-GGUF\gemma-4-E2B-it-Q4_K_M.gguf`: คำตอบไทย, ใช้การ์ด NVIDIA จริง, เวลาโหลด, โทเค็นต่อวินาที, สั่งงานหน้าจอหนึ่งครั้ง, ถามด้วยภาพพร้อม mmproj, หยุดระหว่างโหลด, เปิดไมค์พร้อมกัน, ปิดแอปแล้ว `Get-Process llama-server` ไม่มีตัวของ Fairy ค้าง, DLL ของ CPU มีครบและ `--device none` เปิดได้, ตัวเลือกคำสั่งทุกตัวใช้กับ b12774 ได้
- [ ] **Step 4: ถามผู้ใช้อีกครั้ง** ก่อนดาวน์โหลดโมเดลแนะนำ 3.35 GB แล้วลองครั้งแรกจากฐานข้อมูลว่าง (ใช้ `LOCALAPPDATA` ชั่วคราว ไม่แตะบทสนทนาเดิม) รวมโฟลเดอร์ชื่อไทยมีช่องว่าง
- [ ] **Step 5:** อัปเดตเอกสาร แยกผลควบคุมกับผลจริง ระบุสิ่งที่ยังไม่ลอง และงานถัดไป (ช่วงที่ 2) commit: `Record the managed local engine acceptance`
