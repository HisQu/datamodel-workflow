"""Fixed Windows verification commands and a write/delete-denying asset handle."""

from __future__ import annotations

import ctypes
import json
import os
import subprocess
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO, Iterator

from .lifecycle import wait_for_native_exit
from .updates import InstallerIdentity, SignatureEvidence

_SIGNATURE_SCRIPT = """
$ErrorActionPreference = 'Stop'
$signature = Get-AuthenticodeSignature -LiteralPath $env:DMW_SELECTED_INSTALLER
$fingerprint = ''
if ($null -ne $signature.SignerCertificate) {
  $sha = [System.Security.Cryptography.SHA256]::Create()
  try { $fingerprint = ([BitConverter]::ToString($sha.ComputeHash($signature.SignerCertificate.RawData))).Replace('-', '').ToLowerInvariant() }
  finally { $sha.Dispose() }
}
@{status=$signature.Status.ToString(); publisher_sha256=$fingerprint} | ConvertTo-Json -Compress
"""

_IDENTITY_SCRIPT = """
$ErrorActionPreference = 'Stop'
$installer = New-Object -ComObject WindowsInstaller.Installer
$database = $installer.OpenDatabase($env:DMW_SELECTED_INSTALLER, 0)
$result = @{}
foreach ($entry in @(@('ProductName','product_name'), @('UpgradeCode','upgrade_code'), @('ProductVersion','version'))) {
  $query = "SELECT ``Value`` FROM ``Property`` WHERE ``Property``='" + $entry[0] + "'"
  $view = $database.OpenView($query)
  try {
    $view.Execute()
    $record = $view.Fetch()
    if ($null -eq $record) { throw 'Missing installer identity' }
    $result[$entry[1]] = $record.StringData(1)
  } finally { $view.Close() }
}
$result | ConvertTo-Json -Compress
"""


def _system_program(relative: str) -> Path:
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetSystemDirectoryW.argtypes = [wintypes.LPWSTR, wintypes.UINT]
    kernel.GetSystemDirectoryW.restype = wintypes.UINT
    buffer = ctypes.create_unicode_buffer(32768)
    size = kernel.GetSystemDirectoryW(buffer, len(buffer))
    if size == 0 or size >= len(buffer):
        raise OSError("Windows system directory is unavailable")
    return Path(buffer.value) / relative


@contextmanager
def locked_package(path: Path) -> Iterator[BinaryIO]:
    """Hold the same MSI read-only while signature/identity/installer open it."""
    import msvcrt
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                  ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    handle = kernel.CreateFileW(str(path), 0x80000000, 0x00000001, None, 3, 0x80, None)
    if handle == ctypes.c_void_p(-1).value:
        raise OSError(ctypes.get_last_error(), "Cannot lock the selected installer")
    try:
        descriptor = msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)
    except BaseException:
        kernel.CloseHandle(handle)
        raise
    with os.fdopen(descriptor, "rb") as stream:
        yield stream


def _read_evidence(package: Path, script: str, fields: set[str]) -> dict[str, str]:
    environment = os.environ.copy()
    environment["DMW_SELECTED_INSTALLER"] = str(package)
    try:
        completed = subprocess.run(
            [str(_system_program("WindowsPowerShell/v1.0/powershell.exe")), "-NoProfile", "-NonInteractive", "-Command", script],
            env=environment, capture_output=True, text=True, timeout=30, check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise ValueError("Native installer verification was unavailable") from error
    if completed.returncode != 0 or len(completed.stdout) > 16384:
        raise ValueError("Native installer verification was unavailable")
    try:
        value = json.loads(completed.stdout)
    except json.JSONDecodeError as error:
        raise ValueError("Native installer verification returned invalid evidence") from error
    if not isinstance(value, dict) or set(value) != fields or any(not isinstance(item, str) for item in value.values()):
        raise ValueError("Native installer verification returned invalid evidence")
    return value


def read_signature(package: Path) -> SignatureEvidence:
    value = _read_evidence(package, _SIGNATURE_SCRIPT, {"status", "publisher_sha256"})
    return SignatureEvidence(value["status"], value["publisher_sha256"])


def read_installer_identity(package: Path) -> InstallerIdentity:
    value = _read_evidence(package, _IDENTITY_SCRIPT, {"product_name", "upgrade_code", "version"})
    return InstallerIdentity(value["product_name"], value["upgrade_code"], value["version"])


def run_installer(package: Path) -> int:
    # No shell, arbitrary installer arguments, quiet restart or self-replacement.
    process = subprocess.Popen([str(_system_program("msiexec.exe")), "/i", str(package), "/norestart"])
    return wait_for_native_exit(process)
