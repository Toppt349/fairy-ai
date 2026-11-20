# Fairy AI development instructions

1. Inspect `git status --short --branch`. Read [PROJECT_STATE.md](PROJECT_STATE.md), [ROADMAP.md](ROADMAP.md) and [ARCHITECTURE.md](ARCHITECTURE.md) before editing.
2. Use Python 3.12+ and the existing Qt desktop entry point. Keep inference and storage independent of Qt. Preserve the Thai-first string catalog and English translations. Avoid Rust, Tauri, hardcoded model IDs and unrelated product features.
3. Preserve existing conversations, configuration and user changes. Use parameterized SQLite queries and migrations for schema changes. Keep provider tokens in Windows Credential Manager and omit them from errors and fixtures. Keep credentials and chat data out of the checkout.
4. Require explicit cloud consent before conversation data leaves the device. Treat provider, document and web content as untrusted input. Future tools must validate inputs and check permissions before acting. Record verifiable outcomes and protect cancellation.
5. Implement one testable milestone at a time. Run the commands in [README.md](README.md). For UI changes, exercise the Windows UI at supported sizes. Add regression tests for changed behaviors and use controlled test data.
6. Before handoff, update [PROJECT_STATE.md](PROJECT_STATE.md), [CHANGELOG.md](CHANGELOG.md) and [ROADMAP.md](ROADMAP.md), recording actual test results and the next exact task. Update [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) when adding dependencies. Use a separate worktree for parallel editing and preserve uncommitted changes. Record a local commit where appropriate.
