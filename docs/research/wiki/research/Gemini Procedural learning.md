# Gemini Procedural learning

[[00 Index]] · [[Agent skills and process learning]]

[Unchanged report](../../2026-10-20-r1-r2/gemini-V2x4eeA4wbm3.md) · [Completed audit](../../literature/gemini/r2-procedural-learning.md) · [Citation map](../../2026-10-20-r1-r2/catalogue-map.json)

Supplied model: unspecified. Checked 2026-10-19 UTC; 2026-10-20 is the source label. Imported audit scope only; no fresh retrieval, primary reading or experiment by integration.

## Source and claim denominators

These are separate, overlapping units. Identity verification does not establish claim support. Bibliography clusters split into their actual source routes; failed routes remain distinct from supplemental primary evidence.

```json
{
  "citation_ids": 107,
  "bibliography_entries": 29,
  "bibliography_outcomes": {
    "corrected": 24,
    "verified": 5
  },
  "citation_attribution_outcomes": {
    "qualified": 102,
    "unsupported": 5
  },
  "route_identity_outcomes": {
    "unresolvable": 44,
    "verified": 55,
    "corrected": 8
  },
  "access_outcomes": {
    "unavailable": 29,
    "body_retrieved": 63,
    "shell_or_challenge_only": 8,
    "not_attempted_privacy": 7
  },
  "claim_bundles": 62,
  "claim_outcomes": {
    "qualified": 47,
    "unsupported": 13,
    "contradicted": 2
  },
  "supplemental_primary_routes": 24
}
```

## Citation traceability

| Citation | Canonical source / LIT ID |
|---|---|
| P1 | [[gemini-r2-cite-001|LIT-793]], [[gemini-r2-cite-016|LIT-805]], [[gemini-r2-cite-017|LIT-806]], [[gemini-r2-cite-018|LIT-807]], [[wang2023voyager|LIT-684]], [[gemini-r2-cite-049|LIT-831]], [[gemini-r2-cite-091|LIT-870]] |
| P3 | [[gemini-r2-cite-002|LIT-794]], [[gemini-r2-cite-005|LIT-797]], [[gemini-r2-cite-019|LIT-808]], [[gemini-r2-cite-020|LIT-809]], [[zhao2024expel|LIT-685]], [[gemini-r2-cite-052|LIT-833]] |
| P5 | [[gemini-r2-cite-003|LIT-795]], [[gemini-r2-cite-023|LIT-812]] |
| P4 | [[gemini-r2-cite-004|LIT-796]], [[gemini-r2-cite-015|LIT-804]], [[gemini-r2-cite-022|LIT-811]], [[gemini-r2-cite-053|LIT-834]], [[wang2025awm|LIT-695]], [[gemini-r2-cite-090|LIT-869]] |
| P9 | [[gemini-r2-cite-006|LIT-798]], [[gemini-r2-cite-033|LIT-821]], [[gemini-r2-cite-034|LIT-822]], [[fernando2024promptbreeder|LIT-691]], [[gemini-r2-cite-058|LIT-837]], [[gemini-r2-cite-088|LIT-867]] |
| P11 | [[gemini-r2-cite-007|LIT-799]], [[gemini-r2-cite-038|LIT-823]], [[gemini-r2-cite-059|LIT-838]], [[gemini-r2-cite-060|LIT-839]], [[gemini-r2-cite-061|LIT-840]], [[gemini-r2-cite-094|LIT-872]] |
| P12 | [[gemini-r2-cite-008|LIT-800]], [[gemini-r2-cite-039|LIT-824]], [[gemini-r2-cite-062|LIT-841]], [[gemini-r2-cite-093|LIT-871]] |
| P14 | [[r1-wang2025-promptbridge|LIT-680]], [[gemini-r2-cite-064|LIT-843]] |
| P23 | [[gemini-r2-cite-010|LIT-801]], [[gemini-r2-cite-078|LIT-857]], [[gemini-r2-cite-079|LIT-858]], [[gemini-r2-cite-106|LIT-883]], [[gemini-r2-cite-107|LIT-884]] |
| P13 | [[wang2024fairevaluators|LIT-705]], [[gemini-r2-cite-063|LIT-842]], [[gemini-r2-cite-087|LIT-866]], [[gemini-r2-cite-095|LIT-873]] |
| P2 | [[gemini-r2-cite-012|LIT-802]], [[shinn2023reflexion|LIT-686]] |
| P7 | [[yuksekgonul2024textgrad|LIT-693]], [[gemini-r2-cite-026|LIT-815]], [[gemini-r2-cite-056|LIT-835]], [[gemini-r2-cite-057|LIT-836]] |
| P8 | [[gemini-r2-cite-014|LIT-803]], [[gemini-r2-cite-031|LIT-819]], [[gemini-r2-cite-032|LIT-820]], [[gemini-r2-cite-043|LIT-827]], [[gemini-r2-cite-089|LIT-868]] |
| P6 | [[gemini-r2-cite-024|LIT-813]], [[gemini-r2-cite-044|LIT-828]], [[opsahlong2024mipro|LIT-692]] |
| P10 | [[gemini-r2-cite-025|LIT-814]] |
| P28 | [[gemini-r2-cite-025|LIT-814]] |
| P17 | [[gemini-r2-cite-028|LIT-816]] |
| P27 | [[gemini-r2-cite-029|LIT-817]], [[gemini-r2-cite-030|LIT-818]] |
| P19 | [[gemini-r2-cite-040|LIT-825]], [[gemini-r2-cite-070|LIT-849]], [[gemini-r2-cite-100|LIT-878]], [[gemini-r2-cite-101|LIT-879]] |
| P20 | [[tudorache2013webprotege|LIT-711]], [[gemini-r2-cite-071|LIT-850]], [[gemini-r2-cite-072|LIT-851]], [[gemini-r2-cite-073|LIT-852]], [[gemini-r2-cite-102|LIT-880]] |
| P25 | [[gemini-r2-cite-042|LIT-826]], [[gemini-r2-cite-082|LIT-861]], [[gemini-r2-cite-083|LIT-862]], [[gemini-r2-cite-086|LIT-865]] |
| P21 | [[gemini-r2-cite-045|LIT-829]], [[gemini-r2-cite-074|LIT-853]], [[gemini-r2-cite-075|LIT-854]], [[gemini-r2-cite-076|LIT-855]] |
| P24 | [[gemini-r2-cite-048|LIT-830]], [[gemini-r2-cite-080|LIT-859]], [[gemini-r2-cite-081|LIT-860]] |
| P29 | [[gemini-r2-cite-051|LIT-832]] |
| P15 | [[gemini-r2-cite-065|LIT-844]], [[gemini-r2-cite-066|LIT-845]], [[gemini-r2-cite-067|LIT-846]], [[gemini-r2-cite-096|LIT-874]] |
| P16 | [[gemini-r2-cite-068|LIT-847]] |
| P18 | [[gemini-r2-cite-069|LIT-848]], [[gemini-r2-cite-099|LIT-877]] |
| P22 | [[gemini-r2-cite-077|LIT-856]] |
| P26 | [[gemini-r2-cite-084|LIT-863]], [[gemini-r2-cite-085|LIT-864]], [[gemini-r2-cite-097|LIT-875]], [[gemini-r2-cite-098|LIT-876]] |

## Numbered report citations

| Citation | Canonical source / LIT ID |
|---|---|
| 1 | [[gemini-r2-cite-001|LIT-793]], [[wang2023voyager|LIT-684]], [[gemini-r2-cite-028|LIT-816]], [[gemini-r2-primary-x-19|LIT-888]], [[shinn2023reflexion|LIT-686]], [[gemini-r2-primary-x-21|LIT-889]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-x-6|LIT-891]], [[gemini-r2-cite-039|LIT-824]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 2 | [[gemini-r2-cite-002|LIT-794]], [[wang2023voyager|LIT-684]], [[shinn2023reflexion|LIT-686]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-cite-039|LIT-824]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 3 | [[gemini-r2-cite-003|LIT-795]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-11|LIT-886]], [[gemini-r2-cite-028|LIT-816]], [[gemini-r2-primary-x-19|LIT-888]], [[shinn2023reflexion|LIT-686]], [[gemini-r2-primary-x-21|LIT-889]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-x-6|LIT-891]], [[gemini-r2-cite-039|LIT-824]], [[yang2024opro|LIT-690]], [[gemini-r2-primary-y-1|LIT-892]], [[gemini-r2-primary-y-3|LIT-893]] |
| 4 | [[gemini-r2-cite-004|LIT-796]], [[wang2023voyager|LIT-684]], [[gemini-r2-cite-028|LIT-816]], [[gemini-r2-primary-x-19|LIT-888]], [[shinn2023reflexion|LIT-686]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-x-6|LIT-891]], [[gemini-r2-cite-039|LIT-824]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 5 | [[gemini-r2-cite-005|LIT-797]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-12|LIT-887]], [[gemini-r2-cite-028|LIT-816]], [[gemini-r2-primary-x-19|LIT-888]], [[shinn2023reflexion|LIT-686]], [[gemini-r2-cite-042|LIT-826]], [[gemini-r2-primary-x-21|LIT-889]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-x-6|LIT-891]], [[gemini-r2-cite-039|LIT-824]], [[gemini-r2-cite-066|LIT-845]], [[gemini-r2-primary-y-1|LIT-892]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 6 | [[gemini-r2-cite-006|LIT-798]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-12|LIT-887]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-x-6|LIT-891]], [[gemini-r2-cite-039|LIT-824]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 7 | [[gemini-r2-cite-007|LIT-799]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-12|LIT-887]], [[gemini-r2-primary-x-19|LIT-888]], [[shinn2023reflexion|LIT-686]], [[gemini-r2-cite-042|LIT-826]], [[gemini-r2-primary-x-21|LIT-889]], [[gemini-r2-primary-x-23|LIT-890]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-x-6|LIT-891]], [[gemini-r2-cite-039|LIT-824]], [[gemini-r2-cite-066|LIT-845]], [[gemini-r2-primary-y-1|LIT-892]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 8 | [[gemini-r2-cite-008|LIT-800]], [[wang2023voyager|LIT-684]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-cite-039|LIT-824]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 9 | [[r1-wang2025-promptbridge|LIT-680]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-10|LIT-885]], [[gemini-r2-cite-028|LIT-816]], [[gemini-r2-primary-x-21|LIT-889]], [[gemini-r2-primary-x-23|LIT-890]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-cite-039|LIT-824]], [[gemini-r2-cite-066|LIT-845]], [[gemini-r2-primary-y-1|LIT-892]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 10 | [[gemini-r2-cite-010|LIT-801]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-21|LIT-889]], [[gemini-r2-primary-x-23|LIT-890]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-cite-039|LIT-824]], [[gemini-r2-cite-066|LIT-845]], [[gemini-r2-primary-y-1|LIT-892]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 11 | [[wang2024fairevaluators|LIT-705]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-12|LIT-887]], [[gemini-r2-cite-042|LIT-826]], [[gemini-r2-primary-x-21|LIT-889]], [[gemini-r2-primary-x-23|LIT-890]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-x-6|LIT-891]], [[gemini-r2-cite-039|LIT-824]], [[gemini-r2-cite-066|LIT-845]], [[gemini-r2-primary-y-1|LIT-892]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 12 | [[gemini-r2-cite-012|LIT-802]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-19|LIT-888]], [[shinn2023reflexion|LIT-686]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-x-6|LIT-891]], [[gemini-r2-cite-003|LIT-795]] |
| 13 | [[yuksekgonul2024textgrad|LIT-693]], [[wang2023voyager|LIT-684]], [[gemini-r2-cite-028|LIT-816]], [[gemini-r2-primary-x-19|LIT-888]], [[shinn2023reflexion|LIT-686]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-x-6|LIT-891]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 14 | [[gemini-r2-cite-014|LIT-803]], [[wang2023voyager|LIT-684]], [[gemini-r2-cite-028|LIT-816]], [[gemini-r2-primary-x-19|LIT-888]], [[shinn2023reflexion|LIT-686]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-x-6|LIT-891]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 15 | [[gemini-r2-cite-015|LIT-804]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-19|LIT-888]], [[shinn2023reflexion|LIT-686]], [[gemini-r2-primary-x-21|LIT-889]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-x-6|LIT-891]], [[gemini-r2-cite-066|LIT-845]], [[gemini-r2-primary-y-1|LIT-892]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 16 | [[gemini-r2-cite-016|LIT-805]], [[wang2023voyager|LIT-684]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-x-6|LIT-891]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 17 | [[gemini-r2-cite-017|LIT-806]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-12|LIT-887]], [[gemini-r2-primary-x-21|LIT-889]], [[gemini-r2-primary-x-23|LIT-890]], [[fernando2024promptbreeder|LIT-691]], [[gemini-r2-cite-039|LIT-824]], [[gemini-r2-cite-066|LIT-845]], [[gemini-r2-primary-y-1|LIT-892]], [[gemini-r2-primary-y-3|LIT-893]] |
| 18 | [[gemini-r2-cite-018|LIT-807]], [[wang2023voyager|LIT-684]] |
| 19 | [[gemini-r2-cite-019|LIT-808]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-12|LIT-887]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-cite-039|LIT-824]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 20 | [[gemini-r2-cite-020|LIT-809]] |
| 21 | [[gemini-r2-cite-021|LIT-810]] |
| 22 | [[gemini-r2-cite-022|LIT-811]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-x-6|LIT-891]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 23 | [[gemini-r2-cite-023|LIT-812]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-11|LIT-886]], [[gemini-r2-primary-x-12|LIT-887]], [[gemini-r2-cite-028|LIT-816]], [[gemini-r2-cite-042|LIT-826]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-x-6|LIT-891]], [[gemini-r2-cite-039|LIT-824]], [[yang2024opro|LIT-690]], [[gemini-r2-primary-y-1|LIT-892]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 24 | [[gemini-r2-cite-024|LIT-813]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-11|LIT-886]], [[gemini-r2-primary-x-12|LIT-887]], [[gemini-r2-cite-028|LIT-816]], [[gemini-r2-cite-042|LIT-826]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-x-6|LIT-891]], [[yang2024opro|LIT-690]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 25 | [[gemini-r2-cite-025|LIT-814]], [[gemini-r2-primary-x-11|LIT-886]], [[yang2024opro|LIT-690]], [[gemini-r2-cite-003|LIT-795]] |
| 26 | [[gemini-r2-cite-026|LIT-815]], [[gemini-r2-cite-028|LIT-816]], [[gemini-r2-primary-x-19|LIT-888]], [[fernando2024promptbreeder|LIT-691]], [[gemini-r2-primary-y-3|LIT-893]] |
| 27 | [[yuksekgonul2024textgrad|LIT-693]], [[gemini-r2-cite-028|LIT-816]], [[gemini-r2-primary-x-19|LIT-888]], [[fernando2024promptbreeder|LIT-691]], [[gemini-r2-primary-y-3|LIT-893]] |
| 28 | [[gemini-r2-cite-028|LIT-816]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-10|LIT-885]], [[gemini-r2-primary-x-19|LIT-888]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-x-6|LIT-891]], [[gemini-r2-cite-003|LIT-795]] |
| 29 | [[gemini-r2-cite-029|LIT-817]], [[gemini-r2-primary-x-10|LIT-885]], [[gemini-r2-cite-028|LIT-816]], [[gemini-r2-primary-x-19|LIT-888]] |
| 30 | [[gemini-r2-cite-030|LIT-818]], [[gemini-r2-primary-x-10|LIT-885]], [[gemini-r2-cite-028|LIT-816]], [[gemini-r2-primary-x-19|LIT-888]], [[fernando2024promptbreeder|LIT-691]], [[gemini-r2-primary-y-3|LIT-893]] |
| 31 | [[gemini-r2-cite-031|LIT-819]], [[wang2023voyager|LIT-684]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-x-6|LIT-891]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 32 | [[gemini-r2-cite-032|LIT-820]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-x-6|LIT-891]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 33 | [[gemini-r2-cite-033|LIT-821]], [[fernando2024promptbreeder|LIT-691]], [[gemini-r2-primary-x-6|LIT-891]], [[gemini-r2-primary-y-3|LIT-893]] |
| 34 | [[gemini-r2-cite-034|LIT-822]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-19|LIT-888]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-x-6|LIT-891]], [[gemini-r2-primary-y-3|LIT-893]] |
| 35 | [[wang2023voyager|LIT-684]] |
| 36 | [[zhao2024expel|LIT-685]] |
| 37 | [[fernando2024promptbreeder|LIT-691]], [[gemini-r2-primary-y-3|LIT-893]] |
| 38 | [[gemini-r2-cite-038|LIT-823]] |
| 39 | [[gemini-r2-cite-039|LIT-824]] |
| 40 | [[gemini-r2-cite-040|LIT-825]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-21|LIT-889]], [[gemini-r2-primary-x-23|LIT-890]], [[wang2025awm|LIT-695]], [[gemini-r2-cite-039|LIT-824]], [[gemini-r2-cite-066|LIT-845]], [[gemini-r2-primary-y-1|LIT-892]], [[gemini-r2-cite-003|LIT-795]] |
| 41 | [[tudorache2013webprotege|LIT-711]] |
| 42 | [[gemini-r2-cite-042|LIT-826]], [[gemini-r2-cite-039|LIT-824]], [[gemini-r2-cite-003|LIT-795]] |
| 43 | [[gemini-r2-cite-043|LIT-827]], [[gemini-r2-primary-x-6|LIT-891]] |
| 44 | [[gemini-r2-cite-044|LIT-828]] |
| 45 | [[gemini-r2-cite-045|LIT-829]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-21|LIT-889]], [[gemini-r2-primary-x-23|LIT-890]], [[gemini-r2-cite-039|LIT-824]], [[gemini-r2-cite-066|LIT-845]], [[gemini-r2-primary-y-1|LIT-892]] |
| 46 | [[gemini-r2-cite-010|LIT-801]] |
| 47 | [[wang2024fairevaluators|LIT-705]] |
| 48 | [[gemini-r2-cite-048|LIT-830]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-21|LIT-889]], [[gemini-r2-primary-x-23|LIT-890]], [[wang2025awm|LIT-695]], [[gemini-r2-cite-039|LIT-824]], [[gemini-r2-cite-066|LIT-845]], [[gemini-r2-primary-y-1|LIT-892]], [[gemini-r2-cite-003|LIT-795]] |
| 49 | [[gemini-r2-cite-049|LIT-831]] |
| 50 | [[shinn2023reflexion|LIT-686]] |
| 51 | [[gemini-r2-cite-051|LIT-832]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-12|LIT-887]], [[fernando2024promptbreeder|LIT-691]], [[gemini-r2-cite-039|LIT-824]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 52 | [[gemini-r2-cite-052|LIT-833]] |
| 53 | [[gemini-r2-cite-053|LIT-834]] |
| 54 | [[wang2025awm|LIT-695]] |
| 55 | [[opsahlong2024mipro|LIT-692]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-12|LIT-887]], [[fernando2024promptbreeder|LIT-691]], [[gemini-r2-primary-y-3|LIT-893]] |
| 56 | [[gemini-r2-cite-056|LIT-835]] |
| 57 | [[gemini-r2-cite-057|LIT-836]] |
| 58 | [[gemini-r2-cite-058|LIT-837]], [[fernando2024promptbreeder|LIT-691]], [[gemini-r2-primary-y-3|LIT-893]] |
| 59 | [[gemini-r2-cite-059|LIT-838]] |
| 60 | [[gemini-r2-cite-060|LIT-839]] |
| 61 | [[gemini-r2-cite-061|LIT-840]] |
| 62 | [[gemini-r2-cite-062|LIT-841]] |
| 63 | [[gemini-r2-cite-063|LIT-842]] |
| 64 | [[gemini-r2-cite-064|LIT-843]] |
| 65 | [[gemini-r2-cite-065|LIT-844]], [[wang2025awm|LIT-695]], [[gemini-r2-cite-066|LIT-845]] |
| 66 | [[gemini-r2-cite-066|LIT-845]] |
| 67 | [[gemini-r2-cite-067|LIT-846]] |
| 68 | [[gemini-r2-cite-068|LIT-847]], [[gemini-r2-primary-x-10|LIT-885]], [[gemini-r2-cite-028|LIT-816]], [[gemini-r2-cite-066|LIT-845]], [[gemini-r2-primary-y-1|LIT-892]] |
| 69 | [[gemini-r2-cite-069|LIT-848]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-10|LIT-885]], [[gemini-r2-primary-x-21|LIT-889]], [[gemini-r2-primary-x-23|LIT-890]], [[wang2025awm|LIT-695]], [[gemini-r2-cite-039|LIT-824]], [[gemini-r2-cite-066|LIT-845]], [[gemini-r2-primary-y-1|LIT-892]], [[gemini-r2-cite-003|LIT-795]] |
| 70 | [[gemini-r2-cite-070|LIT-849]] |
| 71 | [[gemini-r2-cite-071|LIT-850]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-21|LIT-889]], [[gemini-r2-primary-x-23|LIT-890]], [[gemini-r2-cite-039|LIT-824]], [[gemini-r2-cite-066|LIT-845]], [[gemini-r2-primary-y-1|LIT-892]] |
| 72 | [[gemini-r2-cite-072|LIT-851]] |
| 73 | [[gemini-r2-cite-073|LIT-852]], [[gemini-r2-primary-x-23|LIT-890]] |
| 74 | [[gemini-r2-cite-074|LIT-853]], [[gemini-r2-primary-x-23|LIT-890]] |
| 75 | [[gemini-r2-cite-075|LIT-854]], [[gemini-r2-primary-x-21|LIT-889]], [[gemini-r2-primary-x-23|LIT-890]] |
| 76 | [[gemini-r2-cite-076|LIT-855]] |
| 77 | [[gemini-r2-cite-077|LIT-856]], [[gemini-r2-cite-042|LIT-826]], [[gemini-r2-primary-x-21|LIT-889]], [[gemini-r2-primary-x-23|LIT-890]], [[gemini-r2-cite-066|LIT-845]], [[gemini-r2-cite-003|LIT-795]] |
| 78 | [[gemini-r2-cite-078|LIT-857]], [[gemini-r2-primary-y-1|LIT-892]] |
| 79 | [[gemini-r2-cite-079|LIT-858]] |
| 80 | [[gemini-r2-cite-080|LIT-859]] |
| 81 | [[gemini-r2-cite-081|LIT-860]], [[gemini-r2-primary-y-1|LIT-892]] |
| 82 | [[gemini-r2-cite-082|LIT-861]] |
| 83 | [[gemini-r2-cite-083|LIT-862]] |
| 84 | [[gemini-r2-cite-084|LIT-863]] |
| 85 | [[gemini-r2-cite-085|LIT-864]], [[gemini-r2-primary-x-10|LIT-885]], [[gemini-r2-cite-028|LIT-816]] |
| 86 | [[gemini-r2-cite-086|LIT-865]], [[gemini-r2-cite-042|LIT-826]], [[gemini-r2-cite-039|LIT-824]], [[gemini-r2-cite-003|LIT-795]] |
| 87 | [[gemini-r2-cite-087|LIT-866]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-12|LIT-887]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-x-6|LIT-891]], [[gemini-r2-cite-039|LIT-824]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 88 | [[gemini-r2-cite-088|LIT-867]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-12|LIT-887]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-x-6|LIT-891]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 89 | [[gemini-r2-cite-089|LIT-868]], [[wang2023voyager|LIT-684]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-x-6|LIT-891]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 90 | [[gemini-r2-cite-090|LIT-869]], [[wang2023voyager|LIT-684]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-x-6|LIT-891]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 91 | [[gemini-r2-cite-091|LIT-870]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-12|LIT-887]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-x-6|LIT-891]], [[gemini-r2-cite-039|LIT-824]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 92 | [[gemini-r2-cite-038|LIT-823]], [[wang2023voyager|LIT-684]], [[fernando2024promptbreeder|LIT-691]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-x-6|LIT-891]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 93 | [[gemini-r2-cite-093|LIT-871]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-12|LIT-887]], [[gemini-r2-cite-042|LIT-826]], [[gemini-r2-primary-x-21|LIT-889]], [[gemini-r2-primary-x-23|LIT-890]], [[fernando2024promptbreeder|LIT-691]], [[gemini-r2-cite-039|LIT-824]], [[gemini-r2-cite-066|LIT-845]], [[gemini-r2-primary-y-1|LIT-892]], [[gemini-r2-primary-y-3|LIT-893]], [[gemini-r2-cite-003|LIT-795]] |
| 94 | [[gemini-r2-cite-094|LIT-872]] |
| 95 | [[gemini-r2-cite-095|LIT-873]], [[gemini-r2-primary-x-23|LIT-890]], [[gemini-r2-cite-039|LIT-824]] |
| 96 | [[gemini-r2-cite-096|LIT-874]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-10|LIT-885]], [[gemini-r2-primary-x-21|LIT-889]], [[gemini-r2-primary-x-23|LIT-890]], [[gemini-r2-cite-039|LIT-824]], [[gemini-r2-cite-066|LIT-845]], [[gemini-r2-primary-y-1|LIT-892]] |
| 97 | [[gemini-r2-cite-097|LIT-875]], [[gemini-r2-primary-x-10|LIT-885]], [[gemini-r2-cite-028|LIT-816]] |
| 98 | [[gemini-r2-cite-098|LIT-876]], [[gemini-r2-primary-x-10|LIT-885]], [[gemini-r2-cite-028|LIT-816]] |
| 99 | [[gemini-r2-cite-099|LIT-877]], [[gemini-r2-primary-y-1|LIT-892]], [[gemini-r2-cite-003|LIT-795]] |
| 100 | [[gemini-r2-cite-100|LIT-878]], [[wang2023voyager|LIT-684]], [[gemini-r2-primary-x-21|LIT-889]], [[gemini-r2-primary-x-23|LIT-890]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-y-1|LIT-892]], [[gemini-r2-cite-003|LIT-795]] |
| 101 | [[gemini-r2-cite-101|LIT-879]], [[gemini-r2-primary-x-21|LIT-889]], [[gemini-r2-primary-x-23|LIT-890]] |
| 102 | [[gemini-r2-cite-102|LIT-880]], [[gemini-r2-primary-x-21|LIT-889]], [[gemini-r2-primary-x-23|LIT-890]], [[wang2025awm|LIT-695]], [[gemini-r2-primary-y-1|LIT-892]] |
| 103 | [[tudorache2013webprotege|LIT-711]], [[gemini-r2-primary-x-23|LIT-890]], [[gemini-r2-primary-y-1|LIT-892]], [[gemini-r2-cite-003|LIT-795]] |
| 104 | [[gemini-r2-cite-104|LIT-881]], [[gemini-r2-primary-x-23|LIT-890]] |
| 105 | [[gemini-r2-cite-105|LIT-882]], [[gemini-r2-primary-x-23|LIT-890]] |
| 106 | [[gemini-r2-cite-106|LIT-883]], [[gemini-r2-primary-y-1|LIT-892]] |
| 107 | [[gemini-r2-cite-107|LIT-884]], [[gemini-r2-primary-y-1|LIT-892]] |

## Evidence limits

Exact verdicts, passages, versions, access outcomes and reading scopes remain in the completed audit and per-source metadata report_attributions. No verdict is aggregated across reports. Inaccessible routes do not establish fabrication. Privacy-excluded profiles retain citation-position placeholders with no profile metadata or locator. Proposed DMW policies remain proposals.
