"""A fictional project's instruction files as a real extraction step holds them: a Markdown guide
its skill bundles by item (so each content version resolves its own), a table the skill bundles
too, and conventions a prompt part reads. For the route tests and the sandbox world."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.public.process import StepContent
from tests.api.test_pinned_library_reads import _merged
from tests.support import at, each
from tests.threads.fictional_threads import ANNOTATION_PROMPT, LABELS, instance_data_step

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
    plain_step: str
    """An extraction step that pins no skill."""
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

    def publish(self, guide: str) -> InstructionFiles:
        """The guide `guide`, the files beside it, the skill and the step that pins it."""
        guide_version = self.merge(markdown(GUIDE_NAME, guide))[0]
        conventions = self.merge(markdown("Fictional conventions", "# Conventions\n\nBrief.\n"))[0]
        table = self.merge(_create({"kind": "artifact", **_TABLE}))[0]
        skill = self.merge(
            skill_bundling(guide={"item": _item(guide_version)}, table={"item": _item(table)})
        )[0]
        plain, pinned = self.steps(skill, guideline=conventions)
        return InstructionFiles(
            guide_version, conventions, table, skill, pinned, plain, self.latest()
        )

    def steps(self, skill: str, guideline: str | None = None) -> tuple[str, str]:
        """An extraction step that pins no skill, and one that pins `skill` and whose prompt
        reads the file `guideline` unless its Run picks another."""
        # The test world's own prompt and labels stay in an unmerged change set: these are merged.
        prompt = self.merge(_create(ANNOTATION_PROMPT.model_dump(mode="json")))[0]
        labels = self.merge(_create(LABELS.model_dump(mode="json")))[0]
        step = instance_data_step(prompt, _item(labels)).model_dump(mode="json")
        plain = self.merge(_create(step))[0]
        definition = step["definition"]
        definition["name"] = "Extract with the fictional guide"
        definition["skills"] = [{"skill": skill, "use": "requested"}]
        if guideline is not None:
            text = f"Guideline:\n{{guideline}}\n\n{ANNOTATION_PROMPT.text}"
            named = {"name": "Extract by the fictional guideline", "text": text}
            guided = ANNOTATION_PROMPT.model_copy(update=named)
            definition["prompt"] = self.merge(_create(guided.model_dump(mode="json")))[0]
            selector = {"kind": "item", "version": 1, "item": {"item": _item(guideline)}}
            definition["placeholders"]["guideline"] = {"source": "selector", "selector": selector}
        pinned = self.merge(_create(StepContent.model_validate(step).model_dump(mode="json")))[0]
        return plain, pinned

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


def binding(
    roles: dict[str, JsonValue] | None = None,
    libraries: dict[str, JsonValue] | None = None,
    module: str = "project",
) -> dict[str, JsonValue]:
    """The project's bindings: the item of each role, the version of each pinned library."""
    return _create(
        {
            "kind": "artifact",
            "name": "Fictional bindings",
            "description": "",
            "media_type": "application/json",
            "schema": "dmw-bindings/1",
            "derived_from": [],
            "content": {"module": module, "libraries": libraries or {}, "roles": roles or {}},
        }
    )


def skill_bundling(**files: JsonValue) -> dict[str, JsonValue]:
    """A new skill that bundles each file by its selector, as `references/<name>.md`."""
    return _create(
        {
            "kind": "skill",
            "name": "fictional-extraction",
            "description": "Extract a fictional entry by the guide.",
            "files": [
                {"path": f"references/{name}.md", "artifact": selector}
                for name, selector in files.items()
            ],
            "body": SKILL_BODY,
        }
    )


def _item(reference: str) -> str:
    return reference.split("@", maxsplit=1)[0]


def _create(content: dict[str, JsonValue]) -> dict[str, JsonValue]:
    return {"operation": "create", "content": content}
