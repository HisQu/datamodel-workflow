"""The `after` step of the reading-round walk (`walks/reading-round.json`): once the lead has
closed the round in the browser, download both of its tables as the lead downloads them, into
the walk's results, for the study's agreement script.

    python -m tests.e2e.reading_round_walk --sandbox-after
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from tests.e2e.sandbox_seed import PAGES_FILE, SEED_OUT_VARIABLE, after_walk

if TYPE_CHECKING:
    from tests.e2e.sandbox_seed import ApiSession

TABLES = ("statements", "missing_items")


def download(session: ApiSession, out: Path) -> None:
    pages = json.loads((Path(os.environ[SEED_OUT_VARIABLE]) / PAGES_FILE).read_text("utf-8"))
    round_id = str(pages["round"]).rsplit("/", 1)[1]
    state = session.client.get(
        f"/api/knowledge-data/reading-rounds/{round_id}", headers=session.headers
    )
    assert state.status_code == 200, state.status_code
    assert state.json()["state"] == "closed", "the walk's lead closes the round"
    for table in TABLES:
        response = session.client.get(
            f"/api/knowledge-data/reading-rounds/{round_id}/export",
            params={"table": table},
            headers=session.headers,
        )
        assert response.status_code == 200, (table, response.status_code)
        assert response.headers["content-type"].startswith("text/csv"), table
        (out / f"{table}.csv").write_bytes(response.content)


if __name__ == "__main__":
    sys.exit(after_walk(download))
