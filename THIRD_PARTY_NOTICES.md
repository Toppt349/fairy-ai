# Third-party notices

The project installs Python packages from upstream wheels. It does not vendor their binaries, images or source. Preserve the notices shipped in the installed packages if creating a distribution and verify the complete transitive license inventory against the exact shipped versions.

| Component | Decision and compatibility | License or upstream notice |
| --- | --- | --- |
| Qt for Python and Shiboken via PySide6-Essentials | Selected for native Widgets and signals. Qt 6.11 and Python 3.12 were tested on Windows 11 x64. Essentials avoids Qt WebEngine and optional Addons. [Windows support](https://doc.qt.io/qtforpython-6.11/overviews/qtdoc-windows.html) | [Qt for Python licensing](https://doc.qt.io/qtforpython-6/licenses.html), LGPLv3/GPLv3 and commercial options. Check individual Qt modules and their bundled notices before redistribution. |
| HTTPX | Selected for async cancellation, HTTPS, streaming and mockable transports on Python 3.12. No inference libraries in the desktop process. [Documentation](https://www.python-httpx.org/async/) | [BSD-3-Clause, Encode OSS Ltd](https://github.com/encode/httpx/blob/master/LICENSE.md) |
| SQLite via CPython | Uses the Windows Python distribution's built-in SQLite module for local transactions without a server. [Documentation](https://docs.python.org/3.12/library/sqlite3.html) | [SQLite public domain dedication](https://www.sqlite.org/copyright.html) |
| Ruff | Development-only formatter and lint tool. Windows x64 wheel tested. [PyPI](https://pypi.org/project/ruff/) | [MIT, Astral Software Inc.](https://github.com/astral-sh/ruff/blob/main/LICENSE) |
| LM Studio, Ollama and llama.cpp | Run separately and communicate through documented HTTP interfaces. The app ships no model weights. [LM Studio endpoints](https://lmstudio.ai/docs/developer/openai-compat) · [Ollama streaming](https://docs.ollama.com/api/streaming) · [llama.cpp](https://github.com/ggml-org/llama.cpp) | Refer to each installed server and model's upstream terms. |
| pywebview and LangGraph | Evaluated for the webview shell and a later agent runtime. Neither is installed as a project dependency. | [pywebview](https://github.com/r0x0r/pywebview) · [LangGraph MIT license](https://github.com/langchain-ai/langgraph/blob/main/LICENSE) |

The native welcome panel combines original procedural graphics with the user's locally installed eye image. Keep this image outside distributed packages until distribution rights are established.
