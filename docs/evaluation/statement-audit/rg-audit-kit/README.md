# Reading the DMW statement audit kit

The versioned [audit kit](dmw-audit-kit-2.0.0.zip) illustrates statement provenance on three test extractions. References to section 6.3 in its README and manifest refer to an earlier manuscript. The seven production drafts for RG V 01928 are a separate case.

To inspect one trace, start with the archived answers in `run/statement-audit-rg/after/audit/answers.json`. In A1, select a statement and its quotation and retain the result identifier. Find that result in A2 to identify the generating step run and workflow. Consult A3 for the executed and pinned step definitions and A4 for the associated pins. The query templates require substitution as described in the README. A1 selects accepted results.

The reference to a `term` function in `replay.py` is stale. No file by that name ships in this ZIP. Use the RDF term conventions in the README’s comparison section. The stored checks are under `run/statement-audit-rg/after/checks.json`. Rebuilding the expected sets that depend on the original seed or walk requires the indicated source revision. The archived results allow inspection without reinstalling DMW.

How the audit was run and what the kit holds: [the method note](../README.md#the-audit-on-the-repertorium-germanicum-the-kit).
