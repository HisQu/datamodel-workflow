"""Module C's services, wired together (`composition.py`) into what other code may ask of
it (`facade.py`)."""

from dmw.threads.module.composition import build_threads_module
from dmw.threads.module.facade import ThreadsModule

__all__ = ["ThreadsModule", "build_threads_module"]
