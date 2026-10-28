# DMW process ontology: the project that develops DMW's own ontologies

DMW's own ontologies are developed in DMW, as Johannes asked: "make sure that the tooling
build for the DMW is kidna build as if it was build through the DMW so that we can make sure
its adequate" (`docs/sources/johannes-intent-2026-10-26.md`). This seed is that project
(J-15 a, built provisionally, awaiting acceptance; design pass §8, X-01 and D-16).

| Items | What they are |
|---|---|
| `seed.json` `released_modules` | The DMW process ontology (`dmwp:`) and the DMW terms (`dmwt:`) as the project's own ontology modules, graph `model`: the drafts under development, checked as the project's data model. They load the released files the server ships (`server/src/dmw/content/process/graph/released-ontologies.toml`), not copies. |
| `items/shapes/ontology-development-shapes.ttl` | VS-01 to VS-19: labels, definitions and examples in English and German, domains and ranges, no functional properties, one base type per data class, release metadata. Run on the OWL 2 RL closure. |
| `items/competency-questions/` | CQ-01 and CQ-04 to CQ-14 of the 1.0.0 draft, each with its expected answer. CQ-02 needs a test graph that must fail (the release-2 defect), which the check contract can't hold yet (design pass X-05); CQ-03 is VS-02's German half, so the shape keeps it. |
| `items/few-shot-examples/` | The test data the questions run on: a fictional Workflow as DMW writes it, and a fictional Thread's run. |
| `items/artifacts/…-bindings.json` | The project's bindings; it binds no roles and pins the DMW library once loaded. |

The project inherits the DMW basis: the DMW library, whose core module is the released
process ontology (graph `process`). Its process checks run against that release; its model
checks run on its own drafts. The page shows both: the drafts as the project's own modules,
the release under the DMW basis.

**Releasing.** Only Johannes releases the process ontology (R1 b). A release Workflow in DMW
comes later (V14, K-13). Until then a release is a commit Johannes authorises that replaces the
shipped file with the project's module at the released version and its entry in
`released-ontologies.toml` (version and SHA-256); the server then refuses any other bytes.
The checks that were the expert's `run-checks.py` (`.local/vocab-review/v3`) are these items
now.

Load it after the server has installed the DMW library:

```sh
just seed-dmw-process-ontology <curator e-mail>
```
