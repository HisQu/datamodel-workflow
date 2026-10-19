# DMW research sources and notes

This folder keeps supplied research reports, verified authored literature/claim audits, a curated source catalog and source notes. Source claims are evidence to check; they do not decide DMW requirements or architecture.

## Layout

```text
research/
  README.md                 workflow and reading conventions
  papers.toml               curated [[paper]] entries, also documents/software
  meta/<key>.json           curated metadata with separate discovery provenance
  wiki/papers/<area>/       source notes; existing locations are preserved
  wiki/Papers by area.md    generated area index
  2026-10-20-gpt6-pro/      supplied reports; keep originals unchanged
  2026-10-20-gemini/        public report captures and source/topic map
  literature/              verified authored literature/claim audits
  literature/gemini/       five completed supplementary audits
  wiki/research/           ten report notes with audit/source provenance
  tools/                    adapted OWL-RS retrieval and note tools
  corpus/<area>/           ignored PDFs and extracted text
  corpus/gemini-rpc/       ignored public-share payloads and retrieval status
```

`2026-10-20` is a supplied source label. Capture and verification metadata use the actual date; the five Gemini captures were fetched on 2026-10-19 UTC. See the [capture map and limitations](2026-10-20-gemini/README.md).

The full corpus has **492 LIT IDs, 488 canonical catalog/metadata/source-note records and 98 distinct identified primary research-paper components**, plus two separately recorded theses. Original scope: 135 IDs/records and 32 paper components. The five Gemini audits add 357 IDs but 353 canonical records after four exact page merges. Canonical identity states are 474 verified and 14 unresolved/provisional. Reading status is 473 skimmed and 15 unread; zero read/studied. This integration imported completed evidence scopes without primary-source reading or fresh network verification. See the [wiki index](wiki/00%20Index.md), [complete alias map](wiki/LIT%20aliases.md), [paper component identities](wiki/Primary%20paper%20components.md) and [validation](wiki/Corpus%20validation.md).

The five Gemini citation maps cover all **346 raw numbered citation IDs**. Their 1,908-share-data-URL inventory also includes UI assets, favicons, discovery and visualization URLs; it is not a cited-primary-literature count. Each report note preserves its audit's citation denominator, unavailable supplied routes and unresolved identities. Source bundles and independent report-claim bundles are counted separately. All original reports, Gemini captured bodies, original paper files and eleven completed audit files remain unchanged by this corpus integration.

## Catalog and provenance

The catalog keeps the OWL-RS `[[paper]]` shape: `key`, `area`, `title`, optional `year`, `pdf` and other bibliographic fields. Documents and software use the same entries with `source_type`. Optional `lit_ids`, `authors`, `venue`, `version`, `source_urls`, `verified_urls`, `checked_date` and verification fields remain curated. Reuse existing keys and LIT IDs. Retrieval never assigns new LIT IDs.

`fetch.py`, `fetch_s2.py`, `fetch_gemini.py` and `notes.py` were adapted from the corresponding read-only files in `OWL-RS/literature/tools/`. Each has an origin comment. The original tools and shared source files were not changed.

The fetchers preserve existing metadata fields and fill missing fields from the curated TOML entry. Provider responses, candidates, match status, errors and retrieval outcomes go under `enrichment.<provider>`, matching the catalog schema. Fuzzy matches remain discovery candidates and never replace title, authors, venue, version, summary, claim checks or reading status. A discovered PDF requires matching DOI, or an exact normalized title and matching year. Curated corrections belong in the catalog/metadata, not in a provider response.

The original 135 `support`, claim and reading fields retain their original attributions. Supplementary claims are explicit `report_attributions` with exact audit entries and citation/claim-ledger rows. New IDs for an exact page can share one canonical key; distinct source revisions and multi-page clusters remain separate. A component's DOI/arXiv base identity can group paper revisions for counting without merging their source records. `verified_urls` is limited to URLs the completed audits actually opened successfully; blocked cited routes stay in `source_urls` and the access ledger. Missing identity, date, author or URL remains unknown.

## Commands

Use Python 3.11 or later. Run these commands from `v2/docs/research`:

```powershell
python tools/fetch.py KEY                 # metadata discovery for one source
python tools/fetch.py                     # metadata discovery for all entries, no PDFs
python tools/fetch_s2.py KEY               # Semantic Scholar fallback discovery
python tools/fetch.py KEY --download      # optional one-key OA PDF retrieval
python tools/fetch_s2.py KEY --download   # optional one-key OA fallback
python tools/notes.py                     # marked headers/new notes and area index
python -B tools/offline_checks.py         # sanitized checks; no network
```

`KEY` is an existing catalog key. `--download` requires exactly one key; bulk PDF downloads are disabled. Documents and software are metadata-only unless an OA PDF is declared. A source page without a PDF stays metadata-only.

PDF candidates come from exact-identity OpenAlex locations explicitly marked `is_oa`, Semantic Scholar's `openAccessPdf`, exact-title arXiv discovery, known OA repositories, curated `oa_url` PDF links, or a curated `pdf` declaration with `pdf_is_oa = true`. A curated arXiv `oa_url` becomes a PDF URL with its version suffix preserved. Other HTML `oa_url` pages stay metadata-only. An arbitrary publisher URL does not prove OA. There is no institutional access fallback, constructed publisher DOI URL, cookie jar, local-file import or external local-path default. Requests send no owner identity, email or API contact parameter. HTTPS requests have two attempts, 20-second socket timeouts and a 64 MiB response limit; candidate lists are capped at eight. Failures are recorded in discovery events.

A PDF must start with `%PDF-`, exceed 20,000 bytes and contain an end marker near its end. HTML/sign-in responses and truncated files are rejected. `pdftotext`, when installed, extracts text beside a PDF with a 30-second process limit; its outcome is recorded. Metadata uses `local_pdf` and `fulltext` for local copies; a curated `pdf` URL alone is not a local copy or proof of reading.

## Notes and honest reading status

`notes.py` creates missing notes with `status: unread`, an empty `read` scope and existing LIT IDs. It refreshes only one well-formed `<!-- meta --> ... <!-- /meta -->` block. Front matter, handwritten sections and existing note locations remain unchanged. Missing/multiple metadata markers leave an existing note untouched. Duplicate note keys stop generation for manual resolution. The generated area index is replaced on each run.

The header exposes full citations, recorded summaries, claims, support verdicts, verification, status and read/evidence-scope fields as recorded metadata. It does not infer that an abstract, documentation page or downloaded PDF has been read. Quoted front-matter values from the curated catalog are supported. Reading status is authored in the note:

- `unread`: no source reading recorded; discovery or secondary-source summaries are insufficient.
- `skimmed`: record the exact sections or documentation pages inspected.
- `read`: name the source version and sections actually read; identify abstract-only or documentation-only scope explicitly.
- `studied`: named sections read and the relevant claims or numbers checked against primary evidence.

Keep source verification, claim verification and reading scope separate. A correct bibliographic match does not confirm a claim. A downloaded full text does not change reading status. A documentation review never establishes paper-fulltext reading.

New notes include DMW sections for the read record, claims and primary-source checks, numbers and setup, techniques, relevance to DMW, comparison and open questions. Use `[[key]]` links to source notes and existing LIT IDs for claim references. Preserve authored claims when refreshing metadata.

## Claim audit and tracked files

For each relied-on claim, record the report passage, source key/LIT ID, exact primary-source section or table, checked version/date, read scope and outcome: supported, qualified, contradicted or not checked. Numerical claims also need hardware, dataset, software/version, workload and limits. Keep proposals separate from observed evidence. Do not promote a report assertion into a verified design fact.

Track original captured Markdown, tools, TOML, JSON metadata, wiki notes and indices. `.gitignore` excludes `corpus/`, PDFs, extracted fulltexts, Python caches and raw RPC payloads/logs. Extracted `.txt` belongs under `corpus/`; elsewhere use a `.fulltext.txt` suffix. Review explicit paths with `git status --short` and `git check-ignore` before staging. Never force-add downloads or raw payloads. These tools do not stage files or make commits.

## Checks performed

On 2026-10-19, all five tools passed syntax checks and the sanitized offline fixtures. The fixtures cover multiline RPC frames, Google citation URLs, rejection of incomplete reports, PDF signatures and end markers, OA-only candidates, pinned arXiv versions, metadata-only documents/software, preservation of curated review fields and exact handwritten note text, and repeatable note/index generation.

The earlier original-corpus check covered 135 records. Full-corpus validation now covers every key, JSON record, source note, LIT alias, numbered Gemini citation row and wiki/local Markdown link, including copied claim-ledger anchors. Header generation is exercised twice in ignored scratch, checking authored prefixes/bodies, front matter, status and idempotence. See the [validation record](wiki/Corpus%20validation.md) for the completed results and cleanup accounting. No bulk downloads or primary fulltexts were added.
