"""Technical issues and step reports, independent of workflow execution."""

from .models import FrozenModel


class Issue(FrozenModel):
    code: str
    location: str
    message: str


class StageReport(FrozenModel):
    valid: bool
    issues: tuple[Issue, ...] = ()
