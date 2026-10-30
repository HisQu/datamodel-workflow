# RG corpus converter

Prepares the Repertorium Germanicum (RG) for import into a DMW v2 server, as one corpus
with one document per petitioner entry (Petentenvita), segmented into its `head` and
`subentry` segments ([overview §1c point 3](../../docs/overview.md#1c-carried-over-from-v1-and-how-dmw-is-built),
FR-CORPUS-1 to 4). Johannes's decision: Q-80 (l) in
[johannes-intent-2026-10-20.md](../../docs/sources/johannes-intent-2026-10-20.md).

It lives in `tools/rg/`, not in `server/`, because it is RG-specific data preparation and
the server must import any corpus without corpus-specific code (FR-CORPUS-1). It talks to
the server only through its import format (content spec D-6, D-7) and its HTTP API; only
the dry run imports server code, to check the output with the server's own functions.

## What it reads

RG_data's patched exporter supplies `rg_json/rg<N>.json`. From the component
clone, run `uv run --no-sync python scripts/rg_XML_to_json.py rg_xml rg_json` first.
The script and `rgdata export json` share the parser, milestone handling and
reviewed known-error corrections. See the [upstream proposal](../../docs/research/rgdata-proposal-2026-10-20.md).

v2 consumes this JSON; XML conversion belongs to HisQu/RG_data (NFR-17).
The generation manifest's XML/JSON digests are checked before cached conversions
are reused, and the complete generation provenance is retained in v2's manifest.

Legacy JSON remains supported. These are the files v1 imported into `RG_raw`:
`legacy/corpus/RG_data/rg_json/rg1.json` … `rg10.json` (read by
`legacy/corpus/RG_data/scripts/json_to_mongo.py`). Each file is one object, RG ID → entry:

```json
{"10100002": {"header": {"text": "…"}, "subentries": {"1": {"text": "…"}}}}
```

RG 10 also lists `entities` (v1's recognised names). They are annotations, not source
text, so they are counted in the manifest and not carried. Unlike v1, nothing is stripped
or deduplicated: texts stay exactly as given.

## What it writes

```text
<output directory>/
  manifest.json            counts, source files and their SHA-256, converter version,
                           and the size and SHA-256 of every output file
  segmentation.json        the dmw-segmentation/1 configuration of the corpus
  documents/rg<N>.jsonl    import input (D-7): {"key", "text", "metadata": {"volume"}}
  segments/rg<N>.jsonl     the source's own split of each document, line by line alike
  findings.jsonl           every anomaly, in source order; nothing is fixed silently
```

- **Key:** the RG ID, such as `10100002`. Re-imports find documents by it.
- **Text:** the head, then each subentry on its own line (`head\nsub 1\nsub 2`). Nothing
  else is added, so every segment's text is exactly the source text.
- **Segmentation:** the `entry` splits at each line break: the first line is the `head`,
  each further line a `subentry`. Segment paths are `head` and `subentry.1`, `subentry.2`…
- **Pre-split input (Q-31):** decided, but the server's import format does not carry
  segments yet. So the source's split is written to `segments/`, and the dry run proves
  the server's segmenter cuts exactly those spans. Once the server accepts segments, these
  files are the input.
- **Deterministic:** sorted keys, `\n` line ends, no times or machine paths. The same
  source and converter version give the same bytes.
- **Findings** have a severity: `error` (content left out, or it would segment
  differently), `warning` (carried as given, but probably damaged, or a segment path
  differs from the source's numbering), `info` (a structural fact). Codes and meanings:
  [`dmw_rg/findings.py`](dmw_rg/findings.py).

## Run

The converter and the upload need Python 3.13 only. The dry run, the tests and the checks
use the server's environment (`uv sync` in `server/` first). From `tools/rg/`:

```sh
# 1. Convert (the output directory must be new or empty; .local/ is git-ignored)
python -m dmw_rg.convert --source-directory ../../../components/RG_data/rg_json \
    --output-directory ../../.local/rg-import

# 2. Dry run against the server's import code: a sample, then everything
uv run --project ../../server python -m dmw_rg.dry_run \
    --conversion-directory ../../.local/rg-import --sample 1000
uv run --project ../../server python -m dmw_rg.dry_run \
    --conversion-directory ../../.local/rg-import \
    --chunk-bytes 16777216 --chunk-documents 10000
```

The dry run reads the server's limits from its configuration (`--server-configuration`
names a local TOML file if yours changes them). Use the same chunk limits as the upload.

## Sample for a seed

The RG project seed (`server/seed/rg`) imports a sample, not all 72,696 entries: the full
import takes about 37 minutes on a Windows PC, because the server syncs every stored
document to disk ([docs/demo/rg/README.md](../../docs/demo/rg/README.md)). The sample is
deterministic: from each of RG 1 to RG 9 it takes 40 entries spread evenly over the volume,
plus every entry a saved example run names. From `tools/rg/`:

```sh
python -m dmw_rg.sample --conversion-directory ../../.local/rg-import \
    --output-file ../../.local/rg-import/sample.jsonl \
    --include-keys-from ../../server/seed/rg/rg-derived/saved-runs \
    [--per-volume 40] [--volume "RG 4" …] [--all]
```

`--all` writes every entry of every volume, for `just seed-rg-full`.

`just seed-rg` and `just seed-rg-full` run `python -m dmw_rg.prepare` with
`server/seed/rg/corpus/source.json`. Preparation checks out that descriptor's full
Git commit in a disposable folder, with LF bytes, then reads its `rg_json`. The supplied
RG_data clone is only a read-only object source: its branch and dirty files are ignored.
No fetch or checkout changes the clone; a missing recorded commit fails locally.
Preparation converts once
into `.local/dmw/rg-import/conversion-<digest of the source files>` and then writes the
sample. The scratch checkout is removed on success or failure. The cache includes the converter
version, source commit and volume digests. `manifest.json` records `source_commit`
(the clone revision; null outside a clone) and the digests of the actual input bytes.

Set `RG_DATA_DIRECTORY` to a clone containing the recorded commit, for example
`$env:RG_DATA_DIRECTORY = (Resolve-Path ..\components\RG_data).Path` from `v2/`.
The new 361-document sample was regenerated locally; do not commit it. The existing
modelling saved run names old text and cannot be imported against this source: see
[the exact affected version](../../docs/research/rg-source-update.md#saved-runs).
Changing a clone does not regenerate saved runs.

## Import into a local stack

1. Start a local stack, for example `docker compose up --build` from the repository root,
   or MongoDB plus `uv run dmw-server` (see [server/README.md](../../server/README.md)).
   Use a database of its own, never a shared or server database.
2. Have an account that may create projects. On a fresh stack, create the first
   administrator: set `accounts.first_administrator_setup_token` (32+ characters) in the
   server's local TOML file, restart, and `POST /api/accounts/first-administrator` with
   `setup_token`, `email`, `password` and `display_name`. Then remove the token again.
3. Upload (the password comes from `DMW_RG_UPLOAD_PASSWORD`, or a prompt):

   ```sh
   python -m dmw_rg.upload --conversion-directory ../../.local/rg-import \
       --server http://127.0.0.1:8000 --email <your account's email>
   ```

   It logs in with a bearer session, creates the project "Repertorium Germanicum" and the
   corpus with `segmentation.json`, and imports each volume through
   `POST /api/corpora/{id}/imports/json-lines?mode=upsert`, in chunks of at most
   16 MiB and 10,000 documents (`--chunk-bytes`, `--chunk-documents`; never above the
   server's `content.maximum_import_bytes` and `maximum_documents_per_import`). Each
   chunk is one corpus version, conditional on the one before (`expected_version`). At
   the end it compares the document count of the last version with the manifest and
   logs out.
4. **Re-runs and updates:** pass `--project-id` and `--corpus-id`. Unchanged documents
   create no new version; changed ones get new blobs only (FR-CORPUS-3). Upserts never
   remove documents. `--single-version` sends everything as one `replace_all` import
   instead (which removes documents missing from the input), if it fits the limits.
5. The script refuses non-loopback servers. `--allow-non-local-server` is for the later
   move to the server, once Johannes decides it (Q-80 (l): "don't replace that just yet").

## Reviewed tool

`reviewed-tool.py` reads the connector's `dmw-local-source-version/1` descriptor and
converts the materialised commit's `rg_json/` directory without network access. It
returns one `corpus_import` documents file with a document count and null segmentation,
plus a text report naming the converter version, source commit, volume counts and
finding counts. Error findings remain available for curator review and do not stop
the output; an unreadable source stops the tool.

Build the pinned `dmw-rg==0.1.0` wheel into the connector's configured `find_links`
folder with `uv build --wheel --out-dir <find_links folder>` from `tools/rg/`.
The library's writer adds the library item and replaces the placeholder item ID.

## Check

From `tools/rg/`:

```sh
uv run --project ../../server ruff check
uv run --project ../../server ruff format --check
uv run --project ../../server mypy
uv run --project ../../server pytest
```

The tests use a tiny fixture of shortened entries in v1's format
(`tests/fixtures/rg_source/`).
