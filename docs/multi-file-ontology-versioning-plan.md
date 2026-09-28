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
- Let users upload one or more changed ontology files in a single release.
- Keep unchanged ontology files at the branch head and include them in the new
  tagged ontology version.
- Store raw and processed ontology files as separate per-module files.
- Generate annotation guidelines from the processed ontology file set.
- Let the viewer switch between ontology files.
- Keep merge review scoped to one configured editable merge target file.

## Non-Goals

- Do not store or publish a combined processed ontology TTL.
- Do not split a merged RDF graph back into multiple ontology files.
- Do not support manual edits to non-merge-target ontology files in review.
- Do not add branch or tag aware annotation label list loading yet.
- Do not change ontology generation prompts or scope in this step.

## Ontology File Manifest

Add a backend-owned manifest that defines the stable ontology file set. The
manifest should be the single source of truth for upload validation, GitHub
paths, viewer labels, editability, and merge target selection.

Example shape:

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
        "label": "Geography",
        "filename": "rgo_geo.ttl",
        "raw_path": "files/raw/rgo_geo.ttl",
        "processed_path": "files/processed/rgo_geo.ttl",
        "editable": False,
        "merge_target": False,
    },
]
```

Only one manifest entry should have `merge_target: True`.

Filenames and file count are expected to remain stable across GitHub branches
and ontology versions. A user upload may include only a subset of manifest
files. At least one uploaded file must match the manifest. Unknown files should
be rejected.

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

For backward compatibility, the backend may temporarily accept `ttl_content`,
but the new frontend should only send `ontology_files`.

Upload algorithm:

1. Resolve the active ontology branch.
2. Match uploaded file IDs against the manifest.
3. Reject the request if no uploaded file matches.
4. Reject unknown file IDs.
5. Validate each uploaded Turtle string.
6. Fetch current raw content for every manifest file that was not uploaded.
7. Build the complete raw file set for the new version.
8. Process the complete raw file set with the new multi-content processor API.
9. Write uploaded raw files to their manifest `raw_path`.
10. Write every processed file returned by the processor to its manifest
    `processed_path`.
11. Generate annotation guidelines from all processed file contents and the
    current main-branch annotation label list.
12. Write annotation guidelines, `VERSION`, and `CHANGELOG.md`.
13. Create the scoped ontology tag after all writes succeed.
14. Update the branch latest ontology version.

Unchanged raw files do not need to be rewritten. They are still part of the new
tag because the tag points at the branch head after the release commit series.
Processed files should be written for the complete processed file set so the
processed ontology snapshot is internally consistent.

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
- Missing manifest files are allowed.
- The version bump dialog still creates one version and one tag for the whole
  ontology file set.

## Merge Review And Publish

The merge path remains scoped to the manifest merge target file at the DMW
workflow level, even though `ontology_merging` now supports logical ontology
documents made from multiple Turtle files.

Use `OntologyDocument` as the integration boundary. Document IDs should be the
manifest file IDs, not transient paths, so add decisions can target stable
application-level file IDs.

The first DMW implementation should keep add and merge decisions constrained to
the configured merge target file. Other ontology files may be loaded as context
later if needed, but manual edits to those files are out of scope.

Review flow:

1. Load the processed merge target file for the selected ontology version.
2. Build a target `OntologyDocument` from that file with document ID equal to
   the manifest merge target ID.
3. Build a snippet `OntologyDocument` from the generated TBox.
4. Use `extract_document_entities(...)` for target document entity extraction.
5. Build `PatchPlanner(target_document=..., snippet_document=...)` for merge
   field comparisons.
6. Parse `add` decisions as `AddEntityOperation(source_iri=...,
   target_document=<merge_target_id>)`.
7. Call `evaluate_workflow(target_document=..., snippet_document=...,
   decisions=..., operation_scope=...)`.
8. Apply decisions to that target document only.

Publish flow:

1. Call `apply_patch(...)` with the target `OntologyDocument`.
2. Read the merged graph for the manifest merge target ID from
   `application_result.graphs`.
3. Serialize that graph as the new raw content for the merge target file.
4. Fetch current raw content for all other manifest files.
5. Process the complete raw file set again with `process_ttl_contents(...)`.
6. Write the merge target raw file and all processed files.
7. Regenerate and write annotation guidelines.
8. Write `VERSION` and `CHANGELOG.md`.
9. Create the scoped ontology tag.
10. Persist the generated ontology snippet updates in MongoDB as today.

Generation should later be adapted so generated TBox output is scoped to the
merge target file. That is outside this refactor.

## DMW Integration Changes

The current DMW integration still uses the previous single-graph package
contracts and must be updated during implementation.

Required backend changes:

- Replace imports and compatibility code that depend on deprecated annotation
  label marking.
- Replace bare target/snippet `Graph` calls with `OntologyDocument` objects in
  merge review.
- Store the target document ID in the merge context.
- Use `extract_document_entities(...)` for target documents.
- Construct `PatchPlanner` with `target_document` and `snippet_document`.
- Include `target_document` when creating `AddEntityOperation`.
- Call `evaluate_workflow(...)` with `target_document` and `snippet_document`.
- Call `apply_patch(...)` with `target_document` and read
  `application_result.graphs[merge_target_id]`.
- Update merge response payloads and tests for graph-per-document application.

## Suggested Implementation Order

1. Add the ontology file manifest and helper functions for lookup, validation,
   and GitHub path access.
2. Update upload request models and backend upload processing.
3. Update guideline generation to use the new multi-file API and current label
   list.
4. Update the frontend import dialog to handle multiple files and subset
   uploads.
5. Update the viewer response and add file selection in the viewer page.
6. Update merge review loading to use `OntologyDocument` for the merge target
   file.
7. Update merge publish to replace raw and processed content through the same
   multi-file processing path used by uploads.
8. Update DMW merge contract tests for required add `target_document` values
   and graph-per-document patch application.
9. Add tests for subset uploads, unknown file rejection, viewer file responses,
   guideline generation inputs, and merge-target-only review loading.

## Follow-Up Work

- Load annotation label lists from the selected ontology branch or tag.
- Adapt ontology generation so generated TBox output targets the configured
  merge file.
- Consider optional all-files viewer support using an in-memory combined graph.
- Consider file ownership metadata only if future merge behavior must update
  more than one ontology file automatically.
