"""The compose MongoDB's secrets (README.md, Path B), which `just configure-local docker` writes
into .local/dmw/ through scripts/local_setup.py: the root, DMW and mongot passwords and the
replica set's key, and the environment files compose.yaml reads them from. None is printed or
committed. Standard library only."""

from __future__ import annotations

import base64
import secrets
from dataclasses import dataclass
from typing import Final

DATABASE_NAME: Final = "dmw"
MONGO_PASSWORD_BYTES: Final = 24
REPLICA_SET_KEY_BYTES: Final = 756
"""1008 base64 characters: mongod's keyFile takes 6 to 1024."""
MONGO_ROOT_USERNAME: Final = "root"
MONGO_DMW_USERNAME: Final = "dmw"


@dataclass(frozen=True)
class MongoCredentials:
    """The compose MongoDB's secrets: hex passwords, so they need no escaping in a URL, and the
    key the replica set's members authenticate each other with (base64, as mongod's keyFile
    requires)."""

    root_password: str
    dmw_password: str
    mongot_password: str
    replica_set_key: str

    @classmethod
    def kept_or_generated(cls, written: dict[str, str]) -> MongoCredentials:
        """The secrets written before, since the volume keeps the users they were made with;
        each one missing is generated."""
        return cls(
            root_password=written.get("MONGO_INITDB_ROOT_PASSWORD")
            or secrets.token_hex(MONGO_PASSWORD_BYTES),
            dmw_password=written.get("MONGO_DMW_PASSWORD")
            or secrets.token_hex(MONGO_PASSWORD_BYTES),
            mongot_password=written.get("MONGOT_PASSWORD")
            or secrets.token_hex(MONGO_PASSWORD_BYTES),
            replica_set_key=written.get("MONGO_REPLICA_SET_KEY")
            or base64.b64encode(secrets.token_bytes(REPLICA_SET_KEY_BYTES)).decode("ascii"),
        )

    def dmw_connection_url(self, host: str) -> str:
        return (
            f"mongodb://{MONGO_DMW_USERNAME}:{self.dmw_password}@{host}/{DATABASE_NAME}"
            f"?authSource={DATABASE_NAME}"
        )


def mongo_environment(credentials: MongoCredentials) -> str:
    return f"""\
# Read by compose.yaml for the mongo and mongo-setup containers: the root user, made when
# the volume is first created (a changed root password needs `just reset-local-data`); DMW's
# user with readWrite on the DMW database only, and mongot's user, both brought up to date at
# every `just up` (scripts/mongo/replica-set.js); and the replica set's key.
# Written by `just configure-local`. Git ignores this folder. Secret: never share it.
MONGO_INITDB_ROOT_USERNAME={MONGO_ROOT_USERNAME}
MONGO_INITDB_ROOT_PASSWORD={credentials.root_password}
MONGO_DMW_DATABASE={DATABASE_NAME}
MONGO_DMW_USERNAME={MONGO_DMW_USERNAME}
MONGO_DMW_PASSWORD={credentials.dmw_password}
MONGOT_PASSWORD={credentials.mongot_password}
MONGO_REPLICA_SET_KEY={credentials.replica_set_key}
"""


def mongot_environment(credentials: MongoCredentials) -> str:
    return f"""\
# Read by compose.yaml for the mongot container: the password of its MongoDB user, which
# mongo-setup gives it at every `just up`. Nothing else of MongoDB's.
# Written by `just configure-local`. Git ignores this folder. Secret: never share it.
MONGOT_PASSWORD={credentials.mongot_password}
"""
