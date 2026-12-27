"""Text to the sounds the clear voice was taught with: Thai and English words in one line of phonetic letters.

The Thai half is TLTK's way of reading (https://pypi.org/project/tltk/, MIT, (c) 2018-2026 Dept of Linguistics,
Chulalongkorn University): syllable patterns, the likeliest cut into syllables, then the likeliest reading of each.
Only what reading aloud needs was rewritten here, without its other tools. English words are looked up in misaki's
word list (https://github.com/hexgrad/misaki, Apache-2.0). `tools/convert_voice.py` makes the tables.
"""

import json
import re
from array import array
from bisect import bisect_left
from functools import lru_cache
from math import log
from pathlib import Path

TABLES = Path(__file__).parent / "assets" / "voice" / "reading.npz"
RUN = re.compile(r"([฀-๿]+)|([A-Za-z][A-Za-z'’]*)|(\s+|-)|(.)", re.S)
TONES = "่้๊๋"
MIDDLE, HIGH, SONORANT = "กจดตฎฏบปอ", "ขฃฉฐถผฝสศษห", "งญณนมยรลวฬ"
# The tone of a syllable for no mark and each of the four marks; None is a spelling that does not exist
LIVE = {"middle": (0, 1, 2, 3, 4), "high": (4, 1, 2, None, None), "low": (0, 2, 3, None, None)}
DEAD = {"middle": (1, None, 2, 3, 4), "high": (1, None, 2, None, None)}
DEAD_LOW = {"long": (2, None, 3, None, 4), "short": (3, 2, None, None, 4)}
NO_CLUSTER = {"ผร", "ดล", "ตล", "ทล", "ดว", "ตว", "ทว", "บว", "ปว", "พว", "ฟว", "ผว", "สล", "สว", "รร", "ศล", "ศว"}
SPELLINGS = (("เเ", "แ"), ("ํา", "ำ"), ("ฤา", "ฤๅ"), ("ฦา", "ฦๅ"))
IPA = (
    ("O", "ɔ"), ("x", "ɛ"), ("@", "ɤ"), ("N", "ŋ"), ("?", "ʔ"), ("U", "ɯ"),
    ("0", "→"), ("1", "˩"), ("2", "↘"), ("3", "↗"), ("4", "↓"),
)  # fmt: skip
# Where a new word certainly begins: "โอเคนะคะ" would else be read as โอ-คะเนะ-คะ. ชนะ and วัฒนะ are whole words.
PARTICLE = r"(?:ค่ะ|คะ|ครับ|จ้ะ|จ้า)"
CUTS = re.compile(rf"(?<=โอเค)|(?<=แอป)(?![ะ-ู็-์])|(?={PARTICLE}$)|(?<![ชสฒธ])(?=นะ{PARTICLE}$)")
VOWELS = "AIOQWYaiuæɑɒɔəɛɜɪʊʌᵻ"  # English vowels, in misaki's letters
SMALL_WORDS = {"a": "ɐ", "an": "ɐn", "in": "ɪn", "i": "ˌI"}


class Reader:
    def __init__(self, path=TABLES):
        import numpy as np

        with np.load(path) as tables:
            first, second, third = (tables[k].astype(np.int64) for k in ("first", "second", "third"))
            counts = tables["counts"].astype(np.int64)
            texts = {k: tables[k].tobytes() for k in ("syllables", "patterns", "readings", "english")}
        names = texts["syllables"].decode().split("\n")
        self.number, self.size = {name: i for i, name in enumerate(names)}, len(names)
        pairs = first * self.size + second
        self.keys = array("q", (pairs * self.size + third).tobytes())  # Sorted, so a pair's triples lie together
        self.upto = array("q", np.concatenate([[0], np.cumsum(counts)]).tobytes())
        self.seen = np.bincount(second, counts, self.size).tolist()
        self.kinds = np.bincount(np.unique(pairs) // self.size, minlength=self.size).tolist()
        self.all = int(counts.sum()) + sum(n > 0 for n in self.seen)
        self.words, self.patterns = {}, []
        rules = json.loads(texts["patterns"])
        self.allowed = rules["pairs"]  # Two consonants said as two syllables: ขนม, สนุก
        self.starts, self.ends = rules["starts"], rules["ends"]
        self.vocab, self.pace = rules["vocab"], rules["pace"]  # The voice's own letters and speed
        for order, (pattern, said) in enumerate(rules["patterns"]):
            if re.search(r"[\[(]", pattern):
                self.patterns.append((order, re.compile(pattern), said))
            else:
                self.words[pattern] = (order, said)
        self.longest = max(map(len, self.words))
        blocks = (block.partition("\n") for block in texts["readings"].decode().split("\n\n"))
        self.readings = {syllable: lines for syllable, _, lines in blocks}
        self.english = texts["english"]
        self.places = array("I", [0, *(m.end() for m in re.finditer(b"\n", self.english))])
        # Kept with this reader, not with the class, so that letting the voice go frees all of it
        self.step, self.lines = lru_cache(20000)(self.step), lru_cache(2000)(self.lines)
        self.shapes = lru_cache(1)(self.shapes)

    def __call__(self, text: str) -> str:
        """The phonetic line for a text of Thai and English words and marks."""
        out, text = [], re.sub(r"\s+ๆ", "ๆ", text)
        for match in RUN.finditer(text):
            thai, english, space, mark = match.groups()
            if thai:
                out.append(self.thai(thai) + " ")  # So the voice learnt it, even before a mark
            elif english:
                out.append(self.word(english, text[match.end() :]))
            else:
                out.append(" " if space else mark)
        return re.sub(r" +", " ", "".join(out)).strip()

    # Thai

    def thai(self, run: str) -> str:
        for wrong, right in SPELLINGS:
            run = run.replace(wrong, right)
        run = re.sub(r"([ะ-ฺ็-๎])\1+|([ก-ฮ])\2{2,}", r"\1\2", re.sub("[^ก-ฮะ-์ๆ]", "", run))  # มาาาก
        out, before = [], ""
        for part in re.findall("[^ๆ]+|ๆ", run):
            if part == "ๆ":  # Say the word before it again: its last syllable, or both of อะไร
                out += out[-2:] if before.endswith("อะไร") else out[-1:]
                continue
            before = part
            for piece in filter(None, CUTS.split(part)):
                out += self.syllables(piece)
        said = "".join(out)
        said = re.sub(r"([aeiouUxO@])\1", r"\1ː", said)
        said = re.sub(r"([ptkc])h", r"\1ʰ", said)
        for letter, sound in IPA:
            said = said.replace(letter, sound)
        said = re.sub(r"[~^'+-]", "", said)
        return said.replace("maːt↘tɤː↘", "maːs↗tɤː↘")  # มาสเตอร์: with its s, or it is heard as another word

    def syllables(self, text: str) -> list[str]:
        """How each syllable of a run of Thai letters is said, in TLTK's letters: ["wan0", "nii3"]."""
        said: dict[str, list[str]] = {}
        spans: list[set[int]] = [set() for _ in text]
        found = []
        for at in range(len(text)):
            for end in range(at + 1, min(at + self.longest, len(text)) + 1):
                if text[at:end] in self.words:
                    order, sounds = self.words[text[at:end]]
                    found.append((order, at, end, (), sounds))
            for order, pattern, sounds in self.patterns:
                if match := pattern.match(text, at):
                    found.append((order, at, match.end(), match.groups(), sounds))
        for _, at, end, letters, sounds in sorted(found, key=lambda item: item[0]):
            form = text[at:end]
            for sound in sounds:
                for reading in self.fill(form, letters, sound):
                    if reading not in said.setdefault(form, []):
                        said[form].append(reading)
            if said.get(form):
                spans[at].add(end)
        self.patch(text, spans)
        best = {0: ([], 0.0)}
        for at in range(len(text)):
            if at in best:
                for end in spans[at]:
                    path = join_silent([*best[at][0], text[at:end]], said)
                    chance = self.chance(path)
                    if end not in best or chance > best[end][1]:
                        best[end] = (path, chance)
        path = ["|", *best[len(text)][0], "|"]
        return [
            self.choose(said.get(path[i], []), *path[i - 1 : i + 2]) for i in range(1, len(path) - 1)
        ]

    def fill(self, form, letters, sound):
        """A pattern's sound with this syllable's consonants and tone: "Xaa" and มา give "maa0"."""
        codes = re.sub("[^AKYDZCRX]", "", sound)
        if not codes:
            return [sound]
        lead, second = letters[0], letters[1] if len(letters) > 1 else ""
        if "." not in form:
            if "CR" in codes and lead + second in NO_CLUSTER:
                return []
            # TLTK checks this for AK only, so เคค่ะ in โอเคค่ะ became one syllable, คะเคะ
            if codes[:2] in ("AK", "XK") and second not in self.allowed.get(lead, ""):
                return []
            if second == "ข" and not re.search("[ุัเ]", form):
                return []
        for code, letter in zip(codes, letters):
            if letter not in (table := self.ends if code in "YDZ" else self.starts):
                return []
            sound = sound.replace(code, table[letter])
        if "AK" in codes or "CR" in codes:
            sound, number = tone(form, sound, lead, second)
        else:
            sound, number = tone(form, sound, "", lead if "X" in codes else "")
        if number is None:
            return []
        sound = shorten(form, sound) + str(number)
        return [sound, "s" + sound[3:]] if form.startswith("ทร") and sound.startswith("thr") else [sound]

    @staticmethod
    def patch(text, spans):
        """Where nothing known leads to the end (a typo), take single letters there and leave them unread."""
        reached = {0}
        for at in range(len(text)):
            if at in reached:
                reached |= spans[at]
        if len(text) in reached:
            return
        for at in range(len(text)):
            if not spans[at]:
                end = at + 1
                while end < len(text) and text[end] in "ัิีึืฺุู็่้๊๋์ํ":
                    end += 1
                spans[at].add(end)

    def chance(self, path) -> float:
        numbers = [-1, -1, *(self.number.get(name, -1) for name in path)]
        numbers[:2] = [self.number["\x1f"]] * 2
        return sum(self.step(*numbers[i : i + 3]) for i in range(len(path)))

    def step(self, before, last, now) -> float:
        """How likely a syllable is after two others (Witten-Bell smoothing), as a logarithm."""
        chance = 1 / self.all
        if now >= 0:
            chance += 0.1 * self.seen[now] / self.all
        if last >= 0:
            if now >= 0 and (pair := self.pair(last, now)[0]):
                chance += 0.15 * pair / (self.seen[last] + self.kinds[last])
            if before >= 0 and now >= 0:
                key = (before * self.size + last) * self.size + now
                at = bisect_left(self.keys, key)
                if at < len(self.keys) and self.keys[at] == key:
                    chance += 0.8 * (self.upto[at + 1] - self.upto[at]) / sum(self.pair(before, last))
        return log(chance)

    def pair(self, one, two) -> tuple[int, int]:
        """How often two syllables stood together, and before how many different ones."""
        low = bisect_left(self.keys, (one * self.size + two) * self.size)
        high = bisect_left(self.keys, (one * self.size + two + 1) * self.size)
        return self.upto[high] - self.upto[low], high - low

    def choose(self, readings, before, this, after) -> str:
        """The likeliest of several readings, from how the syllable was read between these neighbours."""
        if len(readings) < 2:
            return "".join(readings)
        here, ahead, behind = self.lines(this), self.lines(before), self.lines(after)
        shape = letters_only(this)
        both = [(p, n) for a, b, p, n in here if a == before and b == after]
        left = [(p, n) for a, _, p, n in here if a == before] + [(p, n) for _, b, p, n in ahead if b == this]
        right = [(p, n) for _, b, p, n in here if b == after] + [(p, n) for a, _, p, n in behind if a == this]
        alone = [(p, n) for _, _, p, n in here]
        best, most = "", 0.0
        for sound in readings:
            now = 0.8 * share(both, sound) + 0.04 * share(left, sound) + 0.12 * share(right, sound)
            now += 0.03 * share(alone, sound)
            now += 1e-5 * self.shapes().get((shape, vowels_only(sound)), 0.0) + 1e-11
            if now > most or (now == most and "'" in sound and len(sound) > len(best)):
                best, most = sound, now
        return best

    def lines(self, syllable) -> list[tuple[str, str, str, int]]:
        """(syllable before, syllable after, reading, times) wherever this one was read."""
        rows = (line.split("\t") for line in self.readings.get(syllable, "").splitlines())
        return [(a, b, p, int(n)) for a, b, p, n in rows]

    def shapes(self) -> dict[tuple[str, str], float]:
        """How syllables of one written shape are usually read, for one never met before."""
        whole, parts = {}, {}
        for syllable, block in self.readings.items():
            shape = letters_only(syllable)
            for line in block.splitlines():
                _, _, sound, times = line.split("\t")
                whole[shape] = whole.get(shape, 0) + int(times)
                key = (shape, vowels_only(sound))
                parts[key] = parts.get(key, 0) + int(times)
        return {key: (1 + log(n)) / (1 + log(whole[key[0]])) for key, n in parts.items()}

    # English

    def word(self, word: str, after: str = "") -> str:
        word = word.lower().replace("’", "'").strip("'")
        if word in SMALL_WORDS:
            return SMALL_WORDS[word]
        if word in ("the", "to"):
            vowel = re.match(r"\s*[aeiou]", after, re.I)
            return {"the": "ði" if vowel else "ðə", "to": "tʊ" if vowel else "tə"}[word]
        return self.known(word) or self.built(word)

    def known(self, word: str) -> str:
        """From the list, or a listed word with -s, -ed or -ing."""
        if sound := self.listed(word):
            return sound
        if word.endswith("s") and not word.endswith("ss"):
            for end, more in (("'s", ""), ("s", ""), ("es", ""), ("ies", "y")):
                if word.endswith(end) and len(word) > len(end) + 1 and (stem := self.listed(word.removesuffix(end) + more)):
                    return stem + ("s" if stem[-1] in "ptkfθ" else "ᵻz" if stem[-1] in "szʃʒʧʤ" else "z")
        if word.endswith("ed"):
            if stem := self.listed(word[:-1]) or self.listed(word[:-2]):
                if stem[-1] == "t" and stem[-2] in "AIOWYiuæɑəɛɪɹʊʌ":
                    return stem[:-1] + "Tᵻd"
                return stem + ("t" if stem[-1] in "pkfθʃsʧ" else "ᵻd" if stem[-1] in "dt" else "d")
        if word.endswith("ing") and len(word) > 4:
            base = word[:-3]
            twice = base[:-1] if len(base) > 2 and base[-1] == base[-2] else ""
            if stem := self.listed(base) or self.listed(base + "e") or self.listed(twice):
                flap = stem[-1] == "t" and stem[-2] in "AIOWYiuæɑəɛɪɹʊʌ"
                return (stem[:-1] + "T" if flap else stem) + "ɪŋ"
        return ""

    def built(self, word: str) -> str:
        """A name no list has, from the fewest listed parts (Deadlock: dead, lock); a letter alone is said by name."""
        best = {0: (0, "")}
        for at in range(len(word)):
            if at not in best:
                continue
            for end in range(at + 1, len(word) + 1):
                part = word[at:end]
                sound = self.listed(part) if len(part) > 1 or part.isalpha() else " "
                if sound and (len(part) > 2 or len(part) == 1 or any(c in VOWELS for c in sound)):
                    cost = best[at][0] + {1: 9, 2: 4}.get(len(part), 2)
                    if end not in best or cost < best[end][0]:
                        best[end] = (cost, best[at][1] + sound)
        return best.get(len(word), (0, ""))[1]

    def listed(self, word: str) -> str:
        if not word:
            return ""
        key = word.encode() + b"\t"
        at = bisect_left(self.places, key, key=lambda place: self.english[place : place + 48].split(b"\n")[0])
        if at < len(self.places) and self.english.startswith(key, self.places[at]):
            start = self.places[at] + len(key)
            return self.english[start : self.english.find(b"\n", start)].decode()
        return ""


def join_silent(path, said):
    """A silenced letter belongs to the syllable before it: ศุกร์ is one syllable, not สุก and ร์."""
    last = path[-1]
    if len(last) < 4 and "์" in last[1:] and len(path) > 1:
        whole = path[-2] + last
        readings = said.setdefault(whole, [])
        readings += [sound for sound in said.get(path[-2], []) if sound not in readings]
        return [*path[:-2], whole]
    return path


def tone(form, sound, lead, letter):
    """The sound and its tone number: "" when it has one already, None when Thai has no such spelling."""
    if re.search("[0-4]$", sound):
        return sound, ""
    bare = re.sub("[0-4]", "", sound.replace("ch", "C"))
    live = bare[-1:] in ("m", "n", "w", "j", "l", "N") or (
        bare[-1:] not in tuple("pktfscC") and bool(re.search(r"([aeiouxOU@])\1", bare))
    )
    if "+'" in sound:
        sound = sound.replace("+", "1" if lead in MIDDLE + HIGH else "3")
    kind = "low"
    for name, letters in (("middle", MIDDLE), ("high", HIGH)):
        if letter in letters or (letter in SONORANT and lead and lead in letters):
            kind = name
            break
    if live:
        tones = LIVE[kind]
    elif kind == "low":
        tones = DEAD_LOW["long" if re.search("[aeiouxOU@]{2}", sound) else "short"]
    else:
        tones = DEAD[kind]
    mark = next((i for i, m in enumerate(TONES, 1) if m in form), 0)
    return sound, tones[mark]


def shorten(form, sound):
    """Common words said shorter than they are written."""
    if re.search(r"(xx|ee|@@)[nmN][12]", sound):
        sound = re.sub(r"xx|ee|@@", lambda m: m[0][0], sound)
    if form in ("อย่า", "อยู่", "อย่าง", "อยาก") and "'" in sound:
        return sound.split("'")[-1]
    if "ห" in form and "ha1" in sound and not re.search("หนุ$|หก|หท|หพ|หฤ|หโ", form):
        return sound.split("'")[-1]
    if re.search("[จซศส]ร", form) and re.search("[cs]r", sound):
        return sound.replace("r", "")
    return sound


def letters_only(syllable):
    return re.sub("[ก-ฮ]", "C", re.sub(f"[{TONES}]", "", syllable))


def vowels_only(sound):
    return re.sub("[^aeio@OuxU]", "C", re.sub("[0-9]", "", sound))


def share(rows, sound) -> float:
    """How much of what was counted has this reading, softened by logarithms."""
    mine = sum(n for p, n in rows if p == sound)
    return (1 + log(mine)) / (1 + log(sum(n for _, n in rows))) if mine else 0.0
