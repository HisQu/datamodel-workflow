# Ontology Viewer

The ontology viewer is the main inspection surface for ontology terminology. It
lets users browse ontology versions and inspect entities without reading Turtle
by default, while still keeping the processed Turtle available in a raw view.

The viewer currently serves the full version-browser use case. It is also meant
to become the reusable inspection surface for generated ontology snippets in the
merge review workflow.

## Current Flow

Users enter the viewer through the top-bar workspace switcher:

```text
Regest <-> Ontology
```

When `view=ontology` is active, the main application content renders
`OntologyViewerPage` instead of the selected regest content. The drawer top bar
and branch selector remain global application chrome.

`OntologyViewerPage`:

- loads ontology tags for the active branch
- selects the latest tag when no viewer version is present in the URL
- fetches the viewer model for the selected version
- owns the ontology import/upload dialog
- passes a ready presentation model into `OntologyViewer`

`OntologyField` in the regest view no longer owns ontology import/versioning UI.
It only shows the per-regest ontology section and generation/review actions.

## URL State

Viewer navigation state is shareable through URL parameters:

```text
view=ontology
ontology_viewer_version=v1.2.0
ontology_display=structured|raw
ontology_entity_type=classes|objectProperties|dataProperties|annotationProperties
ontology_entity_iri=...
```

This keeps meaningful viewer state stable across workspace switches. Expanded
tree state is comfort state and is stored in local storage using keys that
include branch, version, and entity type.

Switching between regest and ontology workspaces should not reload the branch
list. Branches are global app state and are loaded on authentication changes,
then explicitly refreshed after branch creation or other branch-changing
workflows. Ontology tags may still reload when entering the viewer because they
are local to the viewer's version selection.

## Backend Model

The backend builds a presentation-oriented model in:

```text
src/datamodel_workflow/services/ontology_viewer.py
```

The route is:

```text
GET /api/github_ontology/viewer/{tag}?branch=<branch_slug>
```

The route resolves the active branch, scopes the requested display tag, loads
the processed ontology TTL from GitHub, builds the viewer model, and returns the
model plus the processed TTL as `raw_ttl`.

The model is cached by TTL SHA-256, so the same ontology content does not need
to be reparsed for every request. The frontend also caches fetched viewer
responses by branch/version and clears that cache after ontology import.

Current response shape:

```ts
type OntologyEntityType =
  | "classes"
  | "objectProperties"
  | "dataProperties"
  | "annotationProperties";

interface OntologyViewerModel {
  source: OntologyViewerSource;
  entitiesByType: Record<OntologyEntityType, OntologyEntity[]>;
}

interface OntologyViewerSource {
  branch: string;
  version: string;
  ttlSha256: string;
  classification: "explicit_normalized" | "inferred" | "failed";
  warnings: string[];
}

interface OntologyEntity {
  iri: string;
  type: OntologyEntityType;
  label: LocalizedValue[];
  definition: LocalizedValue[];
  parents: string[];
  children: string[];
  domain: string[];
  range: string[];
}

interface LocalizedValue {
  value: string;
  language?: string;
}
```

Labels are used for display where available. The compact IRI fragment is the
fallback display name.

## Extraction Strategy

The viewer intentionally uses explicit RDFLib extraction plus normalization,
not a full OWL reasoner.

The current classifier:

1. Parses Turtle with RDFLib.
2. Collects declared classes, object properties, data properties, and annotation
   properties.
3. Infers missing property buckets from decisive relation usage, especially
   datatype ranges. The priority for this is: If explicit declarations exist, 
   use those; else check the ranges (i.e. Literals and xsd types become data-
   properties); else fall back to Objectproperties. If the property has sub/
   superproperties, also check their type and infer from that if present (even
   though checking the child is questionable).   
4. Extracts `rdfs:label`.
5. Extracts `skos:definition` for the detail text shown in the viewer.
6. Extracts explicit `rdfs:subClassOf`.
7. Extracts explicit `rdfs:subPropertyOf`.
8. Extracts `rdfs:domain` and `rdfs:range`.
9. Attaches rootless classes to `owl:Thing`.
10. Attaches rootless object properties to `owl:topObjectProperty`.
11. Attaches rootless data properties to `owl:topDataProperty`.
12. Attaches rootless annotation properties to a synthetic presentation root.

The response currently reports:

```text
classification: "explicit_normalized"
```

This is deliberate. It gives incomplete or generated snippets a navigable tree
without requiring the ontology to contain every inferred parent edge. A future
reasoner can enrich the same presentation model and return
`classification: "inferred"` while keeping root normalization as a fallback. A 
reasoner was not included in this iteration and should be discussed properly 
since it would bring a significant overhead for roughly the same capabilities. 

## Frontend Components

The viewer is split into a page/container and reusable rendering components:

```text
frontend/src/components/ontology/viewer/OntologyViewerPage.tsx
frontend/src/components/ontology/viewer/OntologyViewer.tsx
frontend/src/components/ontology/viewer/OntologyHierarchyTree.tsx
frontend/src/components/ontology/viewer/OntologyEntityDetails.tsx
frontend/src/components/ontology/viewer/OntologyRawPanel.tsx
frontend/src/components/ontology/viewer/types.ts
```

`OntologyViewerPage` is specific to the full ontology version-browser workflow.
It owns URL parameters, version loading, GitHub viewer fetches, viewer response
caching, and ontology import.

`OntologyViewer` is the reusable part. It receives:

- a ready `OntologyViewerModel`
- raw Turtle content
- display mode
- active entity type
- selected entity IRI
- selection/display callbacks
- a storage scope for expanded tree state

Because `OntologyViewer` does not fetch data itself, it can be embedded in other
workflows as long as they can provide a viewer model.

## Navigation Inside The Graph

The structured view has four entity-type tabs:

- Classes
- Object Properties
- Data Properties
- Annotation Properties

Each tab renders a hierarchy tree and an entity detail panel.

Parent, child, domain, and range references are clickable when the referenced
IRI exists in the viewer model. This supports graph-style navigation from the
detail panel. Domain and range links may jump across entity-type tabs, for
example from an object property to a class. External or datatype IRIs such as
`xsd:string` remain plain chips unless they are modeled entities in the viewer.

When a related entity is selected, the hierarchy tree expands ancestor nodes so
the selected entity is visible after the jump.

## Ontology Import

Ontology import now belongs to the ontology viewer page, not the per-regest
ontology field. The viewer page opens `OntologyImportDialog`, reads a `.ttl` file,
then asks for a version bump and changelog through `VersionBumpDialog`.

```text
POST /api/github_ontology/upload
```

After a successful upload, the viewer:

- clears the frontend viewer response cache
- reloads ontology tags
- selects the new `v...` version in the URL
- clears the selected entity

This keeps the imported ontology visible immediately after upload.

## Review Integration (TODO)

The next major reuse target is ontology generation review. After generation, the
user lands in `OntologyReviewPanel`, which currently shows raw generated TBox
and ABox content plus `OntologyMergeEntityCard` rows for merge decisions.

The intended direction is to embed `OntologyViewer` there as a snippet viewer.

Recommended future shape:

1. Extend the merge-review backend response with a `snippet_viewer_model`.
2. Build that model from the generated TBox snippet using the existing ontology
   viewer model builder.
3. Prefer sharing the merge-review Turtle parsing/prefix-repair path, or let the
   viewer builder accept an already parsed RDFLib graph, so generated snippets
   that rely on base ontology prefixes parse consistently.
4. Render `OntologyViewer` inside `OntologyReviewPanel` with local state for
   display mode, entity type, and selected entity.
5. Pass `rawTtl={data.tbox}` for technical inspection.
6. Keep save/apply/retry/reject behavior owned by `OntologyReviewDialog` and
   `OntologyReviewPanel`; the viewer should only inspect content and report raw
   edits if editing is explicitly enabled later.

The review integration may need a compact or embedded visual mode for
`OntologyViewer`, because the current component was designed for a full
workspace. That should be a presentation prop rather than a second viewer
implementation.