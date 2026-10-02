import sys
import types

import datamodel_workflow.runtime.settings.bootstrap as bootstrap_module


def test_uuid_preload_replaces_legacy_site_packages_module():
    fake_uuid = types.SimpleNamespace(
        __file__="/usr/local/lib/python3.12/site-packages/uuid.py"
    )
    previous = sys.modules.get("uuid")
    sys.modules["uuid"] = fake_uuid
    try:
        bootstrap_module.ensure_stdlib_uuid_preload()
        loaded = sys.modules.get("uuid")
        loaded_path = str(getattr(loaded, "__file__", "")).replace("\\", "/").lower()
        assert "site-packages/uuid.py" not in loaded_path
        assert loaded_path.endswith("/uuid.py")
    finally:
        if previous is None:
            sys.modules.pop("uuid", None)
        else:
            sys.modules["uuid"] = previous
