"""Current-user Connect startup registration and OS-owned process exclusion."""

from __future__ import annotations

import os
import plistlib
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Literal, Self
from xml.parsers.expat import ExpatError

from .config import default_config_path

_STARTUP_NAME = "DMWConnect"
_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_AGENT_LABEL = "org.hisqu.dmw-connect"


@dataclass(frozen=True)
class StartupPlan:
    executable: Path
    config: Path

    def __post_init__(self) -> None:
        if not self.executable.is_absolute() or not self.config.is_absolute():
            raise ValueError("Startup requires absolute Connect and configuration paths")
        if self.executable.name not in {"dmw-connect.exe", "dmw-connect", "DMW Connect"}:
            raise ValueError("Start at login requires the installed DMW Connect executable")

    @property
    def arguments(self) -> tuple[str, ...]:
        return (str(self.executable), "--config", str(self.config), "run")


def startup_plist(plan: StartupPlan) -> bytes:
    return plistlib.dumps({
        "Label": _AGENT_LABEL, "ProgramArguments": list(plan.arguments),
        "RunAtLoad": True, "ProcessType": "Background",
    })


def _agent_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / (_AGENT_LABEL + ".plist")


def _windows_value() -> str | None:
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as key:
            value, kind = winreg.QueryValueEx(key, _STARTUP_NAME)
    except FileNotFoundError:
        return None
    if kind != winreg.REG_SZ or not isinstance(value, str):
        raise ValueError("Conflicting Connect startup registration")
    return value


def _owned_windows_value(value: str, executable: Path) -> bool:
    prefix = subprocess.list2cmdline([str(executable), "--config"]) + " "
    if not value.startswith(prefix) or not value.endswith(" run"):
        return False
    config = value[len(prefix):-4]
    if config.startswith('"') and config.endswith('"'):
        config = config[1:-1]
    if '"' in config or not Path(config).is_absolute():
        return False
    return value == subprocess.list2cmdline([str(executable), "--config", config, "run"])


def _mac_arguments() -> tuple[str, ...] | None:
    path = _agent_path()
    if not path.exists():
        return None
    if path.is_symlink() or path.stat().st_size > 16_384:
        raise ValueError("Conflicting Connect startup registration")
    try:
        value = plistlib.loads(path.read_bytes())
    except (ValueError, ExpatError) as error:
        raise ValueError("Conflicting Connect startup registration") from error
    if not isinstance(value, dict):
        raise ValueError("Conflicting Connect startup registration")
    arguments = value.get("ProgramArguments")
    if (set(value) != {"Label", "ProgramArguments", "RunAtLoad", "ProcessType"}
            or value.get("RunAtLoad") is not True or value.get("ProcessType") != "Background"
            or value.get("Label") != _AGENT_LABEL or not isinstance(arguments, list) or any(
        not isinstance(item, str) for item in arguments
    )):
        raise ValueError("Conflicting Connect startup registration")
    return tuple(arguments)


def _owned_mac_arguments(arguments: tuple[str, ...], executable: Path) -> bool:
    return (len(arguments) == 4 and arguments[0] == str(executable)
            and arguments[1] == "--config" and arguments[3] == "run"
            and Path(arguments[2]).is_absolute())


def startup_status(plan: StartupPlan) -> Literal["absent", "enabled", "conflict"]:
    if sys.platform == "win32":
        value = _windows_value()
        expected = subprocess.list2cmdline(plan.arguments)
    elif sys.platform == "darwin":
        value = _mac_arguments()
        expected = plan.arguments
    else:
        raise ValueError("Start at login is supported on Windows and macOS only")
    return "absent" if value is None else "enabled" if value == expected else "conflict"


def enable_startup(plan: StartupPlan) -> None:
    """Register the fixed Connect command for the next login; do not launch it."""
    if sys.platform == "win32":
        import winreg

        current = _windows_value()
        if current is not None and not _owned_windows_value(current, plan.executable):
            raise ValueError("Conflicting Connect startup registration")
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as key:
            winreg.SetValueEx(key, _STARTUP_NAME, 0, winreg.REG_SZ, subprocess.list2cmdline(plan.arguments))
    elif sys.platform == "darwin":
        current_args = _mac_arguments()
        if current_args is not None and not _owned_mac_arguments(current_args, plan.executable):
            raise ValueError("Conflicting Connect startup registration")
        path = _agent_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(prefix=".connect-startup-", dir=path.parent)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(startup_plist(plan))
            os.replace(temporary, path)
        finally:
            Path(temporary).unlink(missing_ok=True)
    else:
        raise ValueError("Start at login is supported on Windows and macOS only")


def disable_startup(executable: Path) -> None:
    """Remove only this installed Connect's registration, leaving running work intact."""
    if sys.platform == "win32":
        import winreg

        current = _windows_value()
        if current is None:
            return
        if not _owned_windows_value(current, executable):
            raise ValueError("Conflicting Connect startup registration")
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, _STARTUP_NAME)
    elif sys.platform == "darwin":
        arguments = _mac_arguments()
        if arguments is None:
            return
        if not _owned_mac_arguments(arguments, executable):
            raise ValueError("Conflicting Connect startup registration")
        _agent_path().unlink()
    else:
        raise ValueError("Start at login is supported on Windows and macOS only")


class RunnerBusyError(RuntimeError):
    """The same user's Connect runner or installer still owns the OS lease."""


def wait_for_native_exit(process: subprocess.Popen[bytes]) -> int:
    """Keep the caller's lease until native UI exits, including terminal interrupts."""
    while True:
        try:
            return process.wait()
        except KeyboardInterrupt:
            print("Cancel or finish the native action in its window; Connect is waiting for it to exit.", file=sys.stderr)


class RunnerLease:
    """One nonblocking OS lock shared by run and verified installer handoff."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or default_config_path().parent / "runner.lock"
        self.stream: BinaryIO | None = None

    def __enter__(self) -> Self:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        stream = self.path.open("a+b")
        try:
            if os.fstat(stream.fileno()).st_size == 0:
                stream.write(b"\0")
                stream.flush()
            stream.seek(0)
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            stream.close()
            raise RunnerBusyError("Connect is running; stop it before installing an update") from error
        self.stream = stream
        return self

    def __exit__(self, *args: object) -> None:
        if self.stream is not None:
            self.stream.close()
            self.stream = None
