"""Opt-in destructive-to-demo test of the owner's complete reset contract.

Spec: after rehearsal writes in every persistence domain, demo-reset must restore
A + the two accepted results + bootstrap, removing every post-snapshot write.
Only run after the immutable ready snapshot exists. Never calls a model.
"""

import argparse
import json
import subprocess
from contextlib import closing

from prepare import DEMO, ROOT, api, request
from snapshot import DATABASE, MONGO, VOLUMES, assert_resources, check_snapshot, docker

FILES = [
    "reset-probe.txt",
    "repositories/reset-probe.txt",
    "pc1/reset-probe.txt",
    "pc2/reset-probe.txt",
]
PROBE = DEMO.parent / "reset-probe.json"


def marker(volume, remove_check=False):
    image = docker("inspect", "--format", "{{.Image}}", MONGO, capture=True).strip()
    command = (
        "test ! -e /payload/reset-probe.txt"
        if remove_check
        else "echo rehearsal > /payload/reset-probe.txt"
    )
    docker(
        "run",
        "--rm",
        "--label",
        "dmw.owner=demo",
        "--memory",
        "64m",
        "--network",
        "none",
        "--tmpfs",
        "/data/db",
        "--tmpfs",
        "/data/configdb",
        "-v",
        f"{volume}:/payload" + (":ro" if remove_check else ""),
        image,
        "bash",
        "-ec",
        command,
    )


def contaminate():
    check_snapshot()
    assert_resources(stopped=False)
    ids = json.loads((DEMO / "ids.json").read_text())
    with closing(api()) as client:
        # DMW publishes to ResearchSpace itself (knowledge-data.md K-13): the first release
        # creates the dataset, and publishing regenerates and applies the configuration.
        settings = f"/projects/{ids['project']}/settings"
        rules = request(client, "GET", settings)["rules"]
        if not rules["publish_to_researchspace"]:
            request(
                client,
                "PUT",
                settings,
                {
                    "rules": {**rules, "publish_to_researchspace": True},
                    "reason": "Reset probe: publish to ResearchSpace.",
                },
            )
        release = request(
            client,
            "POST",
            f"/projects/{ids['project']}/releases",
            {
                "metadata": {"title": "Reset probe - remove completely", "licence": "CC-BY-4.0"},
                "members": [ids["changed_result"], ids["unchanged_result"]],
                "expected_latest_version": 0,
            },
        )
        identifier = release["dataset_id"]
        published = request(client, "POST", f"/datasets/{identifier}/versions/1/researchspace")
        if published["state"] != "published":
            raise SystemExit(f"Publishing to ResearchSpace failed: {published['problem']}")
        PROBE.write_text(
            json.dumps({"dataset": identifier, "release": release, "published": published}, indent=2)
        )
    for name in FILES:
        (DEMO / name).write_text("Data created while rehearsing must disappear after reset.\n")
    subprocess.run(
        [
            "git",
            "-C",
            str(DEMO / "RG_data"),
            "checkout",
            "-B",
            "main",
            "915131829fbf23e5085795c224c562459624a712",
        ],
        check=True,
    )
    docker(
        "exec",
        MONGO,
        "mongosh",
        "--quiet",
        DATABASE,
        "--eval",
        "db.demo_reset_probe.insertOne({fictional:true})",
    )
    for volume in VOLUMES:
        marker(volume)
    # Exercise environment restoration as well as file restoration.
    override = DEMO / "override.yml"
    override.write_text(
        override.read_text().replace(
            "http://localhost:5173/api/accounts/companion/",
            "http://localhost:8086/api/accounts/companion/",
        )
    )
    docker(
        "compose",
        "-p",
        "hisqu_datamodel",
        "-f",
        str(ROOT / "compose.researchspace.yml"),
        "-f",
        str(override),
        "up",
        "-d",
        "--no-deps",
        "hydra",
    )
    print(
        "DIRTY: release/export/config, source B, extra Mongo collection, "
        "host/connector files, all volume markers and changed Hydra environment."
    )


def verify_removed():
    for name in FILES:
        if (DEMO / name).exists():
            raise ValueError(f"Reset retained rehearsal file {name}")
    for volume in VOLUMES:
        marker(volume, remove_check=True)
    remaining = docker(
        "exec",
        MONGO,
        "mongosh",
        "--quiet",
        DATABASE,
        "--eval",
        "db.getCollectionNames().includes('demo_reset_probe')",
        capture=True,
    ).strip()
    if remaining != "false":
        raise ValueError("Reset retained an unknown Mongo collection")
    environment = json.loads(
        docker("inspect", "--format", "{{json .Config.Env}}", "dmw-rs-hydra", capture=True)
    )
    if "URLS_LOGIN=http://localhost:5173/api/accounts/companion/login" not in environment:
        raise ValueError("Reset retained the changed container environment")
    print(
        "PASS: all post-snapshot writes removed, "
        "including unknown collection/files and container environment."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["contaminate", "verify-removed"])
    {"contaminate": contaminate, "verify-removed": verify_removed}[parser.parse_args().action]()
