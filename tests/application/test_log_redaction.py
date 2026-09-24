import src.datamodel_workflow.runtime_bootstrap as bootstrap_module
from src.datamodel_workflow.env import load_runtime_env


def test_redact_sensitive_text_masks_mongodb_password():
    text = "MONGO_URI loaded: mongodb://opa_user:SuperSecret123@94.16.31.179:27017/UserData"
    redacted = bootstrap_module.redact_sensitive_text(text)

    assert "SuperSecret123" not in redacted
    assert "mongodb://opa_user:***@" in redacted


def test_redact_sensitive_text_masks_mongodb_connection_attempt():
    text = (
        "Attempting to connect to MongoDB at "
        "mongodb://opa_user:SuperSecret123@94.16.31.179:27017/UserData..."
    )
    redacted = bootstrap_module.redact_sensitive_text(text)

    assert "SuperSecret123" not in redacted
    assert "mongodb://opa_user:***@" in redacted


def test_load_runtime_env_installs_global_log_redaction(monkeypatch):
    monkeypatch.setattr(
        "src.datamodel_workflow.env.bootstrap_haiu_runtime", lambda: None
    )
    load_runtime_env()
    factory = bootstrap_module.logging.getLogRecordFactory()
    record = factory(
        "MongoDBAPI.database_connector",
        bootstrap_module.logging.INFO,
        __file__,
        1,
        "Attempting to connect to MongoDB at "
        "mongodb://opa_user:SuperSecret123@94.16.31.179:27017/UserData...",
        (),
        None,
    )

    assert "SuperSecret123" not in record.msg
    assert "mongodb://opa_user:***@" in record.msg


def test_background_worker_import_installs_global_log_redaction():
    import src.datamodel_workflow.background_workers  # noqa: F401

    factory = bootstrap_module.logging.getLogRecordFactory()
    record = factory(
        "MongoDBAPI.database_connector",
        bootstrap_module.logging.INFO,
        __file__,
        1,
        "MONGO_URI loaded: "
        "mongodb://opa_user:SuperSecret123@94.16.31.179:27017/UserData",
        (),
        None,
    )

    assert "SuperSecret123" not in record.msg
    assert "mongodb://opa_user:***@" in record.msg


def test_redact_sensitive_text_keeps_non_mongodb_text_unchanged():
    text = "No credentials here."
    assert bootstrap_module.redact_sensitive_text(text) == text
