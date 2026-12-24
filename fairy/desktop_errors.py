"""Errors shared by the Windows controller and Freefall transport."""


class DesktopError(Exception):
    def __init__(self, reason, value=""):
        self.reason = reason
        self.value = value


class ControlError(DesktopError):
    def __init__(self, reason, *, waiting_for_idle=False):
        super().__init__(reason)
        self.waiting_for_idle = waiting_for_idle
