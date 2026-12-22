"""A fictional project's instruction files as a real extraction step holds them: a Markdown guide
its skill bundles by item (so each content version resolves its own), a table the skill bundles
too, and conventions a prompt part reads. For the route tests and the sandbox world."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.public.process import StepContent
from tests.api.test_pinned_library_reads import _merged
from tests.support import at, each
from tests.threads.fictional_threads import instance_data_step

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

GUIDE_NAME: Final = "Extraction guide for the fictional register"
SKILL_BODY: Final = "# Extracting a fictional entry\n\nRead references/guide.md first.\n"


@dataclass(frozen=True, slots=True)
class InstructionFiles:
    """Exact versions, as they stand at `content_version`."""

    guide: str
    conventions: str
    table: str
    skill: str
    step: str
    content_version: str


@dataclass(frozen=True, slots=True)
class ContentAuthor:
    """Who merges the project's content."""

    client: TestClient
    headers: dict[str, str]
    project_id: str
    user_id: str

    def merge(self, *edits: dict[str, JsonValue]) -> list[str]:
        """The new version of each item the edits change, in the change set's order."""
        view = _merged(self.client, self.headers, self.project_id, self.user_id, list(edits))
        return [str(at(item, "new")) for item in each(view, "items")]

    def latest(self) -> str:
        read = self.client.get(f"/api/projects/{self.project_id}/content", headers=self.headers)
        assert read.status_code == 200, read.text
        return str(at(read.json(), "latest_version"))

    def reference(self, kind: str) -> str:
        """The project's one item of `kind`."""
        listing = f"/api/projects/{self.project_id}/content/items"
        read = self.client.get(listing, headers=self.headers)
        assert read.status_code == 200, read.text
        [found] = [item for item in each(read.json(), "items") if at(item, "kind") == kind]
        return str(at(found, "reference"))

    def publish(self, guide: str) -> InstructionFiles:
        """The guide `guide`, the files beside it, the skill and the step that pins it."""
        guide_version = self.merge(markdown(GUIDE_NAME, guide))[0]
        conventions = self.merge(markdown("Fictional conventions", "# Conventions\n\nBrief.\n"))[0]
        table = self.merge(_create({"kind": "artifact", **_TABLE}))[0]
        skill = self.merge(_create(_skill(guide_version, table)))[0]
        step = instance_data_step(
            self.reference("prompt"), _item(self.reference("label_list"))
        ).model_dump(mode="json")
        step["definition"]["name"] = "Extract with the fictional guide"
        step["definition"]["skills"] = [{"skill": skill, "use": "requested"}]
        content = StepContent.model_validate(step).model_dump(mode="json")
        pinned = self.merge(_create(content))[0]
        return InstructionFiles(guide_version, conventions, table, skill, pinned, self.latest())

    def rewrite_guide(self, files: InstructionFiles, guide: str) -> str:
        """The guide's next version, which the unchanged skill now bundles."""
        edit = markdown(GUIDE_NAME, guide)
        item = _item(files.guide)
        return self.merge({**edit, "operation": "replace", "item_id": item})[0]


def markdown(name: str, content: str) -> dict[str, JsonValue]:
    return _create(
        {
            "kind": "artifact",
            "name": name,
            "description": "",
            "media_type": "text/markdown",
            "schema": "markdown",
            "derived_from": [],
            "content": content,
        }
    )


_TABLE: Final[dict[str, JsonValue]] = {
    "name": "Fictional abbreviations",
    "description": "",
    "media_type": "application/json",
    "schema": "fictional-table/1",
    "derived_from": [],
    "content": {"dioc.": "diocese"},
}


def _skill(guide: str, table: str) -> dict[str, JsonValue]:
    return {
        "kind": "skill",
        "name": "fictional-extraction",
        "description": "Extract a fictional entry by the guide.",
        "files": [
            {"path": "references/guide.md", "artifact": {"item": _item(guide)}},
            {"path": "references/table.json", "artifact": {"item": _item(table)}},
        ],
        "body": SKILL_BODY,
    }


def _item(reference: str) -> str:
    return reference.split("@", maxsplit=1)[0]


def _create(content: dict[str, JsonValue]) -> dict[str, JsonValue]:
    return {"operation": "create", "content": content}
