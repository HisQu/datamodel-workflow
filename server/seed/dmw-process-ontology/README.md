# DMW process ontology: the project that develops DMW's own ontologies

DMW's own ontologies are developed in DMW, as Johannes asked: "make sure that the tooling
build for the DMW is kidna build as if it was build through the DMW so that we can make sure
its adequate" (`docs/sources/johannes-intent-2026-10-26.md`). This seed is that project
(J-15 a, built provisionally, awaiting acceptance; design pass §8, X-01 and D-16).

| Items | What they are |
|---|---|
| `seed.json` `released_modules` | The DMW process ontology (`dmwp:`) and the DMW terms (`dmwt:`) as the project's own ontology modules, graph `model`: the drafts under development, checked as the project's data model. They load the files the server ships through the release record (`server/src/dmw/kernel/released-ontologies.toml`), not copies. |
| `items/shapes/ontology-development-shapes.ttl` | VS-02 to VS-19 but VS-14: definitions and examples in English and German, domains and ranges, no functional properties, one base type per data class, release metadata. Run on the OWL 2 RL closure. |
| `items/shapes/ontology-quality-shapes.ttl` | VS-20 to VS-30, and VS-01 and VS-14 (one written rdfs:label per term and language, no two terms sharing one): the audit's and the OOPS! pitfall checks (one definition and example per language, scope note pairs, no record codes in published text, declared classes and properties, no hierarchy cycles, one domain and range, naming, a core that names no platform term and is typed with no platform class, and two warnings: unconnected classes and a single subclass). Run on the graphs as written ([process-governance.md](../../../docs/components/process-governance.md), "Ontology quality checks"). |
| `items/competency-questions/` | CQ-01 and CQ-04 to CQ-14 of the 1.0.0 draft, and CQ-15 to CQ-26, one for each relation the coming release adds (an item's versions, parts and wholes, a plan's steps read forward, what a resource uses directly and relies on in the end, a binding's slot and filler, a person step's options, the step input a Workflow input fills, the output a tool step proposes, the module and digest of checked files, and the inputs a definition binding wires), each with its expected answer; CQ-22, CQ-24 and CQ-25 expect no row until the writer states their terms, and CQ-26 until the writer states dmwp:hasBindingInput and an example fills an abstract step with a sub-workflow. CQ-02 needs a test graph that must fail (the release-2 defect), which the check contract can't hold yet (design pass X-05); CQ-03 is VS-02's German half, so the shape keeps it. |
| `items/few-shot-examples/` | The test data the questions run on: a fictional Workflow's process graph and the provenance of one result of a run of it, each written by DMW's own writer (`server/tests/seed/dmw_process_ontology_examples.py`; a test fails when they drift or break the process shapes). |
| `example-items/` | The fictional item files the process graph example is written from: "Tag place names" of the project "Letters of Anna", what it pins, the project's bindings, a deprecated tool and a draft variant. Not loaded by the seed. |
| `items/artifacts/…-bindings.json` | The project's bindings: `released_module` is the process ontology, `publication_target` the publication artifact; it pins the DMW library once loaded. |
| `items/artifacts/…-upstream-modules.json` | The pins (`dmw-upstream-modules/1`, role `upstream_modules`): both drafts follow their files in DMW's own repository, `HisQu/datamodel-workflow`, branch `v2`. A commit there that changes a file becomes a change set here; a change set merged here goes back as a draft pull request with the change placed into the file (the step "Propose the change upstream"). The pins name the commit of the last releases; the load records each draft's own SHA-256, so the first import brings the drafts to the branch (`server/src/dmw/seeding/draft_pins.py`). Until that import a draft is not its pinned commit's file, and DMW proposes nothing upstream. |
| `items/artifacts/…-publication.json` | Where a release goes (`dmw-ontology-publication/1`): `HisQu/hisqu.github.io`, base `master`, a branch per version, the files in pull request #23's layout plus `.jsonld` and `.rdf` beside each main `.ttl`, the core and the platform module under `process/core` and `process/platform`, `dry_run` on. |
| `items/artifacts/dmw-terms-publication.json` | Where a release of the DMW terms goes: the same repository, `public/dmw/terms` beside the process ontology, `dry_run` on. Not bound: the project binds the process ontology's target; a release of the terms binds this one with the terms as `released_module` (each target names its module, and a mismatch is refused). |
| `items/prompts/propose-the-ontology-change.md` | Prompt for the agent step that inspects the project's ontology module, proposes the requested Turtle patch as one change set, and runs the checks. |
| `items/steps/propose-the-ontology-change.json` | Agent step (`Propose the ontology change`) that reads the ontology via MCP, allows `ontology_module` edits, keeps `request` optional so process shape `PS-13` admits a conversation-driven ontology edit, and runs checks. |
| `items/workflows/improve-the-ontology.json` | Five-step Workflow (`Improve the ontology`) that reuses the DMW library's `describe`, `check`, `review` and `merge` steps around `Propose the ontology change` (provisional home in this project's seed until moved to the DMW library after 18 Dec). |

**Two copies of one file.** Each installation holds the process ontology twice, as in ODK's
edit file and release: the project's **draft** (graph `model`), which the pin owns, and the DMW
library's **core** (graph `process`), the file this server ships, which `released_modules` loads
and the "DMW basis update" brings to each release. The seed loads the draft once from the shipped
file; from then on only the pin's imports move it. (The orchestrator's decision, built
provisionally, awaiting Johannes.)

Reading DMW's repository needs its GitHub App on `HisQu/datamodel-workflow` with contents and
pull requests write, and a binding of the repository in this project for the background check.
Without it the check and the import are refused with a message saying what to connect.

The project inherits the DMW basis: the DMW library, whose core module is the process
ontology the server ships (graph `process`): a release, or between releases the development
version after it (W-12). Its process checks run against that core; its model checks run on its
own drafts. The page shows both: the drafts as the project's own modules, the shipped core
under the DMW basis.

**Releasing.** Only Johannes releases the process ontology (R1 b). The project runs the DMW
library's "Release an ontology module" (V14, built provisionally, awaiting acceptance;
[ontology-releases.md](../../../docs/components/ontology-releases.md)): it checks the version,
renders the documentation, has the project's administrator confirm it, and publishes ODK's
artefacts as a draft pull request on `HisQu/hisqu.github.io` in pull request #23's layout
(`items/artifacts/dmw-process-ontology-publication.json`, a dry run until `dry_run` is turned
off). Shipping a release in the server stays a commit Johannes authorises that replaces the
shipped file with the release's `base` and its entry in `released-ontologies.toml` (version and
SHA-256). Between releases the file names the coming release as a pre-release, such as
`1.2.0-dev` (W-12); only then does the server read other bytes.
The checks that were the expert's `run-checks.py` (`.local/vocab-review/v3`) are these items
now.

Load it after the server has installed the DMW library:

```sh
just seed-dmw-process-ontology <curator e-mail>
```

On an installation that cannot fetch upstream yet, bring an existing project's repository-owned
items to this release's seed (stopping before any write if a differing item was edited outside
the loader):

```sh
just deploy-load https://<domain> seed-dmw-process-ontology-update <curator e-mail> <project ID> --password-stdin
```
