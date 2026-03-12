import src.datamodel_workflow.app as app_module


def test_redact_sensitive_text_masks_mongodb_password():
    text = "MONGO_URI loaded: mongodb://opa_user:SuperSecret123@94.16.31.179:27017/UserData"
    redacted = app_module._redact_sensitive_text(text)

    assert "SuperSecret123" not in redacted
    assert "mongodb://opa_user:***@" in redacted


def test_redact_sensitive_text_keeps_non_mongodb_text_unchanged():
    text = "No credentials here."
    assert app_module._redact_sensitive_text(text) == text
