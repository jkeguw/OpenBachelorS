from contextlib import contextmanager
from contextvars import ContextVar


_publication = ContextVar("opening_resource_publication", default=None)


@contextmanager
def resource_view(runtime, active):
    token = _publication.set((runtime, active))
    try:
        yield
    finally:
        _publication.reset(token)


def resource_runtime():
    view = _publication.get()
    return view[0] if view else None


def active_resources():
    view = _publication.get()
    return view[1] if view else None
