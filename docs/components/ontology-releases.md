# Ontology releases: the release Workflow and its artefacts (V14)

Status: **built provisionally, awaiting acceptance** (ADR-0037 D8; the GitHub write is
ADR-0035 amendment D10). Johannes, 28 Oct evening: "Can we though add the publishing route
too? So the DMW release workflow used for it to test it i mean", and on the artefacts: "Ok
we should follow industry standards here!"
([his words](../sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening);
[V14](../decisions-frontend.md)).

## OR-1 · One Workflow, from the DMW library

"Release an ontology module" (`server/seed/library/items/workflows/release-an-ontology-module.json`)
releases the module a project binds to the role `released_module`, at the model version the
Thread is bound to (F29: the version the start dialog picks). The released module must be
the version that model version holds, so the gate checked exactly what is published; a step
pinned to another version of it is refused (BA16-03). Every project that pins the DMW
library has it; the project "DMW process ontology" binds its process ontology and its target.

| Step | Kind | Owner of the work |
|---|---|---|
| Check the release | tool, `builtin:run_checks@1` without a change set | module B's check of a merged version (`model_version_checks`), module D's engine: `reasonable` OWL 2 RL closure first, then consistency, unsatisfiable classes, SHACL and competency questions (F72) |
| Render the ontology documentation | tool, library tool `render_ontology_documentation` | pyLODE 3.6.0 on the connector, pinned with all 36 packages it loads (OR-4) |
| Review the ontology release | person, `review_output` on the page | whoever may `make_release` in the project (OR-5) |
| Publish the ontology release | tool, `builtin:publish_ontology_release@1` | module B makes the files (`ontology_releases.prepare`), module A writes them (`GitHubRepositoryWriter`, through C's `DraftPullRequests` port, which a change proposed upstream shares: [checks.md](checks.md)) |

The run is recorded like every run (V6): the Thread holds the check report, the page, the
confirmation with its author, and the publication's text.

It reuses, and does not copy, what the knowledge-data release has: the person step that
confirms (`review_output`), the authorising answer the built-in step acts on
(`authorizing_answer`), and `make_release` asked afresh when the effect runs. Its parts differ:
the knowledge release's request (`release_request`: results, metadata, ResearchSpace) describes
a dataset version that module D stores; an ontology release is described by the module itself
(`owl:versionInfo`, `owl:versionIRI`, `skos:changeNote`), so it has no request to fill.

## OR-2 · The artefacts, after OBO and ODK

The Ontology Development Kit's release conventions (OBO Foundry): `base` holds the
ontology's own axioms without imports; `full` is the whole ontology with what a reasoner
infers asserted; the main artefact (`ont.owl`) is `full` unless `primary_release` says
otherwise (ODK's project schema: default `"full"`). ROBOT is the reference for the
behaviour, not a dependency: DMW's own engine does the work (`native-low-memory`).

| Artefact | What it holds | Made by |
|---|---|---|
| `base` | the module as the project holds it at the version, without DMW's item header | module B (`rdf_item_body`) |
| `main` | the same authored triples in canonical Turtle, every module's terms included, under the ontology's one header; no closure (ODK `primary_release: base`) | module B (`release_modules.py`) |
| `main_jsonld`, `main_rdfxml` | `main`'s canonical triples, sorted, as JSON-LD and RDF/XML, for w3id to redirect the ontology's IRI to by the `Accept` header | module B, through the `RdfSyntax` port |
| `full` | base plus its OWL 2 RL closure as ordinary triples; `rdf:type owl:Thing` and triples about the W3C vocabularies' own terms left out, as the checks leave them out | module D (`CheckEngine.materialise`, the same `CheckGraphs` the checks reason on) |
| `module`, `module_jsonld`, `module_rdfxml` | for an ontology with modules, each part at the target's paths with `{module}` for its name. The **core** (`core`): every triple that names no module term, under a copy of the ontology's header named `<ontology IRI>/core`, with `owl:versionIRI <ontology IRI>/core/<version>` and no prior version; a statement about the ontology in one of the core's own terms (`dmwp:literalType`) is content, not header, and keeps the ontology's IRI. A reused class or property's declaration goes to the one module whose statements alone name it, so the core declares only what it or its instance data uses; a reused annotation property, and a term no statement names (the instance data's vocabulary), stay in the core (F34). Each **module**: its triples and one `owl:Ontology` header with `owl:versionIRI <module IRI>/<version>` and `owl:imports` of the core's version IRI | module B (`release_modules.py`) |
| `shapes` | the model version's shapes items as one file: a single item as stored, without DMW's item header; several as the union of their graphs in canonical Turtle, every triple kept, each item's blank nodes its own, ordered by item name, the header naming each item; a shape two items describe differently is refused, by name | module B (`release_shapes.py`) |
| `questions` | `dmw-release-questions/1` JSON: each competency question's text, SPARQL, expected answer, inference mode and its result at this release | module B, from the gate's report |
| `question_page` | the same as an HTML page | module B |
| `report` | the gate's report in Markdown: reasoning (engine, versions, triple counts), then each kind of check with its results | module B |
| `documentation` | pyLODE's page, exactly the one the reviewer confirmed | the tool step, kept by module C |
| `process_shapes` | for a reuser (F36): the process shapes of the project and the libraries it pins (`graph: process`), as `shapes` unions them: what DMW checks a process graph with, on its OWL 2 RL closure | module B (`release_shapes.py`) |
| `query` | each process question of the project and its libraries with a query, as a plain SPARQL file at the target's paths with `{name}`, named by its words; comments above the query say the question and whether DMW checks its answer | module B (`release_bundle.py`) |
| `example` | each few-shot example of the project without expected violations, its output graph as Turtle at the target's paths with `{name}` | module B (`release_bundle.py`) |
| `catalogue` | an OASIS XML catalogue (Protégé's `catalog-v001.xml`) that maps the IRI and version IRI of the main artefact, the core and each module to the versioned file the release writes, relative to the catalogue; an import the release does not hold (PROV-O, P-Plan) has no entry | module B (`release_bundle.py`) |
| `readme` | what the folder holds, each import with where it resolves, and how to check a process graph and ask the questions with pySHACL and owlrl; written for its own folder | module B (`release_bundle.py`) |

`simple` is not made: ODK needs it only when it is the primary release, and here it is not.

**Modules and the main artefact** (package ontology-modules, 9 Dec 2026; built provisionally,
awaiting acceptance). An ontology may keep terms in a module on top of it, in its namespace
and its edit file: each term names its document with `rdfs:isDefinedBy`, and the file
describes the module as `dcterms:isPartOf` the ontology, without declaring it an
`owl:Ontology`, so the edit file keeps one header. A statement goes to a module when it names
one of the module's terms or the module itself; statements joined by a blank node stay
together. A term two parts define, or a statement naming terms of two modules, is refused, and
so is a module named `core` or a target that names no module paths for a release with modules.
For an ontology without modules, a target's module paths write nothing, so one target can serve
both. The main artefact holds every module's terms, as the PROV namespace document
(`www.w3.org/ns/prov`) holds every PROV module while each module is also served on its own: a
term's IRI resolves to the namespace document, so that document must hold every term. The core
is the part others reuse and a paper presents; the platform module stands on it. The main
artefact is authored, not the closure: ODK's default `primary_release: full` would publish
inferred triples a reader did not write, so DMW takes ODK's `base` option for the main
artefact and keeps `full` beside it. Johannes asked to "follow the ODK standards all the way"
(26 Oct); this stays within ODK's options, and he reviews it with this package. The DMW
process ontology uses it for its platform module
([process-governance PG-1](process-governance.md#pg-1--an-explicit-meta-model-the-dmw-process-ontology)).

**Where the full artefact differs from ODK's.** ODK merges the imports before reasoning; DMW's
project holds no copy of PROV-O or P-Plan (M-5's web pins are not built), so `full` reasons
over the module alone, as the project's checks do. ODK reasons with ELK and relaxes and reduces
the result; DMW reasons in OWL 2 RL with `reasonable` and writes what it entails, without
relaxation or reduction (V17: NRESE takes over behind the same seam).

## OR-3 · How this maps to the file the server ships

The server ships the DMW process ontology as `server/src/dmw/content/process/graph/dmw-process.ttl`,
named with its SHA-256 in `server/src/dmw/kernel/released-ontologies.toml`, and the project
"DMW process ontology" loads that file as its module (J-15 a).

- **The server ships `base`.** The shipped file is the module's own axioms without imports, which
  is what ODK calls `base`. The server reads it as the vocabulary it writes; it never reasons
  over a shipped `full`.
- **Graph-equal, not byte-equal.** The project stores the module in canonical Turtle, so the
  published `base` is the same graph as the shipped file but not the same bytes (pull request
  #23 copied the shipped bytes). To make them one again, the release commit Johannes authorises
  can replace the shipped file with the published `base` and its digest (proposed, not built).
- **The site serves `main`, the whole ontology.** In pull request #23's layout,
  `public/dmw/process.ttl` and `public/dmw/process/<version>.ttl` are the main artefact, as are
  the `.jsonld` and `.rdf` files of the same name; `-base.ttl` and `-full.ttl` (its closure)
  stand beside them. A `#` fragment never reaches the server, so every `dmwp:` IRI, a platform
  term's too, resolves to `/process`, which holds it.
- **The parts beside it.** The core is `public/dmw/process/core.ttl` and
  `public/dmw/process/core/<version>.ttl`; the platform module is
  `public/dmw/process/platform.ttl` and `public/dmw/process/platform/<version>.ttl`; each with
  its `.jsonld` and `.rdf`. w3id redirects `/process/core` and `/process/platform` to them.
- **The version is the module's own.** `owl:versionInfo` names the files and the branch, and
  the change notes that name that version go into the pull request. A module without a version
  IRI, a version or a change note for its version is not released.

## OR-4 · The documentation tool

`render-ontology-documentation.py` is a library tool (PEP 723 pins, `exclude-newer
2026-10-20`): pyLODE 3.6.0 (BSD-3-Clause) with kurra 3.0.5, rdflib 7.6.0 and their
dependencies, all pure Python, no JVM. Their licences are MIT, BSD, Apache-2.0, MPL-2.0, ISC,
PSF and W3C, and dominate's LGPL-3.0-or-later as a library. It installs 31 MB and renders the
DMW process ontology in about 5 s. kurra stays at 3.0.5 because pyLODE 3.6.0 imports a
function 3.1.0 removed. pyLODE has no language choice, so the page is made from a copy that
keeps the English label or comment wherever a term has one in several languages, as pull
request #23's `scripts/dmw-vocabulary-docs.py` did; that script is superseded by this tool.

## OR-5 · Who releases (built provisionally, awaiting acceptance)

The publish step acts as the person who confirmed the page, after module A answers afresh that
they may `make_release` in the project (F17: the project's `release_roles`, project
administrators by default; a setting in the permission system; after the switch to groups as
permission sets, the group permission "Make and publish releases", accounts.md GS-2). In the project "DMW process
ontology" that is its administrator, today the installation's administrator, which matches R1
(b) for the installation Johannes runs. ADR-0037 D8's installation setting listing the
accounts that may authorise core releases is not built.

## OR-6 · Publishing

The target is the project's artifact bound to `publication_target`, schema
`dmw-ontology-publication/1`: `repository` (`owner/name` on GitHub), `base_branch`, `branch`
(with `{version}`), `dry_run`, per artefact the paths, with `{version}`, and optionally
`module`, the item ID of the one module the target lays out. Paths are relative
and have no `.` or `..` part; a target naming one path twice, or an artefact the release lacks,
is refused, and so is a target whose `module` is not the released module. The DMW process
ontology's target is `HisQu/hisqu.github.io`, base `master`, in pull request #23's layout.

**The second released vocabulary** (package terms-publication, 9 Dec 2026; built
provisionally, awaiting acceptance). The project "DMW process ontology" also develops the DMW
terms (`dmwt:`, `server/src/dmw/kernel/dmw-terms.ttl`), and releases them by the same Workflow
to a target of their own, "DMW terms publication": `public/dmw/terms.{ttl,jsonld,rdf}` and
`public/dmw/terms/<version>.{ttl,jsonld,rdf}`, with base, full, shapes, report and the
documentation under `public/dmw/terms/`, so every `dmwt:` IRI resolves to `/terms`, which
holds it. Each target names its module, and the project binds one pair at a time: the process
ontology and its target. To release the terms, the release commit (W-12) also binds
`released_module` to the terms and `publication_target` to their target, and a later change
set binds the process pair back. A half-switched binding is refused when the publish step
prepares the files, before any release file is made.

- **Dry run** (`dry_run: true`): the step's output is the pull request's title, branch and
  description with every file's path, artefact, size and SHA-256. Nothing is written.
- **Live:** module A's GitHub App ("Datamodel Workflow") mints an installation token for exactly
  that one repository with `contents: write` and `pull_requests: write`, writes one commit on a
  new branch from the base branch's head, opens a **draft** pull request and revokes the token.
  It never merges, never force-pushes and never moves a branch that exists. One rule says when
  the release is already there (BA16-02): the branch's head is one commit holding exactly
  these files on the commit it was cut from, and an open pull request from it targets the
  requested base branch. Then the step returns that pull request, or opens one for the
  branch, so it runs again safely after a stop, even after the base branch moved on; any
  other content on the branch is refused (`export_target_failed`).
- The App must be installed on the repository with both permissions; otherwise the step fails
  with `permission_denied` and writes nothing.

## Not built

- The site's `public/dmw/README.md` release table is not updated by the release; it is
  hand-written in pull request #23.
- Competency question items hold one text; the questions file gives it as `en`. German texts
  need a field on the item (the content model's), not the release.
- ADR-0037 D8's authoring installation and its list of authorisers; a release record outside
  the Thread.
