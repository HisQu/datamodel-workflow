from src.datamodel_workflow.routes import ontology


def test_ontology_worker_timeout_default_covers_cold_rag_setup(monkeypatch):
    monkeypatch.delenv("ONTOLOGY_WORKER_TIMEOUT_SECONDS", raising=False)

    assert ontology._get_ontology_worker_timeout_seconds() == 40 * 60


def test_ontology_worker_timeout_can_be_overridden(monkeypatch):
    monkeypatch.setenv("ONTOLOGY_WORKER_TIMEOUT_SECONDS", "3000")

    assert ontology._get_ontology_worker_timeout_seconds() == 3000
