from src.datamodel_workflow import annotation_labels
from src.datamodel_workflow.annotation_labels import (
    get_relevant_annotation_labels_from_github,
    parse_relevant_annotation_labels,
)


def test_parse_relevant_annotation_labels_splits_whitespace_and_dedupes():
    content = "\ufeff# relevant labels\nPerson Ort\n\nPerson\tPatrozinium\nPfruendenvergabe"

    labels = parse_relevant_annotation_labels(content)

    assert labels == ["Person", "Ort", "Patrozinium", "Pfruendenvergabe"]


def test_get_relevant_annotation_labels_fetches_from_main(monkeypatch):
    captured = {}

    def _fake_get_file_from_branch(repo_name: str, file_path: str, branch: str):
        captured["repo_name"] = repo_name
        captured["file_path"] = file_path
        captured["branch"] = branch
        return "Person Ort\nPatrozinium", "blob-sha"

    monkeypatch.setattr(annotation_labels, "ONTOLOGY_REPO_NAME", "Ontology-Development")
    monkeypatch.setattr(
        annotation_labels,
        "_get_file_from_branch",
        _fake_get_file_from_branch,
    )

    payload = get_relevant_annotation_labels_from_github()

    assert payload == {
        "labels": ["Person", "Ort", "Patrozinium"],
        "source": {
            "repo": "HisQu/Ontology-Development",
            "path": annotation_labels.ANNOTATION_RELEVANT_LABELS_PATH,
            "ref": "main",
            "sha": "blob-sha",
        },
    }
    assert captured == {
        "repo_name": "Ontology-Development",
        "file_path": annotation_labels.ANNOTATION_RELEVANT_LABELS_PATH,
        "branch": "main",
    }
