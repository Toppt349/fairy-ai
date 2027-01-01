# Third-party notices

## Optional local CUDA engine

The [llama.cpp b13866 release](https://github.com/ggml-org/llama.cpp/releases/tag/b13866) provides the MIT-licensed Windows x64 engine. The CUDA 13.5 archive and companion runtime were verified against the release SHA-256 digests and installed outside the checkout. NVIDIA runtime libraries remain subject to NVIDIA licensing. NVML is queried through the installed Windows driver.

## Optional CUDA reference voice

Optional local runtime under voice-reference/cuda124, outside the checkout. [ONNX Runtime GPU 1.24.4](https://pypi.org/project/onnxruntime-gpu/1.24.4/) (MIT) and NVIDIA packages nvidia-cublas-cu12 12.9.1.4, nvidia-cuda-runtime-cu12 12.9.79, nvidia-cuda-nvrtc-cu12 12.9.86, nvidia-cufft-cu12 11.4.1.4 and nvidia-cudnn-cu12 9.10.2.21 are installed separately. See included licenses and [NVIDIA SDK terms](https://developer.nvidia.com/cuda-toolkit-archive). No binaries redistributed. Design references include [DakeQQ F5-TTS-ONNX](https://github.com/DakeQQ/F5-TTS-ONNX) and [ONNX Runtime I/O binding](https://onnxruntime.ai/docs/performance/tune-performance/iobinding.html). No replacement model or third-party inference script was bundled.

## Optional personal reference voice

Local assets outside the checkout include [F5-TH-ONNX](https://huggingface.co/VIZINTZOR/F5-TH-ONNX) revision 91eaf6026e24b1db5338aa302eba288b9732b220, [Vachana G2P 0.0.3](https://pypi.org/project/vachana-g2p/), [PyThaiNLP 5.1.2](https://pypi.org/project/pythainlp/) and [ONNX Runtime DirectML 1.24.4](https://pypi.org/project/onnxruntime-directml/). See upstream terms and installed package notices. The model card does not specify a redistribution license. These assets and the personal recording are excluded from the checkout.

## Stockfish 19
Optional standalone local UCI engine by the Stockfish developers. GNU GPL v3, see [official source and license](https://github.com/official-stockfish/Stockfish/tree/sf_19) and [official release](https://github.com/official-stockfish/Stockfish/releases/tag/sf_19). The executable and NNUE files are external to the checkout. The upstream package with AUTHORS, Copying.txt and source is retained locally. For another Windows x64 installation extract stockfish-windows-x86-64-universal.zip (SHA-256 3c8bf1f9ea66a09350a40df4f632288285ac206d99f33ab5842c408fc30b48a7) under Fairy's data directory in engines/sf19, retaining the stockfish subfolder. If redistributing, include the license and supply the matching complete corresponding source under the GPL.

The project installs Python packages from upstream wheels. It does not vendor their binaries, images or source. Preserve the notices shipped in the installed packages if creating a distribution and verify the complete transitive license inventory against the exact shipped versions.

| Component | Decision and compatibility | License or upstream notice |
| --- | --- | --- |
| Qt for Python and Shiboken via PySide6-Essentials and PySide6-Addons | Selected for native Widgets, signals, QtMultimedia sound effects, and optional QtWebEngine browser. Qt 6.11 and Python 3.12 were tested on Windows 11 x64. [Windows support](https://doc.qt.io/qtforpython-6.11/overviews/qtdoc-windows.html) | [Qt for Python licensing](https://doc.qt.io/qtforpython-6/licenses.html), LGPLv3/GPLv3 and commercial options. Check individual Qt modules and their bundled notices before redistribution. |
| HTTPX | Selected for async cancellation, HTTPS, streaming and mockable transports on Python 3.12. No inference libraries in the desktop process. [Documentation](https://www.python-httpx.org/async/) | [BSD-3-Clause, Encode OSS Ltd](https://github.com/encode/httpx/blob/master/LICENSE.md) |
| NumPy | Used for pixel sampling in the screen translation overlay and numerical audio and vision processing. Required by the desktop startup imports. | [NumPy BSD license](https://github.com/numpy/numpy/blob/main/LICENSE.txt) |
| SQLite via CPython | Uses the Windows Python distribution's built-in SQLite module for local transactions without a server. [Documentation](https://docs.python.org/3.12/library/sqlite3.html) | [SQLite public domain dedication](https://www.sqlite.org/copyright.html) |
| Ruff | Development-only formatter and lint tool. Windows x64 wheel tested. [PyPI](https://pypi.org/project/ruff/) | [MIT, Astral Software Inc.](https://github.com/astral-sh/ruff/blob/main/LICENSE) |
| LM Studio, Ollama and a user's own llama.cpp | Run separately and communicate through documented HTTP interfaces. The app ships no model weights. [LM Studio endpoints](https://lmstudio.ai/docs/developer/openai-compat) · [Ollama streaming](https://docs.ollama.com/api/streaming) · [llama.cpp](https://github.com/ggml-org/llama.cpp) | Refer to each installed server and model's upstream terms. |
| llama.cpp b12774 (Windows Vulkan build) | Optional. Downloaded from the upstream GitHub release only after the user confirms, checked against a pinned SHA-256, and run by Fairy on loopback. Not redistributed. The licence files in the archive, including LLVM OpenMP, stay beside the engine. | [MIT, Copyright (c) 2023-2026 The ggml authors](https://github.com/ggml-org/llama.cpp/blob/master/LICENSE) |
| Gemma 4 E2B IT QAT Q4_0 GGUF (Google) | Optional recommended model and vision file, downloaded from Google's Hugging Face repository at a pinned revision only after the user confirms. Not redistributed. Models a user adds from their own disk keep their own terms. | [Model repository](https://huggingface.co/google/gemma-4-E2B-it-qat-q4_0-gguf) · [Apache License 2.0 for Gemma 4](https://gemma.ai/resources/apache-2/) (read 2026-11-29) |
| Gemma 4 E4B IT GGUF (lmstudio-community), Holo 3.1 4B GGUF (mradermacher, from H Company's model) and faster-whisper large-v3-turbo (mobiuslabsgmbh) | Optional. Offered by the installer and downloaded from Hugging Face at pinned revisions, checked against pinned SHA-256 values, only when the user chooses them. Not redistributed. | Apache-2.0, Apache-2.0 and MIT as stated on the model pages: [Gemma 4 E4B](https://huggingface.co/lmstudio-community/gemma-4-E4B-it-GGUF) · [Holo 3.1 4B](https://huggingface.co/mradermacher/Holo-3.1-4B-GGUF) · [Whisper turbo](https://huggingface.co/mobiuslabsgmbh/faster-whisper-large-v3-turbo) |
| Hugging Face and GitHub APIs | Public, unauthenticated reads for model search and engine versions, only when the user asks. Searched models keep their publishers' licences, shown before download. | [Hugging Face terms](https://huggingface.co/terms-of-service) · [GitHub terms](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service) |
| pywebview and LangGraph | Evaluated for the webview shell and a later agent runtime. Neither is installed as a project dependency. | [pywebview](https://github.com/r0x0r/pywebview) · [LangGraph MIT license](https://github.com/langchain-ai/langgraph/blob/main/LICENSE) |
| Freefall 0.3.0 | Adapted Windows components, MIT license reproduced below. |
| Pillow | Screen capture and compression. HPND. |
| Mineflayer 4.39.0 and mineflayer-pathfinder 2.4.5 | Used by the optional Minecraft trial in `plugins/minecraft`, installed from npm and locked in `package-lock.json`, not vendored. Their 92-package tree reports MIT, ISC, BSD, 0BSD, Apache-2.0 and CC0-1.0 licences. | [Mineflayer MIT](https://github.com/PrismarineJS/mineflayer/blob/master/LICENSE) · [pathfinder MIT](https://github.com/PrismarineJS/mineflayer-pathfinder) |

## Bundled font

| Component | Use and upstream terms |
| --- | --- |
| IBM Plex Sans Thai (Regular, Medium, SemiBold, Bold) | Bundled in `fairy/assets/fonts` for consistent Thai and Latin UI text. Copied unmodified from the [Google Fonts repository](https://github.com/google/fonts/tree/main/ofl/ibmplexsansthai) on 2026-11-21. Copyright © 2017 IBM Corp., Reserved Font Name "Plex". SIL Open Font License 1.1; the license text ships beside the fonts as `OFL.txt`. |

The native welcome panel combines original procedural graphics with the user's locally installed eye image. Keep this image outside distributed packages until distribution rights are established.

## Optional local voice components

Fairy can use a user-downloaded copy in `%LOCALAPPDATA%\Fairy AI\asr\assets` (from [unslothai/Qwen3-ASR-0.6B-GGUF](https://huggingface.co/unslothai/Qwen3-ASR-0.6B-GGUF), source recorded in its `PROVENANCE.json`) or the existing `D:\FAIRY\assets\asr-code-switch` Qwen3-ASR-0.6B GGUF and the `engine-b11669` llama.cpp runtime. No runtime or weights are copied into this checkout. Model source and verification hashes are in the installed `asr-code-switch\PROVENANCE.json`. The installed runtime includes llama.cpp and OpenMP license notices. [Qwen3-ASR and Apache-2.0 license](https://github.com/QwenLM/Qwen3-ASR) · [llama.cpp and MIT license](https://github.com/ggml-org/llama.cpp).

The voice extra and downloaded models are installed separately. This checkout contains no model weights, recordings or redistributed voices.

| Component | Use and upstream terms |
| --- | --- |
| PocketSphinx | Local WebRTC-derived endpointing, keyword search and bundled English acoustic/dictionary/language data. Retain the component and data notices. [PocketSphinx](https://github.com/cmusphinx/pocketsphinx) |
| python-sounddevice and PortAudio | Native capture and playback. [python-sounddevice](https://github.com/spatialaudio/python-sounddevice) · [PortAudio license](https://www.portaudio.com/license.html) |
| faster-whisper, CTranslate2 and Whisper | Offline multilingual STT. [faster-whisper](https://github.com/SYSTRAN/faster-whisper) · [CTranslate2](https://github.com/OpenNMT/CTranslate2) · [Whisper](https://github.com/openai/whisper) · [Converted turbo weights](https://huggingface.co/mobiuslabsgmbh/faster-whisper-large-v3-turbo) |
| Silero VAD and ONNX Runtime | Local speech filtering and optional speech synthesis. [Silero VAD](https://github.com/snakers4/silero-vad) · [ONNX Runtime](https://github.com/microsoft/onnxruntime) |
| uiautomation, pycaw, pywin32, comtypes, psutil | UI Automation reads controls on Windows. The optional `control` extra supports per-app volume and File Explorer selection. MIT or PSF/BSD-style licenses. |
| PyWinRT | Access to installed Windows speech voices and, with the optional `translate` extra, to Windows' own text recognition (OCR) for screen translation, and with the optional `music` extra to the title of the music playing. MIT. [PyWinRT](https://github.com/pywinrt/pywinrt) |
| python-pptx | Writes the .pptx presentations (optional `deck` extra). MIT. [python-pptx](https://github.com/scanny/python-pptx); it brings lxml (BSD), Pillow (HPND) and XlsxWriter (BSD). |
| Wikipedia, Wikimedia Commons, World Bank Open Data, OpenAlex | Read through their public APIs for presentations: Wikipedia text CC BY-SA 4.0, only freely licensed Commons pictures (CC BY, CC BY-SA, CC0, public domain) with credits, World Bank data CC BY 4.0, OpenAlex data CC0. Each deck lists what it used and the licence on its sources slide. |
| Optional Thai female voice | VIZINTZOR Thai fine-tune of Meta MMS, converted by tranhuyluyen. CC BY-NC 4.0. The optional download is for noncommercial use. [Voice card and attribution](https://huggingface.co/tranhuyluyen/piper-voices-thai) |
| Optional reading voice "Young clear" | Wayu Paxa TTS Edge by Wayu / Paxa Labs. Weights CC BY-NC 4.0: credit the authors, non-commercial use only. Downloaded from Hugging Face at a pinned revision, checked against pinned SHA-256 values, only after the user confirms. Not redistributed. `fairy/assets/voice/plan.onnx` and `speak.onnx` describe the calculation of its network (Kokoro, Apache-2.0) and point into that download for the weights; about a hundred of its 82 million trained numbers stand in them. It is a made-up voice and must not be passed off as a recording of a real person. [Model](https://huggingface.co/wayu-ai/wayu-paxa-tts-edge) · [Kokoro](https://github.com/hexgrad/kokoro) |
| TLTK 1.16 and misaki 0.9.4 | `fairy/thai_sounds.py` is a rewrite of TLTK's way of reading Thai; `fairy/assets/voice/reading.npz` holds TLTK's tables (MIT, text below) and misaki's American English word list (Apache-2.0, repacked: lower case, one reading a word). Neither package is installed. [TLTK](https://pypi.org/project/tltk/) · [misaki](https://github.com/hexgrad/misaki) · [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0) |
| FLEURS | Three Thai test recordings used locally for evaluation. CC BY 4.0. [Google FLEURS dataset](https://huggingface.co/datasets/google/fleurs) |
| Hand-gesture control | The ideas of webcam mouse control (a One-Euro filter, an active zone, pinch distances measured in hand sizes, hold timings and cooldowns) were studied in the MIT-licensed [hand-gesture-control](https://github.com/Khansuhai/hand-gesture-control) by Khansuhai. No code was copied; Fairy's implementation is its own. |

## TLTK (tables and method of reading Thai)

MIT License

Copyright (c) 2018-2026 Dept of Linguistics, Chulalongkorn University

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## cryptography (optional, `phone` extra)

Used to make the PC's certificate for the phone connection. Apache License 2.0 or BSD 3-Clause. https://github.com/pyca/cryptography

## Freefall 0.3.0

Windows input and interrupt hooks are adapted in fairy/freefall/. The bundled fairy/freefall/core/ subset includes the original Brain, streaming parser, capture pipeline, coordinate mapping, action executor, local decisions, safety checks and acting lock. Windows event imports and Unicode pacing are adapted for Fairy. See fairy/freefall/LICENSE.

MIT License

Copyright (c) 2026 Freefall contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.


## Open Skydive (source folder 0.1.4, project metadata 0.1.3)

The Windows alias matching and WM_CLOSE approach from act/windows.py informed fairy/freefall/normal_close.py. The UI Automation background approach informs exact invocation in fairy/uia.py. No additional dependency or Rust binary is bundled.

MIT License

Copyright (c) 2026 Freefall contributors (original work, https://github.com/walidboulanouar/freefall)
Copyright (c) 2026 Open Skydive contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## Opensky 0.9.9

Adapted click and zoom comparisons from app/controls/review.js and app/controls/map.js,
region conversion from app/zoom.js and app/screen-sample.js, DOM visibility checks
from app/browser/control.js and early local transcription from app/speech.js.

MIT License

Copyright (c) 2026 Saad Kamal and Opensky contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

