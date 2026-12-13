from .core import Failure

STRINGS = {
    "desktop_launch_title": ("เปิดโปรแกรมใน Windows", "Open Windows apps"),
    "desktop_launch_enable": (
        "อนุญาตให้เปิดโปรแกรมและเว็บไซต์เมื่อฉันสั่ง",
        "Allow opening apps and websites on request",
    ),
    "desktop_launch_allow": (
        "อนุญาตให้ Fairy เปิด {app} ตอนนี้ และเปิดแอปหรือเว็บไซต์เมื่อคุณสั่งในครั้งถัดไปไหมคะ?",
        "Allow Fairy to open {app} now and open apps or websites on future requests?",
    ),
    "desktop_opened_result": ("เปิด {value} แล้วค่ะ", "Opened {value}."),
    "desktop_agent_need_consent": (
        "ฟังแล้วคุณน่าจะอยากให้ Fairy ทำบนหน้าจอ แต่โมเดลที่ใช้อยู่เป็นแบบออนไลน์ "
        "ซึ่งต้องส่งข้อความบนจอออกไป ถ้าต้องการ ให้พิมพ์ “คุมจอ: {value}” เพื่อยืนยันค่ะ",
        "This sounds like something to do on screen, but the current model is online and would "
        "receive screen text. If you want that, type “คุมจอ: {value}” to confirm.",
    ),
    "desktop_agent_thinking": ("กำลังคิดขั้นต่อไป…", "Planning the next step…"),
    "desktop_agent_done": ("{value}", "{value}"),
    "desktop_agent_ask": ("{value}", "{value}"),
    "island_attention_ask": ("Fairy มีคำถามค่ะ", "Fairy has a question"),
    "island_files": (
        "แนบ {n} ไฟล์: {names} (แตะเพื่อดูรายการ)",
        "{n} attached: {names} (click to list)",
    ),
    "ask_hint": ("เลือกคำตอบ หรือพิมพ์ตอบเองก็ได้", "Pick an answer, or type your own"),
    "ask_other": ("อื่น ๆ…", "Other…"),
    "ask_answered": ("ตอบแล้ว: {answer}", "Answered: {answer}"),
    "desktop_agent_stuck": (
        "Fairy ทำต่อไม่ได้ค่ะ\n\n{value}",
        "Fairy could not continue.\n\n{value}",
    ),
    "desktop_agent_limit": (
        "ทำครบจำนวนขั้นหรือเวลาที่กำหนดแล้วแต่ยังไม่เสร็จค่ะ ลองสั่งเป็นขั้นเล็กลง\n\n{value}",
        "Reached the step or time limit before finishing. Try a smaller request.\n\n{value}",
    ),
    "desktop_agent_risky": (
        "Fairy หยุดก่อนขั้นที่อาจลบข้อมูล ส่งข้อความ จ่ายเงิน หรือกรอกรหัสผ่านค่ะ ขั้นนี้ให้คุณทำเอง\n\n{value}",
        "Fairy stopped before a step that could delete, send, pay or enter a password. Please do this one yourself.\n\n{value}",
    ),
    "desktop_agent_bad_reply": (
        "โมเดลนี้ตอบไม่อยู่ในรูปแบบที่ Fairy อ่านได้ค่ะ ลองใช้โมเดลที่ใหญ่ขึ้น\n\n{value}",
        "This model did not reply in a format Fairy can read. Try a larger model.\n\n{value}",
    ),
    "agent_cloud_title": ("ส่งภาพรวมหน้าจอให้โมเดลออนไลน์", "Share screen text with an online model"),
    "agent_cloud_body": (
        "โหมดควบคุมหน้าจอจะส่งชื่อหน้าต่างและข้อความบนจอของคุณไปที่ {host} ทุกขั้น ยืนยันไหมคะ? "
        "เลือกโมเดลในเครื่องถ้าไม่ต้องการให้ข้อมูลออกจากเครื่อง",
        "Screen control sends window titles and on-screen text to {host} at every step. Continue? "
        "Choose a local model to keep it on this PC.",
    ),
    "desktop_website_result": (
        "ส่งคำสั่งเปิด {value} ในเบราว์เซอร์เริ่มต้นแล้วค่ะ",
        "Asked your default browser to open {value}.",
    ),
    "desktop_play_result": (
        "ส่งคลิป “{value}” ให้เบราว์เซอร์เล่นบน YouTube แล้วค่ะ",
        "Asked your browser to play “{value}” on YouTube.",
    ),
    "desktop_play_search_result": (
        "หาคลิปให้เล่นเองไม่ได้ เลยเปิดหน้าค้นหา “{value}” บน YouTube ไว้ให้ค่ะ",
        "Could not pick a video, so I opened the YouTube search for “{value}”.",
    ),
    "desktop_media_result": (
        "ส่งปุ่มสื่อ {value} ให้ Windows แล้วค่ะ",
        "Sent the {value} media key to Windows.",
    ),
    "desktop_media_none": (
        'ไม่พบเครื่องเล่นชื่อ {value} ที่เปิดอยู่ค่ะ (หรือยังไม่ได้ติดตั้ง pip install -e ".[music]")',
        "No open player named {value} was found (or the music extra is not installed).",
    ),
    "desktop_volume_result": ("ตั้งเสียง {value}% แล้วค่ะ", "Set the volume to {value}%."),
    "desktop_file_path_result": (
        "ไฟล์ที่เลือกอยู่ใน File Explorer: {value}",
        "Selected in File Explorer: {value}",
    ),
    "desktop_volume_none": (
        "ไม่พบเสียงของ {value} ค่ะ ต้องเปิดแอปและให้มีเสียงออกอยู่ (กำลังเล่นเพลง) ก่อน จึงปรับระดับเสียงรายแอปได้",
        "No sound from {value} found. The app must be open and playing audio before its volume can be set.",
    ),
    "desktop_filepath_none": (
        "ไม่พบไฟล์ที่เลือกใน File Explorer ค่ะ เลือกไฟล์ในหน้าต่าง Explorer ก่อน",
        "No file is selected in File Explorer. Select one first.",
    ),
    "desktop_fast_library": (
        'ยังไม่ได้ติดตั้งไลบรารี {value} ค่ะ รัน pip install -e ".[control]"',
        'The {value} library is not installed. Run pip install -e ".[control]".',
    ),
    "desktop_search_result": (
        "เปิดเบราว์เซอร์และค้นหา “{value}” ใน Google แล้วค่ะ",
        "Opened the browser and searched Google for “{value}”.",
    ),
    "desktop_opened_no_search": (
        "เปิด {value} แล้วค่ะ แต่ Fairy ยังค้นหาภายในแอปนี้ให้ไม่ได้",
        "Opened {value}, but Fairy cannot search inside this app yet.",
    ),
    "desktop_app_not_found": (
        "ไม่พบแอปชื่อ “{value}” ในเมนู Start ของเครื่องนี้ค่ะ ลองพูดชื่อตามที่เห็นในเมนู Start",
        "No app named “{value}” is in this PC's Start menu. Try the name shown in Start.",
    ),
    "desktop_app_choices": (
        "มีหลายแอปที่ตรงกับชื่อนี้ค่ะ: {value} บอกชื่อเต็มอีกครั้งได้เลย",
        "Several apps match that name: {value}. Say the full name.",
    ),
    "desktop_launch_unverified": (
        "สั่งเปิด {value} แล้ว แต่ยังไม่เห็นหน้าต่างของแอปภายใน 20 วินาทีค่ะ",
        "Asked Windows to open {value}, but no window appeared within 20 seconds.",
    ),
    "desktop_launch_failed": (
        "Windows เปิด {value} ไม่สำเร็จค่ะ",
        "Windows could not open {value}.",
    ),
    "desktop_app_missing": (
        "Windows-MCP หาโปรแกรมนี้ในเมนู Start ไม่เจอค่ะ",
        "Windows-MCP could not find this app in the Start menu.",
    ),
    "wake_sound": (
        "เล่นเสียงบิ๊บเบา ๆ เมื่อ Fairy ได้ยินชื่อ",
        "Play a soft blip when Fairy hears its name",
    ),
    "reply_sound": (
        "เล่นเสียงเบา ๆ เมื่อ Fairy ตอบเสร็จ",
        "Play a soft sound when Fairy finishes answering",
    ),
    "desktop_pause": ("พักควบคุม", "Pause control"),
    "island_elapsed": ("{seconds} วิ", "{seconds}s"),
    "nav_main": ("คุยกับ Fairy", "Fairy"),
    "settings_short": ("ตั้งค่า", "Settings"),
    "current_place": ("อยู่ที่นี่", "Current"),
    "copy_from": ("คัดลอกข้อความ{owner}", "Copy {owner} message"),
    "message_from": ("ข้อความ{owner}", "{owner} message"),
    "owner_you": ("ของคุณ", "your"),
    "owner_fairy": ("ของ Fairy", "Fairy's"),
    "hardware_note": (
        "ค่าทั้งเครื่องจาก Windows ณ ตอนที่กดรีเฟรช ไม่ได้แยกเฉพาะ Fairy",
        "Whole-machine readings from Windows at the moment you refresh, not Fairy alone.",
    ),
    "cpu_sample": ("วัด 0.35 วินาที", "0.35-second sample"),
    "model_current": ("โมเดลที่ใช้อยู่ตอนนี้", "Model in use"),
    "settings_models": ("โมเดลและผู้ให้บริการ", "Models and providers"),
    "desktop_settings_note": (
        "สิทธิ์เปิดโปรแกรมใช้ได้แม้คุณใช้เครื่องอยู่ การคลิกและพิมพ์ต้องใช้สิทธิ์ควบคุม Windows "
        "ขณะ Fairy ควบคุม ถ้าคุณขยับเมาส์หรือกดคีย์บอร์ด การควบคุมจะกลับมาเป็นของคุณ "
        "หรือกดปุ่มลัดหยุดด้านบนได้ทุกเมื่อ",
        "Opening apps works while you use the computer. Clicking and typing need Windows control. "
        "Moving the mouse or pressing a key hands control back to you, and the stop key above "
        "ends it at any time.",
    ),
    "align_left": ("ซ้ายบน", "Top left"),
    "align_center": ("กลางบน", "Top center"),
    "align_right": ("ขวาบน", "Top right"),
    "nav_work": ("ทำงาน", "Work"),
    "nav_media": ("สื่อและเกม", "Media and games"),
    "nav_system": ("ระบบ", "System"),
    "nav_desktop": ("ควบคุม Windows", "Windows control"),
    "nav_web": ("ค้นเว็บ", "Web research"),
    "nav_voice": ("เสียง", "Voice"),
    "nav_models": ("โมเดล AI", "AI models"),
    "nav_activity": ("กิจกรรม", "Activity"),
    "sidebar_collapse": ("ย่อแถบข้าง", "Collapse sidebar"),
    "sidebar_expand": ("ขยายแถบข้าง", "Expand sidebar"),
    "card_model": ("โมเดลที่ใช้อยู่", "Current model"),
    "state_on": ("เปิดอยู่", "On"),
    "state_off": ("ปิดอยู่", "Off"),
    "state_launch_only": ("เปิดโปรแกรมได้เท่านั้น", "Opening apps only"),
    "ram_used": ("ใช้ {used:.1f} จาก {total:.1f} GiB", "{used:.1f} of {total:.1f} GiB used"),
    "search_allowed": ("อนุญาตส่งคำค้นแล้ว", "Search queries allowed"),
    "search_blocked": ("ยังไม่อนุญาตส่งคำค้น", "Search queries not allowed"),
    "desktop_detail": ("ผ่าน Windows-MCP ในเครื่อง", "Through local Windows-MCP"),
    "greeting": ("สวัสดีค่ะ{title}", "Hello{title}"),
    "conversation_count": ("{count} บทสนทนา", "{count} conversations"),
    "desktop_resume": ("ทำต่อ", "Resume"),
    "desktop_paused": ("พักการควบคุมแล้ว", "Desktop control paused"),
    "desktop_screenshot_result": (
        "จับภาพหน้าจอแล้วค่ะ ภาพแสดงในแชตนี้ระหว่างเปิดแอป",
        "Screenshot captured for this open chat view.",
    ),
    "desktop_resume_check": (
        "หน้าจอเปลี่ยนระหว่างพักค่ะ ตรวจตำแหน่งแล้วส่งคำสั่งใหม่ได้",
        "The screen changed while paused. Check the target and send the command again.",
    ),
    "desktop_cursor": (
        "แสดงเมาส์ AI พร้อมเอฟเฟกต์ตอนคลิก",
        "Show the AI pointer with click effects",
    ),
    "desktop_all_displays": ("ให้ AI ควบคุมได้ทุกจอ", "Let the AI control every display"),
    "display_name": ("จอ {number} · {width}×{height}", "Display {number} · {width}×{height}"),
    "display_primary": ("(จอหลัก)", "(main)"),
    "desktop_agent_no_display": (
        "จอที่เลือกไว้ไม่ได้ต่ออยู่แล้วค่ะ เลือกจอใหม่ในหน้าตั้งค่า",
        "The selected display is not connected. Choose another in Settings.",
    ),
    "desktop_hotkey": ("ปุ่มลัดหยุดควบคุมหน้าจอ", "Key that stops screen control"),
    "desktop_prompt": (
        "ให้ Windows-MCP ถามก่อนเริ่มคุมเครื่องทุกครั้ง (นับถอยหลัง 10 วินาที)",
        "Ask before each control period starts (10 second countdown)",
    ),
    "desktop_consent": (
        "อนุญาตให้ Fairy ควบคุม Windows เมื่อฉันสั่ง",
        "Allow Fairy to control Windows when I ask",
    ),
    "desktop_disabled": (
        "เปิดสิทธิ์ควบคุม Windows ในหน้าตั้งค่าก่อนค่ะ",
        "Enable Windows control in settings first.",
    ),
    "desktop_unsupported": (
        "คำสั่งนี้ยังอยู่นอกขอบเขตการควบคุม Windows ของ Fairy ค่ะ",
        "This action is outside Fairy's Windows control scope.",
    ),
    "desktop_offline_browser": (
        "โหมดออฟไลน์จะไม่เปิดเบราว์เซอร์ค่ะ",
        "Offline mode does not launch browsers.",
    ),
    "desktop_connecting": ("กำลังเชื่อมต่อ Windows…", "Connecting to Windows…"),
    "desktop_ready": (
        "Windows-MCP พร้อมใช้งานค่ะ พบเครื่องมือ {value}",
        "Windows-MCP is ready. Discovered tools: {value}",
    ),
    "desktop_observing": ("กำลังดูหน้าต่าง…", "Inspecting the desktop…"),
    "desktop_wait_idle": (
        "รอให้คุณพักเมาส์และคีย์บอร์ด…",
        "Waiting for your mouse and keyboard to be idle…",
    ),
    "desktop_acting": ("กำลังควบคุม Windows…", "Controlling Windows…"),
    "desktop_verifying": ("กำลังตรวจผลบนหน้าจอ…", "Checking the desktop result…"),
    "desktop_stop": ("หยุดควบคุม", "Stop control"),
    "desktop_missing": (
        "เชื่อมต่อ Windows-MCP ไม่สำเร็จหรือหมดเวลาค่ะ",
        "Windows-MCP did not connect or timed out.",
    ),
    "desktop_takeover": (
        "Windows-MCP รายงานว่าเมาส์และคีย์บอร์ดยังอยู่ในการควบคุมของคุณค่ะ",
        "Windows-MCP reports that keyboard and mouse control belongs to you.",
    ),
    "desktop_mcp_disabled": (
        "ตัวบริการ Windows-MCP ปิดการควบคุมเดสก์ท็อปไว้ค่ะ",
        "Desktop control is disabled in the Windows-MCP service.",
    ),
    "desktop_tool_error": (
        "เครื่องมือ Windows รายงานข้อผิดพลาดค่ะ",
        "The Windows tool reported a failure.",
    ),
    "desktop_control_interrupted": (
        "Windows-MCP หยุดการส่งคีย์หรือเมาส์ระหว่างตรวจสิทธิ์ควบคุมค่ะ ตรวจหน้าต่างเป้าหมายก่อนส่งคำสั่งอีกครั้ง",
        "Windows-MCP interrupted keyboard or mouse control. Check the target window before retrying.",
    ),
    "desktop_unverified": (
        "Fairy ยังตรวจยืนยันผลบนหน้าจอไม่ได้ค่ะ",
        "Fairy could not verify the result on screen.",
    ),
    "desktop_capability": (
        "Windows-MCP รุ่นนี้ไม่รองรับเครื่องมือที่จำเป็นค่ะ",
        "This Windows-MCP version lacks a required capability.",
    ),
    "desktop_target": (
        "ใช้คำสั่งนี้ได้เฉพาะกับเป้าหมายที่ Fairy ยืนยันได้ค่ะ",
        "This action requires a verified target.",
    ),
    "desktop_screen_result": ("หน้าต่างที่กำลังใช้งานคือ {value} ค่ะ", "The active window is {value}."),
    "desktop_window_result": ("ยืนยันว่าเปิดหน้าต่าง {value} อยู่ค่ะ", "Verified that {value} is active."),
    "desktop_size_result": ("เปลี่ยนขนาดหน้าต่าง {value} แล้วค่ะ", "Resized the {value} window."),
    "desktop_type_result": (
        "พิมพ์ข้อความในแท็บใหม่ของ {value} และตรวจพบข้อความแล้วค่ะ",
        "Typed the text into a new {value} tab and verified it.",
    ),
    "desktop_input_result": ("ส่งคำสั่งเมาส์แล้วค่ะ", "Sent the mouse action."),
    "web_settings": ("ค้นข้อมูลออนไลน์", "Web research"),
    "web_auto": ("อัตโนมัติ", "Auto"),
    "web_ask": ("เมื่อฉันสั่งเท่านั้น", "Only when I ask"),
    "web_verify": ("ตรวจสอบคำถามข้อเท็จจริง", "Always verify"),
    "web_deep": ("ค้นเชิงลึก", "Deep research"),
    "web_offline": ("ออฟไลน์", "Offline"),
    "web_consent": (
        "อนุญาตให้ส่งคำถามปัจจุบันไปยังบริการค้นหาออนไลน์",
        "Allow the current question to be sent to online search services",
    ),
    "web_ask_title": ("ค้นหาบนอินเทอร์เน็ตไหมคะ", "Search the web?"),
    "web_ask_body": (
        "คำถามนี้ต้องใช้ข้อมูลจากอินเทอร์เน็ต Fairy จะส่งเฉพาะคำค้นสั้น ๆ (ไม่ส่งไฟล์หรือข้อมูลส่วนตัว) "
        "ไปยังเครื่องมือค้นหา เช่น Bing และ DuckDuckGo แล้วอ่านหน้าเว็บสาธารณะ และเก็บแหล่งที่มาไว้กับคำตอบ "
        "ถ้ากด “ไม่ค้น” Fairy จะตอบจากความรู้ของโมเดลเท่านั้น อนุญาตแล้วปิดทีหลังได้ที่ตั้งค่า > ค้นข้อมูลออนไลน์",
        "This question needs the internet. Fairy sends only a short search query (no files or personal data) to "
        "search engines such as Bing and DuckDuckGo, reads public pages and keeps the sources with the answer. "
        "If you decline, Fairy answers from the model alone. You can turn this off in Settings > Web research.",
    ),
    "web_ask_yes": ("ค้นเลย", "Search"),
    "image_auto": (
        "ส่งภาพที่แนบ ภาพหน้าจอ และภาพจากกล้องให้โมเดลออนไลน์ทันที ไม่ถามทุกครั้ง",
        "Send attached pictures, screen pictures and camera pictures to an online model without asking each time",
    ),
    "web_budget": ("เวลาค้นสูงสุด (วินาที)", "Research time limit (seconds)"),
    "web_classify": ("กำลังพิจารณาว่าต้องค้นหรือไม่…", "Checking whether to research…"),
    "web_search": ("กำลังค้นหาข้อมูล…", "Searching the web…"),
    "web_read": ("กำลังอ่านเว็บไซต์…", "Reading sources…"),
    "web_compare": ("กำลังเปรียบเทียบแหล่งข้อมูล…", "Comparing sources…"),
    "web_ready": ("อ่านแหล่งข้อมูลแล้ว", "Sources retrieved"),
    "web_unavailable": ("ยังยืนยันข้อมูลจากเว็บไม่ได้", "Could not verify online"),
    "web_no_evidence": (
        "ฉันยังยืนยันคำตอบจากแหล่งข้อมูลออนไลน์ไม่ได้ค่ะ ลองระบุชื่อเรื่องหรือส่งลิงก์แหล่งข้อมูลทางการมาให้ตรวจได้",
        "I couldn't verify this with online sources. Try naming the subject more precisely or providing an official link.",
    ),
    "show_sources": (
        "แสดงลิงก์แหล่งข้อมูลใต้คำตอบ (ปิดไว้: คำตอบสั้นไม่มีลิงก์ แต่ยังบันทึกแหล่งไว้กับคำตอบ)",
        "Show source links under answers (off: short answers with no links, sources are still saved with the answer)",
    ),
    "web_sources": ("แหล่งข้อมูลที่อ่าน", "Retrieved sources"),
    "nav_usage": ("การใช้งาน", "Usage"),
    "nav_memory": ("ความจำ", "Memory"),
    "voice_style": ("สไตล์เสียงอ่านคำตอบ", "Reading voice style"),
    "voice_online": ("ใช้เสียงออนไลน์ของ Microsoft (เหมือนคนกว่า)", "Use Microsoft's online voice (more natural)"),
    "voice_online_note": (
        "ข้อความที่ Fairy อ่านจะถูกส่งให้ Microsoft Azure ด้วยคีย์ของคุณ อาจมีค่าใช้จ่ายเมื่อเกินโควตาฟรี ถ้าใช้ไม่ได้จะกลับไปใช้เสียงในเครื่อง",
        "What Fairy reads aloud is sent to Microsoft Azure with your key and may cost money beyond the free quota. If it fails, the voice on this PC is used.",
    ),
    "voice_online_try": ("กดใช้การตั้งค่าก่อนแล้วจึงลองฟังได้", "Apply first, then use Try."),
    "voice_online_region": ("ภูมิภาค Azure", "Azure region"),
    "voice_online_key": ("คีย์ Azure Speech", "Azure Speech key"),
    "voice_online_kept": ("บันทึกคีย์ไว้แล้ว เว้นว่างถ้าไม่เปลี่ยน", "A key is saved. Leave empty to keep it."),
    "voice_online_forget": ("ลบคีย์", "Delete key"),
    "voice_online_missing": (
        "ใส่ภูมิภาค (เช่น southeastasia) และคีย์ให้ครบก่อนครับ",
        "Enter the region (for example southeastasia) and the key first.",
    ),
    "voice_online_failed": (
        "ใช้เสียงออนไลน์ไม่ได้ จึงอ่านด้วยเสียงในเครื่องแทน ตรวจคีย์ ภูมิภาค และอินเทอร์เน็ต",
        "The online voice could not be used, so the voice on this PC read it. Check the key, region and internet.",
    ),
    "voice_speed": ("ความเร็วในการพูด", "Speaking speed"),
    "voice_speed_slowest": ("ช้ามาก (70%)", "Slowest (70%)"),
    "voice_speed_slow": ("ช้า (85%)", "Slow (85%)"),
    "voice_speed_normal": ("ปกติ (100%)", "Normal (100%)"),
    "voice_speed_fast": ("เร็ว (120%)", "Fast (120%)"),
    "voice_speed_fastest": ("เร็วมาก (150%)", "Fastest (150%)"),
    "voice_style_natural": ("ธรรมชาติ", "Natural"),
    "voice_style_calm": ("Fairy สุขุม ใจเย็น", "Fairy: calm and measured"),
    "voice_style_bright": ("สดใส เร็วขึ้นนิด", "Bright and a little quicker"),
    "voice_style_pixel": ("สังเคราะห์: พิกเซล 8 บิต", "Synth: 8-bit pixel"),
    "voice_style_robot": ("สังเคราะห์: หุ่นยนต์", "Synth: robot"),
    "voice_style_tiny": ("สังเคราะห์: ตัวจิ๋วเสียงแหลม", "Synth: tiny and high"),
    "voice_style_deep": ("สังเคราะห์: ทุ้มต่ำ", "Synth: deep and low"),
    "voice_style_blip": ("บี๊บแบบตัวละครเกม (ไม่เป็นคำ)", "Game-character beeps (no words)"),
    "voice_try": ("ลองฟัง", "Listen"),
    "voice_try_words": ("สวัสดีค่ะ หนูชื่อแฟรี่ พร้อมช่วยแล้วนะคะ", "Hello, I am Fairy."),
    "voice_read_all": (
        "โหมดพูด: อ่านทุกคำตอบ แม้พิมพ์ถาม",
        "Speak mode: read every answer, typed ones too",
    ),
    "code_settings": ("เขียนโค้ด", "Coding"),
    "code_folder_label": ("โฟลเดอร์โปรเจกต์", "Project folder"),
    "code_no_folder_set": (
        "ยังไม่ได้เลือก (Fairy จะถามตอนสั่งครั้งแรก)",
        "Not chosen (Fairy asks the first time)",
    ),
    "code_pick_folder": ("เลือกโฟลเดอร์โปรเจกต์…", "Choose the project folder…"),
    "code_how": (
        "สั่งด้วย “โค้ด: …” เช่น “โค้ด: อธิบายว่าไฟล์ window.py ทำอะไร” หรือ “โค้ด: แก้บั๊กให้เทสต์ผ่าน” Fairy อ่านไฟล์ได้เฉพาะในโฟลเดอร์นี้ "
        "ไม่แตะไฟล์ลับ (.env, คีย์, รหัสผ่าน) ไม่ลบไฟล์ และถามก่อนแก้ทุกไฟล์ (เห็นส่วนที่เปลี่ยน) และก่อนรันคำสั่งที่ไม่ใช่เทสต์หรือการตรวจ "
        "ย้อนกลับด้วย “โค้ด: ย้อนกลับ”",
        "Start with “code: …”, for example “code: explain what window.py does” or “code: fix the bug so the tests pass”. Fairy reads only inside this folder, "
        "never touches secret files (.env, keys, passwords), never deletes files, and asks before every file change (showing the diff) and before any "
        "command that is not a test or check. Undo with “code: undo”.",
    ),
    "code_no_folder": (
        "ยังไม่ได้เลือกโฟลเดอร์โปรเจกต์ ลองใหม่และเลือกโฟลเดอร์ หรือเลือกในตั้งค่า > เขียนโค้ด",
        "No project folder chosen. Try again and pick one, or choose it in Settings > Coding.",
    ),
    "code_approve_edit": ("อนุมัติการแก้ไฟล์", "Approve this change"),
    "code_approve_command": ("อนุญาตให้รันคำสั่งนี้ไหม", "Allow this command?"),
    "code_command_in": (
        "คำสั่งที่จะรันในโฟลเดอร์โปรเจกต์ (ไม่ผ่าน shell):",
        "Command to run in the project folder (no shell):",
    ),
    "code_command_warn": (
        "คำสั่งนี้อาจเปลี่ยนไฟล์หรือเครื่อง ตรวจให้ดีก่อนอนุญาต",
        "This command may change files or the PC. Check it carefully before you allow it.",
    ),
    "code_allow": ("อนุญาต", "Allow"),
    "code_deny": ("ไม่อนุญาต", "Don't allow"),
    "code_cloud_title": ("ส่งโค้ดให้โมเดลออนไลน์", "Send code to an online model"),
    "code_cloud_body": (
        "โหมดโค้ดจะส่งเนื้อไฟล์จากโฟลเดอร์ “{folder}” ที่ Fairy อ่านไปที่ {host} ไฟล์ลับ (.env, คีย์) ไม่ถูกอ่านหรือส่ง ถามครั้งเดียวต่อโฟลเดอร์ต่อการเปิดโปรแกรม ถ้าไม่ต้องการ ใช้โมเดลในเครื่องได้",
        "The coding mode sends the contents of the files Fairy reads in “{folder}” to {host}. Secret files (.env, keys) are never read or sent. Asked once per folder per run; a local model keeps everything on this PC.",
    ),
    "code_stuck": ("Fairy ทำต่อไม่ได้ค่ะ\n\n{value}", "Fairy could not continue.\n\n{value}"),
    "code_steps": (
        "ครบจำนวนขั้นที่กำหนดแล้วแต่ยังไม่เสร็จค่ะ ลองสั่งเป็นงานเล็กลง\n\n{value}",
        "Reached the step limit before finishing. Try a smaller task.\n\n{value}",
    ),
    "code_time": (
        "หมดเวลาที่กำหนดแล้วแต่ยังไม่เสร็จค่ะ\n\n{value}",
        "Ran out of time before finishing.\n\n{value}",
    ),
    "code_reply": (
        "โมเดลตอบไม่ตรงรูปแบบหลายครั้ง จึงหยุดค่ะ ลองใช้โมเดลที่ใหญ่ขึ้น\n\n{value}",
        "The model kept answering in the wrong form, so Fairy stopped. Try a larger model.\n\n{value}",
    ),
    "code_folder": ("เปิดโฟลเดอร์โปรเจกต์ไม่ได้ค่ะ: {value}", "Cannot open the project folder: {value}"),
    "code_undone": ("ย้อนกลับแล้วค่ะ: {path}", "Undone: {path}"),
    "code_undo_changed": (
        "ไฟล์ {path} ถูกแก้หลังจากนั้นแล้ว Fairy เลยไม่ย้อนทับให้ค่ะ",
        "{path} was edited since, so Fairy left it alone.",
    ),
    "code_nothing_to_undo": (
        "ไม่มีการแก้ไขที่ย้อนกลับได้ในครั้งนี้ค่ะ",
        "There is no change to undo in this run.",
    ),
    "desktop_code_look": ("กำลังดูโครงสร้างโปรเจกต์…", "Looking at the project…"),
    "desktop_code_read": ("กำลังอ่านไฟล์…", "Reading a file…"),
    "desktop_code_search": ("กำลังค้นในโค้ด…", "Searching the code…"),
    "desktop_code_edit": ("รอคุณอนุมัติการแก้ไฟล์…", "Waiting for your approval of a change…"),
    "desktop_code_ask_command": ("รอคุณอนุญาตให้รันคำสั่ง…", "Waiting for your OK to run a command…"),
    "desktop_code_run": ("กำลังรันคำสั่ง…", "Running a command…"),
    "usage_kind_title": ("ตั้งชื่อแชต", "Naming chats"),
    "usage_kind_code": ("เขียนโค้ด", "Coding"),
    "nav_code": ("เขียนโค้ด", "Code"),
    "nav_bench": ("ทดสอบโมเดล", "Model tests"),
    "nav_minecraft": ("Minecraft", "Minecraft"),
    "nav_vision": ("กล้องและการมองเห็น", "Camera and vision"),
    "nav_teach": ("สิ่งที่ Fairy ถูกสอน", "What Fairy is told"),
    "nav_toolcheck": ("ตรวจเครื่องมือ", "Check the tools"),
    "vision_heading": ("กล้องและการมองเห็น — Fairy Vision", "Camera and vision — Fairy Vision"),
    "usage_kind_deck": ("ทำสไลด์", "Presentations"),
    "deck_cloud_title": (
        "ส่งเนื้อหาสไลด์ให้โมเดลออนไลน์",
        "Send presentation content to an online model",
    ),
    "deck_cloud_body": (
        "การทำสไลด์จะส่งหัวข้อ ข้อมูลที่ค้นเจอ และเนื้อหาของแต่ละสไลด์ไปที่ {host} ถ้าไม่ต้องการ ใช้โมเดลในเครื่องแทนได้",
        "Making a presentation sends the topic, the research found and each slide's content to {host}. A local model keeps it all on this PC.",
    ),
    "deck_started": (
        "กำลังทำสไลด์ อาจใช้เวลาหลายนาที…",
        "Making the presentation; this can take a few minutes…",
    ),
    "desktop_deck_research": ("กำลังค้นข้อมูลสำหรับสไลด์…", "Researching for the presentation…"),
    "desktop_deck_pictures": ("กำลังหาภาพที่ใช้ได้อย่างถูกลิขสิทธิ์…", "Finding freely licensed pictures…"),
    "desktop_deck_plan": ("กำลังวางโครงเรื่องสไลด์…", "Planning the slides…"),
    "desktop_deck_write": ("กำลังเขียนสไลด์", "Writing slide"),
    "desktop_deck_build": ("กำลังออกแบบและสร้างไฟล์…", "Designing and building the file…"),
    "deck_failed": (
        "ทำสไลด์ไม่สำเร็จค่ะ โมเดลอาจตอบไม่ตรงรูปแบบหรือไม่ได้เปิดอยู่ ลองสั่งอีกครั้ง หรือใช้โมเดลที่ใหญ่ขึ้น",
        "Could not make the presentation. The model may have answered in the wrong form or is not running. Try again, or use a larger model.",
    ),
    "deck_install": (
        "ต้องติดตั้งตัวสร้างไฟล์ PowerPoint ก่อนค่ะ พิมพ์ในเทอร์มินัล: pip install -e .[deck]",
        "The PowerPoint writer is not installed. Run in a terminal: pip install -e .[deck]",
    ),
    "deck_cancelled": ("หยุดทำสไลด์แล้วค่ะ", "Stopped making the presentation."),
    "deck_ready": (
        "**{title}** · {n} สไลด์ · ธีม {theme}",
        "**{title}** · {n} slides · theme {theme}",
    ),
    "deck_default_style": (
        "ยังไม่ได้ระบุแนวที่ชอบ จึงใช้ธีม {theme} บอกได้ว่าอยากได้แนวไหน เช่น ทางการ มินิมอล สนุกสดใส ธรรมชาติ หรือเทคโนโลยีมืด",
        "No style was named, so I used the {theme} theme. Say what you prefer: formal, minimal, playful, nature or dark tech.",
    ),
    "deck_sources": (
        "ใช้ข้อมูลจาก {n} แหล่ง ระบุไว้ในสไลด์แหล่งข้อมูล พร้อมลิขสิทธิ์ของภาพและข้อมูล",
        "Used {n} sources, listed on the sources slide with the licences of pictures and data.",
    ),
    "deck_open": ("เปิดไฟล์", "Open"),
    "deck_save": ("บันทึกเป็นไฟล์…", "Save as…"),
    "deck_folder": ("เปิดโฟลเดอร์", "Show folder"),
    "deck_edit_hint": (
        "อยากแก้บอกได้เลย เช่น “เปลี่ยนเป็นธีมมืด” “เพิ่มสไลด์สรุป” “สไลด์ 3 ให้สั้นลง” “เปลี่ยนสไลด์ 4 เป็นตารางเปรียบเทียบ”",
        "Ask for changes, for example “change to the dark theme”, “add a summary slide”, “make slide 3 shorter”.",
    ),
    "deck_missing": (
        "ไม่พบไฟล์สไลด์นี้แล้วค่ะ (ไฟล์ชั่วคราวถูกลบไปแล้ว) ลองสั่งทำใหม่",
        "That presentation file is gone. Ask for it again.",
    ),
    "deck_no_viewer": (
        "เปิดไฟล์ไม่ได้ เครื่องนี้อาจยังไม่มีโปรแกรมเปิด .pptx ลองบันทึกเป็นไฟล์แล้วเปิดในเครื่องอื่น",
        "Could not open it; this PC may have no program for .pptx. Save it and open it elsewhere.",
    ),
    "deck_save_title": ("บันทึกสไลด์เป็นไฟล์ PowerPoint", "Save the presentation as a PowerPoint file"),
    "deck_save_failed": ("บันทึกไฟล์ไม่สำเร็จค่ะ", "Could not save the file."),
    "deck_saved": ("บันทึกแล้ว: {path}", "Saved: {path}"),
    "deck_settings": ("สไลด์นำเสนอ", "Presentations"),
    "deck_theme": ("ธีมเริ่มต้น", "Default theme"),
    "deck_slides": ("จำนวนสไลด์เริ่มต้น", "Default number of slides"),
    "deck_pictures": (
        "ใส่ภาพประกอบที่ใช้ได้อย่างถูกลิขสิทธิ์ (Wikimedia Commons) พร้อมระบุที่มา",
        "Add freely licensed pictures (Wikimedia Commons) with credits",
    ),
    "deck_how": (
        "สั่งในแชตว่า “ทำสไลด์เรื่อง … 8 หน้า สไตล์ทางการ” Fairy จะค้นข้อมูลจากแหล่งที่อนุญาต (เว็บสาธารณะที่ robots.txt ให้อ่าน, Wikipedia, ข้อมูลธนาคารโลก, งานวิจัย OpenAlex) ถ้าเปิดการค้นเว็บไว้ "
        "แล้วเขียนทีละสไลด์ ตัวเลขที่ไม่มีในข้อมูลจะถูกตัดออก ไม่เดา ได้ไฟล์ .pptx ที่แก้ต่อใน PowerPoint ได้ ถ้าไม่รู้หัวข้อ Fairy จะถามก่อน",
        "Say “make a presentation about … 8 slides, formal style”. If web search is on, Fairy researches allowed sources (public pages that robots.txt lets it read, Wikipedia, World Bank data, OpenAlex), "
        "writes slide by slide, drops any number the evidence does not contain, and gives you an editable .pptx. If it does not know the topic it asks first.",
    ),
    "usage_kind_memory": ("เรียนรู้ความจำ", "Learning memories"),
    "memory_category": ("หมวดหมู่", "Category"),
    "memory_auto": (
        "ให้ Fairy เรียนรู้ความจำจากการคุยเอง (คัดกรอง และแจ้งทุกครั้ง)",
        "Let Fairy learn memories from our chats (filtered, and it tells me every time)",
    ),
    "memory_auto_note": (
        "หลังตอบ ถ้าข้อความของคุณบอกอะไรเกี่ยวกับตัวคุณ Fairy จะให้โมเดลคัดเฉพาะเรื่องที่ควรจำระยะยาว (ชื่อ ความชอบ งาน โปรเจกต์ ผู้คนใกล้ตัว เป้าหมาย กิจวัตร นัดหมาย) "
        "ไม่จำรหัสผ่าน สุขภาพ การเงิน เลขประจำตัว ศาสนา การเมือง และไม่จำเรื่องที่มีอยู่แล้ว สูงสุด 3 เรื่องต่อข้อความ กดลบได้ทันทีที่แจ้ง",
        "After a reply, if your message says something about you, the model picks only what is worth keeping long term (name, likes, work, projects, people close to you, goals, routines, dates). "
        "Never passwords, health, money, ID numbers, religion or politics, and nothing already known; at most 3 per message. You can delete it right where it is announced.",
    ),
    "memory_learned_tag": ("เรียนรู้เอง", "learned by Fairy"),
    "memory_used": ("ใช้ไป {n} ครั้ง", "used {n} times"),
    "memory_importance": ("ความสำคัญ {n}/5", "importance {n}/5"),
    "memory_learned": ("จำไว้แล้ว: {text}", "Remembered: {text}"),
    "memory_learned_many": ("จำไว้แล้ว {n} เรื่อง", "Remembered {n} things"),
    "memory_undo": ("ลบ", "Delete"),
    "brain_title": ("สมองความจำ 3 มิติ", "Memory brain in 3D"),
    "brain_hint": (
        "จุดแต่ละจุดคือความจำหนึ่งเรื่อง อยู่ในส่วนของสมองตามหมวด เส้นคือความเชื่อมโยงระหว่างเรื่อง ลากเพื่อหมุน เลื่อนล้อเพื่อซูม คลิกจุดเพื่อดูว่าเชื่อมกับอะไร (ใช้ปุ่มซ้าย/ขวาเลื่อนดูทีละจุดได้) กดหมวดด้านล่างเพื่อกรอง",
        "Each point is one memory, placed in the part of the brain for its category; lines join related memories. Drag to turn, scroll to zoom, click a point to see what it connects to (Left/Right keys step through them). Press a category to filter.",
    ),
    "brain_summary": ("สมองความจำ {n} จุด {m} เส้นเชื่อม", "Memory brain: {n} points, {m} links"),
    "brain_empty": ("ยังไม่มีความจำให้แสดงในสมอง", "No memories to show in the brain yet"),
    "brain_links": ("เชื่อมกับ {n} เรื่อง", "linked to {n}"),
    "usage_kind_companion": ("ชวนคุย", "Companion"),
    "companion_settings": ("ชวนคุย", "Companion"),
    "companion_on": ("ให้ Fairy ชวนคุยเอง", "Let Fairy start a chat by itself"),
    "companion_every": ("ทุก ๆ", "Every"),
    "companion_seconds": ("วินาที", "seconds"),
    "companion_minutes": ("นาที", "minutes"),
    "companion_screen": (
        "ดูหน้าจอบางครั้งเพื่อคุยตามสิ่งที่กำลังทำ",
        "Sometimes look at the screen to talk about what I am doing",
    ),
    "companion_voice": (
        "พูดออกเสียงด้วย (เมื่อเปิดอ่านคำตอบออกเสียงไว้ในตั้งค่าเสียง)",
        "Also say it aloud (when reading replies aloud is on in the voice settings)",
    ),
    "companion_online": (
        "ใช้โมเดลออนไลน์ได้ และส่งภาพหน้าจอให้โมเดลออนไลน์ได้ในโหมดนี้",
        "Allow an online model, and sending the screen picture to it, in this mode",
    ),
    "companion_quiet": (
        "เงียบเมื่อมีแอปเต็มจอ (เกม วิดีโอ นำเสนอ) และตอนที่ฉันไม่อยู่หน้าเครื่อง",
        "Stay quiet when an app is full screen (game, video, slides) and when I am away from the PC",
    ),
    "companion_try": ("ลองชวนคุยตอนนี้ (ตามค่าที่บันทึกไว้)", "Try it now (with the saved settings)"),
    "companion_how": (
        "Fairy จะพูดสั้น ๆ ตามนิสัยตัวละครที่ตั้งไว้ บางครั้งดูหน้าจอเพื่อคุยตามสิ่งที่คุณทำ บางครั้งชวนคุยเรื่องอื่น ภาพหน้าจอใช้กับคำขอครั้งนั้นแล้วทิ้ง ไม่บันทึก "
        "ไม่พูดตอนกำลังตอบ กำลังฟัง หรือคุณกำลังพิมพ์ใน Island ปิดไว้เป็นค่าเริ่มต้น",
        "Fairy says something short in the character you set, sometimes looking at the screen to talk about what you are doing and sometimes chatting about something else. "
        "The screen picture is used for that one request and thrown away. It stays quiet while it is answering, listening, or you are typing in the island. Off by default.",
    ),
    "companion_started": (
        "ลองแล้วค่ะ รอสักครู่ Fairy กำลังคิดว่าจะชวนคุยเรื่องอะไร",
        "Trying. Fairy is thinking of something to say.",
    ),
    "companion_blocked": ("ตอนนี้ยังพูดไม่ได้ค่ะ: {why}", "Cannot speak now: {why}"),
    "settings_live": (
        "สวิตช์ ตัวเลือก และแถบเลื่อนมีผลทันที ช่องที่พิมพ์เองกด “บันทึก”",
        "Switches, lists and sliders apply at once. Press Save for typed fields.",
    ),
    "settings_applied": ("ใช้แล้ว: {what}", "Applied: {what}"),
    "settings_close": ("ปิด", "Close"),
    "holidays_on": ("ฉลองวันพิเศษ (ข้อความ เอฟเฟกต์ และเครื่องหมายที่ตา)", "Celebrate special days (words, effect and a mark on the eye)"),
    "birthday": ("วันเกิดของคุณ", "Your birthday"),
    "date_hint": ("วัน/เดือน เช่น 14/3", "day/month, e.g. 14/3"),
    "date_bad": ("ใส่วันที่แบบ วัน/เดือน และชื่อวันด้วยค่ะ", "Type the date as day/month, and a name"),
    "own_day_date": ("เพิ่มวันของคุณ", "Add your own day"),
    "own_day_name": ("ชื่อวัน", "Name of the day"),
    "own_day_effect": ("เอฟเฟกต์", "Effect"),
    "own_day_add": ("เพิ่มวัน", "Add day"),
    "own_day_preview": ("ดูตัวอย่าง", "Preview"),
    "own_day_remove": ("กดเพื่อลบวันนี้", "Press to remove this day"),
    "effect_confetti": ("กระดาษสี", "Confetti"),
    "effect_hearts": ("หัวใจ", "Hearts"),
    "effect_balloons": ("ลูกโป่ง", "Balloons"),
    "effect_fireworks": ("พลุ", "Fireworks"),
    "effect_snow": ("หิมะ", "Snow"),
    "effect_petals": ("กลีบดอกไม้", "Petals"),
    "effect_jasmine": ("ดอกมะลิ", "Jasmine"),
    "effect_water": ("น้ำ", "Water"),
    "effect_lanterns": ("โคมแดง", "Red lanterns"),
    "effect_krathong": ("กระทง", "Krathong"),
    "effect_bats": ("ค้างคาว", "Bats"),
    "beat_strength": ("ความแรงแท่งเสียง (ซ้ายเบา ขวาแรง)", "Sound bar strength"),
    "music_island": (
        "แสดงแอนิเมชันและชื่อเพลงบน Island ตอนกำลังเล่นเพลง (อ่านชื่อเพลงจาก Windows และฟังเสียงของโปรแกรมที่เล่นเพลงสดๆ เพื่อขยับแท่งเสียง ไม่บันทึกและไม่ส่งออก)",
        "Show an animation and the song title on the island while music plays (reads the title from Windows and listens live to the music player's own sound for the bars; nothing is saved or sent)",
    ),
    "music_lyrics": (
        "แสดงซับเพลงบนหน้าเพลงของ Island (ส่งชื่อเพลง ชื่อศิลปินและความยาวเพลงไปค้นที่บริการ LRCLIB ทางอินเทอร์เน็ต)",
        "Show synced lyrics on the Island music page (sends the song title, artist and length to the LRCLIB service online)",
    ),
    "music_lyrics_none": ("ไม่พบซับของเพลงนี้", "No lyrics found for this song"),
    "page_chat": ("แชท", "Chat"),
    "page_music": ("เพลง", "Music"),
    "music_card": (
        "เด้งกล่องเพลงข้าง Island พร้อมซับแบบคาราโอเกะเมื่อเริ่มเล่นเพลง",
        "Pop up a music box beside the island with karaoke-style lyrics when a song starts",
    ),
    "music_lyrics_offset": (
        "เลื่อนเวลาซับ (ขวา = ซับมาเร็วขึ้น ซ้าย = ช้าลง ครั้งละ 0.05 วินาที)",
        "Lyric timing (right = lyrics come earlier, left = later, 0.05 s a step)",
    ),
    "music_shift": ("เวลาซับ {s} วินาที", "Lyric timing {s} s"),
    "liquid_window": (
        "ลากหน้าต่างแบบเหลวเหมือนน้ำ (หน้าต่างตามเมาส์แบบนุ่มๆ และสั่นเบาๆ ตอนปล่อย แต่จะไม่ดูดขอบจอของ Windows)",
        "Drag windows like water (they trail the pointer softly and wobble a little when let go; Windows edge snapping is not used)",
    ),
    "eye_acts": (
        "ตาของ Fairy มีท่าทางเพิ่ม (หลับเมื่อไม่มีใครใช้ ตื่นเมื่อกลับมา กลิตช์ตอนผิดพลาด ส่ายตามเพลง)",
        "Fairy's eye acts out more (falls asleep when nobody is around, wakes when you return, glitches on an error, sways to music)",
    ),
    "orb": (
        "ให้ตาของ Fairy ลอยไปมาบนหน้าจอ (ลากแล้วปล่อยเพื่อโยนได้ ดับเบิลคลิกเพื่อเปิด Fairy ซ่อนเองเมื่อมีแอปเต็มจอ)",
        "Let Fairy's eye float around the screen (drag and let go to throw it, double-click to open Fairy, hides for full-screen apps)",
    ),
    "eye_sleep_minutes": (
        "ตาหลับเมื่อไม่แตะคอมครบกี่นาที",
        "Minutes without any input before the eye falls asleep",
    ),
    "music_goto_title": ("ไปที่เวลา", "Go to time"),
    "music_goto_label": (
        "พิมพ์เวลาที่จะไป เช่น 1:30 หรือ 90 (วินาที)",
        "Type the time to go to, such as 1:30 or 90 (seconds)",
    ),
    "music_goto_bad": ("อ่านเวลาไม่ออก ลองแบบ 1:30", "Could not read that time; try 1:30"),
    "music_none": ("ยังไม่มีเพลงหรือคลิปที่เล่นอยู่", "Nothing is playing right now"),
    "music_lyrics_off": ("ซับเพลงปิดอยู่ · เปิดได้ในตั้งค่า", "Lyrics are off · turn them on in Settings"),
    "island_q_music": ("เพลงที่กำลังเล่น", "Now playing"),
    "screen_auto": (
        "ให้ Fairy ดูหน้าจอเองเมื่อคำพูดบอกว่าหมายถึงสิ่งบนจอ (เช่น “ตรงนี้แปลว่าอะไร”)",
        "Let Fairy look at the screen by itself when my words mean something on it (for example “what does this say”)",
    ),
    "memory_line_tip": (
        "ความจำที่ Fairy หยิบมาใช้กับคำตอบนี้ แก้หรือลบได้ที่หน้าความจำ",
        "The memories Fairy brought forward for this reply. Edit or delete them on the Memory page.",
    ),
    "folder_started": (
        "เริ่มจัดดัชนีโฟลเดอร์แล้วค่ะ เสร็จแล้วจะบอก (ข้อมูลอยู่ในเครื่องนี้เท่านั้น)",
        "Indexing the folder; I will tell you when it is done (stays on this PC).",
    ),
    "folder_done": ("จัดดัชนีเสร็จแล้วค่ะ", "Index ready"),
    "folder_missing": ("ไม่พบโฟลเดอร์ {path} ค่ะ", "Folder not found: {path}"),
    "folder_none": (
        "ไม่เจอไฟล์ที่ตรงค่ะ (ต้องจัดดัชนีโฟลเดอร์ก่อน และคำค้นต้องยาวอย่างน้อย 3 ตัวอักษร)",
        "No matching file (index a folder first; use at least 3 characters).",
    ),
    "folder_forgotten": ("ลืมดัชนีโฟลเดอร์แล้วค่ะ", "Folder index cleared."),
    "routine_steps": ("ขั้น", "steps"),
    "routine_none": (
        "ยังไม่มีขั้นตอนที่บันทึกไว้ค่ะ ทำงานบนหน้าจอให้เสร็จก่อน แล้วพิมพ์ “บันทึกขั้นตอนเป็น ชื่อ”",
        "No saved routines yet. Finish a screen task, then say “save steps as NAME”.",
    ),
    "routine_nothing": (
        "ไม่มีงานบนหน้าจอที่บันทึกซ้ำได้ค่ะ (ต้องเสร็จสำเร็จ และทุกขั้นระบุชื่อปุ่มหรือแอปได้)",
        "No finished screen task can be saved (every step must name its app or button).",
    ),
    "routine_saved": (
        "บันทึกขั้นตอน “{name}” แล้วค่ะ ({count} ขั้น) สั่งซ้ำได้ด้วย “ทำขั้นตอน {name}”",
        "Saved “{name}” ({count} steps). Repeat it with “run routine {name}”.",
    ),
    "routine_deleted": ("ลบขั้นตอน “{name}” แล้วค่ะ", "Deleted “{name}”."),
    "routine_unknown": ("ไม่พบขั้นตอนชื่อ “{name}” ค่ะ", "No routine named “{name}”."),
    "escalate_try": ("ลองด้วย {model} (ส่งออกนอกเครื่อง)", "Try with {model} (leaves this PC)"),
    "escalate_hint": (
        "แนะนำให้ลองโมเดลที่แรงกว่าเมื่อคำตอบจากโมเดลในเครื่องดูอ่อน (ไม่สลับเอง)",
        "Suggest a stronger model when a local reply looks weak (never switches by itself)",
    ),
    "inline_sources": (
        "แสดงที่มาเป็นลิงก์ตัวเลขในคำตอบจากเว็บ (ตอนพิมพ์จะเห็น [1] ก่อน แล้วเปลี่ยนเป็นลิงก์ตอนจบ)",
        "Show sources as numbered links inside web answers (raw [1] marks show while it types)",
    ),
    "magnet_on": (
        "เปิดแม่เหล็กมือแล้วค่ะ ตอนควบคุมด้วยมือ เคอร์เซอร์จะดึงเข้าหาปุ่ม ไอคอน หรือแถวรายการที่อยู่ใกล้ "
        "(อ่านแค่ชื่อและตำแหน่งในหน้าต่างบนสุด ไม่อ่านช่องรหัสผ่าน ไม่บันทึกและไม่ส่งออก) ปิดได้ด้วย “ปิดแม่เหล็กมือ”",
        "Hand magnet is on. While hand control runs, the cursor settles on a nearby button, icon or list row "
        "(only names and places in the top window are read; no password boxes; nothing saved or sent). Say “turn off hand magnet” to stop.",
    ),
    "magnet_off": ("ปิดแม่เหล็กมือแล้วค่ะ", "Hand magnet is off."),
    "holo_title": ("Fairy · โหมดโฮโลแกรม", "Fairy · hologram mode"),
    "holo_mood": ("อารมณ์: {mood}", "Mood: {mood}"),
    "holo_here": ("อยู่ตรงนี้ค่ะ", "Right here."),
    "holo_nothing": ("ยังไม่เห็นอะไรชัด", "Nothing clear yet"),
    "holo_opened": (
        "เปิดโหมดโฮโลแกรมแล้วค่ะ จีบนิ้วหยิบการ์ดเพื่อย้าย กด Esc เพื่อปิด (ถ้ากล้องปิดอยู่จะถามขออนุญาตก่อน)",
        "Hologram mode is open. Pinch a card to move it, press Esc to close (if the camera is off it asks first).",
    ),
    "holo_win_ask_title": ("ให้ Fairy ดึงหน้าต่างโปรแกรมมาลอย?", "Let Fairy float program windows?"),
    "holo_win_ask_body": (
        "Fairy จะถ่ายภาพเฉพาะหน้าต่างที่คุณเลือกมาแสดงเป็นการ์ดลอย ภาพอยู่ในหน่วยความจำเท่านั้น ไม่บันทึกและไม่ส่งออก "
        "ไม่ถ่ายหน้าต่างของ Fairy เอง หรือหน้าต่างที่ชื่อดูเป็นรหัสผ่าน/บัญชี และจีบนิ้วแตะปุ่มที่มีชื่อบนการ์ดจะกดปุ่มนั้นในโปรแกรมจริง "
        "(ปุ่มที่ดูเสี่ยง เช่น ลบหรือจ่ายเงิน จะไม่กดให้) ไม่ใช้เมาส์จริง",
        "Fairy will take pictures of only the windows you pick and show them as floating cards. Pictures stay in memory, nothing is saved or sent. "
        "Fairy's own windows and windows that look like passwords or accounts are never taken. A pinch-tap on a named button on a card presses it "
        "in the real program (risky buttons such as delete or pay are not pressed). The real mouse is not used.",
    ),
    "holo_win_refused": ("ไม่ได้ดึงหน้าต่าง เพราะยังไม่อนุญาตค่ะ", "No window floated: not allowed."),
    "holo_win_full": (
        "การ์ดหน้าต่างเต็มแล้ว ({n} ใบ) ปิดอันเก่าก่อนนะคะ",
        "Window cards are full ({n}). Close one first.",
    ),
    "holo_win_none": ("ไม่เจอหน้าต่างที่ชื่อ “{what}” ค่ะ", "No window named “{what}” found."),
    "holo_win_nothing": ("ไม่มีหน้าต่างใหม่ให้ดึงมาค่ะ", "No other window to float."),
    "holo_win_added": ("ดึง {title} มาลอยแล้วค่ะ", "Floated {title}."),
    "holo_win_loading": ("กำลังดูหน้าต่าง…", "Looking at the window…"),
    "holo_win_gone": ("หน้าต่างนี้ปิดหรือซ่อนอยู่", "This window is closed or hidden"),
    "holo_press_ok": ("กดให้แล้วค่ะ", "Pressed."),
    "holo_press_none": ("ตรงนี้ไม่มีปุ่มที่มีชื่อให้กดค่ะ", "No named button there to press."),
    "holo_press_risky": (
        "ปุ่มนี้ดูเสี่ยง (ลบ จ่ายเงิน หรือรหัส) ไม่กดให้ ถ้าจะทำ ทำเองในหน้าต่างจริงนะคะ",
        "This button looks risky (delete, pay or a secret), so I did not press it. Do it yourself in the real window.",
    ),
    "holo_press_failed": ("โปรแกรมนั้นไม่ยอมให้กดค่ะ", "That program would not let me press it."),
    "holo_failed": (
        "เปิดโหมดโฮโลแกรมไม่ได้ เพราะกล้องยังไม่เปิดค่ะ",
        "Could not open hologram mode: the camera is not on.",
    ),
    "ar_ask_title": ("ให้ Fairy ชี้บนหน้าจอ?", "Let Fairy point on the screen?"),
    "ar_ask_body": (
        "Fairy จะอ่านชื่อปุ่มและข้อความในหน้าต่างบนสุดของโปรแกรมอื่นในเครื่องนี้ เพื่อวาดวงเรืองแสงชี้ให้ดู "
        "ไม่อ่านช่องรหัสผ่าน ไม่อ่านหน้าต่างของ Fairy เอง ไม่บันทึกและไม่ส่งอะไรออกจากเครื่อง "
        "ปิดได้ทุกเมื่อด้วยคำว่า “ปิดการชี้หน้าจอ”",
        "Fairy will read button names and text in the top window of another program on this PC to draw a glowing ring. "
        "It never reads password boxes or Fairy's own windows, saves nothing and sends nothing off this PC. "
        "Turn it off any time by saying “stop pointing on screen”.",
    ),
    "ar_allow": ("อนุญาต", "Allow"),
    "ar_refused": ("ไม่ได้ชี้ เพราะยังไม่อนุญาตค่ะ", "Not pointed: you did not allow it."),
    "ar_off": ("ปิดการชี้หน้าจอแล้วค่ะ", "Pointing on screen is off."),
    "ar_cleared": ("เลิกชี้แล้วค่ะ", "Highlights cleared."),
    "ar_no_window": (
        "ไม่เห็นหน้าต่างโปรแกรมอื่นให้ชี้ค่ะ เปิดหน้าต่างที่ต้องการให้อยู่บนสุดก่อน",
        "No other program's window to point in. Bring the one you mean to the top first.",
    ),
    "ar_secret": (
        "หน้าต่างบนสุดดูเป็นเรื่องส่วนตัว (รหัสผ่านหรือบัญชี) จึงไม่อ่านค่ะ",
        "The top window looks private (passwords or accounts), so I did not read it.",
    ),
    "ar_none": (
        "ไม่เจอ “{what}” ในหน้าต่าง {title} ค่ะ จึงไม่ชี้มั่ว ลองบอกชื่อที่เห็นบนจอตรง ๆ",
        "I could not find “{what}” in {title}, so I am not guessing. Try the name exactly as shown.",
    ),
    "ar_found": ("ชี้ “{what}” ให้แล้วค่ะ (หายเองใน {n} วินาที)", "Pointing at “{what}” (gone in {n} s)."),
    "ar_found_many": (
        "เจอ {count} จุดที่ตรงกับ “{what}” ชี้ให้ตามเลขค่ะ",
        "Found {count} matches for “{what}”, numbered on screen.",
    ),
    "ar_view_title": ("Fairy AR · มองผ่านกล้อง", "Fairy AR · through the camera"),
    "ar_view_hint": ("พิมพ์สิ่งที่ให้ชี้ เช่น แก้ว, คน, cup", "Type what to point at, e.g. cup, person"),
    "ar_view_opened": (
        "เปิดมุมมอง AR แล้วค่ะ ถ้ากล้องปิดอยู่จะถามขออนุญาตก่อน",
        "AR view is open. If the camera is off it asks your permission first.",
    ),
    "ar_view_point": ("ชี้", "Point"),
    "ar_view_ask": ("ถามว่าเห็นอะไร", "What do you see?"),
    "ar_view_open": ("เปิดกล้อง", "Open camera"),
    "ar_view_closed": (
        "กล้องยังปิดอยู่ กด “เปิดกล้อง” แล้วอนุญาตก่อน (ภาพอยู่ในเครื่อง ไม่ถูกบันทึก)",
        "The camera is off. Press “Open camera” and allow it (the picture stays here and is not saved).",
    ),
    "ar_view_model": (
        "ยังไม่มีโมเดลตรวจจับวัตถุ ดาวน์โหลดได้ที่หน้ากล้อง แล้วกลับมาที่นี่",
        "The object-detection model is missing. Download it on the camera page, then come back.",
    ),
    "ar_view_ready": (
        "ป้ายสีฟ้าคือสิ่งที่กล้องเห็นอย่างมั่นใจ พิมพ์ชื่อแล้วกด “ชี้” (ภาพไม่ถูกบันทึกหรือส่งออก)",
        "Blue tags are what the camera is sure it sees. Type a name and press Point (nothing is saved or sent).",
    ),
    "ar_view_found": ("เห็น {what} อยู่ในภาพ (มั่นใจ {score}%)", "I can see {what} (sure {score}%)"),
    "ar_view_missing": (
        "ตอนนี้ไม่เห็น “{what}” ในภาพ จึงไม่ชี้ ลองขยับกล้องหรือเปลี่ยนคำ",
        "I cannot see “{what}” right now, so I am not pointing. Move the camera or try another word.",
    ),
    "ar_view_thinking": ("กำลังดูภาพ…", "Looking…"),
    "ar_view_guess": ("เดาว่า: {text}", "My guess: {text}"),
    "ar_view_nodesc": ("อธิบายภาพไม่ได้ตอนนี้ค่ะ", "I cannot describe the picture right now."),
    "quick_none": (
        "ยังไม่มีข้อความที่เลือกหรือคัดลอกไว้ค่ะ เลือกข้อความหรือกดคัดลอกก่อน แล้วสั่งอีกครั้ง",
        "No selected or copied text yet. Select or copy some text, then ask again.",
    ),
    "quick_none_notice": ("ไม่มีข้อความที่เลือกไว้ค่ะ", "No text selected"),
    "quick_got": ("ได้ข้อความแล้วค่ะ", "Got the text"),
    "quick_cloud_title": ("ส่งข้อความนี้ให้โมเดลออนไลน์?", "Send this text to the online model?"),
    "quick_cloud_body": (
        "Fairy จะส่งข้อความที่เลือกหรือคัดลอกไว้ไปที่ {host} เพื่อทำตามคำสั่งนี้",
        "Fairy will send the selected or copied text to {host} to do this.",
    ),
    "quick_hotkey": (
        "คีย์ลัดจับข้อความที่เลือกแล้วถาม Fairy",
        "Hotkey: grab the selected text and ask Fairy",
    ),
    "quick_hotkey_off": ("ปิด", "Off"),
    "jobs_none": ("ยังไม่มีงานตั้งเวลาค่ะ", "No scheduled jobs yet."),
    "jobs_cleared": (
        "ลบงานตั้งเวลาทั้งหมดแล้วค่ะ ({count} งาน)",
        "All scheduled jobs removed ({count}).",
    ),
    "draft_copy": ("คัดลอกเนื้อความ", "Copy the text"),
    "draft_open": ("เปิดในโปรแกรมอีเมล", "Open in mail program"),
    "draft_edit": ("แก้ไขในช่องพิมพ์", "Edit in the input box"),
    "draft_warn_recipient": (
        "ผู้รับดูไม่ใช่อีเมลปกติ ตรวจสอบก่อนส่ง (ปุ่มเปิดอีเมลจะไม่ใส่ผู้รับให้)",
        "The recipient does not look like a plain address; check it (the mail button leaves it out).",
    ),
    "draft_warn_link": (
        "ในร่างมีลิงก์ที่คุณไม่ได้พูดถึง ตรวจดูก่อนส่ง",
        "The draft has a link you did not mention; check it before sending.",
    ),
    "draft_warn_long": (
        "ร่างยาวมาก ลิงก์เปิดอีเมลจะตัดเหลือบางส่วน ใช้ปุ่มคัดลอกแทน",
        "The draft is long; the mail link is cut short, so use Copy instead.",
    ),
    "plan_title": ("แผนที่ Fairy จะทำ", "The plan Fairy is about to follow"),
    "plan_preview": (
        "ให้ Fairy แสดงแผนก่อนเริ่มงานหลายขั้นตอนบนหน้าจอ และรอให้ฉันอนุญาต",
        "Show me the plan and wait for my yes before a screen task with several steps",
    ),
    "job_added": ("ตั้งไว้แล้วค่ะ {when}: {text}", "Set: {when}: {text}"),
    "job_refused": ("งานตั้งเวลาควบคุมเครื่องไม่ได้ค่ะ", "Scheduled jobs cannot control the PC"),
    "job_cloud_wait": (
        "งานตั้งเวลา “{text}” รอก่อน เพราะยังไม่ได้อนุญาตให้ส่งแชทไปยังโมเดลออนไลน์นี้",
        "The scheduled job “{text}” is waiting: you have not yet allowed this online model to see chats.",
    ),
    "job_answer_ready": ("มีคำตอบจากงานตั้งเวลา: {text}", "A scheduled job has an answer: {text}"),
    "window_context": (
        "ให้ Fairy รู้ชื่อหน้าต่างที่เปิดอยู่และข้อความที่เลือกไว้ เมื่อฉันถามถึง “อันนี้” (ไม่ถ่ายภาพหน้าจอ)",
        "Let Fairy know the open window's title and the text I selected when I ask about “this” (no screenshot)",
    ),
    "window_context_cloud_title": (
        "ส่งชื่อหน้าต่างให้โมเดลออนไลน์?",
        "Send the window name to the online model?",
    ),
    "window_context_cloud_body": (
        "Fairy จะส่งชื่อหน้าต่างและข้อความที่คุณเลือกไว้ไปที่ {host} เพื่อตอบคำถามนี้",
        "Fairy will send the window title and the text you selected to {host} to answer this.",
    ),
    "screen_translate": (
        "ให้ Fairy แปลข้อความบนหน้าจอทับของเดิมเมื่อฉันสั่ง (เช่น “แปลหน้านี้เป็นไทย”)",
        "Let Fairy translate the text on the screen over the original when I ask (for example “translate this page to Thai”)",
    ),
    "translate_reading": (
        "กำลังอ่านและแปลข้อความบนหน้าจอ…",
        "Reading and translating the text on the screen…",
    ),
    "translate_done": (
        "แปลหน้าจอเป็น{language}แล้ว {n} บรรทัด ใช้แถบด้านบนจอเพื่อดูต้นฉบับหรือปิดคำแปลได้ค่ะ ถ้าหน้าเลื่อนหรือเปลี่ยน ให้ปิดแล้วสั่งใหม่",
        "Translated the screen into {language}: {n} lines. Use the bar at the top of the screen to see the original or close the translation. If the page scrolls or changes, close it and ask again.",
    ),
    "translate_partial": ("(แปลได้ {n} จาก {m} บรรทัด)", "({n} of {m} lines translated)"),
    "translate_nothing": (
        "ไม่พบข้อความที่ต้องแปลบนหน้าจอค่ะ (อาจเป็นภาษาไทยอยู่แล้ว เป็นรูปภาพ หรืออ่านไม่ออก)",
        "I found no text to translate on the screen (it may already be in that language, be an image, or be unreadable).",
    ),
    "translate_ocr_language": (
        "ตัวอ่านข้อความของ Windows ยังไม่มีภาษาต้นทางที่ต้องใช้ค่ะ เพิ่มได้ที่ Settings > Time & language > Language & region (เลือกภาษา แล้วติดตั้ง Optical character recognition)",
        "Windows has no text recogniser for the language to read. Add it in Settings > Time & language > Language & region (choose the language and install Optical character recognition).",
    ),
    "translate_ocr_parts": (
        "ยังไม่ได้ติดตั้งตัวช่วยอ่านข้อความบนจอค่ะ ติดตั้งด้วย pip install -e .[translate]",
        "The screen-text reader is not installed. Install it with pip install -e .[translate]",
    ),
    "translate_model": (
        "แปลไม่สำเร็จค่ะ โมเดลไม่ตอบหรือตอบไม่ตรงรูปแบบ ลองใหม่หรือใช้โมเดลที่ใหญ่ขึ้น",
        "The translation did not work: the model did not answer in the right form. Try again or use a larger model.",
    ),
    "translate_refused": (
        "ไม่ได้แปลหน้าจอ เพราะไม่อนุญาตให้ส่งข้อความบนจอไปยังโมเดลออนไลน์ค่ะ",
        "Not translated: you did not allow the screen text to go to the online model.",
    ),
    "translate_cloud_title": (
        "ส่งข้อความบนหน้าจอให้โมเดลออนไลน์",
        "Send the screen text to an online model",
    ),
    "translate_cloud_body": (
        "การแปลจะอ่านข้อความบนหน้าจอแล้วส่งไปที่ {host} เพื่อแปล ข้อความอาจมีข้อมูลส่วนตัว Fairy จะถามครั้งเดียวต่อการเปิดโปรแกรม ถ้าไม่ต้องการ ใช้โมเดลในเครื่องได้",
        "To translate, the text on the screen is read and sent to {host}. It may contain private things. Fairy asks once per run; a local model keeps it on this PC.",
    ),
    "translate_original": ("ต้นฉบับ", "Original"),
    "translate_close": ("ปิดคำแปล ✕", "Close translation ✕"),
    "usage_kind_translate": ("แปลหน้าจอ", "Screen translation"),
    "look_taking": ("กำลังดูหน้าจอของคุณ…", "Looking at your screen…"),
    "look_done": (
        "ดูหน้าจอแล้วค่ะ ภาพจะถูกลบหลังตอบ",
        "Looked at your screen. The picture is deleted after the answer.",
    ),
    "look_cloud_title": ("ส่งภาพหน้าจอให้โมเดลออนไลน์", "Send a screen picture to an online model"),
    "look_cloud_body": (
        "คำถามนี้หมายถึงสิ่งบนหน้าจอ ให้ Fairy ถ่ายภาพจอแล้วส่งไปที่ {host} พร้อมคำถามไหมคะ? ภาพอาจมีข้อมูลส่วนตัวที่เห็นอยู่บนจอ Fairy จะถามครั้งเดียวต่อการเปิดโปรแกรม ถ้าไม่ต้องการ Fairy จะตอบโดยไม่ดูจอ",
        "This question seems to be about what is on your screen. Take a picture and send it to {host} with the question? It may show private things on the screen. Fairy asks once per run; if you decline, it answers without looking.",
    ),
    "screen_name": ("หน้าจอ {time}", "Screen {time}"),
    "screen_ready": (
        "ถ่ายภาพหน้าจอแล้วค่ะ พิมพ์คำถามได้เลย (ถ้าไม่พิมพ์ จะให้ช่วยอธิบายสิ่งที่เห็น)",
        "Screen captured. Type your question (with none, Fairy explains what it sees).",
    ),
    "screen_default": (
        "ดูหน้าจอนี้ แล้วอธิบายสิ่งที่เห็นและช่วยในสิ่งที่น่าจะต้องการ",
        "Look at this screen, explain what you see and help with what I most likely need.",
    ),
    "screen_blind": (
        "โมเดลนี้มองภาพไม่ได้ จึงตอบเรื่องหน้าจอไม่ได้ค่ะ เลือกโมเดลที่รองรับภาพในหน้า “โมเดล AI”",
        "This model cannot see pictures, so it cannot answer about the screen. Pick a model with vision on the AI models page.",
    ),
    "screen_failed": ("ถ่ายภาพหน้าจอไม่สำเร็จค่ะ", "Could not capture the screen."),
    "screen_ask_tip": ("ถามจากหน้าจอ ({combo})", "Ask about the screen ({combo})"),
    "screen_hotkey": ("คีย์ลัดถามจากหน้าจอ", "Ask-about-screen key"),
    "screen_hotkey_off": ("ปิด", "Off"),
    "memory_title": ("ความจำของ Fairy", "Fairy's memory"),
    "memory_count": ("จำไว้ {n} เรื่อง", "{n} things remembered"),
    "memory_how": (
        "บอกในแชตว่า “จำไว้ว่า …” ก็ได้ พิมพ์เพิ่มตรงนี้ หรือให้ Fairy เรียนรู้จากการคุยเอง (ถ้าเปิดไว้) โดยจะแจ้งทุกครั้งที่จำ และไม่จำรหัสผ่าน ข้อมูลลับ สุขภาพ หรือการเงิน",
        "Say “remember that …” in the chat, type it here, or let Fairy learn from your chats (if on). It tells you every time it remembers something, and never keeps passwords, secrets, health or money details.",
    ),
    "memory_placeholder": ("เช่น ฉันชอบกาแฟดำไม่ใส่น้ำตาล", "For example: I take my coffee black"),
    "memory_keep": ("จำไว้", "Remember"),
    "memory_use": ("ให้ Fairy ใช้ความจำตอนตอบ", "Let Fairy use its memory when it answers"),
    "memory_online": ("ใช้ความจำกับโมเดลออนไลน์ด้วย", "Also use memory with online models"),
    "memory_online_note": (
        "ปิดไว้เป็นค่าเริ่มต้น เมื่อเปิด ความจำที่เกี่ยวกับคำถามจะถูกส่งไปกับข้อความถึงผู้ให้บริการออนไลน์ โมเดลในเครื่องใช้ได้เสมอ",
        "Off by default. When on, the memories that fit your question are sent to the online provider with your message. Local models always use them.",
    ),
    "memory_settings": ("ตั้งค่าความจำ", "Memory settings"),
    "home_status": ("สถานะเครื่องมือ", "Tool status"),
    "home_more": ("เพิ่มเติม", "More"),
    "settings_group_ai": ("AI", "AI"),
    "settings_group_devices": ("อุปกรณ์", "Devices"),
    "settings_group_fairy": ("Fairy", "Fairy"),
    "sounds": ("เสียงเอฟเฟกต์", "Sound effects"),
    "sounds_on": ("เปิดเสียงเอฟเฟกต์ทั้งหมด", "Sound effects on"),
    "sound_volume": ("ความดัง", "Volume"),
    "sound_buttons": ("เสียงปุ่ม สวิตช์ และเมนู", "Buttons, switches and menus"),
    "sound_island": ("เสียง Island การส่งข้อความ และแจ้งเตือน", "Island, sending and notices"),
    "sound_opening": ("เสียงตอนเปิดและปิดโปรแกรม", "Opening and quitting"),
    "sound_each": ("ปรับทีละเสียง", "Adjust each sound"),
    "sound_each_note": ("ซ้าย: ความดัง (0 = ปิด) · ขวา: เสียงต่ำ–สูง", "Left: volume (0 = off) · Right: low to high"),
    "sound_pitch": ("ระดับเสียงต่ำ–สูง", "Pitch"),
    "sound_tap": ("กดปุ่ม", "Button"),
    "sound_on": ("เปิดสวิตช์", "Switch on"),
    "sound_off": ("ปิดสวิตช์", "Switch off"),
    "sound_select": ("เลือกรายการ", "Choose an item"),
    "sound_tick": ("เลื่อนแถบ", "Slider"),
    "sound_menu": ("เปิดเมนู", "Menu"),
    "sound_open": ("Island ขยาย", "Island opens"),
    "sound_close": ("Island หุบ", "Island closes"),
    "sound_send": ("ส่งข้อความ", "Message sent"),
    "sound_notice": ("ข้อความแจ้ง", "Notice"),
    "sound_alert": ("รอให้คุณตอบ", "Fairy needs you"),
    "sound_error": ("เกิดข้อผิดพลาด", "Error"),
    "sound_drop": ("วางไฟล์", "File dropped"),
    "sound_reply": ("ตอบเสร็จ", "Answer ready"),
    "sound_wake": ("ได้ยินชื่อ Fairy", "Fairy hears its name"),
    "sound_rise": ("เปิดโปรแกรม: ลูกตาลอยขึ้น", "Opening: the eye rises"),
    "sound_leap": ("เปิดโปรแกรม: พุ่งตัว", "Opening: the leap"),
    "sound_hit": ("เปิดโปรแกรม: ชน Island", "Opening: the hit"),
    "sound_land": ("เปิดโปรแกรม: ลงล็อก", "Opening: the landing"),
    "sound_burst": ("ปิดโปรแกรม: พลุ", "Quit: the firework"),
    "updates": ("อัปเดต", "Updates"),
    "update_version": ("เวอร์ชันที่ใช้อยู่ {version}", "Installed version {version}"),
    "update_auto": (
        "ตรวจหาเวอร์ชันใหม่บน GitHub ตอนเปิดโปรแกรม",
        "Look for a new version on GitHub at start",
    ),
    "update_check": ("ตรวจสอบการอัปเดต", "Check for updates"),
    "update_checking": ("กำลังตรวจสอบ…", "Checking…"),
    "update_none": ("เป็นเวอร์ชันล่าสุดแล้ว", "This is the latest version"),
    "update_found": ("มีเวอร์ชันใหม่ {version}", "Version {version} is available"),
    "update_install": ("ดาวน์โหลดและติดตั้ง {version}", "Download and install {version}"),
    "update_loading": (
        "กำลังดาวน์โหลด… เสร็จแล้ว Fairy จะปิดและเปิดใหม่เอง",
        "Downloading… Fairy then closes and opens again",
    ),
    "update_failed": (
        "ตรวจสอบหรือดาวน์โหลดไม่สำเร็จ ลองใหม่อีกครั้ง",
        "The check or download failed. Please try again",
    ),
    "update_source": (
        "รันจากโฟลเดอร์โค้ดอยู่ ใช้ git pull เพื่ออัปเดต",
        "Running from the source folder: update it with git pull",
    ),
    "memory_list": ("สิ่งที่จำไว้", "What Fairy remembers"),
    "memory_search": ("ค้นหาในความจำ", "Search memories"),
    "memory_edit": ("แก้ไข", "Edit"),
    "memory_delete": ("ลบ", "Delete"),
    "memory_saved_on": ("บันทึกเมื่อ {date}", "Saved {date}"),
    "memory_recall_none": (
        "ยังไม่พบเรื่องนี้ในความจำที่บันทึกไว้ค่ะ",
        "I couldn't find a saved memory for this.",
    ),
    "memory_recall_found": (
        "ที่ Fairy บันทึกไว้มีดังนี้ค่ะ\n\n{lines}",
        "Here's what Fairy has saved.\n\n{lines}",
    ),
    "memory_empty": (
        "ยังไม่มีอะไรในความจำ ลองบอกว่า “จำไว้ว่าฉันชอบกาแฟดำ”",
        "Nothing here yet. Try saying “remember that I take my coffee black”.",
    ),
    "memory_no_match": ("ไม่พบความจำที่ตรงกับคำค้น", "No memory matches that search"),
    "memory_private": (
        "ความจำเก็บในเครื่องนี้เท่านั้น ลบหรือแก้ได้ทุกเมื่อ",
        "Memories stay on this PC only. You can edit or delete them any time.",
    ),
    "memory_clear": ("ลบความจำทั้งหมด", "Delete all memories"),
    "memory_clear_title": ("ลบความจำทั้งหมด", "Delete all memories"),
    "memory_clear_body": (
        "จะลบทุกเรื่องที่ Fairy จำไว้ ย้อนกลับไม่ได้ ข้อความแชตไม่ถูกลบ",
        "This deletes everything Fairy remembers and cannot be undone. Your chats are not deleted.",
    ),
    "memory_saved": (
        "จำไว้แล้วค่ะ: {text}\nดู แก้ หรือลบได้ในหน้า “ความจำ”",
        "Remembered: {text}\nYou can see, edit or delete it on the Memory page.",
    ),
    "memory_exists": ("เรื่องนี้จำไว้อยู่แล้วค่ะ: {text}", "I already remember that: {text}"),
    "memory_full": (
        "ความจำเต็มแล้วค่ะ (200 เรื่อง) ลบบางเรื่องในหน้า “ความจำ” ก่อนนะคะ",
        "Memory is full (200 items). Delete some on the Memory page first.",
    ),
    "memory_secret": (
        "Fairy ไม่เก็บรหัสผ่าน รหัสลับ หรือเลขบัตรไว้ในความจำค่ะ เก็บไว้ในตัวจัดการรหัสผ่านจะปลอดภัยกว่า",
        "Fairy does not keep passwords, secret codes or card numbers in memory. A password manager is safer.",
    ),
    "memory_forgot": ("ลืมแล้วค่ะ: {text}", "Forgotten: {text}"),
    "memory_none": (
        "ไม่พบความจำที่ตรงกับ “{text}” ค่ะ ดูทั้งหมดได้ในหน้า “ความจำ”",
        "I found no memory matching “{text}”. See them all on the Memory page.",
    ),
    "memory_many": (
        "มี {n} เรื่องที่ตรงกัน ยังไม่ได้ลบอะไร:\n{lines}\nเปิดหน้า “ความจำ” เพื่อเลือกลบ หรือบอกให้ชัดขึ้นค่ะ",
        "{n} memories match, so nothing was deleted:\n{lines}\nOpen the Memory page to pick one, or be more specific.",
    ),
    "alias_saved": (
        "รับทราบค่ะ ต่อไปเมื่อคุณพูดหรือพิมพ์ว่า “{heard}” Fairy จะเข้าใจว่า “{meant}” ดูหรือลบได้ในหน้า “ความจำ”",
        "Got it. From now on, when you say or type “{heard}”, Fairy will read it as “{meant}”. See or delete it on the Memory page.",
    ),
    "alias_updated": (
        "แก้แล้วค่ะ “{heard}” จะเข้าใจว่า “{meant}”",
        "Updated: “{heard}” will now be read as “{meant}”.",
    ),
    "alias_full": (
        "สอนคำได้ไม่เกิน 100 คำค่ะ ลบบางคำในหน้า “ความจำ” ก่อนนะคะ",
        "You can teach up to 100 words. Delete some on the Memory page first.",
    ),
    "alias_title": ("คำที่สอน Fairy ไว้", "Words you taught Fairy"),
    "alias_note": (
        "ใช้คำที่สอนเป็นชื่อเรียกแอปหรือคำสั่งสั้น ๆ ได้ในแชต Island และเสียง "
        "โมเดลในเครื่องจะเห็นเฉพาะความหมายที่เกี่ยวข้องกับข้อความปัจจุบัน "
        "สอนในแชตได้ เช่น “เวลาฉันพูดว่า โครม หมายถึง Google Chrome”",
        "Teach an app name or shortcut for chat, Island, and voice. "
        "Local models get only definitions relevant to the current message. "
        "For example, say “when I say chrome I mean Google Chrome”.",
    ),
    "alias_heard": ("เมื่อฉันพูดว่า …", "When I say …"),
    "alias_meant": ("ให้เข้าใจว่า …", "read it as …"),
    "alias_add": ("สอน", "Teach"),
    "alias_empty": ("ยังไม่ได้สอนคำไหนเลย", "No words taught yet"),
    "memory_off": (
        "ความจำปิดอยู่ค่ะ เปิดได้ในหน้า “ความจำ”",
        "Memory is switched off. Turn it on on the Memory page.",
    ),
    "usage_line": ("เข้า {i} · ออก {o} · {s} วินาที", "in {i} · out {o} · {s} s"),
    "usage_estimated": ("(ประมาณ)", "(estimated)"),
    "usage_line_tip": (
        "จำนวนโทเค็นของคำตอบนี้ รวมทุกครั้งที่ Fairy เรียกโมเดล",
        "Tokens for this reply, adding up every time Fairy called the model",
    ),
    "usage_today": ("วันนี้", "Today"),
    "usage_7": ("7 วัน", "7 days"),
    "usage_30": ("30 วัน", "30 days"),
    "usage_total": ("โทเค็นรวมทุกโมเดล", "Tokens, all models"),
    "usage_in": ("ส่งเข้า", "In"),
    "usage_out": ("ตอบออก", "Out"),
    "usage_detail": (
        "ส่งเข้า {i} · ตอบออก {o} · {n} ครั้ง · ใช้เวลารวม {s}",
        "In {i} · out {o} · {n} requests · {s} in total",
    ),
    "usage_min": ("นาที", "min"),
    "usage_sec": ("วินาที", "s"),
    "usage_none_yet": ("ยังไม่มีการใช้โมเดลในช่วงนี้", "No model use in this period yet"),
    "usage_vs_yesterday": ("จากเมื่อวาน", "vs yesterday"),
    "usage_vs_before": ("จากช่วงก่อนหน้า", "vs the period before"),
    "usage_by_hour": ("รายชั่วโมงของวันนี้", "Today, by hour"),
    "usage_by_day": ("รายวัน", "By day"),
    "usage_by_model": ("แยกตามโมเดล", "By model"),
    "usage_by_kind": ("แยกตามงาน", "By kind of work"),
    "usage_kind_chat": ("แชต", "Chat"),
    "usage_kind_files": ("สรุปไฟล์", "File summaries"),
    "usage_kind_control": ("คุมจอ", "Screen control"),
    "usage_kind_search": ("ค้นเว็บ", "Web search"),
    "usage_kind_other": ("อื่น ๆ", "Other"),
    "usage_tip_hour": ("{h}:00 · เข้า {i} · ออก {o}", "{h}:00 · in {i} · out {o}"),
    "usage_tip_day": ("{d} · เข้า {i} · ออก {o}", "{d} · in {i} · out {o}"),
    "usage_empty_title": ("ยังไม่มีข้อมูลการใช้งาน", "No usage yet"),
    "usage_empty_body": (
        "คุยกับ Fairy สักครั้ง แล้วจำนวนโทเค็นจะมาแสดงที่นี่",
        "Talk to Fairy once and the token counts will appear here",
    ),
    "usage_note": (
        "{p}% เป็นตัวเลขจริงจากโมเดล ส่วนที่เหลือเป็นค่าประมาณ · เก็บเฉพาะตัวเลข ไม่เก็บข้อความ",
        "{p}% are the model's own counts, the rest are estimates · only numbers are kept, never text",
    ),
    "usage_private": (
        "เก็บเฉพาะตัวเลข ไม่เก็บข้อความ",
        "Only numbers are kept, never your text",
    ),
    "usage_show_line": ("แสดงจำนวนโทเค็นใต้คำตอบ", "Show tokens under each reply"),
    "usage_clear": ("ล้างสถิติ", "Clear statistics"),
    "usage_clear_title": ("ล้างสถิติการใช้งาน", "Clear usage statistics"),
    "usage_clear_body": (
        "จะลบตัวเลขโทเค็นทั้งหมดที่เก็บไว้ ข้อความแชตของคุณไม่ถูกลบ ย้อนกลับไม่ได้",
        "This removes every stored token count. Your chats are not deleted. It cannot be undone.",
    ),
    "web_published": ("เผยแพร่", "Published"),
    "web_updated": ("อัปเดต", "Updated"),
    "web_local_only": ("โหมดออฟไลน์ต้องใช้โมเดลในเครื่อง", "Offline mode requires a local model"),
    "web_stop": ("หยุดค้น", "Stop research"),
    "voice_output_only": ("กำลังอ่าน · ไมค์ปิด", "Speaking · mic off"),
    "voice_long": (
        "ประโยคยาวเกินไป กรุณาแบ่งพูดทีละประโยค",
        "Please split the question into shorter phrases.",
    ),
    "mic_transcribing": ("กำลังถอดเสียง…", "Transcribing…"),
    "mic_off": ("ไมค์ปิด", "Mic off"),
    "mic_armed": ("Fairy", "Fairy"),
    "mic_starting": ("กำลังเปิดไมค์…", "Starting mic…"),
    "mic_listening": ("กำลังฟัง…", "Listening…"),
    "mic_review": ("ถอดเสียงแล้ว", "Transcription ready"),
    "mic_speaking": ("Fairy กำลังพูด", "Fairy is speaking"),
    "mic_paused": ("พักการฟัง", "Listening paused"),
    "voice_options": ("เสียงและไมโครโฟน", "Voice and microphone"),
    "voice_talk": ("พูด", "Talk"),
    "voice_hold": (
        "แตะเพื่อพูดหนึ่งประโยค หรือกดค้างแล้วปล่อยเมื่อพูดจบ",
        "Tap to dictate a phrase, or hold while speaking and release to finish",
    ),
    "voice_privacy": (
        "พูด “Fairy” แล้วเว้นจังหวะก่อนถาม เสียงประมวลผลในเครื่องและไม่บันทึก ไมค์ปิดทุกครั้งที่เปิดแอป",
        "Say “Fairy”, pause, then ask your question. Audio is processed on this device and never recorded. The microphone starts off each time.",
    ),
    "voice_device": ("ไมโครโฟน", "Microphone"),
    "voice_default": ("ค่าเริ่มต้นของ Windows", "Windows default"),
    "voice_sensitivity": ("ความไวของคำปลุก", "Wake sensitivity"),
    "voice_low": ("ต่ำ", "Low"),
    "voice_normal": ("ปกติ", "Normal"),
    "voice_high": ("สูง", "High"),
    "voice_arm": ("เปิดไมค์เพื่อรอคำปลุก", "Enable microphone for wake word"),
    "voice_auto": ("ส่งคำถามอัตโนมัติเมื่อพูดจบ", "Send automatically after I finish speaking"),
    "nav_fold": ("คลิกเพื่อพับกลุ่มนี้", "Click to fold this group"),
    "nav_unfold": ("คลิกเพื่อกางกลุ่มนี้", "Click to unfold this group"),
    "island_camera_live": ("กล้องเปิดอยู่", "Camera on"),
    "voice_busy_stopped": ("หยุดแล้วค่ะ", "Stopped."),
    "voice_busy_nothing": ("ตอนนี้ไม่มีงานที่ทำอยู่ค่ะ", "Nothing is running now."),
    "voice_busy_only": (
        "ตอนนี้กำลังทำงานอยู่ สั่งได้แค่ หยุด ถึงไหนแล้ว พักก่อน หรือ ทำต่อ ค่ะ",
        "I am working. You can say stop, status, pause or resume.",
    ),
    "voice_busy_paused": ("พักไว้แล้วค่ะ พูดว่า ทำต่อ เมื่อพร้อม", "Paused. Say resume when ready."),
    "voice_busy_resumed": ("ทำต่อแล้วค่ะ", "Resumed."),
    "voice_busy_no_pause": (
        "งานนี้พักไม่ได้ค่ะ สั่งหยุดได้อย่างเดียว",
        "This job cannot pause; you can only stop it.",
    ),
    "status_approval": ("กำลังรอคุณกดอนุญาตบนหน้าจอค่ะ", "Waiting for you to allow it on screen."),
    "status_paused": ("พักอยู่ค่ะ", "Paused."),
    "status_working": ("กำลังทำงานอยู่ค่ะ", "Still working."),
    "status_step": ("ขั้นที่ {n} จาก {total}", "step {n} of {total}"),
    "status_elapsed": ("ทำมาแล้ว {seconds} วินาที", "{seconds}s so far"),
    "voice_end": (
        "ได้ค่ะ ไว้เรียกชื่อใหม่ได้เลยนะคะ",
        "OK. Say my name when you need me again.",
    ),
    "voice_follow": (
        "คุยต่อเนื่อง: เรียกชื่อครั้งเดียว แล้วพูดต่อได้เลย (ฟังต่อ 1 นาที ทุกครั้งที่พูดหรือ Fairy ตอบจะนับใหม่ เงียบครบ 1 นาทีค่อยกลับไปรอชื่อ)",
        "Continuous talk: say the name once, then keep talking (listens for a minute; each time you speak or Fairy answers the minute restarts; after a minute of quiet it waits for the name again)",
    ),
    "voice_greet": (
        "พูดคำทักทายก่อนให้พูด (ช้าลงหลายวินาที ปิดไว้จะฟังได้ทันทีหลังเสียงเรียก)",
        "Speak a greeting before listening (several seconds slower; off means it listens right after the chime)",
    ),
    "voice_read": ("อ่านคำตอบออกเสียง", "Speak voice chat replies"),
    "voice_calibrate": ("ฝึกเสียงเรียกชื่อ “Fairy”", "Teach Fairy my voice"),
    "voice_forget": ("ลบเสียงที่ฝึกไว้", "Forget my voice"),
    "voice_calibrate_hint": (
        "ถ้าพูดว่า “Fairy” แล้วไม่ตอบ ให้กดฝึกเสียง แล้วพูดชื่อทีละครั้ง 4 ครั้ง ในที่เงียบ ๆ พูดให้เหมือนกันทุกครั้ง",
        "If saying the name does not wake Fairy, teach it: say the name once at a time, 4 times, in a quiet place, the same way each time.",
    ),
    "voice_calibrate_step": (
        "พูดว่า “Fairy” ครั้งที่ {done} จาก {total}",
        "Say the name: time {done} of {total}",
    ),
    "voice_calibrate_done": (
        "จำเสียงเรียกของคุณแล้วค่ะ ลองเรียกชื่อได้เลย",
        "Learned your voice. Try saying the name now.",
    ),
    "voice_calibrate_failed": (
        "เสียงแต่ละครั้งต่างกันมากเกินไป ลองใหม่ในที่เงียบ ๆ พูดให้เหมือนกันทุกครั้ง",
        "The samples differ too much. Try again somewhere quiet and say it the same way.",
    ),
    "voice_calibrate_timeout": ("หมดเวลา กดฝึกเสียงใหม่อีกครั้ง", "Timed out. Press teach again."),
    "voice_calibrate_retry": (
        "สั้นหรือยาวเกินไป พูดคำว่า “Fairy” คำเดียวค่ะ",
        "Too short or too long. Say just the name.",
    ),
    "voice_calibrate_cleared": ("ลบเสียงที่ฝึกไว้แล้ว", "Removed the learned voice."),
    "voice_apply": ("ใช้การตั้งค่า", "Apply"),
    "voice_greeting": ("มีอะไรให้ช่วยคะ?", "How can I help?"),
    "voice_greeting_address": ("มีอะไรให้ช่วยคะ {title}?", "How can I help, {title}?"),
    "persona": ("บุคลิกของ Fairy", "Fairy's personality"),
    "persona_address": ("คำเรียกคุณ", "Form of address"),
    "persona_master": ("มาสเตอร์", "Master"),
    "persona_boss": ("เจ้านาย", "Boss"),
    "persona_none": ("ตามบริบท", "Use the context"),
    "persona_humor": ("ระดับอารมณ์ขัน", "Humor"),
    "persona_off": ("งดแซว", "No teasing"),
    "persona_light": ("เบา ๆ", "Light"),
    "persona_balanced": ("พอดี", "Balanced"),
    "persona_detail": ("ความยาวคำตอบ", "Reply length"),
    "persona_short": ("กระชับ", "Concise"),
    "persona_adaptive": ("ตามคำถาม", "Match the question"),
    "persona_detailed": ("ละเอียด", "Detailed"),
    "voice_review": ("แก้ข้อความได้ แล้วกด Enter เพื่อส่ง", "Review your words, then press Enter to send"),
    "voice_nearmiss": (
        "ได้ยินคล้ายเรียก Fairy แต่ยังไม่แน่ใจ ลองเรียกอีกครั้งได้เลย พูดปกติก็พอ ไม่ต้องชัดมาก",
        "That sounded like Fairy but I am not sure. Say it once more, normally.",
    ),
    "voice_quiet": (
        "เสียงเบาเกินไป ลองพูดใกล้ไมค์ขึ้นอีกนิด",
        "Too quiet. Please speak closer to the microphone.",
    ),
    "voice_unclear": ("ฟังไม่ชัด ลองพูดอีกครั้ง", "Speech was unclear. Please try again."),
    "voice_setup": (
        "ยังขาดชุดเสียงในเครื่อง ดูวิธีติดตั้งใน README หัวข้อสนทนาด้วยเสียง",
        "Local voice files are missing. See Voice chat in the README.",
    ),
    "voice_tts_error": (
        "อ่านออกเสียงไม่ได้ ตรวจลำโพงและเสียงอ่านที่ติดตั้ง",
        "Could not speak. Check your speakers and installed voice.",
    ),
    "voice_device_error": (
        "เปิดไมค์หรือระบบเสียงไม่ได้ ตรวจสิทธิ์ไมโครโฟนและเลือกอุปกรณ์อีกครั้ง",
        "Could not start audio. Check microphone permissions and the selected device.",
    ),
    "voice_overflow": (
        "เสียงขาดช่วง กรุณาพูดประโยคนี้อีกครั้ง",
        "Audio was interrupted. Please repeat that phrase.",
    ),
    "island_attention_risky": ("ต้องให้คุณกดเอง", "Needs you to do this step"),
    "island_attention_stuck": ("ทำต่อไม่ได้ ต้องการคุณ", "Stuck: needs your help"),
    "island_stop_key": ("หยุด: {keys}", "Stop: {keys}"),
    "island_copy": ("คัดลอก", "Copy"),
    "island_copied": ("คัดลอกแล้ว", "Copied"),
    "island_q_mic": ("เปิดหรือปิดการฟัง", "Toggle listening"),
    "island_q_control": ("คุมจอ", "Screen"),
    "island_q_web": ("ค้นเว็บ", "Web"),
    "island_q_models": ("โมเดล", "Models"),
    "island_tools": ("เครื่องมือบน Island", "Island tools"),
    "project_read_local": ("อ่านเวอร์ชันที่ติดตั้งในโปรเจกต์", "Read installed project version"),
    "project_opened": (
        "ส่งคำสั่งเปิดโฟลเดอร์ให้ Windows แล้วค่ะ",
        "Asked Windows to open the project folder.",
    ),
    "project_open_failed": (
        "Windows ไม่รับคำสั่งเปิดโฟลเดอร์ค่ะ",
        "Windows did not accept the open-folder request.",
    ),
    "project_read_release": ("ตรวจเวอร์ชันที่เผยแพร่ใน PyPI", "Check the published release on PyPI"),
    "project_report_step": ("ตรวจผลและเตรียมสรุป", "Verify and prepare the summary"),
    "project_package": ("แพ็กเกจ {package}", "Package {package}"),
    "project_installed": (
        "เวอร์ชันใน .venv ของโปรเจกต์ **{version}**",
        "Installed in the project's .venv **{version}**",
    ),
    "project_missing": (
        "ยืนยันเวอร์ชันที่ติดตั้งใน .venv ของโปรเจกต์ไม่ได้ค่ะ",
        "I could not verify an installed version in the project's .venv.",
    ),
    "project_latest": (
        "เวอร์ชันล่าสุดที่ PyPI รายงาน **{version}**",
        "Version reported by PyPI **{version}**",
    ),
    "project_same": ("เวอร์ชันที่ตรวจพบตรงกันค่ะ", "The two version strings match."),
    "project_different": ("เวอร์ชันที่ตรวจพบต่างกันค่ะ", "The two version strings differ."),
    "project_web_missing": (
        "ครั้งนี้ตรวจเวอร์ชันจาก PyPI ไม่สำเร็จค่ะ",
        "PyPI did not provide a verified release for this check.",
    ),
    "project_web_off": ("รอบนี้ตรวจเฉพาะข้อมูลในเครื่องค่ะ", "This check used local data."),
    "project_web_title": ("ตรวจเวอร์ชันกับ PyPI", "Check the version on PyPI"),
    "project_web_body": (
        "อนุญาตให้ส่งเฉพาะชื่อแพ็กเกจ {package} ไปที่ PyPI เพื่อเช็กเวอร์ชันหรือไม่คะ?",
        "Allow sending the package name {package} to PyPI to check its version?",
    ),
    "project_save_title": ("บันทึกผลในความจำของโปรเจกต์", "Save the result to project memory"),
    "project_saved": ("บันทึกผลไว้ในความจำของโปรเจกต์แล้วค่ะ", "Saved in project memory."),
    "project_note_saved": ("บันทึกงานค้างของโปรเจกต์แล้วค่ะ", "Saved the project task note."),
    "project_note_cleared": ("ล้างรายการงานค้างของโปรเจกต์แล้วค่ะ", "Cleared the project task note."),
    "project_recap_title": ("โปรเจกต์ **{folder}**", "Project **{folder}**"),
    "project_recap_check": ("ผลตรวจที่บันทึกล่าสุด · {date}", "Last saved check · {date}"),
    "project_recap_note": ("งานค้างที่คุณบันทึกไว้\n\n{note}", "Your saved open task\n\n{note}"),
    "project_no_note": (
        "โปรเจกต์นี้ยังไม่มีรายการงานค้างที่บันทึกไว้ค่ะ",
        "This project has no saved open task.",
    ),
    "voice_window_title": ("เลือกหน้าต่างที่ให้ Fairy ดู", "Choose a window for Fairy"),
    "voice_window_pick": ("เลือกหน้าต่าง", "Select window"),
    "voice_window_choose": (
        "เลือกหน้าต่างสำหรับบทสนทนาเสียงนี้",
        "Select one window for this voice conversation",
    ),
    "voice_window_share": (
        "ส่งภาพเฉพาะหน้าต่าง {window} ให้โมเดลที่ {host} ในบทสนทนานี้ไหมคะ?",
        "Share images of the window {window} with the model at {host} for this conversation?",
    ),
    "voice_window_none": (
        "รอบนี้ Fairy ไม่ได้อ่านหน้าต่างค่ะ",
        "Fairy skipped reading the window for this turn.",
    ),
    "voice_window_failed": (
        "อ่านภาพจากหน้าต่างที่เลือกไม่ได้ค่ะ เปิดหน้าต่างนั้นแล้วลองถามอีกครั้ง",
        "Fairy could not read the selected window. Open it and ask again.",
    ),
    "island_q_hand": ("ควบคุมด้วยมือ (เริ่มแบบหยุดชั่วคราว)", "Hand control (starts paused)"),
    "island_q_hand_stop": ("หยุดควบคุมด้วยมือทันที", "Stop hand control now"),
    "island_q_hand_pause": ("หยุดมือชั่วคราว", "Pause hand control"),
    "island_q_hand_resume": ("ให้มือควบคุมต่อ", "Resume hand control"),
    "island_hand_manual_start": (
        "พักอยู่ กดรูปมืออีกครั้งเพื่อเริ่ม",
        "Paused. Press the hand button again to start.",
    ),
    "island_hand_on": ("มือ · {gesture}", "Hand · {gesture}"),
    "hand_inspect_start": ("ตรวจมือสด", "Inspect hand tracking"),
    "hand_inspect_stop": ("จบการตรวจมือ", "Stop hand inspection"),
    "hand_inspect_open_camera": ("เปิดกล้องก่อนตรวจมือ", "Open the camera to inspect hand tracking"),
    "hand_inspect_safe": ("โหมดซ้อม · เมาส์จริงไม่ขยับ", "Rehearsal · Desktop mouse stays untouched"),
    "hand_inspect_waiting": ("กำลังรอภาพจากกล้อง…", "Waiting for a camera frame…"),
    "hand_inspect_tracked": ("กำลังตามมือ", "Tracking a hand"),
    "hand_inspect_missing": ("ไม่เห็นมือในภาพล่าสุด", "No hand in the latest frame"),
    "hand_inspect_unselected": (
        "เห็นมือ แต่ยังจับมือที่ใช้ควบคุมไม่ได้",
        "Hand visible, but no control hand selected",
    ),
    "hand_inspect_model": ("ตัวตรวจจับมืออ่านภาพนี้ไม่ได้", "The hand tracker could not read this frame"),
    "hand_inspect_stale": ("ยังไม่มีภาพใหม่จากกล้อง", "No recent camera frame"),
    "hand_inspect_status": (
        "{status} · พบ {count} มือ · หลุดติดตาม {losses} ครั้ง",
        "{status} · {count} visible · {losses} tracking losses",
    ),
    "hand_inspect_left": ("มือซ้าย", "Left hand"),
    "hand_inspect_right": ("มือขวา", "Right hand"),
    "hand_inspect_palm": ("หันฝ่ามือ", "Palm facing camera"),
    "hand_inspect_back": ("หันหลังมือ", "Back of hand facing camera"),
    "hand_inspect_edge": ("หันข้าง", "Side-on palm"),
    "hand_inspect_3d": ("มุมฝ่ามือประมาณ {tilt}°", "Estimated palm angle {tilt}°"),
    "hand_inspect_2d": ("ภาพ 2 มิติ · ยังประเมินมุมฝ่ามือไม่ได้", "2D fallback · Palm angle unavailable"),
    "hand_inspect_no_orientation": ("รอข้อมูลมุมฝ่ามือ", "Waiting for palm angle"),
    "hand_inspect_lean_left": ("แนวมือเอนซ้าย {angle}°", "Hand axis {angle}° left"),
    "hand_inspect_lean_right": ("แนวมือเอนขวา {angle}°", "Hand axis {angle}° right"),
    "hand_inspect_gaps": (
        "ระยะจากนิ้วโป้ง  ชี้ {index:.2f}× · กลาง {middle:.2f}× · นาง {ring:.2f}× · ก้อย {pinky:.2f}×",
        "Thumb gap  Index {index:.2f}× · Middle {middle:.2f}× · Ring {ring:.2f}× · Little {pinky:.2f}×",
    ),
    "hand_inspect_threshold": (
        "ระยะเทียบขนาดมือ · เกณฑ์จีบเริ่ม {close:.2f}× / ปล่อย {release:.2f}×",
        "Gaps are relative to hand size · Base pinch on {close:.2f}× / off {release:.2f}×",
    ),
    "hand_inspect_no_gaps": (
        "ระยะจากนิ้วโป้ง  ชี้ — · กลาง — · นาง — · ก้อย —",
        "Thumb gap  Index — · Middle — · Ring — · Little —",
    ),
    "hand_inspect_state_idle": ("พร้อม", "Ready"),
    "hand_inspect_state_paused": ("พักอยู่", "Paused"),
    "hand_inspect_state_lost": ("หลุดติดตาม", "Tracking lost"),
    "hand_inspect_state_point": ("ชี้ / เลื่อน", "Pointing / moving"),
    "hand_inspect_state_pinch": ("กำลังจีบ", "Pinching"),
    "hand_inspect_state_click": ("คลิกซ้าย", "Left click"),
    "hand_inspect_state_right": ("คลิกขวา", "Right click"),
    "hand_inspect_state_drag": ("กำลังลาก", "Dragging"),
    "hand_inspect_state_scroll": ("กำลังเลื่อน", "Scrolling"),
    "hand_inspect_state_zoom": ("กำลังซูม", "Zooming"),
    "hand_inspect_state_double": ("ดับเบิลคลิก", "Double click"),
    "hand_inspect_state_down": ("เริ่มลาก", "Drag started"),
    "hand_inspect_state_up": ("ปล่อยลาก", "Drag released"),
    "hand_inspect_last_action": ("ท่าล่าสุด {action}", "Last action {action}"),
    "mic_countdown": ("กำลังฟัง · {seconds}", "Listening · {seconds}"),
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
    "island_gap": ("ระยะห่างจากขอบบนจอ (0 = ติดขอบ)", "Gap from the top edge (0 = flush)"),
    "island_holo": ("เอฟเฟกต์โฮโลแกรมพิกเซล", "Pixel hologram effect"),
    "island_holo_off": ("ปิด", "Off"),
    "island_holo_light": ("เบา", "Light"),
    "island_holo_medium": ("กลาง", "Medium"),
    "island_holo_full": ("เต็ม", "Full"),
    "hide_full": ("ซ่อน Island เมื่อใช้แอปเต็มจอ", "Hide Island for fullscreen applications"),
    "home": ("หน้าแรก", "Dashboard"),
    "home_settings": ("อุปกรณ์ในบ้าน", "Smart home"),
    "home_help": (
        "เชื่อม Home Assistant เพื่ออ่านอุณหภูมิหรือสถานะไฟ Fairy ส่งคำขอเฉพาะไปยังที่อยู่ที่คุณกำหนดเมื่อคุณถาม",
        "Connect Home Assistant to read temperature or light state. Fairy contacts only the configured address when asked.",
    ),
    "home_enable": ("อนุญาตให้อ่านสถานะอุปกรณ์", "Allow device status reads"),
    "home_endpoint": ("ที่อยู่เซิร์ฟเวอร์", "Server URL"),
    "home_token": ("โทเคนเข้าถึง", "Access token"),
    "home_token_hint": ("เว้นว่างเพื่อใช้โทเคนที่บันทึกไว้", "Leave blank to keep the saved token"),
    "home_temperature_entity": ("รหัสเซนเซอร์อุณหภูมิ", "Temperature sensor ID"),
    "home_light_entity": ("รหัสไฟโต๊ะ", "Desk light ID"),
    "home_invalid_temperature": (
        "รหัสเซนเซอร์อุณหภูมิต้องขึ้นต้นด้วย sensor.",
        "Temperature sensor ID must start with sensor.",
    ),
    "home_invalid_light": ("รหัสไฟโต๊ะต้องขึ้นต้นด้วย light.", "Desk light ID must start with light."),
    "home_setup": (
        "เปิดใช้งานและกรอกที่อยู่ โทเคน และรหัสอุปกรณ์นี้ใน ตั้งค่า → อุปกรณ์ในบ้าน ก่อนค่ะ",
        "Enable the connection and configure the server, token, and device ID under Settings → Smart home.",
    ),
    "home_offline": (
        "โหมดออฟไลน์อ่านเฉพาะ Home Assistant ในเครือข่ายภายในค่ะ",
        "Offline mode reads only local Home Assistant servers.",
    ),
    "home_auth": (
        "Home Assistant ไม่อนุญาตให้อ่าน ตรวจสอบโทเคนและสิทธิ์ของบัญชีค่ะ",
        "Home Assistant denied the request. Check the token and account permissions.",
    ),
    "home_missing": (
        "Home Assistant หาอุปกรณ์นี้ไม่พบ ตรวจสอบรหัสในหน้าตั้งค่าค่ะ",
        "Home Assistant could not find this device. Check its ID in Settings.",
    ),
    "home_error": (
        "อ่านสถานะจาก Home Assistant ไม่สำเร็จค่ะ ลองตรวจสอบการเชื่อมต่อแล้วถามใหม่",
        "Fairy could not read Home Assistant. Check the connection and try again.",
    ),
    "home_unavailable": (
        "Home Assistant ยังไม่มีค่าที่อ่านได้สำหรับอุปกรณ์นี้ค่ะ",
        "Home Assistant has no readable value for this device.",
    ),
    "home_temperature": (
        "Home Assistant รายงานว่าอุณหภูมิห้องทำงาน {value} {unit} ค่ะ",
        "Home Assistant reports an office temperature of {value} {unit}.",
    ),
    "home_light_on": (
        "Home Assistant รายงานว่าไฟโต๊ะเปิดอยู่ค่ะ",
        "Home Assistant reports that the desk light is on.",
    ),
    "home_light_off": (
        "Home Assistant รายงานว่าไฟโต๊ะปิดอยู่ค่ะ",
        "Home Assistant reports that the desk light is off.",
    ),
    "followup_declined": ("รับทราบค่ะ จะหยุดงานที่เพิ่งถามไว้", "Understood. I won't continue that task."),
    "guess_declined": (
        "ได้ค่ะ ไม่ทำค่ะ ลองพิมพ์คำสั่งอีกครั้งได้เลย",
        "All right, nothing was done. Please type the command again.",
    ),
    "uninstall_button": ("ถอนการติดตั้ง Fairy…", "Uninstall Fairy…"),
    "uninstall_note": (
        "เปิดตัวถอนการติดตั้ง จะลบโปรแกรมและโมเดลที่โหลดผ่าน Fairy เอง ส่วนโมเดลที่มีอยู่ก่อน แชต และการตั้งค่าของคุณไม่ถูกลบ",
        "Opens the uninstaller. It removes the program and the models Fairy downloaded itself. Models that were already there, your chats and settings stay.",
    ),
    "uninstall_missing": ("ไม่พบตัวถอนการติดตั้ง ใช้ได้ที่ ตั้งค่า Windows > แอป", "The uninstaller was not found. Use Windows Settings > Apps."),
    "imagegen_settings": ("วาดรูป (AI สร้างภาพ)", "Draw pictures (image AI)"),
    "imagegen_backend": ("ตัวสร้างภาพ", "Image AI"),
    "imagegen_off": ("ปิด", "Off"),
    "imagegen_endpoint": ("ที่อยู่เซิร์ฟเวอร์ (ว่าง = ค่าเริ่มต้นของตัวนั้น)", "Server address (empty = that backend's default)"),
    "imagegen_model": ("โมเดล / ชื่อไฟล์ checkpoint", "Model / checkpoint file name"),
    "imagegen_size": ("ขนาดภาพ (พิกเซล)", "Picture size (pixels)"),
    "imagegen_cloud": ("อนุญาตส่งคำสั่งวาดไปยังบริการออนไลน์ (คำบรรยายภาพจะออกจากเครื่อง)", "Allow sending the drawing prompt to an online service (the prompt leaves this PC)"),
    "imagegen_refine": ("ให้โมเดลแชตช่วยเขียนคำสั่งวาดให้ละเอียดขึ้น (ภาษาอังกฤษ)", "Let the chat model write a fuller English prompt"),
    "imagegen_note": (
        "ต่อกับ ComfyUI หรือ Automatic1111/Forge ที่รันในเครื่อง หรือ API แบบ OpenAI แล้วพิมพ์ “วาดรูป…” ในแชต ภาพเก็บไว้ในโฟลเดอร์ภาพของ Fairy",
        "Connect a local ComfyUI or Automatic1111/Forge, or an OpenAI-style API, then type “draw a picture of…” in chat. Pictures are kept in Fairy's image folder.",
    ),
    "image_off": ("ยังไม่ได้เลือกตัวสร้างภาพค่ะ ตั้งได้ในตั้งค่า > วาดรูป", "No image AI is chosen yet. Set one in Settings > Draw pictures."),
    "image_cloud": ("ตัวสร้างภาพนี้อยู่ออนไลน์ ต้องเปิด “อนุญาตส่งคำสั่งวาด” ในตั้งค่าก่อนค่ะ", "This image AI is online. Turn on “Allow sending the drawing prompt” in Settings first."),
    "image_done": ("วาดเสร็จแล้วค่ะ\nคำสั่งที่ใช้: {value}", "Done.\nPrompt used: {value}"),
    "image_empty": ("บอกหน่อยว่าจะให้วาดอะไรค่ะ", "Tell me what to draw."),
    "image_long": ("คำบรรยายยาวเกินไปค่ะ (ไม่เกิน 2000 ตัวอักษร)", "That description is too long (2000 characters at most)."),
    "image_bad": ("ตัวสร้างภาพตอบกลับมาไม่ใช่ภาพ Fairy ไม่เก็บไว้ค่ะ", "The image AI did not send a real picture, so nothing was kept."),
    "image_endpoint": ("ที่อยู่เซิร์ฟเวอร์สร้างภาพไม่ถูกต้องค่ะ", "The image server address is not valid."),
    "image_slow": ("ตัวสร้างภาพใช้เวลานานเกินไปค่ะ Fairy หยุดรอแล้ว", "The image AI took too long, so Fairy stopped waiting."),
    "image_failed": ("เชื่อมต่อตัวสร้างภาพไม่ได้หรือมันตอบผิดพลาดค่ะ ตรวจว่าเปิดเซิร์ฟเวอร์อยู่ไหม", "Could not reach the image AI, or it answered with an error. Check that its server is running."),
    "image_key": ("ตัวสร้างภาพไม่รับคีย์ API ค่ะ ใส่คีย์ OpenAI ในตั้งค่าโมเดลก่อน", "The image AI refused the API key. Add the OpenAI key in the model settings first."),
    "image_busy": ("ตัวสร้างภาพไม่ว่างตอนนี้ (ถูกจำกัดจำนวนครั้ง) ลองใหม่อีกครั้งค่ะ", "The image AI is busy (rate limited). Try again later."),
    "image_model": ("ต้องใส่ชื่อไฟล์ checkpoint ของ ComfyUI ในตั้งค่าก่อนค่ะ", "Enter the ComfyUI checkpoint file name in Settings first."),
    "image_open": ("เปิดโฟลเดอร์ภาพของ Fairy", "Open Fairy's image folder"),
    "desktop_image_working": ("Fairy กำลังวาดรูป…", "Fairy is drawing…"),
    "web_result": ("{value}", "{value}"),
    "web_title": ("เบราว์เซอร์ของ Fairy", "Fairy's browser"),
    "web_idle": ("ว่างอยู่ค่ะ สั่งให้ Fairy ทำอะไรในเบราว์เซอร์ของเธอได้", "Idle. Ask Fairy to do something in her browser."),
    "browser_stop": ("หยุด", "Stop"),
    "web_clear": ("ล้างข้อมูลเว็บของ Fairy", "Clear Fairy's web data"),
    "web_clear_ask": ("ล้างคุกกี้และแคชของเบราว์เซอร์ Fairy (จะต้องล็อกอินเว็บใหม่) ใช่ไหม", "Clear Fairy's browser cookies and cache (you will sign in again)?"),
    "web_open": ("เปิดเบราว์เซอร์ของ Fairy", "Open Fairy's browser"),
    "browser_on": (
        "ให้ Fairy ใช้เบราว์เซอร์ของเธอเองในแอป (เปิดหน้าเว็บ อ่านปุ่ม กดและพิมพ์แทนคุณ; ข้อความในหน้าจะถูกส่งให้โมเดลที่ใช้อยู่)",
        "Let Fairy use her own browser in the app (open pages, read, press and type for you; the page text goes to the model in use)",
    ),
    "browser_off": (
        "เบราว์เซอร์ของ Fairy ยังปิดอยู่ค่ะ เปิดได้ในตั้งค่า (ต้องติดตั้ง PySide6-Addons ด้วย)",
        "Fairy's browser is off. Turn it on in Settings (PySide6-Addons must be installed too).",
    ),
    "desktop_web_working": ("Fairy ทำงานในเบราว์เซอร์ของเธอ…", "Fairy is working in her browser…"),
    "workroom": ("ห้องของ Fairy", "Fairy's room"),
    "workroom_open": ("เปิดห้องของ Fairy (งานที่ทำ ไดอารี่ สติกเกอร์)", "Open Fairy's room (what she did, diary, stickers)"),
    "workroom_now": ("ตอนนี้", "Now"),
    "workroom_diary": ("ไดอารี่", "Diary"),
    "workroom_stickers": ("สติกเกอร์", "Stickers"),
    "workroom_facts": ("{notes} เรื่องใน 24 ชั่วโมง · สติกเกอร์ {stickers}/{total}", "{notes} things in 24 hours · stickers {stickers}/{total}"),
    "workroom_today": ("วันนี้", "Today"),
    "workroom_empty": ("ยังไม่มีอะไรใน 24 ชั่วโมงที่ผ่านมา", "Nothing in the last 24 hours yet"),
    "workroom_private": (
        "เก็บเฉพาะในเครื่องนี้ จากสิ่งที่ Fairy ทำจริง (จำนวนครั้งและชื่อเพลง ไม่เก็บเนื้อหาแชท) เก็บ 60 วัน",
        "Kept only on this PC, from what Fairy really did (counts and song names; chat text is not kept) for 60 days",
    ),
    "workroom_clear": ("ล้างงานที่ทำ ไดอารี่ สติกเกอร์ และวิธีกดที่จำไว้", "Clear activity, diary, stickers and remembered ways of pressing"),
    "workroom_clear_ask": ("ล้างงานที่ทำ ไดอารี่ สติกเกอร์ และวิธีกดที่จำไว้ทั้งหมด?", "Clear all activity, the diary, the stickers and the remembered ways of pressing?"),
    "act_chat": ("คุยจบหนึ่งครั้ง", "Finished a chat"),
    "act_search": ("ค้นเว็บ", "Searched the web"),
    "act_desktop": ("ช่วยคุมจอ", "Helped on the screen"),
    "act_music": ("ฟังเพลง", "Listened to"),
    "act_error": ("งานพลาด", "A task failed"),
    "mind_open": (
        "อารมณ์และนิสัยของ Fairy…",
        "Fairy's feelings and habits…",
    ),
    "mind_title": (
        "อารมณ์และนิสัย",
        "Feelings and habits",
    ),
    "mind_subtitle": (
        "อารมณ์เป็นค่าจำลองที่โปรแกรมคำนวณ ไม่ใช่ความรู้สึกจริง ข้อมูลอยู่ในเครื่องเท่านั้น",
        "The feelings are simulated by rules, not real. Everything stays on this PC.",
    ),
    "mind_on": (
        "ให้ Fairy มีอารมณ์จำลอง",
        "Give Fairy simulated feelings",
    ),
    "mind_off": (
        "ปิดอารมณ์จำลองอยู่",
        "Simulated feelings are off",
    ),
    "mind_now": (
        "ตอนนี้: {mood}",
        "Right now: {mood}",
    ),
    "mood_calm": (
        "สงบ",
        "calm",
    ),
    "mood_happy": (
        "ร่าเริง",
        "cheerful",
    ),
    "mood_sleepy": (
        "ง่วง",
        "sleepy",
    ),
    "mood_focused": (
        "มีสมาธิ",
        "focused",
    ),
    "mind_energy": (
        "พลังงาน",
        "Energy",
    ),
    "mind_cheer": (
        "ความร่าเริง",
        "Cheer",
    ),
    "mind_closeness": (
        "ความคุ้นเคย",
        "Familiarity",
    ),
    "mind_focus": (
        "สมาธิ",
        "Focus",
    ),
    "mind_social": (
        "อยากคุยด้วย",
        "Wish for company",
    ),
    "mind_curious": (
        "อยากรู้อยากเห็น",
        "Curiosity",
    ),
    "mind_helpful": (
        "อยากช่วยแก้งาน",
        "Wish to put things right",
    ),
    "mind_traits": (
        "นิสัยเปลี่ยนช้ามากตามวิธีที่คุณคุยกับ Fairy เช่น ชมบ่อยขึ้นจะอบอุ่นขึ้น",
        "Her nature changes very slowly with how you talk: kind words warm it, jokes make it more playful.",
    ),
    "trait_warmth": (
        "อบอุ่น",
        "Warmth",
    ),
    "trait_playfulness": (
        "ขี้เล่น",
        "Playfulness",
    ),
    "trait_curiosity": (
        "ช่างสงสัย",
        "Inquisitiveness",
    ),
    "trait_directness": (
        "ตรงไปตรงมา",
        "Directness",
    ),
    "initiative_on": (
        "ให้ Fairy ทักเองสั้น ๆ เมื่อเหมาะสม (ไม่ทักตอนคุณยุ่ง และห่างกันอย่างน้อย 4 ชั่วโมง)",
        "Let Fairy start a short message when it suits (never while you are busy, at least 4 hours apart)",
    ),
    "tidy_none": (
        "ไม่พบความจำที่ซ้ำกันค่ะ",
        "No duplicate memories found.",
    ),
    "tidy_title": (
        "จัดระเบียบความจำ",
        "Tidy memories",
    ),
    "tidy_body": (
        "พบความจำที่ซ้ำหรือคล้ายกัน {count} ข้อ จะลบข้อที่สำคัญหรือถูกใช้น้อยกว่าและเก็บข้อที่ดีกว่าไว้ ข้อที่จะลบ:\n{shown}",
        "Found {count} memories that repeat another. The weaker one of each pair would be deleted. To be deleted:\n{shown}",
    ),
    "tidy_yes": (
        "ลบที่ซ้ำ",
        "Delete duplicates",
    ),
    "tidy_declined": (
        "ไม่ได้ลบอะไรค่ะ",
        "Nothing was deleted.",
    ),
    "tidy_done": (
        "ลบความจำที่ซ้ำแล้ว {count} ข้อค่ะ",
        "Deleted {count} duplicate memories.",
    ),
    "mind_feelings": (
        "ความรู้สึกตอนนี้",
        "Feelings right now",
    ),
    "mind_wishes": (
        "สิ่งที่ Fairy อยากทำ",
        "What Fairy wants",
    ),
    "mind_wishes_note": (
        "ความอยากเหล่านี้ขึ้นลงตามเวลาและสิ่งที่เกิดขึ้น ถ้าเปิดให้ทักเอง Fairy จะใช้มันตัดสินว่าควรพูดอะไรสั้น ๆ",
        "These wishes rise and fall with time and events. If you allow it, Fairy uses them to decide on a short message.",
    ),
    "mind_nature": (
        "นิสัย",
        "Nature",
    ),
    "mind_noticed": (
        "เหตุผลล่าสุด",
        "Recent reasons",
    ),
    "habits_title": (
        "นิสัยการเปิดแอปที่ Fairy สังเกต",
        "App habits Fairy has noticed",
    ),
    "mind_off_note": (
        "Fairy จะไม่ปรับน้ำเสียง ไม่เปลี่ยนความเร็วเสียง และไม่ทักเอง",
        "Fairy will not change her tone or voice pace and will not speak up on her own.",
    ),
    "mood_note_calm": (
        "สบาย ๆ พร้อมช่วยงาน",
        "Easy and ready to help.",
    ),
    "mood_note_happy": (
        "อารมณ์ดี คุยเล่นได้มากขึ้นนิดหน่อย",
        "In a good mood, a little more playful.",
    ),
    "mood_note_sleepy": (
        "พลังงานต่ำ ตอบสั้นลงและพูดช้าลงเล็กน้อย แต่ข้อมูลยังครบ",
        "Low energy: shorter and slower, but still complete.",
    ),
    "mood_note_focused": (
        "กำลังโฟกัสงาน ตอบตรงประเด็นและไม่เล่นมุก",
        "Busy with a job: direct and no jokes.",
    ),
    "habit_forget_tip": (
        "ให้ Fairy ลืมนิสัยการเปิด {name}",
        "Make Fairy forget the habit of opening {name}",
    ),
    "mind_no_reason": (
        "ยังไม่มีเหตุการณ์ที่เปลี่ยนอารมณ์",
        "Nothing has changed her mood yet",
    ),
    "inner_title": ("ชีวิตระหว่างแชต", "Between chats"),
    "inner_note": (
        "เรื่องที่เธอจะถามต่อ ความชอบของเธอ และสิ่งที่เรียนรู้จากคุณ เก็บในเครื่องนี้เท่านั้น เป็นการจำลอง ไม่ใช่ความรู้สึกจริง",
        "What she means to ask about, her tastes and what she learned from you. Kept on this PC. A simulation, not real feeling.",
    ),
    "inner_on": (
        "ให้ Fairy จำเรื่องที่จะถามต่อ มีความชอบของตัวเอง และปรับตัวจากคำติ",
        "Let Fairy follow up, have tastes of her own and adjust from complaints",
    ),
    "inner_lessons": ("กำลังปรับตัว: {lessons}", "Adjusting because: {lessons}"),
    "inner_no_lessons": ("ยังไม่มีสิ่งที่ต้องปรับจากวันก่อน", "Nothing to adjust from earlier days."),
    "inner_nothing": ("ยังไม่มีเรื่องที่รอถาม", "Nothing waiting to be asked about."),
    "inner_asked": ("ถามแล้ว", "asked"),
    "inner_how_was": ("“{said}” เรื่องนั้นเป็นยังไงบ้างคะ", "“{said}” — how did it go?"),
    "mind_reset": (
        "รีเซ็ตอารมณ์",
        "Reset feelings",
    ),
    "habits_on": (
        "เรียนรู้ว่าฉันมักเปิดแอปไหนเวลาใด แล้วถามก่อนเปิดให้",
        "Notice which apps I open when, and offer to open them",
    ),
    "habits_none": (
        "ยังไม่ได้เรียนรู้นิสัยการเปิดแอป",
        "No app habits yet",
    ),
    "habit_row": (
        "{name} — ราว {hour} ({days} วัน)",
        "{name} — around {hour} ({days} days)",
    ),
    "habits_clear": (
        "ลบนิสัยทั้งหมด",
        "Delete all habits",
    ),
    "habit_ask": (
        "ช่วงนี้คุณมักเปิด {name} ให้เปิดเลยไหมคะ",
        "You usually open {name} around now. Shall I open it?",
    ),
    "habit_declined": (
        "ได้ค่ะ ไม่เปิดค่ะ",
        "All right, I won't open it.",
    ),
    "phone_title": (
        "มือถือ",
        "Phone",
    ),
    "phone_subtitle": (
        "ใช้ Fairy จากมือถือใน Wi-Fi บ้าน ปิดเองเมื่อออกจากโปรแกรม",
        "Use Fairy from a phone on the home network. Off again when Fairy closes.",
    ),
    "phone_open": (
        "เปิดหน้าต่างมือถือ…",
        "Open the phone window…",
    ),
    "phone_on_button": (
        "เปิดรับมือถือ",
        "Allow a phone to connect",
    ),
    "phone_off_button": (
        "ปิดรับมือถือ",
        "Stop allowing phones",
    ),
    "phone_badge": (
        "เปิดรับมือถืออยู่",
        "Phone connection is on",
    ),
    "phone_address": (
        "1. เปิดที่อยู่นี้บนมือถือ: {address}",
        "1. Open this address on the phone: {address}",
    ),
    "phone_qr_name": ("คิวอาร์โค้ดสำหรับมือถือ", "QR code for the phone"),
    "phone_qr_note": (
        "สแกน QR ด้วยกล้องมือถือเพื่อจับคู่ทันที อย่าให้คนอื่นถ่ายรูปโค้ดนี้",
        "Scan the QR code to pair at once. Do not let others photograph it.",
    ),
    "phone_code_name": (
        "รหัสจับคู่",
        "Pairing code",
    ),
    "phone_code_left": (
        "2. พิมพ์รหัสนี้บนมือถือ (เหลือ {seconds} วินาที)",
        "2. Type this code on the phone ({seconds} seconds left)",
    ),
    "phone_code_over": (
        "รหัสใช้แล้วหรือหมดอายุ กดสร้างรหัสใหม่เมื่อจะจับคู่อีกเครื่อง",
        "The code was used or has expired. Make a new one to pair another phone.",
    ),
    "phone_new_code": (
        "สร้างรหัสใหม่",
        "New code",
    ),
    "phone_warning": (
        "ถ้า Windows ถามเรื่องไฟร์วอลล์ ให้อนุญาตเฉพาะเครือข่ายส่วนตัว การเชื่อมต่อไม่ได้เข้ารหัส ใช้เฉพาะ Wi-Fi บ้านที่ไว้ใจ",
        "If Windows asks about the firewall, allow private networks only. The connection is not encrypted: use it only on a home network you trust.",
    ),
    "phone_devices": (
        "เครื่องที่จับคู่แล้ว",
        "Paired devices",
    ),
    "phone_device": (
        "{name} (จับคู่ {added})",
        "{name} (paired {added})",
    ),
    "phone_remove": (
        "ตัดการเชื่อมต่อ",
        "Remove",
    ),
    "phone_remove_all": (
        "ตัดทุกเครื่อง",
        "Remove all",
    ),
    "phone_no_devices": (
        "ยังไม่มีเครื่องที่จับคู่",
        "No paired devices",
    ),
    "phone_allow": (
        "ใช้เครื่องมือได้",
        "May use tools",
    ),
    "phone_allow_title": (
        "อนุญาตเครื่องมือให้เครื่องนี้",
        "Allow tools for this device",
    ),
    "phone_allow_body": (
        "เครื่องนี้จะใช้ความจำของคุณ ค้นเว็บ และสั่งเปิดแอปหรือเว็บที่ Fairy รู้จักบนคอมได้ จนกว่าจะปิด Fairy\n\nการเชื่อมต่อไม่ได้เข้ารหัส คนที่ดักข้อมูลในวง Wi-Fi เดียวกันอาจอ่านข้อความและความจำ หรือสั่งแทนคุณได้",
        "This device may use your memories, search the web and open apps or known websites on this PC until Fairy closes.\n\nThe connection is not encrypted: someone capturing traffic on the same Wi-Fi could read messages and memories, or send commands as you.",
    ),
    "phone_not_allowed": (
        "ต้องอนุญาตบนคอมก่อนค่ะ: หน้าต่างมือถือ → ติ๊ก “ใช้เครื่องมือได้” ที่เครื่องนี้",
        "Allow it on the PC first: phone window → tick “May use tools” for this device.",
    ),
    "phone_clip_got": ("มือถือส่งข้อความเข้าคลิปบอร์ดแล้ว", "The phone put text on the clipboard"),
    "phone_no_ear": ("คอมยังไม่มีชุดถอดเสียง", "This PC has no speech engine installed."),
    "phone_hear_failed": ("ถอดเสียงไม่สำเร็จ ลองพูดอีกครั้งค่ะ", "Could not turn the sound into words. Try again."),
    "phone_only_open": (
        "จากมือถือสั่งได้แค่เปิดแอปหรือเว็บที่รู้จักค่ะ การคุมจอ ปิดแอป กล้อง ไฟล์ และโค้ด ต้องสั่งที่คอม",
        "From the phone only apps and known websites can be opened. Everything else is asked on the PC.",
    ),
    "phone_opening": (
        "มือถือสั่งเปิด {name}",
        "The phone asked to open {name}",
    ),
    "phone_control": (
        "สั่งงานคอม",
        "Control the PC",
    ),
    "phone_control_title": (
        "ให้มือถือเครื่องนี้สั่งงานคอม",
        "Let this phone control the PC",
    ),
    "phone_control_body": (
        "ทุกข้อความจากเครื่องนี้จะทำงานเหมือนพิมพ์บนคอม: คุมจอ เปิดและปิดแอป กล้อง อุปกรณ์ในบ้าน สไลด์ โค้ด และดูภาพหน้าจอได้ จนกว่าจะปิด Fairy หรือไม่ได้ใช้ครึ่งชั่วโมง\n\nให้เฉพาะมือถือของคุณเอง ใครที่ถือเครื่องนี้จะใช้คอมแทนคุณได้",
        "Every message from this device runs as if typed on the PC: screen control, apps, camera, home devices, slides, code, and pictures of the screen, until Fairy closes or half an hour passes unused.\n\nGive it only to your own phone: whoever holds it can use this PC as you.",
    ),
    "phone_badge_control": (
        "มือถือสั่งงานคอมได้",
        "A phone can control the PC",
    ),
    "phone_warning_secure": (
        "เข้ารหัสอยู่ มือถือจะเตือนครั้งแรก ให้ตรวจที่อยู่แล้วกดยอมรับ · ไฟร์วอลล์: เฉพาะเครือข่ายส่วนตัว",
        "Encrypted. Check the address when the phone warns. Firewall: private networks only.",
    ),
    "phone_fingerprint": (
        "ลายนิ้วมือใบรับรอง (SHA-256) เทียบกับที่มือถือแสดงได้",
        "Certificate fingerprint (SHA-256), to compare with what the phone shows",
    ),
    "phone_cannot_encrypt": (
        "สร้างใบรับรองเข้ารหัสไม่ได้",
        "The certificate could not be made.",
    ),
    "phone_files_online": (
        "การส่งไฟล์ไปโมเดลออนไลน์ต้องทำที่คอม",
        "Sending files to an online model is done on the PC.",
    ),
    "phone_busy_pc": (
        "Fairy กำลังตอบมือถืออยู่ รอสักครู่แล้วส่งใหม่ค่ะ",
        "Fairy is answering the phone. Send again in a moment.",
    ),
    "phone_confirm_on_pc": (
        "โมเดลออนไลน์ยังไม่ได้ยืนยัน ปิดแล้วเปิดรับมือถือใหม่บนคอมก่อนค่ะ",
        "Confirm the online model on the PC: switch the phone connection off and on again.",
    ),
    "phone_online_title": (
        "ใช้โมเดลออนไลน์กับมือถือ",
        "Online model for the phone",
    ),
    "phone_online_body": (
        "ข้อความจากมือถือจะถูกส่งไปยัง {endpoint}",
        "Messages from the phone will be sent to {endpoint}.",
    ),
    "phone_no_model": (
        "ยังไม่ได้เลือกโมเดลบนคอม",
        "No model is chosen on the PC.",
    ),
    "phone_no_answer": (
        "Fairy บนคอมไม่ตอบ ลองอีกครั้ง",
        "Fairy on the PC did not answer.",
    ),
    "phone_no_network": (
        "ไม่พบเครือข่ายในบ้าน ต่อ Wi-Fi หรือสายแลนก่อน",
        "No home network found. Connect to Wi-Fi or a cable first.",
    ),
    "phone_cannot_listen": (
        "เปิดรับการเชื่อมต่อไม่ได้",
        "The connection could not be opened.",
    ),
    "followup_choose": (
        "เลือกหรือบอกชื่อตัวเลือกจากคำถามล่าสุดก่อนค่ะ",
        "Select or name an option from the last question first.",
    ),
    "sections": ("สำรวจพื้นที่ทำงาน", "Explore workspace"),
    "planned": ("ตามแผน", "Planned"),
    "hardware": ("ทรัพยากรเครื่อง", "Hardware"),
    "refresh": ("วัดอีกครั้ง", "Refresh readings"),
    "gpu_unavailable": ("GPU · ยังไม่มีค่าที่อ่านได้", "GPU · Reading unavailable"),
    "recent": ("บทสนทนาล่าสุด", "Recent conversation"),
    "none_yet": ("ยังไม่มีบทสนทนา", "No conversations yet"),
    "attach": ("แนบไฟล์", "Attach files"),
    "copy": ("คัดลอก", "Copy"),
    "drop_hint": ("ลากไฟล์มาวางที่นี่", "Drop files here"),
    "drop_release": ("ปล่อยเพื่อแนบ", "Release to attach"),
    "attached_one": ("แนบแล้ว: {name}", "Attached: {name}"),
    "attached_many": ("แนบแล้ว {count} ไฟล์", "Attached {count} files"),
    "attach_unsupported": ("ยังไม่รองรับไฟล์นี้: {name}", "Not supported yet: {name}"),
    "attach_too_big": ("ไฟล์ใหญ่เกิน 1 GB: {name}", "Over 1 GB: {name}"),
    "attach_legacy": (
        "ไฟล์ Office รุ่นเก่า (.doc .xls .ppt) ยังอ่านไม่ได้ ลองบันทึกเป็น .docx .xlsx .pptx: {name}",
        "Old Office files (.doc .xls .ppt) cannot be read; save as .docx .xlsx .pptx: {name}",
    ),
    "attach_corrupt": (
        "ไฟล์เสียหรือชนิดไม่ตรงกับนามสกุล: {name}",
        "Damaged or not the type it claims: {name}",
    ),
    "doc_no_pdf_reader": (
        "อ่านไฟล์ PDF ต้องติดตั้งตัวอ่านก่อน: pip install -e .[files] (ไฟล์: {name})",
        "Reading PDF needs one extra package: pip install -e .[files] (file: {name})",
    ),
    "doc_encrypted": ("PDF นี้ใส่รหัสผ่านไว้ อ่านไม่ได้: {name}", "This PDF is password protected: {name}"),
    "doc_empty": (
        "ไม่พบข้อความในไฟล์ {name} อาจเป็นภาพสแกนหรือว่างเปล่า",
        "No text found in {name}; it may be a scan or empty.",
    ),
    "doc_failed": ("อ่านหรือสรุปไฟล์ {name} ไม่สำเร็จ", "Could not read or summarise {name}."),
    "doc_blind": (
        "(โมเดลนี้ดูรูปไม่ได้ จึงตอบโดยไม่เห็นรูป ลองเลือกโมเดลที่รองรับภาพ)",
        "(This model cannot see images, so it answered without them. Try a model that supports images.)",
    ),
    "doc_reading": ("กำลังอ่านและสรุปไฟล์…", "Reading and summarising files…"),
    "doc_looking": ("กำลังเตรียมรูปภาพ…", "Preparing pictures…"),
    "doc_default_image": ("ช่วยดูรูปที่แนบให้หน่อย", "Please look at the attached picture."),
    "doc_default_question": ("สรุปเนื้อหาของไฟล์ที่แนบให้หน่อย", "Please summarise the attached files."),
    "attach_unreadable": ("เปิดไฟล์ไม่ได้: {name}", "Cannot open: {name}"),
    "attach_binary": ("ไม่ใช่ไฟล์ข้อความ: {name}", "Not a text file: {name}"),
    "attach_empty": ("ไฟล์ว่าง: {name}", "Empty file: {name}"),
    "attach_folder": ("แนบโฟลเดอร์ไม่ได้: {name}", "Folders cannot be attached: {name}"),
    "attach_limit": ("แนบได้สูงสุด 5 ไฟล์", "At most 5 files"),
    "attach_budget": ("ข้อความยาวเกินไปถ้าแนบ {name}", "Too much text with {name}"),
    "attach_remove": ("เอาออก: {name}", "Remove: {name}"),
    "attach_secret": ("ชื่อไฟล์ดูเหมือนข้อมูลลับ: {name}", "This name looks like a secret: {name}"),
    "attach_cloud_title": ("ส่งไฟล์ไปโมเดลออนไลน์", "Send files to an online model"),
    "attach_cloud_body": (
        "ไฟล์ที่แนบ ({names}) จะถูกส่งไปที่ {host} ยืนยันไหมคะ?",
        "The attached files ({names}) will be sent to {host}. Continue?",
    ),
    "island_drop_magnet": (
        "ยืด Island รอเมื่อลากไฟล์เข้าใกล้",
        "Open the island when a file is dragged near it",
    ),
    "file_error": (
        "เลือกไฟล์ข้อความ UTF-8 ที่มีขนาดพอดีกับข้อความ 8,000 ตัวอักษร",
        "Choose a UTF-8 text file that fits the 8,000-character prompt limit.",
    ),
    "performance": ("โหมดการแสดงผล", "Visual quality"),
    "opacity": ("ความทึบแผงกระจก", "Glass opacity"),
    "glass_style": ("ผิวกระจก", "Glass finish"),
    "effort_button": ("คิด: {level}", "Thinking: {level}"),
    "effort_tip": (
        "ยิ่งคิดมาก ยิ่งละเอียด แต่รอนานกว่า (ขึ้นกับโมเดล)",
        "More thinking is more thorough but slower (depends on the model)",
    ),
    "effort_auto": ("อัตโนมัติ", "Automatic"),
    "effort_none": ("ปิด (เร็วสุด)", "Off (fastest)"),
    "effort_low": ("ต่ำ", "Low"),
    "effort_medium": ("กลาง", "Medium"),
    "effort_high": ("สูง", "High"),
    "effort_xhigh": ("สูงมาก", "Extra high"),
    "glass_clear": ("กระจกใส", "Clear"),
    "glass_frosted": ("กระจกขุ่นมัว", "Frosted"),
    "glass_off": ("ปิดกระจก (การ์ดทึบ)", "Off (solid cards)"),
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
    "try_search": ("ค้นข่าววันนี้", "Today's news"),
    "try_search_prompt": ("ค้นหาข่าวเด่นวันนี้ให้หน่อย", "Search today's top news for me"),
    "try_youtube": ("เปิดเพลงใน YouTube", "Music on YouTube"),
    "try_youtube_prompt": (
        "เปิด YouTube แล้วหาเพลงฟังสบาย ๆ ให้หน่อย",
        "Open YouTube and find some relaxing music",
    ),
    "try_screen": ("อธิบายหน้าจอนี้", "Explain my screen"),
    "try_screen_prompt": ("ช่วยดูหน้าจอตอนนี้แล้วอธิบายให้หน่อย", "Look at my screen and explain it"),
    "try_fingers": ("กล้อง: ชูกี่นิ้ว", "Camera: count fingers"),
    "try_fingers_prompt": ("เปิดกล้องแล้วดูว่าฉันชูกี่นิ้ว", "Open the camera and count my fingers"),
    "camera_card_on": ("เปิดอยู่", "On"),
    "camera_card_off": ("ปิดอยู่", "Off"),
    "camera_card_detail": ("ภาพอยู่ในเครื่อง ไม่ถูกบันทึก", "Pictures stay on this PC, never saved"),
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
    "settings_save": ("บันทึกการตั้งค่า", "Save settings"),
    "search_keys_note": (
        "คีย์ของบริการค้นหา (ไม่บังคับ): ใส่เฉพาะบริการที่คุณมีบัญชี ถ้าไม่ใส่ Fairy ยังค้นได้ด้วย Bing, DuckDuckGo, "
        "Wikipedia, Stack Overflow, GitHub และ OpenAlex คีย์เก็บใน Windows Credential Manager",
        "Search service keys (optional): only for services you have an account with. Without them Fairy still searches "
        "Bing, DuckDuckGo, Wikipedia, Stack Overflow, GitHub and OpenAlex. Keys are kept in Windows Credential Manager",
    ),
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
    "fairy_setup": (
        "Fairy เปิดโมเดลในเครื่องเอง ติดตั้งโมเดลได้จากปุ่มใช้โมเดลในเครื่อง",
        "Fairy runs the model on this PC. Install one with the local model button.",
    ),
    "local_button": (
        "ใช้โมเดลในเครื่อง",
        "Use a local model",
    ),
    "local_title": (
        "ใช้โมเดลในเครื่อง",
        "Use a local model",
    ),
    "local_subtitle": (
        "Fairy ดาวน์โหลดและเปิดโมเดลเอง ข้อความแชตไม่ออกจากเครื่อง",
        "Fairy downloads and runs the model. Chat text stays on this PC.",
    ),
    "local_file": (
        "{name}\n{size} · จาก {source} · สัญญาอนุญาต {licence}",
        "{name}\n{size} · from {source} · licence {licence}",
    ),
    "local_ready": (
        "ไฟล์ครบแล้ว ไม่ต้องดาวน์โหลด",
        "Everything is here. Nothing to download.",
    ),
    "local_total": (
        "ดาวน์โหลดรวม {size}",
        "Total download {size}",
    ),
    "local_place": (
        "เก็บที่ {folder}\nพื้นที่ว่าง {free}",
        "Saved in {folder}\n{free} free",
    ),
    "local_vision": (
        "ดูภาพได้ (โหลดไฟล์เพิ่ม)",
        "Can see images (an extra file)",
    ),
    "local_download": (
        "ดาวน์โหลด",
        "Download",
    ),
    "local_use": (
        "ใช้โมเดลนี้",
        "Use this model",
    ),
    "local_own": (
        "ใช้ไฟล์ที่มีอยู่",
        "Use my own file",
    ),
    "local_clean": (
        "ลบไฟล์ค้าง",
        "Delete unfinished files",
    ),
    "local_cleaned": (
        "ลบไฟล์ค้างแล้ว {count} ไฟล์",
        "Deleted {count} unfinished files",
    ),
    "local_pick": (
        "เลือกไฟล์โมเดล GGUF (ไฟล์ของคุณยังไม่ได้ตรวจสอบแหล่งที่มา ใช้ไฟล์จากแหล่งที่เชื่อถือได้เท่านั้น)",
        "Choose a GGUF model (your own file is not verified: only use trusted sources)",
    ),
    "local_pick_vision": (
        "เลือกไฟล์ดูภาพ mmproj (กดยกเลิกเพื่อข้าม)",
        "Choose the mmproj vision file (Cancel to skip)",
    ),
    "local_engine_confirm": (
        "ต้องดาวน์โหลดเอนจิน {size} จาก {source} เก็บที่ {folder}",
        "The engine ({size}) will be downloaded from {source} into {folder}.",
    ),
    "local_progress": (
        "ความคืบหน้าการดาวน์โหลด",
        "Download progress",
    ),
    "local_working": (
        "กำลังติดตั้ง…",
        "Installing…",
    ),
    "local_got": (
        "ได้แล้ว {done} จาก {total}",
        "{done} of {total}",
    ),
    "local_checking": (
        "กำลังตรวจไฟล์…",
        "Checking the files…",
    ),
    "local_offline": (
        "อยู่ในโหมดออฟไลน์ จึงไม่ดาวน์โหลด",
        "Offline mode: nothing is downloaded.",
    ),
    "local_error_space": (
        "พื้นที่ดิสก์ไม่พอหรือเขียนไฟล์ไม่ได้",
        "Not enough disk space, or the file could not be written.",
    ),
    "local_error_host": (
        "ที่อยู่ดาวน์โหลดไม่อยู่ในรายชื่อที่อนุญาต จึงหยุด",
        "Stopped: the download address is not an allowed source.",
    ),
    "local_error_size": (
        "ไฟล์ที่ได้มีขนาดไม่ตรง จึงลบแล้ว",
        "The file had the wrong size and was deleted.",
    ),
    "local_error_hash": (
        "ไฟล์ไม่ตรงกับค่าตรวจสอบ จึงลบแล้ว ลองใหม่ได้",
        "The file failed its checksum and was deleted. Try again.",
    ),
    "local_error_network": (
        "ดาวน์โหลดไม่สำเร็จ กดดาวน์โหลดอีกครั้งเพื่อต่อจากเดิม",
        "The download failed. Press download again to resume.",
    ),
    "local_error_cancelled": (
        "ยกเลิกแล้ว ส่วนที่โหลดได้ยังเก็บไว้ต่อครั้งหน้า",
        "Cancelled. The downloaded part is kept for next time.",
    ),
    "local_error_archive": (
        "แตกไฟล์เอนจินไม่ได้",
        "The engine archive could not be unpacked.",
    ),
    "local_error_file": (
        "เปิดไฟล์ไม่ได้ หรือไม่ใช่ไฟล์ GGUF",
        "The file could not be opened, or it is not a GGUF file.",
    ),
    "local_error_unknown": (
        "ติดตั้งไม่สำเร็จ",
        "The installation failed.",
    ),
    "local_loading": ("กำลังโหลดโมเดล…", "Loading the model…"),
    "local_change": ("เปลี่ยนโฟลเดอร์ติดตั้ง…", "Change install folder…"),
    "local_folder_denied": (
        "เขียนไฟล์ลงโฟลเดอร์นี้ไม่ได้ เลือกโฟลเดอร์อื่น",
        "Fairy cannot write to this folder. Choose another one.",
    ),
    "local_scan": (
        "ใช้โฟลเดอร์โมเดลที่มีอยู่…",
        "Use a folder of models…",
    ),
    "local_scan_pick": (
        "เลือกโฟลเดอร์ที่มีโมเดล AI (GGUF)",
        "Choose the folder with your GGUF models",
    ),
    "local_scan_vision": (
        "เลือกโฟลเดอร์ไฟล์ดูภาพ ถ้าแยกไว้ (กดยกเลิกเพื่อข้าม)",
        "Choose the vision folder if it is separate (Cancel to skip)",
    ),
    "local_scan_none": (
        "ไม่พบไฟล์โมเดล GGUF ในโฟลเดอร์นี้",
        "No GGUF model was found there.",
    ),
    "local_scan_choose": (
        "เลือกโมเดลที่จะใช้ (ไฟล์ของคุณยังไม่ได้ตรวจสอบแหล่งที่มา)",
        "Choose the model to use (your files are not verified)",
    ),
    "local_scan_item": (
        "{name} · ดูภาพได้",
        "{name} · can see images",
    ),
    "local_scan_plain": (
        "{name}",
        "{name}",
    ),
    "perf_title": (
        "ประสิทธิภาพ",
        "Performance",
    ),
    "perf_subtitle": (
        "Fairy ใช้เครื่องนี้แค่ไหน มีผลกับคำถามถัดไป",
        "How much of this PC the model uses. Applies to the next question.",
    ),
    "perf_mode": (
        "โหมด",
        "Mode",
    ),
    "perf_mode_saving": (
        "ประหยัดหน่วยความจำ",
        "Save memory",
    ),
    "perf_mode_balanced": (
        "สมดุล",
        "Balanced",
    ),
    "perf_mode_fast": (
        "เร็ว",
        "Fast",
    ),
    "perf_device": (
        "ประมวลผลด้วย",
        "Run on",
    ),
    "perf_device_auto": (
        "อัตโนมัติ (การ์ดจอ ถ้าไม่ได้ใช้ CPU)",
        "Automatic (graphics card, else CPU)",
    ),
    "perf_device_gpu": (
        "การ์ดจอเท่านั้น",
        "Graphics card only",
    ),
    "perf_device_cpu": (
        "CPU เท่านั้น",
        "CPU only",
    ),
    "perf_context": (
        "ความยาวบริบท",
        "Context length",
    ),
    "perf_by_mode": (
        "ตามโหมด",
        "As the mode says",
    ),
    "perf_layers": (
        "เลเยอร์บนการ์ดจอ",
        "Layers on the graphics card",
    ),
    "perf_threads": (
        "เธรด CPU",
        "CPU threads",
    ),
    "perf_auto": (
        "อัตโนมัติ",
        "Automatic",
    ),
    "perf_note": (
        "โหมดเร็วกันหน่วยความจำการ์ดจอสำรองน้อยลง เครื่องอาจหน่วง หรือโมเดลเปิดไม่ได้ถ้าโปรแกรมอื่นใช้การ์ดจออยู่ บริบทที่สั้นลงจำบทสนทนาและทำงานยาว ๆ ได้น้อยลง",
        "Fast leaves less video memory spare: the PC may stutter, or the model may fail to load while other apps use the card. A shorter context remembers less and limits long tasks.",
    ),
    "perf_idle": (
        "ยังไม่ได้โหลดโมเดล ค่าความเร็วจะแสดงหลังถามครั้งแรก",
        "No model is loaded. Speeds appear after the first question.",
    ),
    "perf_unknown": (
        "ยังไม่ทราบ",
        "not known yet",
    ),
    "perf_speed": (
        "{value} โทเค็น/วินาที",
        "{value} tokens/s",
    ),
    "perf_report": (
        "กำลังใช้: {device}\nเวลาโหลด: {seconds} วินาที\nเลเยอร์บนการ์ดจอ: {layers}\nอ่านคำถาม: {read}\nตอบ: {write}",
        "Running on: {device}\nLoad time: {seconds} s\nLayers on the card: {layers}\nReading: {read}\nAnswering: {write}",
    ),
    "perf_unload": (
        "ถอดโมเดลออกจากหน่วยความจำ",
        "Unload the model",
    ),
    "perf_save": (
        "บันทึก",
        "Save",
    ),
    "perf_flash": (
        "Flash Attention (เร็วขึ้น ใช้หน่วยความจำน้อยลง)",
        "Flash attention (faster, less memory)",
    ),
    "perf_kv": (
        "ความแม่นของแคชความจำ",
        "Memory cache precision",
    ),
    "perf_kv_q8_0": (
        "บีบอัด q8_0 (ประหยัด VRAM)",
        "Compressed q8_0 (saves video memory)",
    ),
    "perf_kv_f16": (
        "เต็ม f16",
        "Full f16",
    ),
    "perf_keep": (
        "ค้างโมเดลไว้",
        "Keep the model loaded",
    ),
    "perf_keep_120": (
        "2 นาที",
        "2 minutes",
    ),
    "perf_keep_600": (
        "10 นาที",
        "10 minutes",
    ),
    "perf_keep_1800": (
        "30 นาที",
        "30 minutes",
    ),
    "perf_keep_3600": (
        "1 ชั่วโมง",
        "1 hour",
    ),
    "perf_keep_-1": (
        "จนกว่าจะปิด Fairy",
        "Until Fairy closes",
    ),
    "perf_preload": (
        "โหลดโมเดลรอไว้ตั้งแต่เปิด Fairy",
        "Load the model when Fairy opens",
    ),
    "models_title": (
        "จัดการโมเดล",
        "Manage models",
    ),
    "models_subtitle": (
        "โมเดลที่ Fairy เปิดเองได้",
        "Models Fairy can run itself",
    ),
    "models_none": (
        "ยังไม่มีโมเดล เพิ่มจากหน้าใช้โมเดลในเครื่อง",
        "No models yet. Add one from the local model window.",
    ),
    "models_sees": (
        "ดูภาพได้",
        "sees images",
    ),
    "models_owned": (
        "Fairy ดาวน์โหลด",
        "downloaded by Fairy",
    ),
    "models_yours": (
        "ไฟล์ของคุณ",
        "your file",
    ),
    "models_use": (
        "ใช้โมเดลนี้",
        "Use this model",
    ),
    "models_delete": (
        "ลบไฟล์",
        "Delete files",
    ),
    "models_forget": (
        "เอาออกจากรายการ",
        "Remove from list",
    ),
    "models_confirm_delete": (
        "ไฟล์ที่ Fairy ดาวน์โหลดจะถูกลบถาวร",
        "The files Fairy downloaded will be deleted for good.",
    ),
    "models_confirm_forget": (
        "ไฟล์ของคุณยังอยู่ที่เดิม แค่ไม่แสดงใน Fairy",
        "Your file stays where it is. Fairy just stops listing it.",
    ),
    "models_eyes_on": (
        "เพิ่มไฟล์ดูภาพ…",
        "Add a vision file…",
    ),
    "models_eyes_off": (
        "เลิกใช้ไฟล์ดูภาพ",
        "Stop using the vision file",
    ),
    "local_error_rate": (
        "ถูกจำกัดจำนวนคำขอ รอสักครู่แล้วลองใหม่",
        "Too many requests. Wait a moment and try again.",
    ),
    "local_error_protocol": (
        "ได้ข้อมูลที่ใช้ไม่ได้จากต้นทาง",
        "The source sent something Fairy cannot use.",
    ),
    "search_title": (
        "ค้นหาและติดตั้งโมเดล",
        "Search and install models",
    ),
    "search_subtitle": (
        "ค้นจาก Hugging Face ส่งเฉพาะคำค้นและชื่อโมเดล ไม่ส่งข้อความแชต",
        "Searches Hugging Face. Only the search words and model names are sent.",
    ),
    "search_words": (
        "ชื่อโมเดล เช่น gemma หรือ qwen",
        "A model name, such as gemma or qwen",
    ),
    "search_order": ("เรียงผลค้นหาตาม", "Sort results by"),
    "search_order_downloads": ("ดาวน์โหลดมากสุด", "Most downloaded"),
    "search_order_likes": ("ถูกใจมากสุด", "Most liked"),
    "search_order_lastModified": ("อัปเดตล่าสุด", "Recently updated"),
    "search_order_createdAt": ("ใหม่ล่าสุด", "Newest"),
    "search_updated": (" · อัปเดต {date}", " · updated {date}"),
    "search_folder": ("📁 เก็บโมเดลไว้ที่: {folder}  (ไดรฟ์นี้ว่าง {free})", "📁 Models are saved in: {folder}  ({free} free)"),
    "search_folder_change": ("เลือกโฟลเดอร์เอง…", "Browse for a folder…"),
    "search_folder_open": ("เปิดโฟลเดอร์", "Open folder"),
    "search_folder_set": (
        "เปลี่ยนที่เก็บแล้ว โมเดลที่โหลดไว้ก่อนยังอยู่ที่เดิม",
        "Folder changed. Models downloaded before stay where they are.",
    ),
    "search_drive": ("ย้ายไปไดรฟ์อื่น…", "Put them on another drive…"),
    "search_drive_item": ("ไดรฟ์ {drive}  ว่าง {free}", "Drive {drive}  {free} free"),
    "search_start": (
        "กดปุ่มหมวดด้านบน หรือพิมพ์ชื่อโมเดลแล้วกด “ค้นหา”",
        "Press a button above, or type a name and press Search.",
    ),
    "search_pick": ("เลือกโมเดลทางซ้ายก่อน", "Choose a model on the left first."),
    "search_quick_thai": ("ภาษาไทย", "Thai"),
    "search_quick_gemma": ("Gemma", "Gemma"),
    "search_quick_qwen": ("Qwen", "Qwen"),
    "search_quick_llama": ("Llama", "Llama"),
    "search_quick_code": ("เขียนโค้ด", "Code"),
    "search_quick_vision": ("ดูภาพได้", "Sees images"),
    "search_quick_new": ("มาใหม่", "New"),
    "search_size": ("ขนาด {size}", "size {size}"),
    "search_by": ("โดย {author}", "by {author}"),
    "search_tag_thai": ("ภาษาไทย", "Thai"),
    "search_tag_vision": ("ดูภาพ", "vision"),
    "search_tag_code": ("เขียนโค้ด", "code"),
    "search_tag_reasoning": ("คิดหลายขั้น", "reasoning"),
    "search_best": ("★ แนะนำ · ", "★ Suggested · "),
    "search_go": (
        "ค้นหา",
        "Search",
    ),
    "search_busy": (
        "กำลังค้นหา…",
        "Searching…",
    ),
    "search_none": (
        "ไม่พบโมเดล",
        "No models found.",
    ),
    "search_repo": (
        "{name}\n{kind}\n⬇ {downloads} · ♥ {likes} · {license}",
        "{name}\n{kind}\n⬇ {downloads} · ♥ {likes} · {license}",
    ),
    "search_gated": (
        "{name}\nต้องใช้บัญชี Hugging Face ยังติดตั้งในแอปไม่ได้",
        "{name}\nNeeds a Hugging Face account; cannot be installed here yet.",
    ),
    "search_unknown_license": (
        "ไม่ระบุสัญญา",
        "no licence stated",
    ),
    "search_no_files": (
        "โมเดลนี้ไม่มีไฟล์ที่ติดตั้งได้",
        "This model has no file that can be installed.",
    ),
    "search_models": (
        "โมเดลที่พบ",
        "Models found",
    ),
    "search_files": (
        "ไฟล์ของโมเดลที่เลือก (ป้ายความพอดีเป็นการประมาณ)",
        "Files of the chosen model (the fit is a guess)",
    ),
    "search_fit_gpu": (
        "น่าจะลงการ์ดจอ",
        "should fit the card",
    ),
    "search_fit_mixed": (
        "ใช้ CPU ร่วม อาจช้า",
        "uses the CPU too, may be slow",
    ),
    "search_fit_big": (
        "ใหญ่เกินเครื่อง",
        "too big for this PC",
    ),
    "search_vision": (
        "ดูภาพได้ (+{size})",
        "Can see images (+{size})",
    ),
    "search_install": (
        "ติดตั้ง",
        "Install",
    ),
    "search_confirm": (
        "{repo}\n{files}\n\nดาวน์โหลดรวม {size} จาก huggingface.co\nสัญญาอนุญาต: {license} (อ่านเงื่อนไขที่หน้าโมเดลก่อนใช้)\nเก็บที่ {folder}\n\nการตรวจไฟล์ยืนยันว่าตรงกับต้นทาง ไม่ได้รับรองผู้เผยแพร่",
        "{repo}\n{files}\n\nTotal download {size} from huggingface.co\nLicence: {license} (read the model page first)\nSaved in {folder}\n\nThe checksum proves the file matches the source, not that the publisher is trustworthy.",
    ),
    "search_too_big": (
        "\n\nคำเตือน: ไฟล์นี้น่าจะใหญ่เกินเครื่อง",
        "\n\nWarning: this file is probably too big for this PC.",
    ),
    "engine_title": (
        "รุ่นเอนจิน",
        "Engine version",
    ),
    "engine_subtitle": (
        "อัปเดต llama.cpp หรือย้อนไปรุ่นเดิม รุ่นเก่าไม่ถูกลบ",
        "Update llama.cpp or go back. Older builds are kept.",
    ),
    "engine_now": (
        "กำลังใช้: {build}",
        "In use: {build}",
    ),
    "engine_none": (
        "ยังไม่ได้ติดตั้ง",
        "not installed",
    ),
    "engine_tested": (
        "{build} (รุ่นที่ทดสอบกับ Fairy)",
        "{build} (tested with Fairy)",
    ),
    "engine_untested": (
        "{build} (ยังไม่ได้ทดสอบกับ Fairy)",
        "{build} (not tested with Fairy)",
    ),
    "engine_use": (
        "ใช้รุ่นนี้",
        "Use this build",
    ),
    "engine_check": (
        "ตรวจรุ่นใหม่",
        "Check for a newer build",
    ),
    "engine_checking": (
        "กำลังถาม GitHub…",
        "Asking GitHub…",
    ),
    "engine_latest": (
        "รุ่นล่าสุด {build} ติดตั้งแล้ว",
        "The newest build, {build}, is already installed.",
    ),
    "engine_confirm": (
        "ดาวน์โหลด llama.cpp {build} ({size}) จาก github.com เก็บที่ {folder}\n\nรุ่นนี้อาจยังไม่ได้ทดสอบกับ Fairy ถ้าเปิดโมเดลไม่ได้ ให้กลับมาเลือกรุ่นเดิม",
        "Download llama.cpp {build} ({size}) from github.com into {folder}?\n\nIt may be untested with Fairy. If models stop loading, come back and choose the old build.",
    ),
    "engine_switched": (
        "จะใช้ {build} กับคำถามถัดไป",
        "{build} is used from the next question.",
    ),
    "local_close": (
        "ปิด",
        "Close",
    ),
    "local_tab_mine": (
        "โมเดลของฉัน",
        "My models",
    ),
    "local_tab_find": (
        "หาโมเดลใหม่",
        "Get a model",
    ),
    "local_tab_settings": (
        "ตั้งค่า",
        "Settings",
    ),
    "local_empty": (
        "ยังไม่มีโมเดล เลือกได้สองทาง: ติดตั้งโมเดลแนะนำ หรือใช้ของที่มีอยู่ในเครื่อง",
        "No model yet. Install the recommended one, or use files you already have.",
    ),
    "local_recommend": (
        "ติดตั้งโมเดลแนะนำ",
        "Install the recommended model",
    ),
    "local_suggested": (
        "โมเดลแนะนำ: {name}",
        "Recommended: {name}",
    ),
    "local_now_none": (
        "ยังไม่ได้เลือกโมเดลในเครื่อง",
        "No local model is in use",
    ),
    "local_now_chosen": (
        "ใช้ {name} · จะโหลดเมื่อถามคำถามแรก",
        "Using {name} · loads at the first question",
    ),
    "local_now_ready": (
        "พร้อมใช้: {name} · {device}",
        "Ready: {name} · {device}",
    ),
    "models_using": (
        "ใช้อยู่",
        "in use",
    ),
    "perf_hint_saving": (
        "ใช้ทรัพยากรน้อย",
        "Light on the PC",
    ),
    "perf_hint_balanced": (
        "แนะนำ",
        "Recommended",
    ),
    "perf_hint_fast": (
        "ใช้เครื่องเต็มที่ขึ้น",
        "Uses more of the PC",
    ),
    "perf_advanced": (
        "ขั้นสูง",
        "Advanced",
    ),
    "perf_saved": (
        "บันทึกแล้ว มีผลกับคำถามถัดไป",
        "Saved. Applies to the next question.",
    ),
    "slow_button": (
        "ทำไมช้า?",
        "Why is it slow?",
    ),
    "slow_looking": (
        "กำลังตรวจเครื่อง…",
        "Checking this PC…",
    ),
    "slow_failed": (
        "ตรวจไม่สำเร็จ",
        "The check failed.",
    ),
    "slow_fine": (
        "ไม่พบอะไรผิดปกติ โมเดลและเครื่องดูพร้อมดี",
        "Nothing stands out: the model and this PC look fine.",
    ),
    "slow_on_cpu": (
        "โมเดลรันบน CPU ทั้งหมด จึงช้า ตั้ง ขั้นสูง → ประมวลผลด้วย เป็นอัตโนมัติ และปิดโปรแกรมที่ใช้การ์ดจอ",
        "The whole model runs on the CPU. Set Advanced → Run on to automatic, and close apps using the graphics card.",
    ),
    "slow_split": (
        "โมเดลลงการ์ดจอได้ {on} จาก {total} เลเยอร์ ส่วนที่เหลือใช้ CPU ลองโมเดลเล็กลง หรือเทียบกับโหมด CPU อย่างเดียว",
        "Only {on} of {total} layers fit on the card; the rest use the CPU. Try a smaller model, or compare with CPU only.",
    ),
    "slow_slow_writing": (
        "ตอบได้แค่ {speed} โทเค็นต่อวินาที โมเดลนี้หนักเกินไปสำหรับค่าปัจจุบัน",
        "It writes only {speed} tokens a second: this model is heavy for these settings.",
    ),
    "slow_too_big": (
        "ไฟล์โมเดล {size} GB ใหญ่กว่าหน่วยความจำการ์ดจอ {card} GB ใช้โมเดลเล็กกว่านี้จะเร็วขึ้นมาก",
        "The model file ({size} GB) is larger than the card's memory ({card} GB). A smaller model will be much faster.",
    ),
    "slow_low_ram": (
        "แรมว่างเหลือ {free} GB ปิดโปรแกรมที่ไม่ใช้ เช่น เกม หรือแท็บเบราว์เซอร์",
        "Only {free} GB of RAM is free. Close apps you are not using, such as games or browser tabs.",
    ),
    "slow_card_busy": (
        "การ์ดจอว่างเหลือ {free} MB มีโปรแกรมอื่นใช้อยู่ ปิดเกมหรือโปรแกรมกราฟิกก่อนโหลดโมเดล",
        "Only {free} MB of card memory is free: another program is using it.",
    ),
    "slow_other_ai": (
        "{apps} เปิดอยู่ ถ้าโหลดโมเดลไว้จะแย่งหน่วยความจำกับ Fairy ปิดได้ถ้าไม่ใช้",
        "{apps} is open. A model loaded there competes with Fairy for memory; close it if unused.",
    ),
    "slow_not_loaded": (
        "โมเดลยังไม่ถูกโหลด คำถามแรกต้องรอโหลดก่อน เปิด “โหลดโมเดลรอไว้ตั้งแต่เปิด Fairy” ได้",
        "The model is not loaded, so the first question waits for it. “Load when Fairy opens” avoids that.",
    ),
    "slow_slow_load": (
        "การโหลดโมเดลใช้ {seconds} วินาที ตั้งให้ค้างโมเดลนานขึ้น หรือย้ายไฟล์ไปไดรฟ์ที่เร็วกว่า",
        "Loading took {seconds} s. Keep the model loaded longer, or move the file to a faster drive.",
    ),
    "slow_memory_learning": (
        "หลังตอบ Fairy ใช้โมเดลคัดสิ่งที่ควรจำ คำถามที่ถามต่อทันทีต้องรอ ปิดการจำอัตโนมัติได้ในหน้าความจำ",
        "After a reply the model picks what to remember, so a quick next question waits. Turn automatic memory off if that matters.",
    ),
    "slow_web_checks": (
        "โหมดค้นเว็บเป็นอัตโนมัติ บางคำถามถูกถามโมเดลก่อนว่าต้องค้นไหม และการค้นเว็บใช้เวลาเพิ่ม",
        "Web search is automatic: some questions first ask the model whether to search, and searching takes time.",
    ),
    "timeline_title": (
        "สิ่งที่ Fairy ทำ",
        "What Fairy did",
    ),
    "timeline_subtitle": (
        "30 วันล่าสุด เก็บในเครื่องนี้เท่านั้น",
        "The last 30 days, kept on this PC only",
    ),
    "timeline_kind_goal": (
        "คำสั่งคุมจอ",
        "Screen request",
    ),
    "timeline_kind_step": (
        "ขั้นตอนบนจอ",
        "Screen step",
    ),
    "timeline_kind_result": (
        "ผลลัพธ์",
        "Result",
    ),
    "timeline_kind_memory": (
        "จำเรื่องใหม่",
        "Remembered",
    ),
    "timeline_kind_code": (
        "แก้ไฟล์",
        "File change",
    ),
    "timeline_can_undo": (
        "ย้อนได้",
        "can be undone",
    ),
    "timeline_undo": (
        "ย้อนกลับ",
        "Undo",
    ),
    "timeline_clear": (
        "ล้างประวัติบนจอ",
        "Clear screen history",
    ),
    "timeline_keep": (
        "บันทึกสิ่งที่ Fairy ทำบนจอ (ซ่อนช่องรหัสผ่าน)",
        "Record what Fairy does on screen (private fields are hidden)",
    ),
    "timeline_empty": (
        "ยังไม่มีรายการ",
        "Nothing yet.",
    ),
    "timeline_no_undo": (
        "การคลิกและพิมพ์ในโปรแกรมอื่นย้อนกลับไม่ได้",
        "Clicks and typing in other programs cannot be undone.",
    ),
    "timeline_no_undo_code": (
        "ย้อนแล้ว หรือเป็นการแก้ก่อนมีประวัตินี้",
        "Already undone, or changed before this history existed.",
    ),
    "timeline_confirm_memory": (
        "ให้ Fairy ลืมเรื่องนี้ใช่ไหม\n\n{what}",
        "Make Fairy forget this?\n\n{what}",
    ),
    "timeline_confirm_code": (
        "คืนไฟล์นี้เป็นแบบก่อนที่ Fairy แก้ใช่ไหม\n\n{what}",
        "Put this file back as it was before Fairy's change?\n\n{what}",
    ),
    "timeline_confirm_clear": (
        "ลบรายการคุมจอทั้งหมดถาวร ความจำและสำเนาไฟล์ไม่ถูกลบ",
        "Delete all screen history for good. Memories and file copies stay.",
    ),
    "timeline_done": (
        "ย้อนกลับแล้ว",
        "Undone.",
    ),
    "timeline_changed": (
        "ไม่ได้ย้อน เพราะถูกแก้หลังจากนั้นแล้ว ของใหม่ยังอยู่ครบ",
        "Not undone: it was edited since, and your edits are kept.",
    ),
    "timeline_gone": (
        "ย้อนไม่ได้ ไม่พบของเดิมแล้ว",
        "Cannot undo: it is no longer there.",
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
    "close_hide": ("ซ่อนแชต (Fairy ยังทำงานอยู่)", "Hide the chat (Fairy keeps running)"),
    "tray_open": ("เปิดแชต", "Open the chat"),
    "tray_quit": ("ออกจาก Fairy", "Quit Fairy"),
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
    Failure.ENGINE: (
        "เปิดโมเดลในเครื่องไม่สำเร็จ ลองปิดโปรแกรมที่กินแรม เช่น LM Studio หรือเกม แล้วลองใหม่",
        "The local model could not start. Close memory-heavy apps such as LM Studio or games, "
        "then try again.",
    ),
    Failure.CONTEXT: (
        "ข้อความยาวเกินบริบทของโมเดล เริ่มแชตใหม่ หรือเพิ่มความยาวบริบทในหน้าประสิทธิภาพ",
        "This is longer than the model's context. Start a new chat, or raise the context length.",
    ),
    Failure.VISION: (
        "โมเดลนี้ยังดูภาพไม่ได้ ต้องเพิ่มไฟล์ดูภาพ (mmproj)",
        "This model cannot see images. Add its vision (mmproj) file.",
    ),
}


class Strings:
    def __init__(self, language: str = "th") -> None:
        self.language = language

    def __call__(self, key: str, **values: object) -> str:
        return STRINGS[key][self.language == "en"].format(**values)

    def error(self, failure: Failure) -> str:
        return ERRORS[failure][self.language == "en"]
