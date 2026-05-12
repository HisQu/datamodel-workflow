import src.datamodel_workflow.runtime_bootstrap as bootstrap_module


def test_redact_sensitive_text_masks_mongodb_password():
    text = "MONGO_URI loaded: mongodb://opa_user:SuperSecret123@94.16.31.179:27017/UserData"
    redacted = bootstrap_module.redact_sensitive_text(text)

    assert "SuperSecret123" not in redacted
    assert "mongodb://opa_user:***@" in redacted


def test_redact_sensitive_text_keeps_non_mongodb_text_unchanged():
    text = "No credentials here."
    assert bootstrap_module.redact_sensitive_text(text) == text
