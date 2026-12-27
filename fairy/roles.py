"""Settings > AI models > Roles: which AI does which job, what it really uses now, and what is still missing."""

from urllib.parse import urlsplit

from PySide6.QtCore import QObject
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout

from . import control_model, hub, setup_ai, window_live
from .core import CLOUD_PROVIDERS, FairyError, Provider
from .freefall import picker
from .local_task import Job, size_words
from .models_page import FIT_COLORS, Dot, Row, breakable, wrapped
from .widgets import Select, button
from .workspace import memory

GOOD, CARE, BAD = FIT_COLORS["gpu"], FIT_COLORS["mixed"], FIT_COLORS["big"]
DRAWERS = {"comfyui": "ComfyUI", "a1111": "Automatic1111 / Forge", "openai": "OpenAI"}


class Role(Row):
    """One job: what it is for, what is chosen for it (`end`), and in words beside a colour how it stands."""

    def __init__(self, name: str, about: str, end=None, tip: str = ""):
        super().__init__()
        lines = QVBoxLayout(self)
        lines.setContentsMargins(0, 0, 0, 0)
        lines.setSpacing(5)
        top = QHBoxLayout()
        top.setSpacing(18)
        top.addWidget(wrapped(name, rowName=True), 1)
        if end is not None:
            end.setAccessibleName(name)
            end.setAccessibleDescription(about)
            end.setToolTip(tip)
            top.addWidget(end)
        lines.addLayout(top)
        about = wrapped(about, note=True)
        about.setToolTip(tip)
        lines.addWidget(about)
        foot = QHBoxLayout()
        foot.setSpacing(8)
        self.dot = Dot(GOOD)
        self.state = wrapped("", strong=True)
        self.act = button("")
        self.act.clicked.connect(lambda: self.do())
        foot.addWidget(self.dot)
        foot.addWidget(self.state, 1)
        foot.addWidget(self.act)
        lines.addLayout(foot)

    def show_state(self, color: str, text: str, act: str = "", do=None) -> None:
        self.dot.color = QColor(color)
        self.dot.update()
        self.state.setText(text)
        self.do = do
        self.act.setText(act)
        self.act.setAccessibleDescription(text)
        self.act.setVisible(bool(act))
        self.updateGeometry()


class Roles(QObject):
    """The cards "roles", "control_model" and "senses" of the settings page.

    What is said about a job comes from the functions that Fairy herself asks when the job begins.
    """

    def __init__(self, page, section, engine):
        super().__init__(page)
        self.page, self.main, self.t, self.store = page, page.host, page.t, page.store
        self.engine, self.library = engine, engine.library
        self.catalog = page.models.catalog
        self.card = None  # Bytes of memory on the graphics card, once asked
        self.looking = Job(self.main, self)
        self.offered = {}  # Models of a connected service, as its own list named them
        self.downloading = False
        t = self.t

        form = section("roles")
        form.addRow(wrapped(t("roles_about"), note=True))
        self.best = button(t("roles_best"))
        self.best.clicked.connect(self.use_best)
        form.addRow(self.best)
        self.chat, self.live_engine = Select(), Select()
        self.chat.setPlaceholderText(t("role_pick"))
        self.chat.activated.connect(self.talk_with)
        self.chat_role = self.add(form, "chat", self.chat)
        self.live_role = self.add(form, "live", self.live_engine, t("live_engine_note"))

        form = section("control_model")
        self.control_model, self.control_guide, self.control_helper = Select(), Select(), Select()
        self.eyes_role = self.add(form, "eyes", self.control_model, t("control_model_note"))
        self.guide_role = self.add(form, "guide", self.control_guide, t("control_guide_note"))
        self.helper_role = self.add(form, "helper", self.control_helper, t("control_helper_note"))

        form = section("senses")
        self.hear_role = self.add(form, "hear")
        voice, drawing = button(t("role_read_change")), button(t("role_draw_change"))
        voice.clicked.connect(self.change_voice)
        drawing.clicked.connect(lambda: page.show_section("imagegen"))
        self.read_role = self.add(form, "read", voice)
        self.draw_role = self.add(form, "draw", drawing)

        self.main.downloads.changed.connect(self.follow_download)
        self.refresh()

    def add(self, form, key: str, end=None, tip: str = "") -> Role:
        role = Role(self.t("role_" + key), self.t(f"role_{key}_about"), end, tip)
        form.addRow(role)
        return role

    # What can be chosen

    def refresh(self) -> None:
        """List what can be chosen again and say how each job stands."""
        t, store, chat = self.t, self.store, self.chat_profile()
        talkers = [
            (control_model.value(Provider.FAIRY, m.name), m.name)
            for m in self.library.models()
            if m.name == chat.model or not control_model.HOLO.search(m.name)
        ] + [
            (control_model.value(p), f"{p.value} · {model}")
            for p in Provider
            if p is not Provider.FAIRY and (model := store.profile(p).model)
        ]
        using = control_model.value(chat.provider, chat.model if chat.provider is Provider.FAIRY else "")
        self.fill(self.chat, talkers, using if chat.model else None)
        listed = dict(control_model.choices(store, self.library))
        eyes = {
            control_model.AUTO: t("control_model_auto"),
            control_model.SAME: t("control_model_same"),
            **{key: name for key, name in listed.items() if not self.gone(key)},
            **{key: name for key, name in self.offered.items() if key not in listed},
        }
        self.fill(self.control_model, eyes.items(), self.chosen(self.control_model, control_model.KEY) or control_model.AUTO)
        for box, key, items in (
            (self.control_guide, control_model.GUIDE, [("", t("control_model_auto")), *control_model.guides(self.library)]),
            (self.control_helper, control_model.HELPER, [("", t("control_helper_off")), *control_model.helpers(store)]),
            (self.live_engine, window_live.ENGINE, [("", t("live_engine_local")), ("gemini", t("live_engine_gemini"))]),
        ):
            self.fill(box, items, self.chosen(box, key))
        self.show_states()

    def gone(self, key: str) -> bool:
        provider, _, name = key.partition("|")
        return provider == Provider.FAIRY and self.library.find(name) is None

    def chosen(self, box, key: str) -> str:
        return box.currentData() if box.count() else self.store.preference(key, "")

    def fill(self, box, items, wanted) -> None:
        """What was chosen stays chosen, also when it is gone: only the user changes a setting."""
        items = list(items)
        if wanted is not None and wanted not in (key for key, _ in items):
            items.append((wanted, self.t("role_gone", name=wanted.strip("|").replace("|", " · "))))
        box.blockSignals(True)
        box.clear()
        for key, name in items:
            box.addItem(name, key)
        box.setCurrentIndex(-1 if wanted is None else box.findData(wanted))
        box.blockSignals(False)
        box.update()

    def offer(self, provider: Provider, names) -> None:
        """Any model of a connected service may also be the one that works the screen."""
        saved = self.store.profile(provider).model  # Already listed, as the service's own
        self.offered.update(
            {control_model.value(provider, name): f"{provider} · {name}" for name in names if name != saved}
        )
        self.refresh()

    # What it really uses

    def chat_profile(self):
        return self.store.profile(self.page.in_use)

    def eyes_profile(self):
        """The model that would work the screen now, asked as the window asks it."""
        return control_model.resolve(self.store, self.library, self.chat_profile())

    def show_states(self) -> None:
        self.show_chat()
        self.show_live()
        self.show_eyes()
        self.show_guide()
        self.show_helper()
        self.show_senses()

    def has_key(self, profile) -> bool:
        try:
            return bool(self.page.credentials.read(profile))
        except FairyError:
            return False

    def connect_page(self, provider: Provider):
        """Opens the tab where the key and model of a service are set."""

        def go():
            self.page.show_section("provider")
            self.page.provider.setCurrentIndex(self.page.provider.findData(provider))

        return go

    def show_chat(self) -> None:
        t, role, chat = self.t, self.chat_role, self.chat_profile()
        if not chat.model:
            role.show_state(BAD, t("role_chat_none"), t("models_tab_find"), lambda: self.page.show_section("find"))
        elif chat.provider is not Provider.FAIRY:
            if chat.provider in CLOUD_PROVIDERS and not self.has_key(chat):
                role.show_state(BAD, t("role_no_key", provider=chat.provider), t("role_connect"), self.connect_page(chat.provider))
                return
            role.show_state(
                GOOD if chat.local else CARE,
                t("role_app" if chat.local else "role_chat_online", provider=chat.provider),
                t("role_others"),
                self.see_others,
            )
        elif (found := self.library.find(chat.model)) is None:
            role.show_state(BAD, t("role_lost"), t("models_tab_find"), lambda: self.page.show_section("find"))
        elif not self.library.engine_exe(self.catalog.engine):
            role.show_state(BAD, t("role_engine"), t("local_download"), lambda: self.page.models.use(found))
        else:
            color, words = GOOD, [t("role_here")]
            if found.mmproj:
                words.append(t("models_sees"))
            if fit := self.fit(found):
                color = FIT_COLORS[fit]
                words.append(t("role_fit_" + fit))
            role.show_state(color, " · ".join(words))

    def fit(self, model) -> str:
        """How it runs here: a guess from the size of its file, once the graphics card is known."""
        if self.card is None:
            return ""
        ram = memory()
        return hub.fit(model.path.stat().st_size, self.card, ram.total if ram else 0)

    def show_live(self) -> None:
        """In Control mode the choice here counts; while chatting it is Gemini Live when the chat model is Gemini."""
        t = self.t
        offline = self.store.preference("web_mode", "auto") == "offline"
        wanted = self.store.preference(window_live.ENGINE, "") == "gemini"
        talks = self.page.in_use == Provider.GEMINI
        if not (wanted or talks):
            self.live_role.show_state(GOOD, t("role_live_here"))
        elif offline:
            self.live_role.show_state(CARE, t("role_live_offline"))
        elif not self.has_key(self.store.profile(Provider.GEMINI)):
            self.live_role.show_state(
                BAD, t("role_live_no_key"), t("role_connect"), self.connect_page(Provider.GEMINI)
            )
        else:
            which = "both" if wanted and talks else "control" if wanted else "chat"
            self.live_role.show_state(CARE, t("role_live_" + which))

    def show_eyes(self) -> None:
        t, role, eyes = self.t, self.eyes_role, self.eyes_profile()
        chosen = self.store.preference(control_model.KEY, control_model.AUTO)
        picked = control_model.SAME, control_model.value(eyes.provider, eyes.model), control_model.value(eyes.provider)
        # Nobody chose it: nothing made for the job is here, so the chat model has to do it
        instead = chosen not in picked and not control_model.HOLO.search(eyes.model)
        get = (*self.getting("eyes", True),) if instead or not eyes.model else ()
        if not eyes.model:
            role.show_state(BAD, t("role_eyes_none"), *get)
            return
        name = breakable(eyes.model)
        words = t("role_eyes_instead", name=name) if instead else t("role_uses", name=name)
        if not eyes.local:
            role.show_state(CARE, f"{words} · {t('role_eyes_online', provider=eyes.provider)}", *get)
            return
        found = self.library.find(eyes.model) if eyes.provider is Provider.FAIRY else None
        if found and not self.library.engine_exe(self.catalog.engine):
            role.show_state(BAD, t("role_engine"), *self.getting("eyes", True))
            return
        if eyes.provider is Provider.FAIRY and not (found and found.mmproj):
            role.show_state(BAD, f"{words} · {t('role_eyes_blind')}", *get)
            return
        role.show_state(CARE if instead else GOOD, f"{words} · {t('role_eyes_here')}", *get)

    def show_guide(self) -> None:
        t, role, name = self.t, self.guide_role, control_model.guide(self.store, self.library)
        if name is None:
            role.show_state(CARE, t("role_guide_none"), *self.getting("chat", "e2b"))
        elif self.eyes_profile().provider is Provider.FAIRY:
            role.show_state(GOOD, f"{t('role_uses', name=breakable(name))} · {t('role_here')}")
        else:
            role.show_state(self.page.colors.muted, t("role_guide_idle", name=breakable(name)))

    def show_helper(self) -> None:
        t, role, off = self.t, self.helper_role, self.page.colors.muted
        chosen = self.store.preference(control_model.HELPER, "")
        if not chosen:
            if control_model.helpers(self.store):
                role.show_state(off, t("role_helper_off"))
            else:
                role.show_state(off, t("role_helper_nobody"), t("role_connect"), lambda: self.page.show_section("provider"))
        elif control_model.helper(self.store, self.page.credentials) is None:
            known = next((p for p in Provider if p == chosen), Provider.GROQ)
            role.show_state(BAD, t("role_helper_broken", provider=chosen), t("role_connect"), self.connect_page(known))
        elif not self.eyes_profile().local:
            role.show_state(off, t("role_helper_idle"))
        else:
            role.show_state(CARE, t("role_helper_on"))

    def show_senses(self) -> None:
        from .clear_voice import folder as clear_voice
        from .local_asr import LocalASR, asr_root
        from .voice_audio import can_hear, voice_files

        t, store = self.t, self.store
        if can_hear():
            root = asr_root()
            own = root and root.lower() != "off" and LocalASR.installed(root)
            self.hear_role.show_state(GOOD, t("role_hear_here", name="Qwen3-ASR" if own else "Whisper"))
        else:
            size = size_words(sum(item.bytes for item in self.catalog.speech.files))
            self.hear_role.show_state(
                BAD, t("role_hear_none"), t("local_get", size=size), self.main.downloads.hearing
            )
        wants_clear = store.preference("voice_clear", "1") == "1"
        if self.main.voice.online_region():
            self.read_role.show_state(CARE, t("role_read_online"))
        elif wants_clear and clear_voice():
            self.read_role.show_state(GOOD, t("role_read_clear"))
        else:
            try:
                plain = bool(voice_files())
            except Exception:  # noqa: BLE001 - as the voice itself decides: whatever is wrong, Windows reads
                plain = False
            get = ()
            if wants_clear:
                size = size_words(sum(item.bytes for item in self.catalog.reading.files))
                get = t("role_read_get", size=size), self.main.downloads.reading
            self.read_role.show_state(GOOD, t("role_read_plain" if plain else "role_read_windows"), *get)
        drawer = store.preference("imagegen_backend", "")
        if not drawer:
            self.draw_role.show_state(self.page.colors.muted, t("role_draw_off"))
        elif drawer == "openai":
            allowed = store.preference("imagegen_cloud", "0") == "1"
            self.draw_role.show_state(CARE if allowed else BAD, t("role_draw_online" if allowed else "role_draw_blocked"))
        else:
            self.draw_role.show_state(GOOD, t("role_uses", name=DRAWERS.get(drawer, drawer)))

    # What changes by itself

    def tick(self) -> None:
        """The graphics card is asked once the page is really on show: it takes a moment."""
        if self.card is None and self.looking.worker is None:
            self.looking.start(lambda **_: self.engine.card_memory(), self.found_card, lambda _: self.found_card(0))

    def found_card(self, size) -> None:
        self.card = size or 0
        if self.page.isVisible():  # The answer may come after the window was closed
            self.show_chat()

    def follow_download(self) -> None:
        running = self.main.downloads.worker is not None
        ended, self.downloading = self.downloading and not running, running
        if ended:
            self.refresh()

    # What the user does

    def talk_with(self, *_) -> None:
        provider, _, name = self.chat.currentData().partition("|")
        chat = self.chat_profile()
        if provider == Provider.FAIRY:
            found = self.library.find(name)
            if found and (chat.provider, chat.model) != (Provider.FAIRY, name):
                self.page.models.use(found)
        elif provider != chat.provider:
            self.page.use_provider(Provider(provider))
        self.refresh()  # The list says what is in use, also after a no

    def see_others(self) -> None:
        """The other models of the service in use."""
        self.page.show_section("provider")
        if self.page.worker is None:
            self.page.fetch()

    def change_voice(self) -> None:
        self.main.voice.options()
        self.show_senses()

    def getting(self, part: str, choice) -> tuple:
        """The words and the work of a button that fetches one of the models Fairy is made for."""
        plan = setup_ai.saved()  # What an earlier start could not finish comes along
        plan[part] = plan.get(part) or choice
        files = [item for _, held in setup_ai.wanted(self.library, self.catalog, plan) for item, _ in held]
        size = size_words(sum(item.bytes for item in files))

        def get():
            if not self.page.models.may_download():
                return
            t, models = self.t, setup_ai.chosen(self.catalog, plan)
            lines = [
                t(
                    "local_file",
                    name=item.name,
                    size=size_words(item.bytes),
                    source=urlsplit(item.url).hostname,
                    licence=next((m.license for m in models.values() if item in (m.file, m.mmproj)), self.catalog.engine.license),
                )
                for item in files
            ]
            body = t(
                "search_confirm",
                repo=models[part].file.name.removesuffix(".gguf"),
                files="\n".join(lines),
                size=size,
                folder=self.library.folder,
            )
            if not files or self.main.confirm(t("search_title"), body, t("local_download")):
                setup_ai.save(plan)
                self.main.downloads.setup()

        return self.t("local_get", size=size) if files else self.t("models_use"), get

    def use_best(self) -> None:
        """What suits this PC. No online service is switched on or off by it."""
        t, changed = self.t, []
        models = self.library.models()
        holo = any(control_model.HOLO.search(m.name) and m.mmproj and m.mmproj.is_file() for m in models)
        for box, role, best, fine in (
            (self.control_model, "role_eyes", control_model.AUTO, holo and self.eyes_profile().local),
            (self.control_guide, "role_guide", "", picker.installed(self.library)),
        ):
            if fine and box.currentData() != best:
                box.setCurrentIndex(box.findData(best))
                changed.append(f"{t(role)}: {box.currentText()}")
        self.page.apply_now()
        chat = self.chat_profile()
        lost = chat.provider is Provider.FAIRY and self.library.find(chat.model) is None
        talkers = {m: m.path.stat().st_size for m in models if not control_model.HOLO.search(m.name)}
        if talkers and (not chat.model or lost):
            # As control_model.spare picks: the biggest that fits the card, else the smallest
            fits = [m for m in talkers if self.fit(m) == "gpu"]
            pick = max(fits, key=talkers.get) if fits else min(talkers, key=talkers.get)
            self.page.models.use(pick)
            changed.append(f"{t('role_chat')}: {pick.name}")
        self.refresh()
        if self.main.downloads.worker is None:
            self.page.tell(
                t("roles_best_done", what=" · ".join(changed)) if changed else t("roles_best_same"), "accent"
            )
