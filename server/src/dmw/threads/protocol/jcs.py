"""Moved to `dmw.kernel.json_forms.rfc8785` (Q-133). This name stays for code written
before the move; new code imports the kernel."""

from dmw.kernel.json_forms.rfc8785 import jcs_digest, jcs_text

__all__ = ["jcs_digest", "jcs_text"]
