"""The model that works the screen, chosen apart from the chat model, and the one that steps in for an online chat model.

The `control_model` preference holds "auto", "same" or "<provider>|<model>". An empty model means the one
saved for that provider. The chat model's own settings are never written here.
"""

from __future__ import annotations

import re
from dataclasses import replace

from .core import CLOUD_PROVIDERS, DEFAULT_ENDPOINTS, Failure, FairyError, Profile, Provider
from .fullscreen import screen_covered
from .hub import fit
from .local_llm import shared
from .providers import ChatProvider

KEY = "control_model"
HELPER = "control_helper"  # The cloud provider to ask, in words only, when a local control model is stuck; "" is none
GUIDE = "control_guide"  # The local text model that tells the control model which button is meant; "" is the smallest Gemma
AUTO, SAME = "auto", "same"
HOLO = re.compile(r"holo[-_ ]?3", re.I)  # The family trained to point at a screen


def value(provider: Provider, model: str = "") -> str:
    return f"{provider.value}|{model}"


def _readers(library) -> list:
    """Installed models that can read a picture."""
    return [m for m in library.models() if m.mmproj and m.mmproj.is_file()]


def _local(store, name: str) -> Profile:
    return replace(store.profile(Provider.FAIRY), model=name)


def _auto(store, library, chat: Profile) -> Profile:
    # The smallest Holo: it has to fit the graphics card and answer at every step.
    found = [m for m in _readers(library) if HOLO.search(m.name)]
    return _local(store, min(found, key=lambda m: m.path.stat().st_size).name) if found else chat


def resolve(store, library, chat: Profile) -> Profile:
    """The profile for control mode. A choice that is gone falls back to the automatic one."""
    chosen = store.preference(KEY, AUTO)
    if chosen == SAME:
        return chat
    name, _, model = chosen.partition("|")
    try:
        provider = Provider(name)
    except ValueError:
        return _auto(store, library, chat)
    if provider is Provider.FAIRY:
        return _local(store, model) if library.find(model) else _auto(store, library, chat)
    saved = store.profile(provider)
    picked = replace(saved, model=model or saved.model)
    return picked if picked.model else _auto(store, library, chat)


def choices(store, library) -> list[tuple[str, str]]:
    """(value, caption) of every model that can be chosen, besides "auto" and "same"."""
    found = [(value(Provider.FAIRY, m.name), m.name) for m in _readers(library)]
    for provider in Provider:
        if provider is not Provider.FAIRY and (model := store.profile(provider).model):
            found.append((value(provider), f"{provider.value} · {model}"))
    current = store.preference(KEY, AUTO)
    if current not in (AUTO, SAME, *(key for key, _ in found)):
        provider, _, model = current.partition("|")
        if model:  # Picked in the model list: keep it selectable, so saving does not drop it
            found.append((current, f"{provider} · {model}"))
    return found


def spare(liked: list[str], engine, asked: ChatProvider) -> ChatProvider | None:
    """The chat model on this PC that answers for the online one that was asked, or None when none is installed.

    The first of `liked` that is installed (the one the user saved, then the ones they chatted with most), else the
    biggest that fits the graphics card, else the smallest. Models made for the screen are left out.
    """
    found = {m.name: m.path.stat().st_size for m in engine.library.models() if not HOLO.search(m.name)}
    if not found or engine.library.engine_exe(engine.catalog.engine) is None:
        return None
    if screen_covered():  # A game needs the graphics card, and nobody asked for a model to be loaded
        raise FairyError(Failure.FULL_SCREEN)
    name = next((name for name in liked if name in found), "")
    if not name:
        card = engine.card_memory()
        fits = [each for each, size in found.items() if fit(size, card, 0) == "gpu"]
        name = max(fits, key=found.get) if fits else min(found, key=found.get)
    other = ChatProvider(
        Profile(Provider.FAIRY, DEFAULT_ENDPOINTS[Provider.FAIRY], name),
        persona=asked.persona,
        desktop_context=asked.desktop_context,
        memory_context=asked.memory_context,
        engine=engine,
    )
    other.kind, other.effort, other.calls = asked.kind, asked.effort, asked.calls  # One turn, one count
    return other


def guides(library) -> list[tuple[str, str]]:
    """(value, caption) of the models on this PC that can tell which button is meant. Holo reads Thai too badly for it."""
    return [(m.name, m.name) for m in library.models() if not HOLO.search(m.name)]


def guide(store, library=None) -> str | None:
    """The model chosen for it, else the smallest Gemma, or None when there is none."""
    from .freefall import picker

    chosen = store.preference(GUIDE, "")
    return chosen if chosen and (library or shared().library).find(chosen) else picker.installed(library)


def helpers(store) -> list[tuple[str, str]]:
    """(value, caption) of the cloud models the user has set up."""
    return [(p.value, f"{p.value} · {model}") for p in Provider if p in CLOUD_PROVIDERS and (model := store.profile(p).model)]


def helper(store, credentials) -> ChatProvider | None:
    """The cloud model the user allowed Fairy to ask when stuck, or None."""
    chosen = store.preference(HELPER, "")
    if not chosen:
        return None
    try:
        profile = store.profile(Provider(chosen))
        api = ChatProvider(profile, credentials.read(profile))
    except (ValueError, FairyError):  # No longer set up, or its key is gone
        return None
    api.kind, api.effort = "control", "none"  # Thinking made it slower and no better (tried on made-up lists)
    return api
