"""Optional local-only crop reader. The planner remains the sole action authority."""

import os

from ..core import DEFAULT_ENDPOINTS, Profile, Provider
from ..providers import ChatProvider


def crop_provider(primary):
    model = os.getenv("FAIRY_GROUNDING_MODEL", "").strip()
    if not model:
        return primary
    # Never copy a planner credential, persona, memory or remote endpoint.
    endpoint = os.getenv("FAIRY_GROUNDING_URL", "").strip() or DEFAULT_ENDPOINTS[Provider.LM_STUDIO]
    profile = Profile.checked(Provider.LM_STUDIO, endpoint, model)
    if profile == getattr(primary, "profile", None):
        return primary
    reader = ChatProvider(profile)
    reader.kind = "control"
    reader.effort = "none"
    return reader
