"""Build a native development package from the companion's frozen runtime lock."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def native_target(system: str) -> tuple[str, str]:
    if system == "Windows":
        return "windows", "msi"
    if system == "Darwin":
        return "macOS", "pkg"
    raise ValueError("Native companion packaging requires Windows or macOS.")


def wheel_override(wheels: list[Path]) -> str:
    if not wheels or any(path.suffix != ".whl" for path in wheels):
        raise ValueError("The frozen runtime must be supplied as wheels.")
    return "requires=" + json.dumps([str(path.resolve()) for path in sorted(wheels)])


def verify_registry_wheels(wheels: list[Path], lock: dict) -> None:
    """Check registry artifacts against the authoritative lock's published hashes."""
    packages = {item["name"].replace("-", "_").replace(".", "_"): item for item in lock["package"]}
    for wheel in wheels:
        name, version, _ = wheel.name.split("-", 2)
        package = packages[name.lower().replace(".", "_")]
        if version != package["version"]:
            raise ValueError(f"Wheel version differs from the frozen lock: {wheel.name}")
        if "registry" in package["source"]:
            with wheel.open("rb") as stream:
                digest = "sha256:" + hashlib.file_digest(stream, "sha256").hexdigest()
            if digest not in {item["hash"] for item in package.get("wheels", [])}:
                raise ValueError(f"Wheel is not an artifact authorized by the frozen lock: {wheel.name}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", action="store_true", help="Check public-release readiness (currently blocked).")
    args = parser.parse_args()
    if args.release:
        parser.error("Public release requires a maintainer redistribution license and verified signing/notarization acceptance; development metadata grants no rights.")
    target, package = native_target(platform.system())
    work = ROOT.parent / ".local" / "connect-packaging"
    work.mkdir(parents=True, exist_ok=True)

    def run(*command: str) -> None:
        subprocess.run(command, cwd=ROOT, check=True, timeout=1800)

    with tempfile.TemporaryDirectory(prefix="runtime-", dir=work) as temporary:
        directory = Path(temporary)
        requirements = directory / "runtime.txt"
        wheels = directory / "wheels"
        run("uv", "export", "--frozen", "--extra", "local", "--no-dev", "--no-default-groups", "--no-emit-project", "--no-hashes", "--output-file", str(requirements))
        run(sys.executable, "-m", "pip", "wheel", "--no-deps", "--no-build-isolation", "-r", str(requirements), "--wheel-dir", str(wheels))
        runtime_wheels = list(wheels.glob("*.whl"))
        verify_registry_wheels(runtime_wheels, tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8")))
        override = wheel_override(runtime_wheels)
        # Installer templates capture configuration at creation; always recreate
        # this generated app tree so startup/uninstall metadata cannot go stale.
        generated = (ROOT / "build" / "dmw-connect").resolve()
        if not generated.is_relative_to(ROOT.resolve()):
            raise ValueError("Generated app tree resolves outside the companion workspace.")
        if generated.exists():
            shutil.rmtree(generated)
        run(sys.executable, "-m", "briefcase", "create", target, "app", "--no-input", "-C", override)
        run(sys.executable, "-m", "briefcase", "build", target, "app", "--no-input", "-C", override)
        # Briefcase run passes these arguments directly to the existing console CLI.
        run(sys.executable, "-m", "briefcase", "run", target, "app", "--no-input", "--", "--help")
        options = ["--adhoc-sign"]
        if target == "macOS":
            options += ["--no-sign-installer", "--no-notarize"]
        run(sys.executable, "-m", "briefcase", "package", target, "app", "--no-input", "-p", package, *options)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
