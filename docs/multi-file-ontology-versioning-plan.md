# Multi-File Ontology Versioning Plan

This plan describes the first implementation step for moving ontology
versioning from one Turtle file to a stable set of ontology module files.

The implementation assumes the external packages already expose the required
multi-file APIs:

- `rg_ontology_processor.process_ttl_contents(...)`
- `rg_ontology_processor.generate_guidelines_from_contents(...)`
- `rg_ontology_processor.parse_class_names(...)`
- `ontology_merging.model.OntologyDocument`
- `ontology_merging.model.OperationScope`
- `ontology_merging.workflow.evaluate_workflow(...)`
- `ontology_merging.apply.apply_patch(...)`

## Goals

- Version a stable set of ontology files with one Git tag.
- Let users upload the complete configured ontology file set in a single
  release.
- Store raw and processed ontology files as separate per-module files.
- Generate annotation guidelines from the processed ontology file set.
- Let the viewer switch between ontology files.
- Let merge review apply manual edits and merge decisions to any configured
  ontology file.

## Non-Goals

- Do not store or publish a combined processed ontology TTL.
- Do not split a merged RDF graph back into multiple ontology files.
- Do not add branch or tag aware annotation label list loading yet.
- Do not change ontology generation prompts or scope in this step.
- Do not change the OPA ontology generation contract in this step. DMW will
  continue to send only `rgo_core.ttl` content as the ontology context for now,
  and the OPA dependency must be adapted later to consume the full file set.

## Ontology File Manifest

Add a backend-owned manifest that defines the stable ontology file set. The
manifest should be the single source of truth for upload validation, GitHub
paths, viewer labels, editability, and merge target selection.

Initial manifest:

```py
ONTOLOGY_FILE_MANIFEST = [
    {
        "id": "rgo_core",
        "label": "RGO Core",
        "filename": "rgo_core.ttl",
        "raw_path": "files/raw/rgo_core.ttl",
        "processed_path": "files/processed/rgo_core.ttl",
        "editable": True,
        "merge_target": True,
    },
    {
        "id": "rgo_geo",
        "label": "RGO Geography",
        "filename": "rgo_geo.ttl",
        "raw_path": "files/raw/rgo_geo.ttl",
        "processed_path": "files/processed/rgo_geo.ttl",
        "editable": True,
        "merge_target": False,
    },
    {
        "id": "rgo_events",
        "label": "RGO Events",
        "filename": "rgo_events.ttl",
        "raw_path": "files/raw/rgo_events.ttl",
        "processed_path": "files/processed/rgo_events.ttl",
        "editable": True,
        "merge_target": False,
    },
    {
        "id": "rgo_bibliography",
        "label": "RGO Bibliography",
        "filename": "rgo_bibliography.ttl",
        "raw_path": "files/raw/rgo_bibliography.ttl",
        "processed_path": "files/processed/rgo_bibliography.ttl",
        "editable": True,
        "merge_target": False,
    },
    {
        "id": "fco",
        "label": "FCO",
        "filename": "fco.ttl",
        "raw_path": "files/raw/fco.ttl",
        "processed_path": "files/processed/fco.ttl",
        "editable": True,
        "merge_target": False,
    },
    {
        "id": "fco_extraction",
        "label": "FCO Extraction",
        "filename": "fco_extraction.ttl",
        "raw_path": "files/raw/fco_extraction.ttl",
        "processed_path": "files/processed/fco_extraction.ttl",
        "editable": True,
        "merge_target": False,
    },
]
```

The starting files are the Turtle files in `rgo-core/`. They correspond to the
raw and processed module files under `files/raw/` and `files/processed/` in the
ontology repository. Existing ontology branches will be manually migrated to
contain the full file set; new branch creation must use this manifest-aware
flow.

`rgo_core` remains the default generation context file until OPA can accept a
multi-file ontology context. `merge_target` marks the default target when the UI
needs an initial selection, not the only editable file.

Filenames and file count are expected to remain stable across GitHub branches
and ontology versions. For the first implementation, a user upload must include
every manifest file exactly once. Unknown files and missing manifest files
should be rejected. This rule should live in the manifest helper so later work
can relax it without changing every call site.

## Backend Upload Flow

Replace the single-file upload path with a file-set-aware flow.

Request shape:

```ts
interface OntologyFileUpload {
  id: string;
  ttl_content: string;
}

interface OntologyUploadRequest {
  ontology_identity: OntologyVersionIdentity;
  ontology_files: OntologyFileUpload[];
  changelog_entry: string;
  branch: string;
  commit_prefix?: string;
}
```

No backward compatibility for legacy single-file upload payloads is required.
The backend and frontend should use `ontology_files`.

Upload algorithm:

1. Resolve the active ontology branch.
2. Match uploaded file IDs against the manifest.
3. Reject missing manifest file IDs.
4. Reject unknown file IDs.
5. Validate each uploaded Turtle string.
6. Build the complete raw file set for the new version from the uploaded files.
7. Process the complete raw file set with the new multi-content processor API.
8. Write uploaded raw files to their manifest `raw_path`.
9. Write every processed file returned by the processor to its manifest
    `processed_path`.
10. Generate annotation guidelines from all processed file contents and the
    current main-branch annotation label list.
11. Write annotation guidelines, `VERSION`, and `CHANGELOG.md`.
12. Create the scoped ontology tag after all writes succeed.
13. Update the branch latest ontology version.

Raw files and processed files should be written for the complete file set so
the tagged ontology snapshot is internally consistent.

Branch creation should use the same file-set-aware processing path. Creating a
new ontology branch should upload every manifest file, process the complete set,
write all raw and processed files, and create the initial scoped tag.

## Annotation Guidelines

Use the new guideline generator directly. Do not use the deprecated annotation
label marking compatibility path.

For this step, the label list continues to come from:

```text
files/guidelines/relevant-labels.md on main
```

Backend guideline generation should:

1. Fetch `relevant-labels.md`.
2. Parse it with `parse_class_names(...)`.
3. Pass all processed Turtle contents and parsed class names into
   `generate_guidelines_from_contents(...)`.
4. Write the generated Markdown to the configured annotation guideline path.

Later work can make annotation label loading branch or tag aware.

## Viewer Flow

The viewer route should return a file list instead of one ontology model.

Example response:

```ts
interface OntologyViewerFile {
  id: string;
  label: string;
  raw_path: string;
  processed_path: string;
  editable: boolean;
  merge_target: boolean;
  raw_ttl: string;
  model: OntologyViewerModel;
}

interface OntologyViewerResponse {
  success: boolean;
  version: string;
  files: OntologyViewerFile[];
}
```

The frontend should keep `OntologyViewer` focused on one model and one raw TTL.
Add file selection in `OntologyViewerPage` and pass the selected file into the
existing viewer component.

An "all files" view is optional and should be skipped in the first pass if it
adds significant implementation cost.

## Import Dialog

The import dialog should accept multiple `.ttl` files. It should map filenames
to manifest entries and show which known files are selected.

Rules:

- At least one selected file must match the manifest.
- Unknown files should block submission.
- Missing manifest files block submission in the first implementation.
- The version bump dialog still creates one version and one tag for the whole
  ontology file set.

## Generation Context

Generation still expects one Turtle string in this repository and in the OPA
dependency. For this implementation, resolve ontology identity by fetching the
processed `rgo_core.ttl` file for the selected branch/tag and send that content
as today.

This is intentionally temporary. OPA should later accept a multi-file ontology
context or an ontology ref that it can resolve to the complete processed file
set.

## Merge Review And Publish

The merge path should use the complete manifest file set. Users may make manual
edits in any editable file and may choose the target ontology file for add
decisions, so generated entity `x` can be added to file `y`.

Use `OntologyDocument` as the integration boundary. Document IDs should be the
manifest file IDs, not transient paths, so add decisions can target stable
application-level file IDs.

Use `OperationScope(include_prefixes=("https://hisqu.de/rgo#",))` for merge
review and patch application. Entities outside that prefix may still appear as
context, but matching, decisions, and dangling-reference checks should be scoped
to the RGO namespace.

Review flow:

1. Load all processed manifest files for the selected ontology version.
2. Build a target `OntologyDocument` from the processed file set with document
   IDs equal to manifest file IDs.
3. Build a snippet `OntologyDocument` from the generated TBox.
4. Use `extract_document_entities(...)` for target document entity extraction.
5. Build `PatchPlanner(target_document=..., snippet_document=...)` for merge
   field comparisons.
6. Parse `add` decisions as `AddEntityOperation(source_iri=...,
   target_document=<selected_manifest_file_id>)`.
7. Call `evaluate_workflow(target_document=..., snippet_document=...,
   decisions=..., operation_scope=...)`.
8. Apply decisions to the target document and expose per-file merged graphs.

Publish flow:

1. Call `apply_patch(...)` with the target `OntologyDocument`.
2. Read merged graphs from `application_result.graphs` by manifest file ID.
3. Serialize changed graphs as the new raw content for their manifest files.
4. Fetch current raw content for unchanged manifest files.
5. Process the complete raw file set again with `process_ttl_contents(...)`.
6. Write changed raw files and all processed files.
7. Regenerate and write annotation guidelines.
8. Write `VERSION` and `CHANGELOG.md`.
9. Create the scoped ontology tag.
10. Persist the generated ontology snippet updates in MongoDB as today.

Generation should later be adapted so generated TBox output can carry document
targeting information for one or more ontology files. That is outside this
refactor.

## DMW Integration Changes

The current DMW integration still uses the previous single-graph package
contracts and must be updated during implementation.

Required backend changes:

- Replace imports and compatibility code that depend on deprecated annotation
  label marking.
- Replace bare target/snippet `Graph` calls with `OntologyDocument` objects in
  merge review.
- Store manifest document IDs in the merge context and response payloads.
- Use `extract_document_entities(...)` for target documents.
- Construct `PatchPlanner` with `target_document` and `snippet_document`.
- Include `target_document` when creating `AddEntityOperation`.
- Call `evaluate_workflow(...)` with `target_document` and `snippet_document`.
- Call `apply_patch(...)` with `target_document` and read
  `application_result.graphs` by manifest file ID.
- Update merge response payloads and tests for graph-per-document application.

## Suggested Implementation Order

1. Add the ontology file manifest and helper functions for lookup, validation,
   complete-set enforcement, and GitHub path access.
2. Update upload request models and backend upload processing.
3. Update guideline generation to use the new multi-file API and current label
   list.
4. Update branch creation to use the same manifest-aware file-set processing
   path.
5. Update the frontend import dialog to handle complete-set multi-file
   uploads.
6. Update the viewer response and add file selection in the viewer page.
7. Keep generation identity/context loading pointed at processed `rgo_core.ttl`
   and document the temporary OPA limitation in code/tests.
8. Update merge review loading to use `OntologyDocument` for the complete
   processed manifest file set.
9. Update merge decisions/manual edits so add operations can target any editable
   manifest file.
10. Update merge publish to replace raw and processed content through the same
   multi-file processing path used by uploads.
11. Update DMW merge contract tests for required add `target_document` values
   and graph-per-document patch application.
12. Add tests for missing file rejection, unknown file rejection, branch creation,
   viewer file responses, guideline generation inputs, generation context
   loading from `rgo_core`, and multi-document merge review/publish.

## Follow-Up Work

- Load annotation label lists from the selected ontology branch or tag.
- Adapt OPA and ontology generation so the full ontology file set is available
  as context instead of only `rgo_core.ttl`.
- Adapt ontology generation so generated TBox output can target one or more
  configured ontology files.
- Consider optional all-files viewer support using an in-memory combined graph.
