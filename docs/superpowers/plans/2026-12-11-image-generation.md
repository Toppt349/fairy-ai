# Image generation backends (ready for a future image AI) Implementation Plan

**Goal:** Fairy can draw a picture when asked ("วาดรูป...", "generate an image of..."), through any image AI the user connects: a local one (ComfyUI, Automatic1111/Forge) or an OpenAI-style API. Nothing is installed or downloaded now; with no backend chosen, nothing changes.

**Architecture:** `fairy/imagegen.py` holds a small `Backend` contract (`async generate(ImageRequest) -> Picture`) with three adapters (`OpenAIImages`, `A1111`, `ComfyUI`), the request checks, the picture checks (real PNG/JPEG/WebP, size limit, decodable), the gallery folder (`%LOCALAPPDATA%\Fairy AI\images`) and the optional prompt refiner (the chat model turns a Thai request into a detailed English prompt, falling back to the raw words). A new `Command("image", prompt)` is routed like the browser job; the worker runs it and the picture is shown with the existing screenshot-image path. A new backend is one class plus one line in `BACKENDS`.

## Global Constraints
- Off by default (`imagegen_backend` empty). A cloud endpoint (not 127.0.0.1) needs its own toggle `imagegen_cloud` (the prompt leaves the PC); API key from the existing credential store (OpenAI key for the OpenAI adapter).
- Prompt max 2000 chars; size 256..2048 in steps of 64; 180 s limit; at most 20 MB; only a picture that decodes is kept or shown; no raw exception text reaches the chat.
- Thai-first strings; ruff clean; no commit unless asked.

## Review Focus
- Backend returns an error page, an empty list, a huge file or not-an-image: a plain Thai message, nothing saved.
- User stops mid-generation: the task is cancelled, ComfyUI job is told to interrupt.
- Prompt that asks for a cloud service while the toggle is off: refused with the reason.
- A Thai request without a refiner model or when the refiner fails: the raw words are used.

## Tasks
1. `imagegen.py` core: request/picture checks, gallery save, adapters with fake HTTP tests.
2. Prompt refiner + `image_goal` detector + tests.
3. Worker branch, window wiring, settings group, strings, room link to the gallery folder.
4. Controlled end-to-end test with a fake image server on 127.0.0.1 (real HTTP), docs.

## Not in this plan
Downloading or installing an image model, editing/inpainting, video, a live test with a real backend (needs the user's).
