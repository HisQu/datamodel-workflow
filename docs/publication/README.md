# Publishing DMW: public code, resolvable ontologies, citable releases

The [ESWC Resources call](https://2027.eswc-conferences.org/calls/papers-resource-track/)
asks how readers can obtain, cite and reuse the resources. Johannes decides which
versions to publish, when to release them and which licences apply.

| Part | What | Owner |
|---|---|---|
| PB-1 | Licences | Johannes (decided 30 Nov) |
| PB-2 | Where the public code lives | Johannes |
| PB-3 | Ontology releases: process 2.0.0, terms 1.1.0 | Johannes releases; the release Workflow publishes |
| PB-4 | w3id.org: `w3id/.htaccess` and `w3id/README.md` | Johannes maintains the redirects |
| PB-5 | Archive and citation: Zenodo, `CITATION.cff`, `.zenodo.json`, LOV | Johannes |
| PB-6 | FAIR checks | anyone; FOOPS! only after PB-4 |
| PB-7 | A path for a stranger to try DMW | Johannes chooses |

## PB-1 · Licences

Decided by Johannes on 30 Nov 2026 ([README](../../README.md#licence)): the code under MIT
(`LICENSE`); the process ontology, DMW's own seed data and the documentation under CC BY 4.0
(`LICENSE-CC-BY-4.0.txt`). `server/seed/rg/` keeps the Repertorium Germanicum's own terms;
pinned components carry their own. The ontology files already state CC BY 4.0
(`dcterms:license`).

The following materials retain their own terms.

| Path | What | Licence today |
|---|---|---|
| `server/seed/rg/` (about 60 files with regest text, among them `rg-derived/history/`, the few-shot examples, `historians-taxonomy.md`) | real RG regests and material derived from them | none; published with the permission of the DHI in Rome (December 2026) |
| `connector/packaging/carried-wheels/embedding-0.5.1-py3-none-any.whl` | a built wheel of `HisQu/Embedding` (public) | MIT, in that repository; no licence file beside the wheel |
| `frontend/src/vendor/regest-view/` | vendored from `HisQu/fco-viewer` (public) | MIT, in that repository |
| `.claude/skills/frontend-design/` | a third-party skill | its own `LICENSE.txt` |
| `server/seed/rg/rg-derived/items/ontology-modules/upstream-*.ttl` | Daniel Motz's ontology modules and W3C OWL-Time | CC BY 4.0 and W3C, stated in the files |

## PB-2 · Where the public code lives

Decided by Johannes on 11 Dec 2026 and confirmed on 16 Dec: `HisQu/datamodel-workflow` itself
becomes public, with its history. No second repository is made. Since 16 Dec its default branch
`main` holds this tree, and the first version of DMW is on the branch `v1`.

The two ways considered before that decision, a new public repository from a clean export or
one with this tree's history only, were not taken.

## PB-3 · Ontology releases

The published files are [DMW process 2.0.0](https://w3id.org/hisqu/dmw/process/2.0.0)
and [DMW terms 1.1.0](https://w3id.org/hisqu/dmw/terms/1.1.0). Both version IRIs
identify releases. The software tag identifies a different artefact. Its process Turtle
file can already be the next development version.

[The release registry](../../server/src/dmw/kernel/released-ontologies.toml) records the
versions and digests of the source files at release. Check the files’ own
`owl:versionInfo` and `owl:versionIRI` before using them. For the ontology deposit,
take the published serialisations and companions from the release output. Compare the
archived Turtle bytes with the versioned downloads. Serialisation can change the bytes
from the source files. Compare RDF graphs when checking equivalent serialisations.
Keep issued versions intact. Changes follow the [ontology release workflow](../components/ontology-releases.md).

The process release is served at these paths under the HisQu site.
`/dmw/process.{ttl,jsonld,rdf}`, `/dmw/process/` (documentation),
`/dmw/process/2.0.0.{ttl,jsonld,rdf,html}`, the modules
`/dmw/process/{core,platform}[/2.0.0].{ttl,jsonld,rdf}`, and `/dmw/process/2.0.0-{base,full,shapes}.ttl`,
`-cqs.{json,html}` and `-report.md`.

## PB-4 · w3id.org

The [redirect rules](w3id/.htaccess) send requests to the HisQu site. Check both
versioned IRIs from PB-3 and the two unversioned ones. For each, follow the redirect
using `Accept: text/turtle`, `application/ld+json`, `application/rdf+xml` and
`text/html`. Verify the response format and the version that the content describes.

## PB-5 · Archive and citation

- **Software.** Check [the release notes](release-notes-v2.0.0.md) against the selected
  commit. Enable the repository in Zenodo before publishing the authorised GitHub
  release. [Zenodo reads](https://help.zenodo.org/docs/vcs/describe-software/)
  [the software metadata](../../.zenodo.json) in preference to
  [the software citation](../../CITATION.cff). Check the archived source and version DOI.
  Add the actual release date and version DOI to the software citation after publication.
- **Ontology.** Use [the upload values](zenodo-ontology-record.json) for the combined
  dataset. It contains both releases in PB-3. Include their version IRIs as parts and
  the software version DOI as a related resource once available. The archive's own
  citation describes the dataset and its creators. Keep it separate from the software
  citation. A reserved DOI is pending until the record is published.
- **Verification.** Open both records without a login. Check their downloads, creators,
  versions, licences and DOI resolution. Cite each version DOI with its own resource.
  Optional [LOV registration](https://lov.linkeddata.es/dataset/suggest) requires curator review.

## PB-6 · FAIR checks

Use the release reports, the shapes and the competency questions shipped with each
vocabulary. For live accessibility and metadata checks, run
[FOOPS!](https://foops.linkeddata.es/) against both persistent IRIs and record the
date and version examined.

## PB-7 · A path for a stranger

What exists: the README's "Try it out" (Docker Compose, a fictional project with six Workflows,
the fictional register of Valdoria and one merged change set; measured on a clean clone on
Linux), the connector installer from a hosted server's **Connect this PC** page (Windows),
and the deployment guide for an installation. An agent run needs the connector and the person's own
Claude Code or Codex login; API-key routes need `HisQu/GTA`, which is public (MIT).

| Option | What a reviewer gets | Cost and risk |
|---|---|---|
| Self-hosting from the public repository | everything, on their own PC | 15–30 min; Docker |
| A reviewer account on a hosted DMW, in a project with fictional data only | the platform without installing | an account to make and remove; data of other projects must stay out of its reach |
| A shipped reviewed result in the fictional project | provenance and a merged result without an agent | a seed change |
