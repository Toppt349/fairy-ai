# Claude Code handoff

Use [AGENTS.md](AGENTS.md) as the shared project instructions. Start with [PROJECT_STATE.md](PROJECT_STATE.md) for the latest milestone and tests. Refer to [ARCHITECTURE.md](ARCHITECTURE.md), [ROADMAP.md](ROADMAP.md), and [README.md](README.md) for design, phase boundaries and commands. Record continuity in this repository before ending a session.

## Continue the Fairy AI project

Work in `D:\FAIRY_AI`. Start with `git status --short --branch` and `git log -8 --oneline`, then read AGENTS.md, PROJECT_STATE.md, ARCHITECTURE.md, ROADMAP.md, README.md and CHANGELOG.md. Preserve the existing Python 3.12 Qt desktop app, the user's local configuration and conversations, original Fairy eye artwork, Island and Thai-first interface. Windows-MCP runs separately with Python 3.14. The separately installed `D:\FAIRY` supplies optional Qwen3-ASR assets.

### First milestone

Use the normal chat and Island entry points. The launch-only path has been verified with real Notepad and Calculator in an isolated profile. Try Chrome and the other supported aliases. Then test “เปิด Notepad แล้วพิมพ์สวัสดีมาสเตอร์” on an idle desktop with explicit keyboard permission. Verify a fresh tab and the final text via UI Automation. Respect Windows-MCP takeover and stop when the user resumes control. Use controlled text and never rely on a model's success claim. Measure the cold launch path separately from app startup.

### Continue the other work in testable milestones

1. **Web research.** Preserve Auto, Verify, Deep and Offline, search consent and sources saved with the response. Test Brave and Tavily using authorized keys and SearXNG using an authorized instance. Use a Thai and English query set, record fallback and citation quality, and recheck the live GitHub-to-local-model latency. The public GitHub/Python retrieval tests passed. Broad search adapters used controlled data. Gemma did not finish the live grounding run within its 110-second test limit.
2. **Voice.** Keep Qwen3-ASR local with Whisper fallback. Test the user's real Thai/English wake words on the approved microphone, plus mixed-language dictation, latency, background noise and readback interruption. Keep recordings out of the repository.
3. **Dynamic Island.** Preserve the spring interaction, original layered eye, compact thinking indicator, latest-reply preview and soft reply chime. Inspect at 1366×768 and 1920×1080 with 100% and 150% scaling. Remaining acceptance includes mixed-DPI monitors, fullscreen behavior, Narrator and chime volume on the user's speakers and headset.
4. **Models and persona.** Preserve Thai-first behavior, local/cloud provider selection and cloud consent. Run authenticated provider checks only with authorized credentials. Use the existing provider adapters, credential store and SQLite migrations.

For each milestone, run the README checks, separate controlled tests from live results, and update PROJECT_STATE.md, CHANGELOG.md and ROADMAP.md. Record the next exact acceptance task and a local commit. Report verified results and remaining blockers in Thai.
