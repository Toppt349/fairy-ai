"""One set of trusted certificates for every connection."""

from functools import cache

import httpx


@cache
def trusted():
    """What httpx reads anew for each client: about 0.24 s each time, also for a model on this computer. Pass it as verify."""
    return httpx.create_ssl_context(trust_env=False)
