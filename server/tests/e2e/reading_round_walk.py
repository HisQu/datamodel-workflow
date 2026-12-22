"""The `after` step of the reading-round walk (`walks/reading-round.json`): once the lead has
closed the round in the browser, download both of its tables as the lead downloads them, into
the walk's results, for the study's agreement script. Then show what the screen no longer
offers: the lead opens a check round over the first document for Rita, and her refusal with a
claim's error type on an entity's statement is refused, with its reason; the error types each
statement offers go beside it.

    python -m tests.e2e.reading_round_walk --sandbox-after
"""

from __future__ import annotations

import csv
import io
import json
import os
import sys
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

from dmw.kernel.json_forms import readable_json_bytes
from tests.e2e.sandbox_seed import PAGES_FILE, SEED_OUT_VARIABLE, after_walk

if TYPE_CHECKING:
    from tests.e2e.sandbox_seed import ApiSession

TABLES = ("statements", "missing_items")
CHECK_ROUND = "check_round"


def download(opened: dict[str, str], session: ApiSession, out: Path) -> None:
    pages = json.loads((Path(os.environ[SEED_OUT_VARIABLE]) / PAGES_FILE).read_text("utf-8"))
    round_id = str(pages["round"]).rsplit("/", 1)[1]
    state = session.client.get(
        f"/api/knowledge-data/reading-rounds/{round_id}", headers=session.headers
    )
    assert state.status_code == 200, state.status_code
    reading_round = state.json()
    assert reading_round["state"] == "closed", "the walk's lead closes the round"
    for table in TABLES:
        response = session.client.get(
            f"/api/knowledge-data/reading-rounds/{round_id}/export",
            params={"table": table},
            headers=session.headers,
        )
        assert response.status_code == 200, (table, response.status_code)
        assert response.headers["content-type"].startswith("text/csv"), table
        (out / f"{table}.csv").write_bytes(response.content)
    rows = csv.DictReader(io.StringIO((out / "statements.csv").read_text("utf-8")))
    first = {
        row["statement"]: (row["builds_on"], row["passages"]) for row in rows if row["item"] == "1"
    }
    # Ortwin's petition names him; the parish church and the date are said of the petition; his
    # card names the diocese that statement 6 types.
    assert first == {
        "1": ("6", "1"),
        "2": ("1", "1"),
        "3": ("2", "1"),
        "4": ("", "1"),
        "5": ("2", "1"),
        "6": ("", "1"),
    }, first
    read = reading_round["documents"][0]
    check = session.client.post(
        f"/api/projects/{reading_round['project_id']}/knowledge-data/reading-rounds",
        json={
            "title": "Check: error types by kind of statement",
            "annotators": reading_round["annotators"][:1],
            "documents": [{key: read[key] for key in ("document", "sources", "assembled")}],
            "error_types": reading_round["error_types"]["label_list"],
            "comment_required_for": reading_round["comment_required_for"],
            "slot_types": reading_round["slot_types"]["label_list"],
        },
        headers=session.headers,
    )
    assert check.status_code == 201, check.text
    opened[CHECK_ROUND] = str(check.json()["round_id"])


def refuse(opened: dict[str, str], session: ApiSession, out: Path) -> None:
    """Rita, the check round's reader: Ortwin's card (#1, a person) offers the mention and
    entity types and X0, his petition (#2) the mention and claim types and X0, and the
    petition holding the parish church (#3) both families; a claim's type on #1 is refused."""
    path = f"/api/knowledge-data/reading-rounds/{opened[CHECK_ROUND]}/documents/1"
    document = session.client.get(path, headers=session.headers)
    assert document.status_code == 200, document.text
    applying: dict[str, list[str]] = document.json()["applying"]
    (out / "applying.json").write_bytes(readable_json_bytes(applying))
    families = {number: {key[0] for key in keys} for number, keys in applying.items()}
    assert families["1"] == {"m", "e", "x"}, applying["1"]
    assert families["2"] == {"m", "c", "x"}, applying["2"]
    assert families["3"] == {"m", "e", "c", "x"}, applying["3"]
    refused = session.client.put(
        f"{path}/verdicts",
        json={"number": 1, "verdict": "refuse", "error_type": "c1"},
        headers=session.headers,
    )
    assert refused.status_code == 422, refused.text
    problem = refused.json()
    assert problem["details"]["reason"] == "error_type_not_applicable", problem
    (out / "refusal.json").write_bytes(readable_json_bytes(problem))


def main() -> int:
    opened: dict[str, str] = {}
    return after_walk(partial(download, opened)) or after_walk(
        partial(refuse, opened), person="rita"
    )


if __name__ == "__main__":
    sys.exit(main())
