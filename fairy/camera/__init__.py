"""Fairy Vision: the camera, and (in later phases) what Fairy can see through it.

Everything here is local-first and opt-in. The camera is opened only after the user's permission, a visible
indicator shows while it is on, nothing is recorded or saved unless the user asks, and every opening and
closing is written to a visible audit trail.
"""
