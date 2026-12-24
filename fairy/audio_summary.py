"""Qt-free audio file decoder, chunked local transcriber, and easy-to-understand summary builder.

Supports .wav, .mp3, .m4a, .ogg, .flac, .webm, .aac, .wma, .opus locally (zero cloud upload for
transcription):
- Decodes via stdlib `wave` (16 kHz mono WAV fast-path), PyAV (`av`), or `ffmpeg` fallback.
- Splits long recordings at quiet valleys (~25-30 s chunks) so words are never cut mid-syllable.
- Transcribes locally with Qwen3-ASR (`LocalASR`) first, falling back to `faster-whisper`.
- Formats clean `[MM:SS]` timestamped text + a structured, easy-to-understand summary guide.
"""

from __future__ import annotations

import shutil
import subprocess
import wave
from array import array
from dataclasses import dataclass
from pathlib import Path

from .local_asr import LocalASR, asr_root
from .voice_audio import prepare_speech_pcm

RATE = 16000
BYTES_PER_SECOND = RATE * 2  # 16-bit mono PCM
MAX_AUDIO_SECONDS = 3600  # Cap at 60 minutes per file for safety

AUDIO_SUFFIXES: frozenset[str] = frozenset(
    {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".webm", ".aac", ".wma", ".opus"}
)


@dataclass(frozen=True)
class TranscriptSegment:
    start_s: float
    end_s: float
    text: str


def format_timestamp(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def decode_audio_to_pcm16k(path: str | Path) -> tuple[bytes, float]:
    """Decode an audio file into 16 kHz mono int16 PCM bytes and return (pcm, duration_seconds)."""
    src = Path(path)
    if not src.is_file():
        raise FileNotFoundError(str(src))

    # 1. Fast zero-dependency path for 16 kHz mono 16-bit WAV
    if src.suffix.lower() == ".wav":
        try:
            with wave.open(str(src), "rb") as wf:
                if wf.getnchannels() == 1 and wf.getsampwidth() == 2 and wf.getframerate() == RATE:
                    max_frames = MAX_AUDIO_SECONDS * RATE
                    pcm = wf.readframes(max_frames)
                    return pcm, len(pcm) / BYTES_PER_SECOND
        except wave.Error:
            pass

    # 2. In-process PyAV (`av`) path — supports mp3, m4a, ogg, flac, webm, aac, wma, opus, wav
    try:
        import av

        chunks: list[bytes] = []
        total_bytes = 0
        max_bytes = MAX_AUDIO_SECONDS * BYTES_PER_SECOND
        with av.open(str(src)) as container:
            audio_streams = [s for s in container.streams if s.type == "audio"]
            if not audio_streams:
                raise ValueError("No audio stream found in file.")
            resampler = av.audio.resampler.AudioResampler(
                format="s16", layout="mono", rate=RATE
            )
            for frame in container.decode(audio_streams[0]):
                for resampled in resampler.resample(frame):
                    data = bytes(resampled.planes[0])
                    if total_bytes + len(data) > max_bytes:
                        data = data[: max_bytes - total_bytes]
                    if data:
                        chunks.append(data)
                        total_bytes += len(data)
                    if total_bytes >= max_bytes:
                        break
                if total_bytes >= max_bytes:
                    break
        pcm = b"".join(chunks)
        return pcm, len(pcm) / BYTES_PER_SECOND
    except ImportError:
        pass

    # 3. Fallback to system `ffmpeg` if available
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        proc = subprocess.run(
            [
                ffmpeg,
                "-v",
                "error",
                "-i",
                str(src),
                "-t",
                str(MAX_AUDIO_SECONDS),
                "-ac",
                "1",
                "-ar",
                str(RATE),
                "-f",
                "s16le",
                "pipe:1",
            ],
            capture_output=True,
            timeout=120,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout:
            return proc.stdout, len(proc.stdout) / BYTES_PER_SECOND

    raise RuntimeError("Could not decode audio file (install PyAV or ffmpeg).")


def split_pcm_chunks(
    pcm: bytes,
    *,
    target_s: float = 28.0,
    search_window_s: float = 4.0,
) -> list[tuple[float, float, bytes]]:
    """Split 16 kHz mono int16 PCM into ~target_s chunks at quiet valleys to avoid clipping words."""
    if not pcm:
        return []
    total_len = len(pcm) - (len(pcm) % 2)
    pcm = pcm[:total_len]
    target_bytes = int(target_s * BYTES_PER_SECOND)
    target_bytes -= target_bytes % 2
    if total_len <= target_bytes:
        return [(0.0, total_len / BYTES_PER_SECOND, pcm)]

    window_bytes = int(search_window_s * BYTES_PER_SECOND)
    step_bytes = int(0.1 * BYTES_PER_SECOND)  # 100 ms RMS scan step
    chunks: list[tuple[float, float, bytes]] = []
    pos = 0
    while pos < total_len:
        end = min(total_len, pos + target_bytes)
        if end < total_len:
            # Find the quietest 100 ms valley near `end`
            lo = max(pos + BYTES_PER_SECOND * 5, end - window_bytes)
            hi = min(total_len - step_bytes, end + window_bytes)
            best_cut = end
            best_rms = float("inf")
            cursor = lo - (lo % 2)
            while cursor <= hi:
                seg = array("h", pcm[cursor : cursor + step_bytes])
                if seg:
                    rms = sum(s * s for s in seg) / len(seg)
                    if rms < best_rms:
                        best_rms = rms
                        best_cut = cursor
                cursor += step_bytes
            end = best_cut - (best_cut % 2)
            if end <= pos:
                end = min(total_len, pos + target_bytes)
        chunks.append((pos / BYTES_PER_SECOND, end / BYTES_PER_SECOND, pcm[pos:end]))
        pos = end
    return chunks


def transcribe_pcm(
    pcm: bytes,
    *,
    transcriber=None,
    target_chunk_s: float = 28.0,
) -> list[TranscriptSegment]:
    """Transcribe 16 kHz mono int16 PCM into timestamped segments using Qwen3-ASR or Whisper."""
    chunks = split_pcm_chunks(pcm, target_s=target_chunk_s)
    if not chunks:
        return []

    local_asr = None
    whisper_model = None
    if transcriber is None:
        root = asr_root()
        if root and root.lower() != "off":
            local_asr = LocalASR.installed(root)

    segments: list[TranscriptSegment] = []
    try:
        for start_s, end_s, raw in chunks:
            cleaned = prepare_speech_pcm(raw, ambient=0.0, pad_ms=140)
            text = ""
            if transcriber is not None:
                text = (transcriber(cleaned) or "").strip()
            else:
                if local_asr is not None:
                    try:
                        text = (local_asr.transcribe(cleaned, partial=False) or "").strip()
                    except Exception:  # noqa: BLE001
                        local_asr.close()
                        local_asr = None
                if not text and local_asr is None:
                    from .voice_audio import speech_model, transcript

                    if whisper_model is None:
                        whisper_model = speech_model()
                    text = (transcript(whisper_model, cleaned, partial=False) or "").strip()
            if text:
                segments.append(TranscriptSegment(start_s, end_s, text))
    finally:
        if local_asr is not None:
            local_asr.close()
    return segments


def format_transcript_document(
    filename: str,
    duration_s: float,
    segments: list[TranscriptSegment],
) -> str:
    """Format timestamped transcript + clear summary instructions for the chat model."""
    dur_str = format_timestamp(duration_s)
    if not segments:
        return (
            f"[ไฟล์เสียง: {filename} · ความยาว {dur_str}]\n"
            "(ไม่พบเสียงพูดที่ชัดเจนในไฟล์เสียงนี้)"
        )
    lines = [
        f"[ไฟล์เสียง: {filename} · ความยาว {dur_str} · ถอดเสียงในเครื่องเรียบร้อย]",
        "คำแนะนำสำหรับสรุปให้อ่านง่ายและเข้าใจทันที: "
        "เมื่อผู้ใช้ขอให้สรุปไฟล์เสียงนี้ ให้จัดโครงสร้างเป็น "
        "(1) สรุปใจความสั้น ๆ 2–3 บรรทัด "
        "(2) ประเด็นสำคัญเป็นข้อ ๆ พร้อมระบุช่วงเวลา [MM:SS] "
        "(3) ข้อสรุป/สิ่งที่ต้องทำต่อ (ถ้ามี) "
        "(4) อธิบายคำศัพท์หรือเรื่องยากให้เข้าใจง่ายเหมือนเล่าให้เพื่อนฟัง",
        "",
        "--- บทถอดเสียงพร้อมช่วงเวลา ---",
    ]
    for seg in segments:
        lines.append(f"[{format_timestamp(seg.start_s)}–{format_timestamp(seg.end_s)}] {seg.text}")
    return "\n".join(lines)


def read_audio_for_document(
    path: str | Path,
    name: str = "",
    *,
    transcriber=None,
) -> tuple[str, int]:
    """Decode & transcribe an attached audio file, returning (formatted_text, segment_count)."""
    src = Path(path)
    label = name or src.name
    pcm, duration_s = decode_audio_to_pcm16k(src)
    segments = transcribe_pcm(pcm, transcriber=transcriber)
    return format_transcript_document(label, duration_s, segments), max(1, len(segments))
