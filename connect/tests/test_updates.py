from __future__ import annotations

import hashlib
import subprocess
import sys
from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from dmw_connect import __main__ as cli
from dmw_connect import lifecycle, updates, windows_installer
from dmw_connect.lifecycle import RunnerBusyError, RunnerLease
from dmw_connect.updates import InstallerIdentity, ReleaseTrust, SignatureEvidence

PIN = "ab" * 32
CODE = "6667c497-aa6b-5a23-a101-5d34ffdbd50f"
TRUST = ReleaseTrust("DMW Connect", CODE, (PIN,))


@pytest.mark.parametrize("value", [None, {}, {"product_name": "DMW Connect", "upgrade_code": CODE, "publisher_sha256": []},
                                      {"product_name": "DMW Connect", "upgrade_code": CODE, "publisher_sha256": ["untrusted"]}])
def test_empty_or_invalid_release_trust_cannot_authorize_installation(value):
    with pytest.raises(ValueError):
        updates.release_trust_from_dict(value)


def test_missing_shipped_trust_blocks_before_asset_config_keyring_or_native_work(monkeypatch, tmp_path, capsys):
    def forbidden(*args, **kwargs):
        raise AssertionError("Unsigned build must stop before selected asset or native work")

    monkeypatch.setattr(updates, "_stage_package", forbidden)
    monkeypatch.setattr(windows_installer, "read_signature", forbidden)
    monkeypatch.setattr(cli, "load_configuration", forbidden)
    monkeypatch.setattr(cli, "require_store", forbidden)
    monkeypatch.setattr(sys, "argv", ["dmw-connect", "update", "--package", str(tmp_path / "absent.msi"),
                                     "--sha256", PIN, "--version", "0.2.0"])
    assert cli.main() == 1
    assert capsys.readouterr().out == ""


def test_signature_and_product_checks_are_fail_closed():
    trust = updates.release_trust_from_dict({"product_name": "DMW Connect", "upgrade_code": "{" + CODE.upper() + "}", "publisher_sha256": [PIN.upper()]})
    assert trust == TRUST
    updates.verify_signature(trust, SignatureEvidence("Valid", PIN.upper()))
    updates.verify_installer_identity(trust, InstallerIdentity("DMW Connect", "{" + CODE.upper() + "}", "0.2.0"), "0.2.0")
    for signature in (SignatureEvidence("UnknownError", PIN), SignatureEvidence("NotSigned", PIN), SignatureEvidence("Valid", "cd" * 32)):
        with pytest.raises(ValueError):
            updates.verify_signature(trust, signature)
    for identity in (InstallerIdentity("Foreign", CODE, "0.2.0"), InstallerIdentity("DMW Connect", "other", "0.2.0"), InstallerIdentity("DMW Connect", CODE, "0.3.0")):
        with pytest.raises(ValueError):
            updates.verify_installer_identity(trust, identity, "0.2.0")


@pytest.fixture
def installer_boundary(monkeypatch, tmp_path):
    events = []
    source = tmp_path / "selected.msi"
    content = b"synthetic installer bytes, not an executable package"
    source.write_bytes(content)
    digest = hashlib.sha256(content).hexdigest()
    lease = tmp_path / "runner.lock"
    monkeypatch.setattr(updates, "load_release_trust", lambda: TRUST)
    monkeypatch.setattr(updates, "sys", SimpleNamespace(platform="win32"))
    monkeypatch.setattr(updates, "RunnerLease", lambda: RunnerLease(lease))

    @contextmanager
    def locked(path):
        events.append(("locked", path))
        try:
            with path.open("rb") as stream:
                yield stream
        finally:
            events.append(("unlocked", path))

    def signature(path):
        events.append(("signature", path))
        return SignatureEvidence("Valid", PIN)

    def identity(path):
        events.append(("identity", path))
        return InstallerIdentity("DMW Connect", CODE, "0.2.0")

    def run(path):
        events.append(("install", path))
        with pytest.raises(RunnerBusyError):
            with RunnerLease(lease):
                raise AssertionError("Installer must retain runner exclusion")
        assert events[-4:][0][0] == "locked"
        assert path.read_bytes() == content
        return 3010

    monkeypatch.setattr(windows_installer, "locked_package", locked)
    monkeypatch.setattr(windows_installer, "read_signature", signature)
    monkeypatch.setattr(windows_installer, "read_installer_identity", identity)
    monkeypatch.setattr(windows_installer, "run_installer", run)
    return source, digest, events, lease


def test_locked_verified_bytes_and_lease_span_native_handoff(installer_boundary):
    source, digest, events, lease = installer_boundary
    result = updates.update_from_package(source, digest, "0.2.0")
    assert result.state == "restart_required"
    assert result.requested_version == "0.2.0"
    assert result.package_sha256 == digest
    assert [event[0] for event in events] == ["locked", "signature", "identity", "install", "unlocked"]
    assert len({path for _, path in events}) == 1
    assert events[0][1] != source
    assert not events[0][1].exists()
    assert source.exists()
    with RunnerLease(lease):
        pass


@pytest.mark.parametrize("failure", ["hash", "signature", "identity"])
def test_invalid_selected_release_never_reaches_installer(monkeypatch, installer_boundary, failure):
    source, digest, events, _ = installer_boundary
    if failure == "hash":
        digest = PIN
    elif failure == "signature":
        monkeypatch.setattr(windows_installer, "read_signature", lambda path: SignatureEvidence("NotSigned", PIN))
    else:
        monkeypatch.setattr(windows_installer, "read_installer_identity", lambda path: InstallerIdentity("foreign", CODE, "0.2.0"))
    with pytest.raises(ValueError):
        updates.update_from_package(source, digest, "0.2.0")
    assert "install" not in [event[0] for event in events]


def test_busy_runner_rejects_before_asset_work(monkeypatch, installer_boundary):
    source, digest, _, lease = installer_boundary

    def forbidden(*args, **kwargs):
        raise AssertionError("Busy runner cannot stage an installer")

    monkeypatch.setattr(updates, "_stage_package", forbidden)
    with RunnerLease(lease), pytest.raises(RunnerBusyError):
        updates.update_from_package(source, digest, "0.2.0")


def test_native_wait_keeps_lease_after_terminal_interrupt(tmp_path, capsys):
    path = tmp_path / "runner.lock"

    class Process:
        calls = 0

        def wait(self):
            self.calls += 1
            with pytest.raises(RunnerBusyError):
                with RunnerLease(path):
                    raise AssertionError("Terminal interrupt must not allow runner restart")
            if self.calls == 1:
                raise KeyboardInterrupt
            return 1602

    with RunnerLease(path):
        assert lifecycle.wait_for_native_exit(Process()) == 1602
    assert capsys.readouterr().out == ""


@pytest.mark.skipif(sys.platform != "win32", reason="Windows handle semantics")
def test_native_package_handle_denies_write_and_delete_until_exit(tmp_path):
    package = tmp_path / "synthetic.msi"
    package.write_bytes(b"not an installer")
    with windows_installer.locked_package(package) as stream:
        assert stream.read() == b"not an installer"
        with pytest.raises(OSError):
            package.write_bytes(b"changed")
        with pytest.raises(OSError):
            package.unlink()
    package.unlink()


def test_fixed_native_handoff_inherits_stdio_and_waits(monkeypatch, tmp_path):
    observed = []
    monkeypatch.setattr(windows_installer, "_system_program", lambda relative: tmp_path / relative)

    class Process:
        def wait(self):
            return 0

    def spawn(argv, **kwargs):
        observed.append((argv, kwargs))
        return Process()

    monkeypatch.setattr(windows_installer.subprocess, "Popen", spawn)
    package = tmp_path / "release.msi"
    assert windows_installer.run_installer(package) == 0
    assert observed == [([str(tmp_path / "msiexec.exe"), "/i", str(package), "/norestart"], {})]


def test_native_evidence_uses_literal_path_and_fixed_program_and_rejects_malformed_output(monkeypatch, tmp_path):
    monkeypatch.setattr(windows_installer, "_system_program", lambda relative: tmp_path / relative)
    package = tmp_path / "quote';$(not-a-command).msi"

    def run(argv, **kwargs):
        assert argv[:4] == [str(tmp_path / "WindowsPowerShell/v1.0/powershell.exe"), "-NoProfile", "-NonInteractive", "-Command"]
        assert str(package) not in argv[4]
        assert kwargs["env"]["DMW_SELECTED_INSTALLER"] == str(package)
        assert kwargs["timeout"] == 30
        return subprocess.CompletedProcess(argv, 0, stdout='{"status":"Valid","publisher_sha256":false}')

    monkeypatch.setattr(windows_installer.subprocess, "run", run)
    with pytest.raises(ValueError):
        windows_installer.read_signature(package)


def test_native_verification_timeout_is_controlled_and_releases_lease(monkeypatch, installer_boundary):
    source, digest, events, lease = installer_boundary

    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("fixed verifier", 30)

    monkeypatch.setattr(windows_installer, "_system_program", lambda relative: source.parent / relative)
    monkeypatch.setattr(windows_installer.subprocess, "run", timeout)
    monkeypatch.setattr(windows_installer, "read_signature", lambda path: SignatureEvidence(
        **windows_installer._read_evidence(path, windows_installer._SIGNATURE_SCRIPT, {"status", "publisher_sha256"})))
    with pytest.raises(ValueError):
        updates.update_from_package(source, digest, "0.2.0")
    assert [event[0] for event in events] == ["locked", "unlocked"]
    with RunnerLease(lease):
        pass
