"""Offline speech adapters. Imported only by the opt-in voice process."""

import asyncio
import io
import json
import os
import threading
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import errorlog, online_voice, reference_voice, thai_speech, voice_fx
from .credentials import Credentials

RATE = 16000
THAI_VOICE = "tranhuyluyen/piper-voices-thai"
VOICE_REVISION = "3f78c561e47fc5692f369a2ff65ad2139a7e6c3d"
VOICE_FILE = "th_TH-mms_female-medium.onnx"
# The same voice, kept by the older project, is used when it is not in the Hugging Face cache.
OLD_PROJECT_VOICE = Path(os.getenv("FAIRY_THAI_VOICE") or r"D:\FAIRY\assets\tts-th-female")
# (noise, length, noise width) for the voice model; the third value is how much the pauses stretch.
STYLES = {
    "natural": (0.667, 1.0, 0.8),
    "calm": (0.55, 1.08, 0.7),  # Fairy: steadier, a little slower, longer pauses
    "bright": (0.7, 0.95, 0.85),
    "fairy": (0.4, 1.04, 0.6),
}
SPEEDS = (0.7, 0.85, 1.0, 1.2, 1.5)  # Choices for how fast Fairy reads; 1.0 is the voice's own pace
IDLE_SECONDS = 30  # The Thai voice is given back to memory this long after it last spoke
VOICE_GAIN = (
    1.3  # The model's output is quiet (peak about 0.5); this brings it near the chime's level
)


def inputs():
    import sounddevice as sd

    return {
        d["name"]: i
        for i, d in enumerate(sd.query_devices())
        if d["max_input_channels"] and sd.query_hostapis(d["hostapi"])["name"] == "Windows WASAPI"
    }


def open_input(device, callback):
    import sounddevice as sd

    if device:
        index = inputs()[device]
    else:
        index = next(
            (
                host["default_input_device"]
                for host in sd.query_hostapis()
                if host["name"] == "Windows WASAPI" and host["default_input_device"] >= 0
            ),
            None,
        )

    def receive(data, frames, timing, status):
        callback(bytes(data) if frames == 480 and not status.input_overflow else None)

    device_info = sd.query_devices(index, "input")
    wasapi = sd.query_hostapis(device_info["hostapi"])["name"] == "Windows WASAPI"
    return sd.RawInputStream(
        device=index,
        channels=1,
        samplerate=RATE,
        dtype="int16",
        blocksize=480,
        callback=receive,
        extra_settings=sd.WasapiSettings(auto_convert=True) if wasapi else None,
    )


class Keyword:
    def __init__(self, sensitivity):
        from pocketsphinx import Decoder

        threshold = {"low": 1e-18, "normal": 1e-23, "high": 1e-28}[sensitivity]
        self.decoder = decoder = Decoder(
            keyphrase="fairy", kws_threshold=threshold, loglevel="ERROR"
        )
        self.english_search = decoder.current_search()
        decoder.add_word("fahree", "F AE R IY", False)
        decoder.add_word("faylee", "F EH L IY", False)
        # Thai "แฟรี่" is said with a long vowel and a rolled or soft r; spoken English spells it
        # several ways too, so a few close pronunciations are tried as well.
        decoder.add_word("fehree", "F EH R IY", False)
        decoder.add_word("faaree", "F AA R IY", False)
        decoder.add_word("falee", "F AE L IY", False)
        self.variants = ("fahree", "faylee", "fehree", "faaree", "falee")
        for name in self.variants:
            decoder.add_keyphrase(name, name)

    def matches(self, pcm):
        return self.verdict(pcm) == "yes"

    def verdict(self, pcm):
        """ "yes" when it was the name (said alone, or with a greeting like "hey"), "maybe" when the spotter heard
        the name but the rest does not fit cleanly (a mis-spelt word, extra words, odd timing), else "no"."""
        if not 0.15 * RATE * 2 <= len(pcm) <= 2.6 * RATE * 2:
            return "no"
        import numpy as np

        samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32)
        peak = np.abs(samples).max()
        if peak < 220 or only_noise(pcm):
            return "no"
        # Keep quiet and loud microphones comparable without clipping peaks.
        pcm = (samples * min(8, 14000 / peak)).astype("<i2").tobytes()
        decoder = self.decoder
        candidates = []
        for search in (self.english_search, *self.variants):
            decoder.activate_search(search)
            decoder.start_utt()
            decoder.process_raw(bytes(3200) + pcm + bytes(9600), False, True)
            decoder.end_utt()
            if decoder.hyp():
                candidates.extend((word.start_frame, word.end_frame) for word in decoder.seg())
        if not candidates:
            return "no"
        from pocketsphinx import Decoder

        # A keyword search alone also fires on words embedded in a sentence.
        # Ask the unrestricted acoustic decoder what the whole utterance was.
        verifier = Decoder(loglevel="ERROR")
        verifier.start_utt()
        verifier.process_raw(bytes(4800) + pcm + bytes(6400), False, True)
        verifier.end_utt()
        hypothesis = verifier.hyp()
        name = hypothesis.hypstr.strip() if hypothesis else ""
        blocks = samples[: len(samples) // 160 * 160].reshape(-1, 160)
        voiced = np.flatnonzero(np.sqrt(np.mean(blocks**2, axis=1)) > max(35, peak * 0.065))
        span = (voiced[0] + 10, voiced[-1] + 10) if len(voiced) else None
        return classify(name, candidates, span, len(samples) / RATE)


# Words the unrestricted decoder writes for a spoken "Fairy", and greetings people put in front of it.
FAIRY_WORDS = {"fairy", "ferry", "faerie", "faye", "fay", "fairly", "fairie", "ferri", "fari"}
MISHEARD = {"very", "free", "furry", "hello", "fair", "fare", "fur", "far"}
GREETINGS = {"hey", "hi", "hello", "okay", "ok", "oh", "yo", "a", "hay"}
# Common unrelated short words the English decoder emits on noise or ambient Thai speech.
NON_WAKE_WORDS = {
    "the", "a", "an", "to", "in", "on", "at", "of", "or", "and", "but", "not", "no", "yes",
    "yeah", "ok", "okay", "oh", "ah", "uh", "um", "mm", "hmm", "hi", "bye", "it", "is", "be",
    "so", "do", "go", "me", "we", "he", "she", "you", "my", "one", "two", "what", "that", "this",
}


def classify(name, candidates, span, seconds):
    """Pure decision from what the decoders reported: "yes", "maybe" or "no" (a keyword candidate exists)."""
    name = name.strip().lower()
    if not name:
        return "no"
    words = name.split()
    if name in {"fairy", "ferry", "faerie", "faye", "fay"} and seconds <= 1.8:
        return "yes"
    if len(words) > 1:
        # "hey fairy": a greeting and the name, short, with the name first or last.
        if (
            seconds <= 2.4
            and len(words) <= 3
            and (words[-1] in FAIRY_WORDS or words[0] in FAIRY_WORDS)
            and all(w in FAIRY_WORDS or w in GREETINGS for w in words)
        ):
            return "yes"
        return (
            "maybe" if seconds <= 2.6 and any(w in FAIRY_WORDS | MISHEARD for w in words) else "no"
        )
    if name in MISHEARD:
        return "maybe"
    if name in NON_WAKE_WORDS:
        return "no"
    if span is None:
        return "no"
    first, last = span
    # Permit an isolated pronunciation even when the English language
    # model cannot spell it. A trailing syllable still disqualifies it.
    if name in {"hey", "they"}:
        # This is how the verifier sometimes spells the stressed Thai
        # vowel. Require the quieter second syllable as well.
        if last - first < 24:
            return "maybe"
        tail = 22
    elif name in FAIRY_WORDS:
        tail = 7 if name == "fairly" else 13
    else:
        # Any other unrelated single word is at most a close call ("maybe"),
        # never an immediate "yes" wake or speech interruption.
        return "maybe" if seconds <= 1.8 else "no"
    if seconds <= 1.8 and any(
        start - first <= 13 and last - end <= tail and end - start >= 18
        for start, end in candidates
    ):
        return "yes"
    return "maybe"


def speech_name() -> str:
    """Which Whisper to load: the one asked for, the one the installer fetched, or Hugging Face's own copy."""
    from .model_files import Library, load_catalog

    return os.getenv("FAIRY_STT_MODEL") or str(Library().speech(load_catalog().speech) or "turbo")


def can_hear() -> bool:
    """Whether a model that turns speech into text is on this PC: Qwen3-ASR or a Whisper."""
    from .local_asr import LocalASR, asr_root
    from .model_files import load_catalog

    root = asr_root()
    if root and root.lower() != "off" and LocalASR.installed(root):
        return True
    if speech_name() != "turbo":  # Fetched by Fairy, or the user's own choice
        return True
    from huggingface_hub import try_to_load_from_cache

    return isinstance(try_to_load_from_cache(load_catalog().speech.repo, "model.bin"), str)


def speech_model():
    from faster_whisper import WhisperModel

    return WhisperModel(
        speech_name(),
        device="cpu",
        compute_type="int8",
        cpu_threads=max(4, (os.cpu_count() or 8) // 2),  # About one per real core
        num_workers=1,
        local_files_only=True,
    )


def transcript(model, pcm, partial=False):
    import numpy as np
    from faster_whisper.transcribe import get_compression_ratio
    from faster_whisper.vad import VadOptions, get_speech_timestamps

    audio = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
    if not get_speech_timestamps(audio, VadOptions(min_speech_duration_ms=120)):
        return ""
    # The language detector and decoder share one encoder pass. Padding to Whisper's full 30 s took 9-10 s a phrase
    # here and left short phrases unreadable, so a final gets 10 s, or the phrase plus 1 s when that is longer.
    features = model.feature_extractor(audio)
    width = max(features.shape[-1] + (0 if partial else 100), 600 if partial else 1000)
    encoded = model.encode(np.pad(features, ((0, 0), (0, width - features.shape[-1]))))
    languages = model.model.detect_language(encoded)[0]
    language, confidence = next(
        (tag, probability) for tag, probability in languages if tag in ("<|th|>", "<|en|>")
    )
    if language == "<|en|>" and confidence < 0.35:
        language = "<|th|>"  # Thai first; the score checks below still reject noise
    prefix = ("<|startoftranscript|>", language, "<|transcribe|>", "<|notimestamps|>")
    tokens = [model.hf_tokenizer.token_to_id(t) for t in prefix]
    result = model.model.generate(
        encoded,
        [tokens],
        beam_size=1 if partial else 3,
        max_length=400,
        return_scores=True,
        return_no_speech_prob=True,
    )[0]
    text = model.hf_tokenizer.decode(result.sequences_ids[0]).strip()
    if (
        not text
        or result.scores[0] < -0.95
        or result.no_speech_prob > 0.65
        or get_compression_ratio(text) > 2.4
    ):
        return ""
    return text


def voice_files(local=True):
    """The Thai voice's model and settings files: the Hugging Face copy, else the older project's."""
    from huggingface_hub import hf_hub_download

    try:
        return [
            hf_hub_download(
                THAI_VOICE, VOICE_FILE + ext, revision=VOICE_REVISION, local_files_only=local
            )
            for ext in ("", ".json")
        ]
    except Exception:
        model, config = OLD_PROJECT_VOICE / "model.onnx", OLD_PROJECT_VOICE / "model.onnx.json"
        if local and model.is_file() and config.is_file():
            return [str(model), str(config)]
        raise


class ThaiSpeaker:
    def __init__(self):
        import onnxruntime as ort

        path, config = voice_files()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        self.session = ort.InferenceSession(path, options, providers=["CPUExecutionProvider"])
        self.mapping = json.loads(Path(config).read_text("utf-8"))["phoneme_id_map"]

    def render(self, text, style="natural", speed=1.0):
        import numpy as np

        sequence = [0]
        for char in text:
            for value in self.mapping.get(char, ()):
                sequence.extend((value, 0))
        if len(sequence) == 1:
            return np.zeros(1, np.float32)
        return self.session.run(
            None,
            {
                "input": np.asarray([sequence], np.int64),
                "input_lengths": np.asarray([len(sequence)], np.int64),
                "scales": scales(style, speed),
            },
        )[0].reshape(-1)


def clamp_speed(speed):
    try:
        return max(0.5, min(2.0, float(speed)))
    except (TypeError, ValueError):
        return 1.0


def scales(style, speed=1.0):
    """The voice model's (noise, length, noise width); a quicker pace is a shorter length."""
    import numpy as np

    noise, length, width = STYLES.get(style, STYLES["natural"])
    return np.asarray([noise, length / clamp_speed(speed), width], np.float32)


_speaker = None
_idle = None
_gate = threading.Lock()


def thai_speaker(kind=ThaiSpeaker):
    """The voice in use, loaded once and kept while Fairy keeps talking."""
    global _speaker
    with _gate:
        if _idle is not None:
            _idle.cancel()
        if not isinstance(_speaker, kind):
            _speaker = kind()
        return _speaker


def prepare_reference():
    """Load the local graphs while the assistant is listening or composing."""
    try:
        thai_speaker(reference_voice.ReferenceVoice)
    except Exception:
        return  # The normal playback path retries and has a local fallback.
    release_soon(180)


def release_thai_speaker():
    global _speaker
    with _gate:
        _speaker = None


def release_soon(seconds=IDLE_SECONDS):
    global _idle
    with _gate:
        if _idle is not None:
            _idle.cancel()
        _idle = threading.Timer(seconds, release_thai_speaker)
        _idle.daemon = True
        _idle.start()


def thai_audio(text, style, speed=1.0):
    """(samples, rate) from the local Thai voice, or None when it is not installed."""
    try:
        speaker = thai_speaker()
    except Exception:
        return None
    audio = speaker.render(text, style, speed) * VOICE_GAIN
    return audio.clip(-0.95, 0.95), 22050


def clear_audio(text, style, speed=1.0):
    """(samples, rate) from the voice that sounds like a person, or None when it is not here or fails."""
    from . import clear_voice

    try:
        speaker = thai_speaker(clear_voice.ClearVoice)
        length = STYLES.get(style, STYLES["natural"])[1]
        tune = clear_voice.TUNES.get(style, (1.0, 1.0))
        return speaker.render(text, clamp_speed(speed) / length, tune), clear_voice.RATE
    except FileNotFoundError:
        return None
    except Exception as exc:  # noqa: BLE001 - whatever it is, the older voice goes on reading
        errorlog.note(exc)
        return None


async def windows_audio(text, language, speed=1.0):
    import numpy as np
    from winrt.windows.media.speechsynthesis import SpeechSynthesizer, VoiceGender
    from winrt.windows.storage.streams import DataReader

    with SpeechSynthesizer() as synth:
        voices = [
            v for v in SpeechSynthesizer.all_voices if v.language.lower().startswith(language)
        ]
        if not voices:
            return None
        synth.voice = next((v for v in voices if v.gender == VoiceGender.FEMALE), voices[0])
        synth.options.speaking_rate = clamp_speed(speed)
        with await synth.synthesize_text_to_stream_async(text) as stream:
            with DataReader(stream.get_input_stream_at(0)) as reader:
                size = await reader.load_async(stream.size)
                data = bytearray(size)
                reader.read_bytes(data)
        with wave.open(io.BytesIO(data), "rb") as wav:
            return np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").astype(
                np.float32
            ) / 32768, wav.getframerate()


def reference_phrases(text, style):
    phrases = thai_speech.phrases(thai_speech.prepare(text))
    if style != "reference_jp":
        return phrases
    grouped = []
    for phrase, pause in phrases:
        if grouped and len(grouped[-1][0]) + 1 + len(phrase) <= thai_speech.MAX_PIECE:
            grouped[-1] = (grouped[-1][0] + " " + phrase, pause)
        else:
            grouped.append((phrase, pause))
    return grouped


def reference_audio(text, speed, interrupted, style="reference"):
    from .reference_voice import RATE, ReferenceVoice

    pace = max(0.75, min(1.35, clamp_speed(speed)))
    duration, gap = reference_voice.TONES[style][1:3] if style in reference_voice.TONES else (1.0, 1.0)
    for phrase, pause in reference_phrases(text, style):
        if interrupted.is_set():
            return
        if style == "reference_jp":
            # Retry the selected voice once. Never substitute a different speaker.
            try:
                samples = thai_speaker(ReferenceVoice).render(phrase, pace / duration, interrupted, steady=True)
            except Exception:
                if interrupted.is_set():
                    return
                samples = thai_speaker(ReferenceVoice).render(phrase, pace / duration, interrupted, steady=True)
        else:
            try:
                samples = thai_speaker(ReferenceVoice).render(phrase, pace / duration, interrupted)
            except Exception as error:
                import logging
                logging.getLogger(__name__).warning("Local reference voice unavailable (%s)", type(error).__name__)
                if not interrupted.is_set():
                    yield from local_audio(phrase, "natural", speed)
                continue
        if samples is not None:
            yield reference_voice.tune(samples, style), RATE, pause * gap / pace


def local_audio(text, style, speed, clear=True):
    """(samples, rate, seconds of quiet after) for each short piece, made on this PC."""
    stretch = thai_speech.timing(style) / clamp_speed(speed)  # Quicker reading pauses less too
    text = thai_speech.prepare(text)
    if clear and style != "blip":
        phrases = thai_speech.phrases(text)
        for index, (phrase, pause) in enumerate(phrases):
            audio = clear_audio(phrase, style, voice_fx.speed(style, clamp_speed(speed)))
            if audio is None:  # What is left is said by the older voice
                text = "\n".join(phrase for phrase, _ in phrases[index:])
                break
            yield (*audio, pause * stretch)
        else:
            return
    for piece, pause, language in thai_speech.pieces(text):
        if style == "blip":
            audio = voice_fx.blips(piece, clamp_speed(speed))
        else:
            pace = voice_fx.speed(style, clamp_speed(speed))
            audio = thai_audio(piece, style, pace) if language == "th" else None
            if audio is None:
                audio = asyncio.run(windows_audio(piece, language, pace))
        if audio is None:
            if language == "en":
                continue  # No English voice here: skip the word rather than stop reading
            raise RuntimeError("voice unavailable")
        yield (*audio, pause * stretch)


def spoken_audio(text, style, speed, region, failed, clear=True):
    """The online voice when it was chosen; what it cannot say is said by the voice on this PC."""
    if region and style != "blip":
        chunks = online_voice.pieces(text)
        for index, chunk in enumerate(chunks):
            try:
                key = Credentials().read(online_voice.key_slot(region))
                pace = voice_fx.speed(style, clamp_speed(speed))
                audio = online_voice.audio(chunk, pace, region, key)
            except Exception:  # No network, a wrong key, a used-up quota: keep talking anyway
                failed.append(True)
                text = " ".join(chunks[index:])
                break
            yield (*audio, 0.1)
        else:
            return
    yield from local_audio(text, style, speed, clear)


def continuous_reference(text, speed, interrupted, style, next_text, finished):
    """Pull compatible live text while the last buffer is still playing."""
    while text and not interrupted.is_set():
        # Join ready fragments only. Never hold the first words waiting for more.
        if next_text and style == "reference_jp":
            for _ in range(3):
                if len(text) >= thai_speech.MAX_PIECE // 2 or interrupted.is_set():
                    break
                extra = next_text()
                if not extra:
                    break
                text += " " + extra
        produced = False
        for samples, rate, pause in reference_audio(text, speed, interrupted, style):
            produced = True
            yield samples, rate, min(pause, 0.12) if style == "reference_jp" else pause
        if not produced or not next_text or interrupted.is_set():
            return
        text = next_text()
        while text is None and not interrupted.is_set():
            if finished.wait(0.02):
                return
            text = next_text()


def ahead(pieces, finished=None):
    """Make each piece while the one before it is heard, so that reading has no gaps."""
    maker = ThreadPoolExecutor(1)
    try:
        coming = maker.submit(next, pieces, None)
        while (piece := coming.result()) is not None:
            if finished is not None:
                finished.clear()
            coming = maker.submit(next, pieces, None)
            try:
                yield piece
            finally:
                if finished is not None:
                    finished.set()
    finally:
        maker.shutdown(wait=False, cancel_futures=True)  # Stopping must not wait for a piece half made


def speak(text, interrupted, style="natural", speed=1.0, online="", clear=True, played=None, next_text=None):
    """Read a reply aloud; False when the online voice was wanted and could not be used.
    `played(samples, rate)` is told of every piece just before it is heard.

    Numbers and known English words are said in Thai first by the local voice, and the text is
    cut into short pieces so that stopping is quick, with a pause after each sentence."""
    import numpy as np
    import sounddevice as sd

    stream, rate_now, failed = None, 0, []
    try:
        finished = threading.Event() if next_text else None
        pieces = (
            continuous_reference(text, speed, interrupted, style, next_text, finished)
            if style in reference_voice.STYLES
            else spoken_audio(text, style, speed, online, failed, clear)
        )
        for samples, rate, pause in ahead(pieces, finished):
            if interrupted.is_set():
                return not failed
            samples = voice_fx.change(style, samples, rate)
            if stream is None or rate != rate_now:
                if stream is not None:
                    stream.stop()
                    stream.close()
                stream = sd.OutputStream(samplerate=rate, channels=1, dtype="float32")
                stream.start()
                rate_now = rate
            samples = np.concatenate(
                [samples.astype(np.float32), np.zeros(int(rate * pause), np.float32)]
            )
            for start in range(0, len(samples), rate // 20):
                if interrupted.is_set():
                    stream.abort()
                    return not failed
                piece = samples[start : start + rate // 20]
                if played:
                    played(piece, rate)
                stream.write(piece)
        return not failed
    finally:
        if stream is not None:
            stream.close()
        release_soon(180 if style in reference_voice.STYLES else IDLE_SECONDS)


# Words speech models invent for silence or noise; a real request is never only one of these.
JUNK_TRANSCRIPTS = {
    "you",
    "bye",
    "thank you",
    "thanks for watching",
    "thank you for watching",
    "ขอบคุณที่รับชม",
    "ขอบคุณที่ติดตามชม",
    "ขอบคุณที่ติดตาม",
    "ซับไทย",
}


def mostly_rumble(pcm, share=0.6):
    """True for wind, handling noise or a breath on the microphone.

    Speech keeps under about a fifth of its energy below 180 Hz; wind keeps nearly all of it. A mouth close to the
    microphone booms and blows as well, so what has a voice in it is never rumble.
    """
    import numpy as np

    samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32)
    if len(samples) < 3200:
        return False
    spectrum = np.abs(np.fft.rfft(samples * np.hanning(len(samples)))) ** 2
    frequencies = np.fft.rfftfreq(len(samples), 1 / RATE)
    return bool(
        spectrum[frequencies < 180].sum() / (spectrum.sum() + 1e-9) > share
        and voiced_seconds(samples, 500) < 0.12  # Of 336 winds and bumps the most was 0.04
    )


def only_noise(pcm):
    """Rumble, or a sound under 0.6 s without a voice in it: a breath, a bump, a click. Whispered words last longer."""
    import numpy as np

    return mostly_rumble(pcm) or (
        len(pcm) < 0.6 * RATE * 2 and not voiced_seconds(np.frombuffer(pcm, dtype="<i2").astype(np.float32), 300)
    )


def voiced_seconds(samples, above):
    """How long something above this many Hz repeats itself 80 to 400 times a second, as a voice does and air does not.

    It may be quiet: a weak microphone is a reason to come close. Only against strong wind must it stand out more."""
    import numpy as np

    size = RATE // 25  # 40 ms
    spectrum = np.fft.rfft(samples)
    frequencies = np.fft.rfftfreq(len(samples), 1 / RATE)
    spectrum[(frequencies < above) | (frequencies > 4000)] = 0
    frames = np.fft.irfft(spectrum, len(samples))[: len(samples) // size * size].reshape(-1, size)
    echo = np.fft.irfft(np.abs(np.fft.rfft(frames, 2 * size)) ** 2)[:, :size] / (size - np.arange(size))
    floor = max(60**2, float(np.mean(samples**2)) / 50**2)
    voiced = (echo[:, 0] >= floor) & (echo[:, RATE // 400 : RATE // 80].max(1) > 0.6 * echo[:, 0])
    return float(voiced.sum()) * size / RATE


def plain_text(text):
    """Lower-case letters, Thai vowel and tone marks and digits only, single-spaced."""
    import unicodedata

    kept = "".join(
        ch if unicodedata.category(ch)[0] in "LMN" or ch.isspace() else " "
        for ch in text.casefold()
    )
    return " ".join(kept.split())


# Sounds people make that are not a request; heard alone they are never typed.
FILLERS = {
    "ครับ", "ค่ะ", "คะ", "นะ", "อืม", "อือ", "เอ่อ", "เอ้อ", "อ่า", "อา", "อะ", "เออ", "หือ", "ฮะ", "ฮึ", "โอ้", "เฮ้อ",
    "yeah", "yes", "uh", "um", "hmm", "mm", "oh", "ah", "huh", "okay", "ok",
}  # fmt: skip


def junk_transcript(text):
    """A transcript that is only punctuation, one character, a filler sound, one word said over and over,
    or a known noise hallucination."""
    plain = plain_text(text)
    words = plain.split()
    return (
        len(plain.replace(" ", "")) < 2
        or plain in {plain_text(j) for j in JUNK_TRANSCRIPTS}
        or plain in FILLERS
        or (len(words) >= 3 and len(set(words)) == 1)
    )


MIN_SPEECH = 0.35  # Seconds of real speech sound a request must have
LOUD_FLOOR = 350  # Lowest frame loudness (16-bit RMS) that can be speech
LOUD_PEAK = 600  # A request's loudest part must reach at least this
OVER_ROOM = 2.5  # ... and be this many times the room's usual level


def faint_speech(pcm):
    """A second or more with something voice-loud in it: too weak to take, but worth telling the speaker."""
    import numpy as np

    samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32)
    frame = RATE // 50
    count = len(samples) // frame
    if count < 50:
        return False
    loudness = np.sqrt((samples[: count * frame].reshape(count, frame) ** 2).mean(1))
    return float(loudness.max()) >= 260


def plausible_speech(pcm, ambient=0.0):
    """False for sounds that are too short, too quiet or too close to the room's own noise to be a request:
    a click, a cough, a chair, a fan, something said in another room.

    When a quiet room has been measured (`0 < ambient < 120`, typical for desk-distance USB microphones),
    adapt the floor downward so normal speaking distance works without holding the mic to the mouth.
    """
    import numpy as np

    samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32)
    frame = RATE // 50  # 20 ms
    count = len(samples) // frame
    if count < 10:
        return False
    loudness = np.sqrt((samples[: count * frame].reshape(count, frame) ** 2).mean(1))
    if 0.0 < ambient < 120.0:
        bar = max(210.0, 3.2 * ambient)
        peak_bar = max(310.0, 4.0 * ambient)
    else:
        bar = max(LOUD_FLOOR, OVER_ROOM * ambient)
        peak_bar = max(LOUD_PEAK, 1.2 * OVER_ROOM * ambient)
    voiced = int((loudness >= bar).sum())
    return voiced * 0.02 >= MIN_SPEECH and float(loudness.max()) >= peak_bar


def prepare_speech_pcm(pcm: bytes, ambient: float = 0.0, pad_ms: int = 140) -> bytes:
    """Trim excess leading/trailing silence and gently normalize quiet speech for faster, clearer ASR.

    Short clips (< 0.45 s) are never trimmed so one-word commands like 'หยุด' or 'ใช่' stay intact.
    """
    import numpy as np

    samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32)
    frame = RATE // 50  # 20 ms = 320 samples
    count = len(samples) // frame
    if count >= 23:  # >= 460 ms
        loudness = np.sqrt((samples[: count * frame].reshape(count, frame) ** 2).mean(1))
        threshold = max(100.0, 1.4 * ambient)
        active = np.flatnonzero(loudness >= threshold)
        if active.size:
            pad_frames = max(1, pad_ms // 20)
            start_f = max(0, int(active[0]) - pad_frames)
            end_f = min(count, int(active[-1]) + 1 + pad_frames)
            trimmed = samples[start_f * frame : end_f * frame]
            if len(trimmed) >= RATE // 4:  # Keep at least 250 ms
                samples = trimmed

    # Gentle gain boost for quiet USB mics (never amplifies pure noise floor, never clips)
    peak = float(np.max(np.abs(samples))) if samples.size else 0.0
    if 220.0 <= peak < 10000.0:
        gain = min(6.0, 14000.0 / peak)
        samples = np.clip(samples * gain, -32767.0, 32767.0)
    return samples.astype("<i2").tobytes()
