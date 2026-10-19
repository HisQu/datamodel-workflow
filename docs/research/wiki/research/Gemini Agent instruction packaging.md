# Gemini Agent instruction packaging

[[00 Index]] · [[Agent skills and process learning]]

[Unchanged report](../../2026-10-20-r1-r2/gemini-2tcr1NZ1ALqU.md) · [Completed audit](../../literature/gemini/r1-instruction-packaging.md) · [Citation map](../../2026-10-20-r1-r2/catalogue-map.json)

Supplied model: unspecified. Checked 2026-10-19 UTC; 2026-10-20 is the source label. Imported audit scope only; no fresh retrieval, primary reading or experiment by integration.

## Source and claim denominators

These are separate, overlapping units. Identity verification does not establish claim support. Bibliography clusters split into their actual source routes; failed routes remain distinct from supplemental primary evidence.

```json
{
  "citation_ids": 90,
  "bibliography_entries": 44,
  "bibliography_outcomes": {
    "corrected": 43,
    "unresolvable": 1
  },
  "citation_attribution_outcomes": {
    "qualified": 55,
    "unsupported": 10,
    "supported": 25
  },
  "route_identity_outcomes": {
    "verified": 86,
    "unresolvable": 3,
    "corrected": 1
  },
  "access_outcomes": {
    "body_retrieved": 87,
    "shell_or_listing_only": 3
  },
  "claim_bundles": 69,
  "claim_outcomes": {
    "qualified": 57,
    "unsupported": 11,
    "contradicted": 1
  },
  "supplemental_primary_routes": 5
}
```

## Citation traceability

| Citation | Canonical source / LIT ID |
|---|---|
| S36 | [[gemini-r1-cite-001|LIT-717]], [[gemini-r1-cite-058|LIT-762]], [[gemini-r1-cite-090|LIT-790]] |
| S29 | [[gemini-r1-cite-002|LIT-718]] |
| S42 | [[gemini-r1-cite-003|LIT-719]], [[gemini-r1-cite-076|LIT-777]], [[gemini-r1-cite-083|LIT-783]], [[gemini-r1-cite-090|LIT-790]] |
| S1 | [[agentskillsndformat|LIT-060]] |
| S12 | [[gemini-r1-cite-005|LIT-720]], [[gemini-r1-cite-066|LIT-769]] |
| S6 | [[gemini-r1-cite-006|LIT-721]] |
| S17 | [[r1-cursor-rules|LIT-651]], [[gemini-r1-cite-028|LIT-734]] |
| S20 | [[r1-github-about-agent-skills|LIT-657]], [[gemini-r1-cite-036|LIT-742]], [[gemini-r1-cite-038|LIT-744]], [[r1-github-add-skills|LIT-658]], [[gemini-r1-cite-041|LIT-746]], [[gemini-r1-cite-042|LIT-747]] |
| S28 | [[gem390-agent-skills-microsoft-learn|LIT-390]] |
| S27 | [[mcp2026revision|LIT-065]], [[r1-mcp-server-concepts-20260728|LIT-644]], [[gemini-r1-cite-061|LIT-764]], [[gemini-r1-cite-062|LIT-765]] |
| S30 | [[r1-superpowers|LIT-676]], [[gemini-r1-cite-063|LIT-766]], [[gemini-r1-cite-064|LIT-767]] |
| S31 | [[r1-pstack|LIT-675]] |
| S5 | [[gemini-r1-cite-013|LIT-722]] |
| S26 | [[gemini-r1-cite-014|LIT-723]], [[gemini-r1-cite-055|LIT-759]] |
| S7 | [[gemini-r1-cite-015|LIT-724]] |
| S32 | [[gemini-r1-cite-017|LIT-725]] |
| S10 | [[gemini-r1-cite-018|LIT-726]], [[gemini-r1-cite-069|LIT-771]] |
| S11 | [[gemini-r1-cite-019|LIT-727]] |
| S9 | [[anthropicndcodeskills|LIT-061]] |
| S35 | [[gemini-r1-cite-021|LIT-728]] |
| S14 | [[gemini-r1-cite-022|LIT-729]] |
| S13 | [[openaindbuildskills|LIT-063]] |
| S16 | [[gemini-r1-cite-024|LIT-730]] |
| S34 | [[gemini-r1-cite-025|LIT-731]] |
| S15 | [[gemini-r1-cite-026|LIT-732]] |
| S18 | [[gemini-r1-cite-027|LIT-733]] |
| S19 | [[gemini-r1-cite-029|LIT-735]], [[gemini-r1-cite-030|LIT-736]], [[gemini-r1-cite-077|LIT-778]] |
| S37 | [[gemini-r1-cite-031|LIT-737]], [[gemini-r1-cite-032|LIT-738]], [[gemini-r1-cite-033|LIT-739]], [[gemini-r1-cite-071|LIT-773]] |
| S21 | [[gemini-r1-cite-035|LIT-741]] |
| S22 | [[gemini-r1-cite-037|LIT-743]], [[gemini-r1-cite-044|LIT-749]], [[gemini-r1-cite-072|LIT-774]] |
| S33 | [[gemini-r1-cite-043|LIT-748]], [[gemini-r1-cite-070|LIT-772]], [[gemini-r1-cite-075|LIT-776]] |
| S24 | [[gemini-r1-cite-045|LIT-750]], [[gemini-r1-cite-046|LIT-751]], [[gemini-r1-cite-048|LIT-753]], [[gemini-r1-cite-049|LIT-754]] |
| S23 | [[gemini-r1-cite-047|LIT-752]], [[gemini-r1-cite-050|LIT-755]], [[gemini-r1-cite-051|LIT-756]] |
| S25 | [[gemini-r1-cite-052|LIT-757]], [[gemini-r1-cite-053|LIT-758]], [[r1-jetbrains-agent-instructions|LIT-673]], [[gemini-r1-cite-056|LIT-760]], [[r1-jetbrains-project-rules|LIT-672]], [[gemini-r1-cite-074|LIT-775]] |
| S2 | [[gemini-r1-cite-057|LIT-761]] |
| S3 | [[gemini-r1-cite-065|LIT-768]] |
| S4 | [[anthropicndagentskills|LIT-062]] |
| S8 | [[gemini-r1-cite-068|LIT-770]] |
| S38 | [[gemini-r1-cite-078|LIT-779]], [[gemini-r1-cite-084|LIT-784]] |
| S40 | [[gemini-r1-cite-079|LIT-780]] |
| S39 | [[gemini-r1-cite-080|LIT-781]] |
| S41 | [[gemini-r1-cite-082|LIT-782]] |
| S44 | [[gemini-r1-cite-085|LIT-785]], [[gemini-r1-cite-086|LIT-786]], [[gemini-r1-cite-088|LIT-788]], [[gemini-r1-cite-089|LIT-789]] |
| S43 | [[gemini-r1-cite-087|LIT-787]] |

## Numbered report citations

| Citation | Canonical source / LIT ID |
|---|---|
| 1 | [[gemini-r1-cite-001|LIT-717]], [[gemini-r1-cite-080|LIT-781]] |
| 2 | [[gemini-r1-cite-002|LIT-718]], [[gemini-r1-cite-087|LIT-787]] |
| 3 | [[gemini-r1-cite-003|LIT-719]] |
| 4 | [[agentskillsndformat|LIT-060]], [[gemini-r1-cite-087|LIT-787]], [[gemini-r1-cite-080|LIT-781]], [[gemini-r1-primary-x-22|LIT-792]] |
| 5 | [[gemini-r1-cite-005|LIT-720]], [[gemini-r1-cite-080|LIT-781]] |
| 6 | [[gemini-r1-cite-006|LIT-721]], [[gemini-r1-cite-080|LIT-781]], [[gemini-r1-primary-x-22|LIT-792]] |
| 7 | [[r1-cursor-rules|LIT-651]], [[gemini-r1-primary-x-22|LIT-792]] |
| 8 | [[r1-github-about-agent-skills|LIT-657]] |
| 9 | [[gem390-agent-skills-microsoft-learn|LIT-390]], [[gemini-r1-cite-087|LIT-787]], [[gemini-r1-cite-080|LIT-781]], [[gemini-r1-primary-x-22|LIT-792]] |
| 10 | [[mcp2026revision|LIT-065]] |
| 11 | [[r1-superpowers|LIT-676]], [[gemini-r1-cite-080|LIT-781]] |
| 12 | [[r1-pstack|LIT-675]], [[gemini-r1-cite-080|LIT-781]] |
| 13 | [[gemini-r1-cite-013|LIT-722]], [[gemini-r1-cite-080|LIT-781]], [[gemini-r1-primary-x-22|LIT-792]] |
| 14 | [[gemini-r1-cite-014|LIT-723]], [[gemini-r1-cite-080|LIT-781]], [[gemini-r1-primary-x-22|LIT-792]] |
| 15 | [[gemini-r1-cite-015|LIT-724]] |
| 16 | [[agentskillsndformat|LIT-060]] |
| 17 | [[gemini-r1-cite-017|LIT-725]] |
| 18 | [[gemini-r1-cite-018|LIT-726]] |
| 19 | [[gemini-r1-cite-019|LIT-727]] |
| 20 | [[anthropicndcodeskills|LIT-061]], [[gemini-r1-primary-x-22|LIT-792]] |
| 21 | [[gemini-r1-cite-021|LIT-728]] |
| 22 | [[gemini-r1-cite-022|LIT-729]] |
| 23 | [[openaindbuildskills|LIT-063]], [[gemini-r1-primary-x-22|LIT-792]] |
| 24 | [[gemini-r1-cite-024|LIT-730]], [[gemini-r1-cite-087|LIT-787]], [[gemini-r1-cite-080|LIT-781]] |
| 25 | [[gemini-r1-cite-025|LIT-731]], [[gemini-r1-cite-080|LIT-781]] |
| 26 | [[gemini-r1-cite-026|LIT-732]] |
| 27 | [[gemini-r1-cite-027|LIT-733]] |
| 28 | [[gemini-r1-cite-028|LIT-734]], [[gemini-r1-primary-x-22|LIT-792]] |
| 29 | [[gemini-r1-cite-029|LIT-735]] |
| 30 | [[gemini-r1-cite-030|LIT-736]] |
| 31 | [[gemini-r1-cite-031|LIT-737]] |
| 32 | [[gemini-r1-cite-032|LIT-738]] |
| 33 | [[gemini-r1-cite-033|LIT-739]] |
| 34 | [[gemini-r1-cite-034|LIT-740]] |
| 35 | [[gemini-r1-cite-035|LIT-741]] |
| 36 | [[gemini-r1-cite-036|LIT-742]] |
| 37 | [[gemini-r1-cite-037|LIT-743]] |
| 38 | [[gemini-r1-cite-038|LIT-744]], [[gemini-r1-primary-x-22|LIT-792]] |
| 39 | [[r1-github-add-skills|LIT-658]] |
| 40 | [[gemini-r1-cite-040|LIT-745]] |
| 41 | [[gemini-r1-cite-041|LIT-746]] |
| 42 | [[gemini-r1-cite-042|LIT-747]] |
| 43 | [[gemini-r1-cite-043|LIT-748]] |
| 44 | [[gemini-r1-cite-044|LIT-749]] |
| 45 | [[gemini-r1-cite-045|LIT-750]] |
| 46 | [[gemini-r1-cite-046|LIT-751]], [[gemini-r1-cite-087|LIT-787]] |
| 47 | [[gemini-r1-cite-047|LIT-752]] |
| 48 | [[gemini-r1-cite-048|LIT-753]] |
| 49 | [[gemini-r1-cite-049|LIT-754]] |
| 50 | [[gemini-r1-cite-050|LIT-755]] |
| 51 | [[gemini-r1-cite-051|LIT-756]] |
| 52 | [[gemini-r1-cite-052|LIT-757]] |
| 53 | [[gemini-r1-cite-053|LIT-758]] |
| 54 | [[r1-jetbrains-agent-instructions|LIT-673]] |
| 55 | [[gemini-r1-cite-055|LIT-759]] |
| 56 | [[gemini-r1-cite-056|LIT-760]] |
| 57 | [[gemini-r1-cite-057|LIT-761]] |
| 58 | [[gemini-r1-cite-058|LIT-762]], [[gemini-r1-cite-080|LIT-781]], [[gemini-r1-primary-x-22|LIT-792]] |
| 59 | [[gemini-r1-cite-059|LIT-763]] |
| 60 | [[r1-mcp-server-concepts-20260728|LIT-644]] |
| 61 | [[gemini-r1-cite-061|LIT-764]] |
| 62 | [[gemini-r1-cite-062|LIT-765]] |
| 63 | [[gemini-r1-cite-063|LIT-766]] |
| 64 | [[gemini-r1-cite-064|LIT-767]] |
| 65 | [[gemini-r1-cite-065|LIT-768]] |
| 66 | [[gemini-r1-cite-066|LIT-769]] |
| 67 | [[anthropicndagentskills|LIT-062]] |
| 68 | [[gemini-r1-cite-068|LIT-770]] |
| 69 | [[gemini-r1-cite-069|LIT-771]] |
| 70 | [[gemini-r1-cite-070|LIT-772]] |
| 71 | [[gemini-r1-cite-071|LIT-773]] |
| 72 | [[gemini-r1-cite-072|LIT-774]] |
| 73 | [[r1-jetbrains-project-rules|LIT-672]] |
| 74 | [[gemini-r1-cite-074|LIT-775]] |
| 75 | [[gemini-r1-cite-075|LIT-776]] |
| 76 | [[gemini-r1-cite-076|LIT-777]], [[gemini-r1-primary-x-15|LIT-791]], [[gemini-r1-cite-080|LIT-781]], [[gemini-r1-cite-082|LIT-782]], [[gemini-r1-primary-x-22|LIT-792]] |
| 77 | [[gemini-r1-cite-077|LIT-778]] |
| 78 | [[gemini-r1-cite-078|LIT-779]] |
| 79 | [[gemini-r1-cite-079|LIT-780]], [[gemini-r1-primary-x-15|LIT-791]], [[gemini-r1-cite-080|LIT-781]], [[gemini-r1-cite-082|LIT-782]], [[gemini-r1-primary-x-22|LIT-792]] |
| 80 | [[gemini-r1-cite-080|LIT-781]], [[gemini-r1-primary-x-15|LIT-791]], [[gemini-r1-cite-082|LIT-782]], [[gemini-r1-primary-x-22|LIT-792]] |
| 81 | [[gemini-r1-cite-080|LIT-781]], [[gemini-r1-primary-x-15|LIT-791]], [[gemini-r1-cite-082|LIT-782]], [[gemini-r1-primary-x-22|LIT-792]] |
| 82 | [[gemini-r1-cite-082|LIT-782]], [[gemini-r1-primary-x-15|LIT-791]], [[gemini-r1-cite-080|LIT-781]], [[gemini-r1-primary-x-22|LIT-792]] |
| 83 | [[gemini-r1-cite-083|LIT-783]], [[gemini-r1-primary-x-15|LIT-791]], [[gemini-r1-cite-080|LIT-781]], [[gemini-r1-cite-082|LIT-782]], [[gemini-r1-primary-x-22|LIT-792]] |
| 84 | [[gemini-r1-cite-084|LIT-784]] |
| 85 | [[gemini-r1-cite-085|LIT-785]], [[gemini-r1-cite-087|LIT-787]], [[gemini-r1-cite-080|LIT-781]] |
| 86 | [[gemini-r1-cite-086|LIT-786]], [[gemini-r1-cite-087|LIT-787]] |
| 87 | [[gemini-r1-cite-087|LIT-787]] |
| 88 | [[gemini-r1-cite-088|LIT-788]], [[gemini-r1-cite-087|LIT-787]] |
| 89 | [[gemini-r1-cite-089|LIT-789]] |
| 90 | [[gemini-r1-cite-090|LIT-790]], [[gemini-r1-cite-080|LIT-781]] |

## Evidence limits

Exact verdicts, passages, versions, access outcomes and reading scopes remain in the completed audit and per-source metadata report_attributions. No verdict is aggregated across reports. Inaccessible routes do not establish fabrication. Privacy-excluded profiles retain citation-position placeholders with no profile metadata or locator. Proposed DMW policies remain proposals.
