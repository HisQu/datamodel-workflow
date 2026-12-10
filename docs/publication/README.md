# Publishing DMW: public code, resolvable ontologies, citable releases

How DMW becomes publicly available, resolvable and citable, as the ESWC 2027 Resources track
asks ("Is the resource published at a persistent URI (PURL, DOI, w3id)?", "Is the resource
publicly available?", "Is it registered in (community) registries?"). Written on 10 Dec 2026 at
origin/v2 `e50d0946b`. Every step that publishes something, accepts a release or chooses a
licence is Johannes's (`role.owners`); this page prepares them. The ontology's own release path
is the release Workflow of [ontology-releases.md](../components/ontology-releases.md) (OR-1 to
OR-6); this page does not repeat it.

| Part | What | Owner |
|---|---|---|
| PB-1 | Licences | Johannes (decided 30 Nov) |
| PB-2 | Where the public code lives | Johannes |
| PB-3 | Ontology releases: process 2.0.0, terms 1.1.0 | Johannes releases; the release Workflow publishes |
| PB-4 | w3id.org: `w3id/.htaccess` and `w3id/README.md` | Johannes opens the pull request |
| PB-5 | Archive and citation: Zenodo, `CITATION.cff`, `.zenodo.json`, LOV | Johannes |
| PB-6 | FAIR checks | anyone; FOOPS! only after PB-4 |
| PB-7 | A path for a stranger to try DMW | Johannes chooses |

## PB-1 · Licences

Decided by Johannes on 30 Nov 2026 ([README](../../README.md#licence)): the code under MIT
(`LICENSE`); the process ontology, DMW's own seed data and the documentation under CC BY 4.0
(`LICENSE-CC-BY-4.0.txt`). `server/seed/rg/` keeps the Repertorium Germanicum's own terms;
pinned components carry their own. The ontology files already state CC BY 4.0
(`dcterms:license`).

Parts in the tree that the two licences do not cover, and that a public copy must settle:

| Path | What | Licence today |
|---|---|---|
| `server/seed/rg/` (about 60 files with regest text, among them `rg-derived/history/`, the few-shot examples, `historians-taxonomy.md`) | real RG regests and material derived from them | none stated; redistribution needs the RG's rights holder ([licensing research](../research/licensing.md#rg-online-and-rg-derived-datasets)) |
| `connector/packaging/carried-wheels/embedding-0.5.1-py3-none-any.whl` | a built wheel of `HisQu/Embedding`, a private repository | none |
| `frontend/src/vendor/regest-view/` | vendored from `HisQu/fco-viewer` (public) | none in that repository |
| `.claude/skills/frontend-design/` | a third-party skill | its own `LICENSE.txt` |
| `server/seed/rg/rg-derived/items/ontology-modules/upstream-*.ttl` | Daniel Motz's ontology modules and W3C OWL-Time | CC BY 4.0 and W3C, stated in the files |

## PB-2 · Where the public code lives

`HisQu/datamodel-workflow` is private and is not made public as it is: it holds v1's history,
every pull request's refs, and records that were never meant to be public. The audit's findings
are kept outside the repository. Two ways that need no history rewrite:

- **(c) A new public repository from a clean export** of the release commit: one commit, the
  tree without the paths in the exclusion list (agent instructions, recorded intent and
  internal reviews, production and host files, `server/seed/rg/`). The private repository keeps
  the history; credit goes into `CITATION.cff` and `.zenodo.json`.
- **(c′) A new public repository with the `v2` branch's history only.** v2's history is
  separate from v1's (its first commit is `b74c32005`, 12 Oct 2026, with no v1 ancestor), and
  its own commits hold no credential. It still holds everything the exclusion list leaves out
  in (c).

Either way, the README's clone line (`git clone --branch v2 https://github.com/HisQu/datamodel-workflow.git`)
names the new repository, and its default branch is the one with this tree.

## PB-3 · Ontology releases

The shipped files are development versions (W-12): `dmw-process.ttl` is `1.2.0-dev`,
`dmw-terms.ttl` `1.1.0-dev`, and neither has an `owl:versionIRI`, so the release Workflow
refuses them ("The ontology has 0 owl:versionIRI; a release needs exactly one"). The releases
1.1.0 (`5e078a7c3`) and terms 1.0.0 (`04bb8e76c`) had one.

**Versions.** By the ontology's own rule ("major for a renamed, removed or redefined term"),
the next process release is **2.0.0**: its change note says `dmwp:Role` is no longer a subclass
of `prov:Role`, "so the next release is a major one". The terms add terms only: **1.1.0**.

**The release commit** (Johannes authorises it; the orchestrator makes and gates it), one per
ontology:

- the file's `owl:versionInfo` becomes `2.0.0` (or `1.1.0`), with `owl:versionIRI
  <…/process/2.0.0>` (or `<…/terms/1.1.0>`), `dcterms:issued` the release day, and
  `dcterms:modified`; every `1.2.0-dev` (`1.1.0-dev`) in change notes, editorial notes and the
  citation names the release;
- `server/src/dmw/kernel/released-ontologies.toml`: version and SHA-256;
- what reads the version: `frontend/src/api/generated/processVocabulary.ts` and
  `schema/process-vocabulary.schema.json` (regenerated), the fixtures that name
  `dmw-process 1.2.0-dev`, and the seed's few-shot examples' header lines.

**`owl:priorVersion` 1.1.0** was never published, so it would answer 404. Publish 1.1.0's
files once from `5e078a7c3` beside the release, or drop the statement in the release commit.

**Publishing** is the release Workflow (OR-1): load the release into the project "DMW process
ontology", set the publication target's `dry_run` to false by a change set, run "Release an
ontology module", confirm the page. It opens a draft pull request on `HisQu/hisqu.github.io`
(OR-6); merging it publishes under `https://www.hisqu.de/dmw/`. The GitHub App needs access to
that repository. The terms are released by the same Workflow with their own target (OR-6,
"The second released vocabulary"). Close `HisQu/hisqu.github.io#23` afterwards: it has the
old integer layout.

The site then serves, for the process ontology (the terms alike under `/dmw/terms`):
`/dmw/process.{ttl,jsonld,rdf}`, `/dmw/process/` (documentation),
`/dmw/process/2.0.0.{ttl,jsonld,rdf,html}`, the modules
`/dmw/process/{core,platform}[/2.0.0].{ttl,jsonld,rdf}`, and `/dmw/process/2.0.0-{base,full,shapes}.ttl`,
`-cqs.{json,html}` and `-report.md`.

## PB-4 · w3id.org

`w3id/.htaccess` and `w3id/README.md` are the two files of the pull request to
`perma-id/w3id.org`, as `ids/hisqu/.htaccess` and `ids/hisqu/README.md`, on a fresh branch from
its `master`. `/hisqu/` was free on 10 Dec 2026. The rules answer with 303: Turtle, JSON-LD or
RDF/XML by `Accept`, HTML otherwise; a version IRI only for `x.y.z`; the modules and the terms
alike; a release's other files by name; `/hisqu/` itself 302 to the home page. Open it only
once the site serves every target (`curl -sI`), as w3id's checklist asks.

Pull request title: `hisqu: add identifier with content negotiation for the DMW process ontology`.

```markdown
## Brief description

Adds `/hisqu/` for the HisQu research project (https://www.hisqu.de/).

- `/hisqu/dmw/process` is the DMW process ontology (OWL, extends PROV-O and P-Plan, CC BY 4.0).
  It answers with Turtle, JSON-LD or RDF/XML by `Accept` and with its HTML documentation
  otherwise, using 303 redirects. An explicit `.ttl`, `.jsonld`, `.rdf` or `.html` suffix gets
  that file.
- `/hisqu/dmw/process/<x.y.z>` is a release's `owl:versionIRI`, negotiated the same way.
- `/hisqu/dmw/process/core` and `/hisqu/dmw/process/platform` (and `/<x.y.z>` below each) are
  the ontology's two modules served on their own; the namespace document holds both.
- `/hisqu/dmw/terms` (and `/<x.y.z>`) is the DMW terms vocabulary, negotiated the same way.
- `/hisqu/` redirects to the project's home page (302). `data`, `ontology` and `rg` are
  reserved in the README and have no rules yet.

The files are served by GitHub Pages from https://github.com/HisQu/hisqu.github.io (`public/dmw/`).

## Checklist

- [x] Branch updated from `master`
- [x] Redirects tested: <w3id checker output, or the curl lines after the merge>
- [x] One identifier
- [x] Only `.htaccess` and `README.md` in `ids/hisqu/`
- [x] Maintainer: @Krarilotus
```

After the merge: `curl -sI -H 'Accept: text/turtle' https://w3id.org/hisqu/dmw/process`, and the
same for `application/ld+json`, `application/rdf+xml`, `text/html` and `/process/2.0.0`.

## PB-5 · Archive and citation

- **Software:** Zenodo's GitHub integration on the public repository (PB-2). Switch the
  repository on in Zenodo, then publish a GitHub release (tag `v2.0.0`, continuing v1's
  `v1.1.4`). Zenodo reads `.zenodo.json` and mints a version DOI and a concept DOI. Then add
  both to `CITATION.cff`'s `identifiers`.
- **Ontology:** a manual Zenodo upload of the release files, CC BY 4.0, the form's values in
  `zenodo-ontology-record.json`. "Reserve DOI" first if the DOI is to stand in the file's
  `dcterms:bibliographicCitation`.
- **LOV:** once w3id resolves, suggest the vocabulary at <https://lov.linkeddata.es/dataset/suggest>
  with the IRI `https://w3id.org/hisqu/dmw/process` (prefix `dmwp`). Curators review by hand;
  the paper says "submitted", not "registered", until they accept it.

## PB-6 · FAIR checks

Before publication, offline: OOPS! (the paper's pitfall scan), DMW's own shapes and checks in
the release Workflow, and a metadata check of the release headers against FOOPS!'s metadata
items. On 10 Dec the release candidates of both ontologies had title, description, creator,
licence, created, modified, publisher, version IRI, version info, citation, prefix, namespace
URI, prior version and languages, and every term had a label and a definition. Missing:
`dcterms:issued` (the release commit adds it) and a DOI (PB-5). The two module files carry a
shorter header than the ontology (no citation, prefix or prior version).

After PB-4: run FOOPS! (<https://foops.linkeddata.es/>) on `https://w3id.org/hisqu/dmw/process`;
its findability and accessibility checks dereference the IRI.

## PB-7 · A path for a stranger

What exists: the README's "Try it out" (Docker Compose, a fictional project with six Workflows,
the fictional register of Valdoria and one merged change set; measured on a clean clone on
Linux), the connector installer from a hosted server's **Connect this PC** page (Windows),
and `deploy.md` for an installation. An agent run needs the connector and the person's own
Claude Code or Codex login; API-key routes need `HisQu/GTA`, which is private.

| Option | What a reviewer gets | Cost and risk |
|---|---|---|
| Self-hosting from the public repository | everything, on their own PC | 15–30 min; Docker |
| A reviewer account on a hosted DMW, in a project with fictional data only | the platform without installing | an account to make and remove; data of other projects must stay out of its reach |
| A shipped reviewed result in the fictional project | provenance and a merged result without an agent | a seed change |
