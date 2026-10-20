# Licensing DMW and HisQu research outputs

This is legal information, not legal advice. Research checked on 2026-10-20. The university's legal office or
technology-transfer office must confirm the rights, funding conditions and release authority before licences
are applied.

## Recommendation

DFG funding does not select a particular software licence. Share research software with an appropriate
licence, clear rights, documentation and an archived release. Check the award's programme-specific terms. Some
infrastructure programmes require open-source licensing. The following choices support reuse and
collaboration. They are proposals for institutional approval, not release decisions. [D1], [D2], [D3], [D7]

| Artifact | Proposed licence | Reason and limit |
| --- | --- | --- |
| DMW v2 Python server, TypeScript connector and React app | Apache-2.0 | Permissive reuse, including commercial reuse. Explicit contributor patent grant. Clear copied v1 rights first. |
| GTA | MIT, if the rights holders confirm its existing classifier | Preserve an intended upstream licence. Add its actual licence text and notices. A classifier alone is insufficient evidence of release authority. |
| Embedding code, MongoDBAPI, RG-parser and Python ontology tools | Apache-2.0, subject to rights clearance | A consistent permissive code policy helps other projects integrate them. It does not cover models, indexes or input data. |
| Ontology-Development Turtle ontologies and declarative SHACL shapes | CC BY 4.0; CC0 if unrestricted combination matters more | Attribution for original modelling work. CC0 reduces attribution stacking across vocabularies. Preserve imported terms' licences. |
| Original research corpora and curated annotations | CC BY 4.0 after source-rights clearance | Credit with modification and commercial reuse allowed. Upstream text rights remain separate. |
| Factual data, catalogue metadata and mappings intended for broad aggregation | CC0-1.0 where rights permit | Minimise restrictions and database-right uncertainty. Request scholarly citation separately. |
| Documentation and course material | CC BY 4.0 | Allows translation and adaptation with credit. Mark executable examples Apache-2.0 where useful. |
| RG_data, RG-derived embeddings/indexes and third-party PDFs | No new blanket licence yet | Obtain the source-specific permission described below. Publishing a converter is a separate decision. |
| v1 app | Apache-2.0 only after the same rights review | A v2 licence cannot retroactively clear v1 contributions or third-party code. |

MIT is also a reasonable default for cleared code if the institution prioritises brevity and alignment with
GTA. Apache-2.0 adds express patent terms. Neither requires downstream improvements to be shared. Choose
AGPL-3.0 only if sharing modified hosted versions is an explicit project goal. DFG funding alone is not a
reason to choose it. [L1], [L2], [L5]

## What DFG requires and what it recommends

### Requirements and conditions to check

- **Good research practice:** institutions must implement the Code's guidelines and
  explanations in a legally binding form to receive DFG funding. The Code entered
  into force on 2019-08-01. [D1]
- **Guideline 13:** when results are published, describe them fully. Make supporting
  materials and software available where possible and reasonable. Publish self-written
  software with its source. Software provided to third parties needs an appropriate
  licence. There can be justified restrictions, including patent issues. This does
  not name a compulsory licence or override third-party rights. [D2]
- **Guideline 17:** preserve published results, central supporting materials and,
  where applicable, research software appropriately. The explanation normally uses
  ten years for underlying research data, with justified exceptions. The period starts
  at publication. This is not a requirement to run a public web service for ten years.
  Institutions must provide suitable archiving infrastructure. [D3]
- **Project conditions:** the award, approved proposal, cooperation agreements and
  programme rules may be stricter. For example, the DFG research-data infrastructure
  programme's FAQ requires open-source licences allowing free third-party reuse for
  infrastructure software. Do not assume every DFG grant has identical terms. [D7]
- **Data management:** the DFG expects a description of handling research data in
  proposals and reporting. Its 2015 guidelines call for planning, documentation and
  long-term availability for reuse. Copyright and other legitimate restrictions must
  be considered. Neither document mandates CC0 for every dataset. [D6]

### Recommendations

The research-software principles cover development standards, quality, accessible source and workflows,
citation, reuse and sustainability. They favour checking reuse rights, machine findability and open licensing.
They are cross-disciplinary guidance, adapted to the software's purpose and maturity. [D4]

The applicant guidance asks projects to explain development, access and maintenance choices. A separate
software management plan is **not generally required** with the application. It recommends versioning and
machine-readable citation. Third-party code must be documented and used under its licence. Rights and research
contributions of employees, students and contractors should be settled early. Open Science and FAIR4RS
publication routes are preferred unless there are reasons against them. [D5]

The software commentary on the Research Integrity portal recommends persistently identifiable source versions,
version control, established development practices and standardised tests. Distinguish this evolving
commentary from the Code's binding institutional implementation. [D3]

DFG supports open access. The Allianz's 2014 appeal recommends standard open licences, notably CC BY and CC0,
for scientific outputs. These are recommendations, not a rule that DMW code must use Creative Commons. Use
software licences for code. The Allianz publication list verifies the appeal's record; its archived full text
could not be retrieved during this check. Recheck that text before quoting it. [D8], [D9]

## Comparable guidance and conference expectations

- **Helmholtz:** the 2019 model software policy connects FAIR publication with rights
  checks, licence advice, institutional release procedures and technology transfer.
  Its appendix distinguishes permissive licences from copyleft. It is a model for
  centres to adopt, not a DMW policy. [B1]
- **DLR:** the 2022 open-source brochure explains licence duties and compatibility.
  The software engineering guidelines require a defined licence, compliance with
  third-party terms and licence information before external distribution. This is
  useful process guidance, not a mandate to choose one licence. [B2]
- **MPDL:** its document-licensing guide strongly recommends CC BY for documents
  without other restrictions. This older guide was last edited in 2009. It supports
  the documentation choice, not CC BY for executable software. [B3]
- **NFDI4Culture:** offers a sustainable research-software guide and a Legal Helpdesk.
  Its Culture Knowledge Graph requires CC0 for integrated metadata. That condition
  does not automatically license the underlying cultural objects. [B4]
- **Text+:** its 2024 data management questionnaire addresses licences, rights and
  publication repositories. Its registry distinguishes CC0 catalogue metadata from
  copyrighted source works. Its website uses CC BY-SA and EUPL for website code.
  These examples do not establish a universal Text+ licence requirement. [B5]
- **NFDI4Memory:** RADAR4Memory offers FAIR publication and preservation of historical
  data. Its service description does not prescribe a universal code or data licence.
  Use its research-data support when selecting a history repository. [B6]
- **EU:** EUPL-1.2 is an approved copyleft option with multilingual authoritative texts,
  patent provisions, network distribution and an outbound compatibility mechanism.
  It is not required merely because a project is publicly funded in Europe. [L6]

**ESWC 2026 Resources Track:** covers datasets, annotated corpora, ontologies, vocabularies, services and
software frameworks. Review criteria include a persistent URI, a preferably open licence, documentation,
findability and maintenance. The call asks for resource type, licence, DOI and URL after the abstract, and
accessible evaluation materials and code during review. It does not select MIT or Apache. [C1]

**ISWC 2026 Resources Track:** includes software, datasets, ontologies and educational resources. A persistent
URI and a licence specification are explicitly mandatory. Documentation, tutorials and human- and
machine-readable descriptions are review criteria. Access is expected during and after review. Exceptionally,
reviewers may receive anonymous access with reasons why a resource cannot be public. A DOI is one permitted
persistent identifier; PURL and w3id are also named. [C2]

These are the 2026 calls checked for this report. Their submission deadlines have passed. Recheck the intended
future edition. The paper's publication licence and the resource's licence are separate. An accepted paper
does not clear input-data rights.

## Licence choices and compatibility

| Code licence | Main trade-off |
| --- | --- |
| MIT | Short and permissive. Keep copyright and permission notices. No express patent grant comparable to Apache's. Allows closed derivatives. [L1] |
| Apache-2.0 | Permissive, with contributor patent grant and patent-litigation termination. Include licence, retained notices, modification notices and any applicable NOTICE information. More administrative text than MIT. [L2] |
| BSD-2-Clause / BSD-3-Clause | Permissive notice preservation. The third clause forbids endorsement using contributor names without permission. Specify the exact variant; “BSD” is ambiguous. No equivalent express patent grant. [L3] |
| GPL-3.0 | Strong copyleft for conveyed covered/combined works. Recipients receive corresponding source and GPL freedoms. Private modifications and ordinary network use alone do not generally require source publication. Can deter integrations requiring permissive distribution. [L4] |
| AGPL-3.0 | Adds a source offer to remote users interacting with a modified covered program. Appropriate if reciprocal sharing of hosted modifications matters. It does not automatically cover every independent service in a deployment. [L5] |
| EUPL-1.2 | European copyleft with network-use provisions and listed compatible outbound licences. Official language versions and jurisdiction rules may suit institutional policy. Compatibility is conditional, not a general right to relicense everything. [L6] |

MIT, BSD-2-Clause and BSD-3-Clause code can normally enter an Apache-2.0 project with their notices preserved.
Apache-2.0 code can enter a GPLv3 combined work; the reverse does not allow GPL code to become Apache-only.
Apache-2.0 is incompatible with GPL-2.0-only without a suitable exception. “Or later” grants and dual
licensing can change the available route. GPLv3 and AGPLv3 have specific combination provisions; AGPL network
obligations still matter for the combination. EUPL's compatibility list and conditions need a separate check.
[L2], [L4], [L5], [L6], [L7]

MPL-2.0 uses file-level copyleft. Separate project files can use Apache-2.0 while distributed MPL files and
changes retain MPL obligations. Provide the required source access and notices when distributing covered
executable forms. This matters for Lightning CSS and pathspec below. Choosing DOMPurify's Apache alternative
avoids its MPL route. [L8]

CC BY 4.0 and CC0 fit ontologies, shapes and data. CC BY requires attribution, a licence reference and change
indication when sharing. CC0 waives relevant rights as far as legally possible and supplies a fallback
licence. German non-waivable rights can remain. CC0 has no enforceable attribution condition; scholarly
citation remains good practice. Neither grants rights in someone else's material. [L9], [L10]

In the EU, original database structure and substantial investment in a database can have different protection.
Individual facts may lack copyright while substantial extraction or repeated systematic extraction can still
engage database rights. CC BY **4.0** covers applicable sui generis database rights. CC0 addresses copyright
and database rights too. Identify who can grant both. [L9], [L10], [R2]

Keep artifact licences explicit. An Apache app may process a CC BY corpus without relicensing that corpus. A
CC BY ontology cannot simply lose its attribution because it is packaged with Apache code. Imported vocabulary
files, generated documentation, copied text and bundled examples may need separate notices. Code embedded in
shapes or course material should have a software licence where appropriate. Avoid NC and ND for intended open
reusable artifacts: they obstruct commercial use or adaptation. Do not add a compulsory paper-citation clause
to a standard software licence.

## Rights specific to DMW

### Employment, contributors and the copied frontend

Under UrhG §69b, the employer normally exercises the economic rights in software an employee creates as part
of duties or instructions, unless agreed otherwise. The author remains the author. The rule also applies
correspondingly to service relationships. An employed student assistant can fall within it. Being a student,
having grant support or submitting a thesis does not itself transfer software rights. University research
freedom, employment duties, outside work and individual contracts need institution-specific assessment. Other
works, such as prose and ontologies, need their own analysis; §69b is a software rule. [R1]

The legal or technology-transfer office must establish the rights chain and who can sign the public release.
It should check employment and student agreements, partner agreements, publication authority, patent interests
and the institution's software policy. Do not infer that the principal investigator owns all project code, or
that DFG funding makes it public domain. The DFG itself calls for early rights clarification. [D5], [B1], [B2]

For CO-1, trace copied frontend files from `legacy/dmw/datamodel-workflow/frontend/` into v2. Record the
origin, applicable terms and author/employer permissions in a restricted institutional rights register. Obtain
permission from the actual rights holders where it is missing. Academic credit and team publication agreement
are separate from economic licensing authority. A teammate's approval may not substitute for employer
permission, and vice versa. No licence file means no safe assumption of general reuse permission. Do the same
for every HisQu component. GTA's MIT classifier is evidence of intent, not a complete rights audit.

### RG Online and RG-derived datasets

The **Deutsches Historisches Institut in Rom (DHI Rome)** publishes the Repertorium Germanicum. DHI's HisQu
project description identifies RG as its example dataset and describes semantic modelling of its digitised
material. DHI Rome belongs to the Max Weber Stiftung. Do not confuse RG with Repertorium Academicum
Germanicum. [R3]

**Current terms check:** the live RG Online imprint identifies DHI Rome and the DENQ software. The help page
explains searching, a reading list and printing entries. Neither page states an open licence or grants bulk
redistribution, derivative-dataset publication or sublicensing. The site's root currently returns an Apache
installation test page. The functional application is under `/denqRG/index.htm`. Its imprint link was followed
from the application's header, rather than guessed. [R4]

**Conclusion: open redistribution permission was not established.** Free online access and printing are not a
blanket open-data grant. Do not publish RG_data, extracted regests, substantial transformed graphs or
RG-derived indexes under CC0/CC BY on that basis. Medieval facts and source texts can be old while modern
editorial work and database investment remain protected. Parsing or embedding does not itself clear those
rights. [R2], [R4]

The university's legal office must obtain confirmation from DHI Rome/Max Weber Stiftung of the rights holder
and applicable agreements. The permission must cover extraction, transformation, bulk publication,
embeddings/indexes, commercial reuse and downstream licensing under the proposed licence. Check
volume-specific publishing rights too. Until then, release cleared converter code separately, with fictional
demonstration input. Public project descriptions are not a substitute for that permission.

### Annual reports and EUR-Lex

Corporate annual-report PDFs can contain protected text, photographs and graphics. Mandatory publication or
free downloading does not by itself permit public corpus redistribution. German research text-and-data-mining
rules can allow research copies under conditions; they do not give a general right to publish the full corpus.
Release cleared extraction code, provenance links and suitable derived facts instead. The legal office must
check each source's terms and any quoted or reproduced content. Do not assume embeddings are automatically
unrestricted. [R5]

EUR-Lex's current notice is more explicit. Legal documents may generally be reused commercially or
non-commercially unless stated otherwise. EU-owned editorial content, legislation summaries and consolidated
texts use CC BY 4.0. EUR-Lex metadata uses CC0. Special conditions can apply, including to International
Accounting Standards and third-party works. Retain source identifiers and change notices. Check the individual
document rather than labelling all EUR-Lex content identically. [R6]

### MongoDB, mongot and selected Python libraries

MongoDB Community Server uses SSPL for releases from 2018-10-16. The current mongot source is also SSPL;
MongoDB announced its source release on 2026-01-15. SSPL is source-available, not OSI-approved open source. Do
not label these dependencies Apache or imply the entire deployed stack uses an OSI licence. [R7], [R8]

MongoDB's FAQ distinguishes an application using MongoDB as its database from offering MongoDB functionality
to third parties as a service. It says the former SaaS case does not trigger section 13 copyleft. Providing
the database service can require all Service Source Code, including supporting management and hosting
software, under SSPL. The test is about functionality, not merely whether the service charges money. [R7]

**Application to DMW:** running separate MongoDB/mongot dependencies does not by itself force DMW code to use
SSPL. Keep that deployment distinction documented. The university's legal office must confirm the boundary if
DMW exposes general database/search services, particularly through MongoDBAPI. Applying MongoDB's SaaS
explanation to mongot is an interpretation of the shared licence, not a separate vendor exemption.
Distribution of server binaries, modified versions or container images creates additional compliance work even
when the service trigger is absent. A commercial licence is another route. [R7], [R8]

pyoxigraph's upstream licensing is **MIT OR Apache-2.0**, matching local metadata for 0.5.12. pdfplumber is
**MIT**, matching the installed 0.11.10 classifier and upstream licence. They do not themselves impose
GPL/AGPL on DMW. Native bundled components still require their own notice review. Local metadata reports
rdflib as BSD-3-Clause and pySHACL as Apache-2.0. markitdown was not present in the five inspected locks;
inventory it and its optional dependencies if introduced. [R9]

## Dependency inventory

Run from v2: `python scripts/licence_inventory.py` for every dependency row, or add `--json` for structured
output. The script writes only to stdout. It makes no network requests, installs nothing and imports no
dependency code. It reads lock metadata and exact-name/version installed distribution metadata, including
local virtual environments and the invoking interpreter's installed metadata. It never emits author/contact
fields or raw licence prose. Unrecognised expressions remain UNKNOWN. Generic BSD classifiers do not establish
the clause count. This conservative normalisation can report a licence as unknown even when local licence text
could settle it manually.

Snapshot on 2026-10-20: **944 lock entries; 658 distinct ecosystem/name/version/licence records**. Root
projects are excluded from their own locks. Repeated packages across locks are counted separately in the first
column. Dev, optional and platform variants are included. These totals are not the number of packages shipped
to production.

| Licence expression | Lock entries | Distinct records |
| --- | ---: | ---: |
| MIT | 702 | 515 |
| Apache-2.0 | 58 | 36 |
| BSD-3-Clause | 43 | 21 |
| ISC | 40 | 31 |
| MPL-2.0 | 27 | 13 |
| UNKNOWN | 25 | 17 |
| BSD-2-Clause | 19 | 11 |
| PSF-2.0 | 5 | 2 |
| Apache-2.0 OR BSD-2-Clause | 3 | 1 |
| Apache-2.0 OR BSD-3-Clause | 3 | 1 |
| MIT OR Apache-2.0 | 3 | 1 |
| MIT-0 | 3 | 1 |
| W3C-20150513 | 3 | 1 |
| BlueOak-1.0.0 | 2 | 1 |
| MIT-CMU | 2 | 1 |
| Python-2.0 | 2 | 1 |
| (MIT OR CC0-1.0) | 1 | 1 |
| (MPL-2.0 OR Apache-2.0) | 1 | 1 |
| CC-BY-4.0 | 1 | 1 |
| Unlicense | 1 | 1 |

Coverage: connector 310 entries; frontend 455; server 57; annual-reports tool 55; text-corpus tool 67.
`tools/rg` has no independent lock and uses the server environment. No required lock was missing. The working
tree changed during research; these are the final-run counts. Installed metadata from all three Python
project environments was available in the final run. Exact-version matches elsewhere locally are also used.

### Copyleft and unknowns to resolve

- **MPL-2.0:** `lightningcss` 1.33.0 plus its 11 platform packages occur in both npm
  locks (24 entries). `pathspec` 1.1.1 occurs in all three Python locks (3 entries).
  Preserve covered-file source and notices when distributed. Check the shipped build
  tools and binaries. These do not automatically force DMW's own files under MPL. [L8]
- **Dual licence:** frontend `dompurify` 3.4.15 offers MPL-2.0 OR Apache-2.0.
  Document choosing Apache-2.0. Do not count the expression as unconditional copyleft.
- **GPL exception:** `pygit2` 1.20.1 is UNKNOWN in the automatic inventory because its
  metadata says GPLv2 with a linking exception, not a recognised SPDX expression.
  Manual reading of installed `pygit2-1.20.1.dist-info/licenses/COPYING` confirms
  GPLv2 terms and permission to link compiled library combinations. The exception
  does not erase duties for the library itself or its modifications. Review the
  precise release and libgit2/native dependencies before shipping; do not treat it
  as unexcepted GPL-2.0-only, or as permissive code that can be relicensed Apache.
- **SDK terms:** `@anthropic-ai/claude-agent-sdk` 0.3.300 and eight platform packages
  are UNKNOWN (nine distinct npm records). The installed main package says
  `SEE LICENSE IN README.md`; its README points to commercial terms. This is not
  evidence of an OSI licence. Institutional review must establish redistribution
  rights. Otherwise replace or exclude the affected distribution. Optional packaging
  alone does not settle the terms.
- **Other UNKNOWN Python records:** `cobble` 0.1.4; `colorama` 0.4.6; `dmw` 0.1.0;
  `google-re2` 1.1.20251105; `httpx2-jsfetch` 1.0; `pypdfium2` 5.14.0;
  `reportlab` 4.5.1. Along with pygit2 these are eight distinct Python records and
  sixteen lock occurrences. `dmw` is first-party code pulled into the annual-reports
  and text-corpus locks. httpx2-jsfetch lacks exact-version local metadata. Several others have only
  generic BSD information. pypdfium2 declares multiple licences and dependency
  licences; review its PDFium/native bundle rather than inventing an OR expression.

**Compatibility result:** no confirmed unavoidable incompatibility with Apache-2.0 for DMW's own code was
established. This is **not release clearance**. MPL duties, pygit2's exception, SDK redistribution terms and
all unknowns remain to be resolved. Third-party components retain their own licences. The Python/native and
npm bundles must be checked beyond package-level metadata. SSPL services, other repositories, embedding
models, fonts, icons, input corpora and generated indexes are outside this lock inventory. The missing GTA
licence remains a separate rights issue.

## Contributions, citation and preservation

Use a clear inbound-equals-outbound contribution policy, with **DCO 1.1** certification for future
contributions. A DCO certifies the contributor's right to submit under the stated licence. It does not
transfer ownership or retrospectively clear existing code. Commit sign-off records can include
identity/contact information; the institution must agree the public attribution and record-handling process
before adoption. [P1]

A **CLA** can grant explicit copyright and patent permissions and can support later dual licensing. It creates
more administration and can discourage contributors if too broad. Use one only where the institution needs
those extra rights. A DCO is the simpler starting proposal. Employer authority and rights in past
contributions still need confirmation under either approach. Apache section 5 also governs intentionally
submitted contributions unless stated otherwise. [P1], [P2], [L2]

Use **REUSE** per-file information: `SPDX-License-Identifier` plus accurate `SPDX-FileCopyrightText`, licence
texts in `LICENSES/`, and `.license` sidecars or `REUSE.toml` for files without comments. Do not replace
upstream notices with a guessed institutional owner. A root LICENSE alone does not describe a mixed code/data
repo. Run `reuse lint` as part of the eventual release checks. [P3]

Add **CITATION.cff** for human-readable, machine-readable citation information and **codemeta.json** for
software discovery metadata. Include the version, source URL, licence, release identifier and related paper
identifier. Agree public credit with the institution; this research file deliberately contains no contributor
identities. Neither metadata file grants missing rights. [P4], [P5]

Archive versioned releases in **Zenodo** for a DOI. Cite the specific version used in each paper; a concept
DOI serves the evolving software as a whole. Also archive source with **Software Heritage** and record the
release/commit SWHID. A DOI identifies a deposited research object; a SWHID identifies source content. GitHub
alone is not the archiving plan. Deposit ontologies and cleared data separately with their own licences,
provenance and identifiers. Preserve stable ontology namespace/version IRIs too. [P6], [P7], [D3]

## Checklist before going public

- [ ] Legal/technology-transfer office confirms the employing institutions, authority
  to license, partner rights, patent checks and applicable DFG award conditions.
- [ ] Clear CO-1 and all other v1/component contributions. Keep a restricted rights
  register. Resolve GTA's MIT intent with its authorised rights holder.
- [ ] Obtain written RG rights confirmation. Separate code, data, weights, indexes,
  source PDFs and model/provider terms. Publish only the cleared subsets.
- [ ] Choose an approved licence per repository and artifact kind. Add actual LICENSE
  files, any required NOTICE files and matching package metadata. Describe exceptions.
- [ ] Add REUSE headers/sidecars and `LICENSES/` texts. Preserve third-party notices.
- [ ] Re-run the inventory on the final locks. Resolve every unknown. Review native
  bundles and actual distributed artifacts. Document MPL and GPL-exception compliance.
- [ ] Adopt contribution terms (DCO, or an institution-approved CLA where needed).
  Obtain permissions for past work separately.
- [ ] Add README, installation steps, examples, limitations, maintenance contact at
  organisation level, CITATION.cff and codemeta.json.
- [ ] Have authorised maintainers check full Git history, branches, tags, release
  archives and fixtures for secrets and personal data. Do not print discovered values.
  Agree any remediation before publication. This research did not scan such content.
- [ ] Tag releases. Deposit cleared code/data/ontologies with version DOIs. Archive
  source with Software Heritage. Test downloads and persistent links without sign-in.
- [ ] Include the resource licence, persistent identifier and access statement in the
  intended conference submission. Recheck that edition's call and award reporting.

## Questions for Johannes

1. Which institutions employ the contributors, and which legal or technology-transfer
   office can authorise licensing, including student and thesis contributions?
2. Which DFG programme, award conditions and HisQu partner agreements apply? Do they
   already specify publication, rights ownership or licence choices?
3. Can the institution confirm the rights chain and permissions for v1/CO-1 and all
   components, including GTA's intended MIT release?
4. Is there a written agreement with DHI Rome/Max Weber Stiftung covering RG extraction,
   derived datasets, embeddings/indexes and downstream open licensing?
5. Is unrestricted reuse the priority, or must hosted modifications be shared back?
   Will DMW expose general MongoDB/search functionality as a service?

## Primary sources

All URLs were accessed or attempted on **2026-10-20**. “Undated” means no reliable publication date was
established. Dates of licence versions are not page-update dates. Organisations are named instead of
individual authors. Local evidence is identified by file and installed version above. These sources do not
establish DMW's private contracts or institutional approval.

- **D1 — DFG**, *Code of Conduct: Guidelines for Safeguarding Good Research Practice*, effective 2019-08-01; current explanatory page, undated. [Source][D1].
- **D2 — DFG Research Integrity portal**, *Making research results accessible on the internet free of charge*, Guideline 13 and explanation; Code 2019, commentary undated. [Source][D2].
- **D3 — DFG Research Integrity portal**, *Entwicklung von Forschungssoftware und deren Archivierung*, Guideline 17, explanation and software commentary; Code 2019, commentary undated. [Source][D3].
- **D4 — DFG**, *Leitende Prinzipien der DFG bei der Entwicklung von Forschungssoftware*, current page, undated; research-software guidance also published in 2024. [Principles][D4]; [2024 publication](https://doi.org/10.5281/zenodo.13919790).
- **D5 — DFG**, *Hinweise für die Antragstellung: Die (Weiter-)Entwicklung von Forschungssoftware im Rahmen der Projektförderung*, current page, undated. [Source][D5].
- **D6 — DFG**, *Guidelines on the Handling of Research Data*, adopted 2015-09-30; and *Handling of Research Data*, current page, undated. [Guidelines][D6]; [current requirements](https://www.dfg.de/en/basics-topics/digital-topics/research-data).
- **D7 — DFG**, *FAQ: Funding Programme “Information Infrastructures for Research Data”*, current page, undated. [Source][D7].
- **D8 — DFG**, *Open Access*, current page, undated. [Source][D8].
- **D9 — Allianz der Wissenschaftsorganisationen**, *Appell zur Nutzung offener Lizenzen in der Wissenschaft*, 2014-11-20. [Publication DOI][D9]; [Allianz publication list](https://www.allianzschwerpunkt-digitalitaet.de/publikationen-positionen/). The list was readable; DOI/archive retrieval failed. The CC BY/CC0 recommendation is also recorded by a research institution in [BBAW, *Lizenzierung von Forschungsdaten*, undated](https://forschungsdatenmanagement.bbaw.de/de/lizenzen).
- **B1 — Helmholtz Open Science Office**, *Muster-Richtlinie Nachhaltige Forschungssoftware an den Helmholtz-Zentren*, 2019-11-21. [Source][B1].
- **B2 — DLR**, *Nutzung von Open-Source-Software im DLR*, 2022; *DLR Software Engineering Guidelines*, current English page, undated. [Brochure][B2]; [guidelines](https://rse.dlr.de/guidelines/00_dlr-se-guidelines_en.html).
- **B3 — Max Planck Digital Library**, *MPDL License*, last edited 2009-01-08. [Source][B3].
- **B4 — NFDI4Culture**, *Leitfaden für die nachhaltige Entwicklung und Nutzung von Forschungssoftware*, undated; *Data integration into the Culture Knowledge Graph — Frequently asked questions*, undated. [Guide][B4]; [metadata terms](https://docs.nfdi4culture.de/ta5-research-data-culture-knowledge-graph/en/faq).
- **B5 — Text+**, *RDMO catalogue questionnaire*, 2024-10-23; *The Text+ Catalogue*, current, undated. [Questionnaire][B5]; [catalogue](https://registry.text-plus.org/default/landing?lang=en); [website terms](https://text-plus.org/categories/).
- **B6 — NFDI4Memory**, *RADAR4Memory*, current service description, undated. [Source][B6].
- **C1 — ESWC**, *Call for Papers: Resources Track*, 2026 edition, publication date unstated. [Source][C1].
- **C2 — ISWC**, *Call for Resource Track Papers*, 2026 edition, publication date unstated. Read in the rendered official site because it requires JavaScript. [Source][C2].
- **L1 — Open Source Initiative**, *The MIT License*, licence date unspecified. [Text][L1].
- **L2 — Apache Software Foundation**, *Apache License, Version 2.0*, January 2004. [Text][L2].
- **L3 — Open Source Initiative**, *The 3-Clause BSD License*, date unspecified. [Text][L3].
- **L4 — Free Software Foundation**, *GNU General Public License version 3*, 2007-06-29; official licence text reproduced by OSI. [Text][L4].
- **L5 — Free Software Foundation**, *GNU Affero General Public License version 3*, 2007-11-19; official licence text reproduced by OSI. [Text][L5].
- **L6 — European Commission**, *European Union Public Licence, Version 1.2*, 2017-05-19; *How to use the EUPL* and *FAQs*, current, undated. [Guidance][L6]; [licence entry](https://interoperable-europe.ec.europa.eu/licence/european-union-public-licence-version-12-eupl); [FAQ](https://interoperable-europe.ec.europa.eu/collection/eupl/faqs).
- **L7 — Apache Software Foundation**, *Apache License v2.0 and GPL Compatibility*, undated. [Source][L7].
- **L8 — Mozilla**, *MPL 2.0 FAQ*, undated. [Source][L8].
- **L9 — Creative Commons**, *Attribution 4.0 International — Legal Code*, version 4.0, 2013-11-25; *Data*, undated. [Text][L9]; [database explanation](https://wiki.creativecommons.org/wiki/data).
- **L10 — Creative Commons**, *CC0 1.0 Universal — Legal Code*, 2009. [Text][L10].
- **R1 — German federal justice administration**, *Urheberrechtsgesetz §69b — Urheber in Arbeits- und Dienstverhältnissen* and *§43*, current consolidated law, undated. [§69b][R1]; [§43](https://www.gesetze-im-internet.de/urhg/__43.html).
- **R2 — German federal justice administration**, *Urheberrechtsgesetz §87b — Rechte des Datenbankherstellers*, current consolidated law, undated. [Text][R2].
- **R3 — DHI Rome**, *Forschungsdateninfrastruktur Historische Quellen (HisQu)*, undated; **Max Weber Stiftung**, *Deutsches Historisches Institut Rom*, undated. [HisQu][R3]; [institution](https://www.maxweberstiftung.de/dhi-rom.html).
- **R4 — DHI Rome / RG Online**, *Impressum* and *Hilfe*, undated live pages. [Imprint][R4]; [help](https://rg-online.dhi-roma.it/denqRG/index.php?view=doc_hilfe_layout); [application](https://rg-online.dhi-roma.it/denqRG/index.htm); [root test page](https://rg-online.dhi-roma.it/).
- **R5 — German federal justice administration**, *Urheberrechtsgesetz §60d — Text und Data Mining für Zwecke der wissenschaftlichen Forschung*, current law, undated. [Text][R5].
- **R6 — Publications Office of the European Union**, *EUR-Lex Legal notice*, current copyright notice 1998–2026, substantive update date unspecified. Read in the rendered official site. [Notice][R6]; **European Commission**, *Decision 2011/833/EU on the reuse of Commission documents*, 2011-12-12, [decision](https://eur-lex.europa.eu/eli/dec/2011/833/oj).
- **R7 — MongoDB**, *Server Side Public License FAQ*, current, undated; *Server Side Public License*, version 1, 2018. [FAQ][R7]; [text](https://www.mongodb.com/legal/licensing/server-side-public-license).
- **R8 — MongoDB**, *Now Source Available: The Engine Powering MongoDB Search*, 2026-01-15; *mongot LICENSE*, current branch, undated. [Announcement][R8]; [licence](https://github.com/mongodb/mongot/blob/main/LICENSE).
- **R9 — Oxigraph project**, *pyoxigraph project metadata* and *LICENSE-MIT*, current branch, undated; **pdfplumber project**, *LICENSE.txt*, stable branch, undated. [pyoxigraph metadata][R9]; [MIT text](https://github.com/oxigraph/oxigraph/blob/main/LICENSE-MIT); [pdfplumber text](https://github.com/jsvine/pdfplumber/blob/stable/LICENSE.txt).
- **P1 — Developer Certificate of Origin project**, *Developer Certificate of Origin 1.1*, 2004/2006. [Text][P1].
- **P2 — Apache Software Foundation**, *ASF Contributor Agreements*, undated. [Source][P2].
- **P3 — Free Software Foundation Europe / REUSE**, *REUSE Specification 3.3*, 2024-11-14. [Specification][P3].
- **P4 — Citation File Format project**, *Citation File Format*, current documentation, undated. [Source][P4].
- **P5 — CodeMeta project**, *The CodeMeta Project*, current documentation, undated. [Source][P5].
- **P6 — Zenodo**, *GitHub and Software*, current documentation, undated. [Source][P6].
- **P7 — Software Heritage**, *How to archive and reference your code*, current guidance, undated. [Source][P7].

[D1]: https://www.dfg.de/en/basics-topics/basics-and-principles-of-funding/good-research-practice/code-of-conduct
[D2]: https://www.wissenschaftliche-integritaet.de/en/gl-13-free-of-charge-395196
[D3]: https://www.wissenschaftliche-integritaet.de/de/ll-17-entw-forschungssoftware-390428
[D4]: https://www.dfg.de/de/grundlagen-themen/digitale-themen/forschungssoftware/prinzipien
[D5]: https://www.dfg.de/de/grundlagen-themen/digitale-themen/forschungssoftware/antragstellung
[D6]: https://www.dfg.de/resource/blob/172098/guidelines-research-data.pdf
[D7]: https://www.dfg.de/en/research-funding/proposal-funding-process/faq/lis-information-infrastructures-research-data
[D8]: https://www.dfg.de/en/basics-topics/digital-topics/open-access
[D9]: https://doi.org/10.2312/allianzoa.008
[B1]: https://os.helmholtz.de/open-research-software/muster-richtlinie/
[B2]: https://www.dlr.de/de/sc/medien/publikationen/opensource-software_dlr_2022.pdf/@@download/file
[B3]: https://colab.mpdl.mpg.de/mediawiki/MPDL_License
[B4]: https://docs.nfdi4culture.de/ta3-sustainable-research-software
[B5]: https://text-plus.org/en/themen-dokumentation/files/2024-10-23_Textplus_RDMO-Katalog_Formular_en.pdf
[B6]: https://4memory.de/dienste-ressourcen/dienstportfolio/detail/radar4memory/
[C1]: https://2026.eswc-conferences.org/calls/papers-resource-track/
[C2]: https://iswc2026.semanticweb.org/#/calls/resource
[L1]: https://opensource.org/license/mit
[L2]: https://www.apache.org/licenses/LICENSE-2.0
[L3]: https://opensource.org/license/bsd-3-clause
[L4]: https://opensource.org/license/gpl-3.0
[L5]: https://opensource.org/license/agpl-3.0
[L6]: https://interoperable-europe.ec.europa.eu/collection/eupl/how-use-eupl
[L7]: https://www.apache.org/licenses/GPL-compatibility.html
[L8]: https://www.mozilla.org/en-US/MPL/2.0/FAQ/
[L9]: https://creativecommons.org/licenses/by/4.0/legalcode.en
[L10]: https://creativecommons.org/publicdomain/zero/1.0/legalcode.en
[R1]: https://www.gesetze-im-internet.de/urhg/__69b.html
[R2]: https://www.gesetze-im-internet.de/urhg/__87b.html
[R3]: https://dhi-roma.it/index.php?L=11&cHash=eafb6e9cf218cb5ffd1c918460f7fe1e&id=digital_humanities_singleview0&tx_ttnews%5Bday%5D=01&tx_ttnews%5Bmonth%5D=01&tx_ttnews%5Btt_news%5D=4680&tx_ttnews%5Byear%5D=1970
[R4]: https://rg-online.dhi-roma.it/denqRG/index.php?view=doc_impressum_layout
[R5]: https://www.gesetze-im-internet.de/urhg/__60d.html
[R6]: https://eur-lex.europa.eu/content/legal-notice/legal-notice.html
[R7]: https://www.mongodb.com/legal/licensing/server-side-public-license/faq
[R8]: https://www.mongodb.com/products/updates/now-source-available-the-engine-powering-mongodb-search/
[R9]: https://github.com/oxigraph/oxigraph/blob/main/python/pyproject.toml
[P1]: https://developercertificate.org/
[P2]: https://www.apache.org/licenses/contributor-agreements.html
[P3]: https://reuse.software/spec-3.3/
[P4]: https://citation-file-format.github.io/
[P5]: https://codemeta.github.io/
[P6]: https://help.zenodo.org/docs/github/
[P7]: https://www.softwareheritage.org/how-to-archive-reference-code/
