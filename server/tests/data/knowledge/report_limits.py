"""The release-report limits as shipped (`configuration_defaults.toml`), measured as MongoDB
stores a report, for tests of the report bounds."""

from __future__ import annotations

import tomllib
from pathlib import Path

import dmw.kernel
from dmw.data.knowledge.domain.release_report_budget import ReportLimits
from dmw.kernel.persistence.mongo import MongoDocumentCollection

_DEFAULTS = Path(dmw.kernel.__file__).parent / "configuration_defaults.toml"


def shipped_limits(*, maximum_report_bytes: int | None = None) -> ReportLimits:
    """The shipped limits; `maximum_report_bytes` overrides the whole report's limit."""
    defaults = tomllib.loads(_DEFAULTS.read_text(encoding="utf-8"))["data"]
    return ReportLimits(
        maximum_text_bytes=defaults["knowledge"]["maximum_check_report_text_bytes"],
        maximum_report_bytes=maximum_report_bytes
        or defaults["knowledge"]["maximum_check_report_bytes"],
        maximum_checks_per_run=defaults["checks"]["maximum_checks_per_run"],
        report_size=MongoDocumentCollection.stored_size,
    )
