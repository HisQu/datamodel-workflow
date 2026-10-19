# Type stubs for the part of google-re2 that DMW uses. The package ships none.

from collections.abc import Iterator, Mapping

class error(Exception): ...  # noqa: N801, N818 - the library's own name

class Options:
    log_errors: bool
    max_mem: int

class _Match:
    def start(self, group: int = 0) -> int: ...
    def end(self, group: int = 0) -> int: ...

class _Regexp:
    @property
    def groupindex(self) -> Mapping[str, int]: ...
    def search(self, text: str) -> _Match | None: ...
    def sub(self, replacement: str, text: str) -> str: ...
    def finditer(
        self, text: bytes, pos: int | None = None, endpos: int | None = None
    ) -> Iterator[_Match]: ...

def compile(pattern: str, options: Options | None = None) -> _Regexp: ...  # noqa: A001
