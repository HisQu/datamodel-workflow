"""Capture/restore this machine's complete, stopped fictional demo data.

Called under demo.ps1's lifecycle lock, after application and container shutdown.
The immutable snapshot is outside the restored directories. Raw stopped volumes
remove collections/graphs/files created after capture, including unknown ones.
"""

import argparse
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # scripts/, for docker_command
from docker_command import run_docker

# Each Docker command's bound: the slowest, a stopped volume's tar, was never measured; an hour is
# a stated bound, past which a Docker that stopped answering no longer holds demo.ps1's lock.
DEMO_SECONDS = 3600

CONTROL = Path("C:/Users/Johannes/Documents/DMW/.local/demo")
DEMO = CONTROL / "ready"
REPO = Path(__file__).resolve().parents[2]
RS_CONFIG = REPO / ".local/researchspace"
SNAPSHOT = CONTROL / "ready-snapshot"
INCOMPLETE = CONTROL / "reset-incomplete"
MONGO = "dmw-demo-mongo"
DATABASE = "dmw_demo_ready_20261026"
VOLUMES = {
    "dmw-demo-ready-data": (MONGO, "/data/db"),
    "dmw-demo-ready-rs-data": ("dmw-rs-platform", "/runtime-data"),
    "dmw-demo-ready-qlever-data": ("dmw-rs-qlever", "/data"),
    "dmw-demo-ready-hydra-data": ("dmw-rs-hydra-db", "/var/lib/postgresql/data"),
}


def docker(*arguments, capture=False):
    """The demo's Docker command for snapshot and probe_reset; a failure stops the step."""
    output = subprocess.PIPE if capture else None
    ran = run_docker(["docker", *arguments], seconds=DEMO_SECONDS, stdout=output, stderr=None)
    ran.check_returncode()
    return ran.stdout


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def checked_path(path):
    # Check links before resolve(), including directory junctions and parent links.
    absolute = path.absolute()
    for component in (absolute, *absolute.parents):
        require(
            not component.is_symlink() and not component.is_junction(),
            f"Refusing linked demo path: {component}",
        )
    return absolute.resolve()


def assert_resources(*, stopped):
    """Refuse replaced/shared resources before any snapshot or test mutation."""
    for volume, (name, destination) in VOLUMES.items():
        (container,) = json.loads(docker("inspect", name, capture=True))
        require(container["Config"]["Labels"].get("dmw.owner") == "demo", name)
        require(container["State"]["Running"] != stopped, f"Unexpected running state: {name}")
        if stopped:
            require(container["State"]["ExitCode"] in (0, 143), f"{name} did not stop normally")
        require(
            any(
                m.get("Name") == volume and m["Destination"] == destination
                for m in container["Mounts"]
            ),
            f"Unexpected {name} mount",
        )
        users = docker(
            "ps", "-a", "--filter", f"volume={volume}", "--format", "{{.Names}}", capture=True
        )
        require(set(users.split()) == {name}, f"{volume} is shared with another container")
    for name in ("dmw-rs-hydra", "dmw-rs-gateway", "dmw-rs-hydra-migrate"):
        (container,) = json.loads(docker("inspect", name, capture=True))
        require(container["Config"]["Labels"].get("dmw.owner") == "demo", name)


def assert_stopped():
    assert_resources(stopped=True)
    require(
        json.loads((DEMO / "processes.json").read_text(encoding="utf-8-sig")) == [],
        "Application processes remain",
    )
    for pc in ("pc1", "pc2"):
        require(not list((DEMO / pc).rglob("connector.lock")), f"{pc} remains locked")


def remove_owned_tree(path):
    """Only exact data targets or staging directories can be recursively removed."""
    resolved = checked_path(path)
    allowed = resolved in (checked_path(DEMO), checked_path(RS_CONFIG))
    allowed |= resolved.parent == checked_path(CONTROL) and resolved.name.startswith(
        "snapshot-staging-"
    )
    if not allowed:
        raise ValueError(f"Refusing recursive removal outside demo data: {resolved}")
    if resolved.exists():
        shutil.rmtree(resolved, onexc=remove_read_only)


def remove_read_only(function, path, error):
    # Git's Windows pack files are read-only. Correct that attribute only;
    # locked/inaccessible files still fail and keep reset-incomplete in place.
    if not isinstance(error, PermissionError) or os.stat(path).st_mode & stat.S_IWRITE:
        raise error
    os.chmod(path, stat.S_IWRITE)
    function(path)


def reject_nested_links(source):
    checked_path(source)
    pending = [source]
    while pending:
        for child in pending.pop().iterdir():
            require(
                not child.is_symlink() and not child.is_junction(),
                f"Refusing linked snapshot descendant: {child}",
            )
            if child.is_dir():
                pending.append(child)


def archive_folder(source, target):
    reject_nested_links(source)
    with tarfile.open(target, "w:gz", compresslevel=1) as archive:
        archive.add(source, arcname=".")


def extract_folder(source, target):
    target.mkdir()
    with tarfile.open(source, "r:gz") as archive:
        # Python's data filter refuses traversal, external links and device nodes.
        archive.extractall(target, filter="data")


def volume_archive(volume, archive, *, restore):
    require(volume in VOLUMES, "Unowned volume")
    require(archive.name == volume + ".tar.gz", "Unexpected archive name")
    image = docker("inspect", "--format", "{{.Image}}", MONGO, capture=True).strip()
    operation = (
        # find removes dotfiles too, preserves the volume root and never follows links.
        f"find /payload -mindepth 1 -maxdepth 1 -exec rm -rf -- {{}} + "
        f"&& tar xzf /backup/{archive.name} -C /payload"
        if restore
        else f"tar czf /backup/{archive.name} -C /payload ."
    )
    docker(
        "run",
        "--rm",
        "--label",
        "dmw.owner=demo",
        "--memory",
        "128m",
        "--cpus",
        "1",
        "--network",
        "none",
        "--tmpfs",
        "/data/db",
        "--tmpfs",
        "/data/configdb",
        "-v",
        f"{volume}:/payload" + ("" if restore else ":ro"),
        "-v",
        f"{archive.parent}:/backup" + (":ro" if restore else ""),
        image,
        "bash",
        "-ec",
        operation,
    )


def check_snapshot():
    manifest = json.loads((SNAPSHOT / "manifest.json").read_text(encoding="utf-8"))
    require(manifest["format"] == "dmw-demo-snapshot/1", "Unsupported snapshot")
    require(manifest["root"] == str(DEMO), "Unexpected snapshot root")
    require(manifest["database"] == DATABASE, "Unexpected database")
    require(manifest["volumes"] == list(VOLUMES), "Unexpected volumes")
    expected = {"host.tar.gz", "researchspace-config.tar.gz", "mongo.archive.gz"}
    expected |= {volume + ".tar.gz" for volume in VOLUMES}
    require(set(manifest["sha256"]) == expected, "Incomplete snapshot")
    for name, digest in manifest["sha256"].items():
        require(sha256(SNAPSHOT / name) == digest, f"Snapshot digest mismatch: {name}")
    return manifest


def capture():
    checked_path(DEMO)
    checked_path(RS_CONFIG)
    for name in (
        "RG_data/.git",
        "repositories",
        "knowledge",
        "tool-uploads",
        "pc1/servers",
        "pc2/servers",
        "recordings",
    ):
        require((DEMO / name).is_dir(), f"Missing snapshot domain: {name}")
    require(
        subprocess.check_output(
            ["git", "-C", str(DEMO / "RG_data"), "rev-parse", "main"], text=True
        ).strip()
        == "b5b325e810ce45c02a770bd26ef4c4d36f752cfa",
        "Source is not at A",
    )
    assert_stopped()
    if SNAPSHOT.exists():
        raise ValueError("Snapshot already exists; capture never overwrites the clean point")
    staging = Path(tempfile.mkdtemp(prefix="snapshot-staging-", dir=CONTROL))
    try:
        # Portable logical backup in addition to the complete stopped-volume backup.
        docker("start", MONGO)
        try:
            docker(
                "exec",
                MONGO,
                "mongodump",
                "--quiet",
                "--db",
                DATABASE,
                "--gzip",
                "--archive=/tmp/demo-ready.archive.gz",
            )
            docker("cp", f"{MONGO}:/tmp/demo-ready.archive.gz", str(staging / "mongo.archive.gz"))
            docker("exec", MONGO, "rm", "/tmp/demo-ready.archive.gz")
        finally:
            docker("stop", "--timeout", "60", MONGO)
        assert_stopped()
        archive_folder(DEMO, staging / "host.tar.gz")
        archive_folder(RS_CONFIG, staging / "researchspace-config.tar.gz")
        for volume in VOLUMES:
            volume_archive(volume, staging / (volume + ".tar.gz"), restore=False)
        manifest = {
            "format": "dmw-demo-snapshot/1",
            "created_at": datetime.now(UTC).isoformat(),
            "root": str(DEMO),
            "database": DATABASE,
            "volumes": list(VOLUMES),
            "git_commit": subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=REPO, text=True
            ).strip(),
            "sha256": {p.name: sha256(p) for p in staging.iterdir()},
            "external_dependencies": [
                "Windows account's existing scoped device keys",
                "agent logins",
                "cached tool wheels",
            ],
        }
        (staging / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        staging.rename(SNAPSHOT)
    finally:
        remove_owned_tree(staging)
    check_snapshot()
    print("Complete clean snapshot captured and verified; all containers remain stopped.")


def restore():
    check_snapshot()  # Verify every artifact before stopping or replacing any data.
    assert_stopped()
    checked_path(DEMO)
    checked_path(RS_CONFIG)
    staging = Path(tempfile.mkdtemp(prefix="snapshot-staging-", dir=CONTROL))
    try:
        extract_folder(SNAPSHOT / "host.tar.gz", staging / "host")
        extract_folder(SNAPSHOT / "researchspace-config.tar.gz", staging / "researchspace")
        # Host staging succeeds before the first destructive replacement.
        INCOMPLETE.write_text("Restore in progress; rerun demo-reset after resolving any failure.")
        for volume in VOLUMES:
            volume_archive(volume, SNAPSHOT / (volume + ".tar.gz"), restore=True)
        remove_owned_tree(DEMO)
        shutil.move(str(staging / "host"), DEMO)
        remove_owned_tree(RS_CONFIG)
        shutil.move(str(staging / "researchspace"), RS_CONFIG)
    finally:
        remove_owned_tree(staging)
    print(
        "Restored database, repositories, both connector folders, source A, "
        "RS configuration and all RS/QLever/Hydra data."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["capture", "restore", "verify", "paths"])
    action = parser.parse_args().action
    {
        "capture": capture,
        "restore": restore,
        "verify": check_snapshot,
        "paths": lambda: (checked_path(DEMO), checked_path(RS_CONFIG), checked_path(SNAPSHOT)),
    }[action]()
