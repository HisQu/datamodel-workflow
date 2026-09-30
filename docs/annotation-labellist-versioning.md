# Annotation Labellist Versioning Contract

This contract covers the retained Git ontology module editors and release
adapters. Upload, branch creation, and merge publication validate the complete
six-module manifest and process the files together. These adapters do not define
the current snapshot workflow: that workflow freezes its selected snapshot,
module closure, profile, and authored label/guideline artifacts. Its ontology
context is not restricted to `rgo_core`.

## Release identity and selection

The Git labellist belongs to the ontology release, with the same branch,
semantic version, and branch-scoped tag as its ontology files and guidelines.
It has no independent version number. The canonical path remains
`files/guidelines/relevant-labels.md`.

New releases store the explicitly authored selection as newline-delimited,
full class IRIs. `annotation_labels: string[]` carries that selection; the same
resolved IRIs produce the stored labellist and guidelines. Selection order is
preserved and duplicates are removed. An empty selection, an unknown class, or
an ambiguous short name is rejected. Discovering a class does not select it.

Existing authored full IRIs are preserved when the classes remain available.
Historical local names can be carried into a new release only when the SDK
resolver identifies exactly one class. Missing or ambiguous historical entries
are excluded from the proposed carry-forward list; they are never guessed.
An omitted release selection uses this existing authored list and is rejected
if no labels remain. New branch preparation reads the inherited selection from
its pinned base commit. Historical release files are not rewritten.

## Selectable options and editor behavior

`POST /api/github_ontology/annotation-label-options` accepts a branch and the
complete proposed `ontology_files` set. It offers every explicitly declared
URI `owl:Class` across the processed files, deduplicated by full IRI. Classes
with identical local names in different namespaces remain separate options:

```json
{
  "id": "https://hisqu.de/rgo#Person",
  "label": "Person",
  "iri": "https://hisqu.de/rgo#Person"
}
```

The editor treats `id` as an opaque value. Display text uses a deterministically
chosen English `rdfs:label`, including tags such as `en-GB`, or the local class
identifier when no English label exists. Options are sorted deterministically
by display text and IRI.

The response includes `options`, canonical full-IRI `selected_labels`, and the
commit identity used to read the existing policy. The wired upload, branch,
and merge editors preselect that authored list, let the user change it, and
submit the resulting IRIs before their version step. They do not select all
ontology classes automatically. Backend validation and guideline preparation
finish before branch creation or release writes.

## Historical reads

`GET /api/github_annotation/labels?branch=...` reads the current branch list.
With `ontology_version=...`, it reads the corresponding branch-scoped release
tag and reports `available: false` if the labellist is absent. It never
substitutes a newer list. Available responses preserve the historical authored
content and report the resolved commit and file blob identities. Explicit
version and ref selectors also support pinned reads; moved release tags are
rejected rather than silently changing the selected revision.

An older branch can start recording a reviewed full-IRI list in its next
release. That new release stores the list alongside its ontology and
guidelines; archived tags and their original label spelling stay unchanged.
