"""Clear errors for everything that can go wrong when talking to Memoria."""


class MemoriaError(Exception):
    """Base class: catch this to handle any Memoria problem."""


class MissingKeyError(MemoriaError):
    """No API key was found."""


class RefusedKeyError(MemoriaError):
    """Memoria does not accept the API key."""


class NoActionsError(MemoriaError):
    """The account has no actions left."""


class RateLimitError(MemoriaError):
    """Too many requests in a short time."""


class MemoriaServerError(MemoriaError):
    """Memoria is unreachable, or failed while answering."""


class RequestRefusedError(MemoriaError):
    """Memoria understood the request but said no, for example for an unknown memory ID."""
