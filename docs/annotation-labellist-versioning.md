# Annotation Labellist Versioning Contract

This documents the target contract. The current labels endpoint defaults to
`main`; callers can specify a branch or ontology version to fetch its list.

## Release identity

The annotation labellist belongs to an ontology release. It uses the same
ontology branch, semantic version, and branch-scoped Git tag as the ontology
file set. It does not have an independent version number. A release tag is the
historical snapshot for the ontology files, labellist, and annotation
guidelines together.

The canonical Git path remains
`files/guidelines/relevant-labels.md`. Its contents are newline-delimited
stable class identifiers, preserving the format consumed by the current
guideline generator. A release request will carry the selected identifiers as
`annotation_labels: string[]`; the backend writes those values to the canonical
path and passes the same values to guideline generation.

## Selectable label options

The backend extracts options from the combined contents of the ontology files
for the release being prepared. Extraction considers explicitly declared
`owl:Class` resources across all files, deduplicated by the same local class
identifier used by guideline generation. An identifier that maps to multiple
class IRIs is omitted because the current guideline generator cannot resolve it
unambiguously.

Each extracted option has this shape:

```json
{
  "id": "Person",
  "label": "Person",
  "iri": "https://hisqu.de/rgo#Person"
}
```

`id` is the stored value. `label` is the first English `rdfs:label` (including
language tags such as `en-GB`) or, if none exists, the identifier itself. `iri`
identifies the class for UI disambiguation and future callers. Options are
returned in deterministic display-label order.

`POST /api/github_ontology/annotation-label-options` accepts a branch and the
complete proposed `ontology_files` set. It returns `options` and
`selected_labels`, where the selection is the current branch labellist filtered
to identifiers still available in the proposed ontology.

## Editor behavior

The editor receives the extracted options and the previous labellist. It
preselects previous identifiers that still appear in the options. Identifiers
that are no longer available are omitted. The submitted `annotation_labels`
must be a subset of the extracted option IDs.

`GET /api/github_annotation/labels?branch=...` reads the current list from that
branch. Supplying `ontology_version=...` reads the corresponding branch-scoped
tag instead and returns `available: false` when the list is absent. Release
requests for ontology upload, branch creation, and merge publish accept
`annotation_labels`. Until their frontend editors are wired, an omitted value
preserves the current branch list after filtering it against the new ontology;
the release is rejected if no labels remain.

Merge, ontology upload, and ontology branch creation all use this contract.
Each flow prepares its resulting ontology contents first, then asks the user to
review the labellist before the existing version bump step. The initial
labellist for a new branch is selected from the labels extracted from that
branch's provided ontology files.

## Historical reads and migration

Historical reads resolve the labellist from the selected branch-scoped ontology
tag. If the file is absent at that tag, the viewer reports the labellist as
unavailable; it does not substitute a newer list. Older branches can start
versioning their labellist with their next ontology release. That release asks
the user to select labels from its ontology contents and stores the first
versioned list aligned with that ontology version. No historical tags need to
be rewritten.
