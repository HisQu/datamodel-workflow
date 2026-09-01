# Ontology Viewer Implementation Plan

This document describes the planned ontology terminology viewer. It is intended
as a living implementation plan that can be updated as the viewer replaces older
raw TTL inspection surfaces.

## Goal

Add a simplified ontology viewer that lets users inspect ontology terminology
without reading Turtle by default. The viewer should become the shared ontology
inspection surface for version browsing first, and later for ontology review
workflows.

The first milestone replaces the current modal version file view in
`frontend/src/components/ontology/OntologyVersionsDialog.tsx` with a persistent
viewer mode in the main application area.

## Scope For The First Milestone

The initial implementation should cover:

- parsing versioned processed ontology TTL
- constructing a presentation-oriented ontology model
- normalizing hierarchy roots for incomplete snippets
- rendering entity-type tabs
- rendering expandable hierarchies
- selecting entities
- rendering labels, comments, hierarchy relations, domains, and ranges
- providing a structured/raw toggle
- making raw TTL read-only in the version-browser context
- replacing the current `OntologyVersionsDialog` entry point with the new viewer

The initial milestone does not include replacing
`frontend/src/components/ontology/OntologyReviewDialog.tsx`. Review integration
comes later, after the version-browser viewer is stable.

## Viewer Modes

The viewer has two display modes:

- `structured`: terminology-oriented view with hierarchy and entity details.
- `raw`: technical Turtle view.

Raw mode should support editing only when the embedding workflow explicitly
allows it. The reusable viewer should receive this as a prop, for example
`rawEditable`, instead of deriving permissions internally.

For the first milestone, raw mode is read-only because the viewer replaces the
ontology versions dialog.

## Entity Types

The structured viewer provides separate tabs for:

- Classes
- Object Properties
- Data Properties
- Annotation Properties

Each tab has a hierarchy tree on the left and selected entity details on the
right.

## Presentation Model

The backend should transform RDF into a presentation model before rendering.
The frontend should not parse Turtle or perform hierarchy classification.

Conceptual pipeline:

```text
TTL / RDF
    -> RDF graph
    -> explicit hierarchy extraction
    -> hierarchy normalization
    -> presentation model
    -> ontology viewer
```

Initial response shape:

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
  comment: LocalizedValue[];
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

Labels should be used for display where available. The compact IRI fragment
should be the fallback display name.

## Classification Strategy

For the first milestone, use RDFLib parsing plus explicit relation extraction
and hierarchy normalization. Do not block the viewer on a full OWL reasoner.

The first classifier should:

1. Parse Turtle with RDFLib.
2. Collect declared entities by type.
3. Infer entity buckets from relation usage when declarations are missing.
4. Collect `rdfs:label` and `rdfs:comment`, preserving multiple values and
   language tags.
5. Collect explicit `rdfs:subClassOf` for classes.
6. Collect explicit `rdfs:subPropertyOf` for object, data, and annotation
   properties.
7. Collect `rdfs:domain` and `rdfs:range` for properties.
8. Attach rootless classes to `owl:Thing`.
9. Attach rootless object properties to `owl:topObjectProperty`.
10. Attach rootless data properties to `owl:topDataProperty`.
11. Attach rootless annotation properties to a synthetic root in the
    presentation model.

The response should mark this as `classification: "explicit_normalized"`.

This gives partial generated snippets a usable tree immediately. For example, a
snippet that declares `:Student rdfs:subClassOf :Person` but does not explicitly
state `:Person rdfs:subClassOf owl:Thing` still renders with `Person` under
`owl:Thing`.

Later, a real reasoner can enrich the same presentation model and return
`classification: "inferred"`. The root-normalization fallback should remain in
place even after reasoning is added, because partial snippets may still be
underspecified.

## Backend Plan

Add a service:

```text
src/datamodel_workflow/services/ontology_viewer.py
```

Responsibilities:

- parse Turtle into an RDFLib graph
- extract ontology entities and metadata
- build parent/child links
- add normalized roots
- cache parsed models by TTL SHA-256
- return JSON-safe presentation data

Add a route in `src/datamodel_workflow/routes/ontology.py`:

```text
GET /api/github_ontology/viewer/{tag}?branch=...
```

The route should:

1. Resolve the active ontology branch.
2. Scope the requested tag using the existing branch/tag helper.
3. Load the processed ontology TTL from GitHub.
4. Build or reuse the cached viewer model by TTL hash.
5. Return the viewer model and raw processed TTL.

The raw TTL should be included for the structured/raw toggle. If response size
becomes an issue later, raw TTL can move to a separate endpoint.

## Frontend Plan

Add viewer components:

```text
frontend/src/components/ontology/viewer/OntologyViewer.tsx
frontend/src/components/ontology/viewer/OntologyHierarchyTree.tsx
frontend/src/components/ontology/viewer/OntologyEntityDetails.tsx
frontend/src/components/ontology/viewer/OntologyRawPanel.tsx
frontend/src/components/ontology/viewer/types.ts
```

The core viewer should accept:

```ts
interface OntologyViewerProps {
  model: OntologyViewerModel;
  rawTtl?: string;
  rawEditable?: boolean;
  rawValue?: string;
  onRawChange?: (value: string) => void;
}
```

The first milestone can omit raw editing controls and pass
`rawEditable={false}`.

## Application State

Use URL parameters for meaningful navigation state:

```text
view=ontology
ontology_viewer_version=v1.2.0
ontology_display=structured|raw
ontology_entity_type=classes|objectProperties|dataProperties|annotationProperties
ontology_entity_iri=...
```

Use local storage for comfort state that does not need to be shareable:

- expanded tree nodes
- hierarchy/details panel width
- possibly last selected entity per branch/version/entity type

Local storage keys should include branch and ontology version.

## Workspace Mounting Note

The current implementation treats the regest view and ontology viewer as
separate workspace modes selected by `view=...`. Switching modes may unmount the
inactive React view, but shareable ontology viewer state remains in the URL,
expanded hierarchy state remains in local storage, and parsed viewer data is
cached by branch/version on the frontend and by TTL hash on the backend.

Keeping both workspaces mounted and hiding the inactive one would preserve more
ephemeral UI state, such as scroll position or unsaved editor state. That may be
useful later, especially when raw ontology editing or review integration becomes
more central. For now, the simpler mount/unmount structure is acceptable because
the important ontology state is preserved independently from regest selection.

## Replacing The Version Dialog

The ontology viewer should be opened from the main top bar as a sibling
workspace to the regest view. The old version dialog is removed, and the
ontology field no longer needs a full-view action.

Initial flow:

1. User chooses the ontology state in the top-bar view switcher.
2. App sets `view=ontology` while preserving existing ontology viewer params.
3. Main content renders the ontology viewer instead of the selected regest
   content.
4. Viewer loads selectable ontology tags and defaults to the latest ontology
   version when no viewer version was selected before.
5. Changing the version updates `ontology_viewer_version` and reloads the
   viewer model.
6. Switching back to the regest view only changes `view`; ontology version,
   display mode, selected entity, and expanded hierarchy state remain available
   for the next ontology-view activation.

This keeps the viewer available on demand without a modal that has to be opened
and closed.

## Later Review Integration

After the first milestone, integrate the same viewer into ontology review.

Review mode should pass generated snippet TTL into the same backend model
builder, then render it with:

- structured mode for semantic inspection
- raw mode for technical inspection
- raw editing enabled only when the review workflow is currently editing TBox or
  ABox content

The review workflow should continue owning save/apply/retry/reject behavior.
The viewer should only render ontology content and report raw edits when enabled.

## Suggested First Implementation Slice

Start with a narrow vertical slice:

1. Add backend `ontology_viewer.py` with RDFLib parsing, explicit hierarchy
   extraction, and root normalization.
2. Add tests for class hierarchy, property hierarchy, labels/comments,
   domain/range, and orphan class attachment to `owl:Thing`.
3. Add `GET /api/github_ontology/viewer/{tag}`.
4. Add frontend viewer types and a minimal `OntologyViewer` shell.
5. Render entity-type tabs and a flat details panel first.
6. Add expandable hierarchy behavior.
7. Add structured/raw toggle with read-only raw TTL.
8. Add the top-bar regest/ontology switcher and make it preserve viewer state
   independently from regest selection.
9. Remove `OntologyVersionsDialog.tsx` after the new flow is verified.

This sequence gives useful checkpoints and avoids coupling the review refactor
to the initial viewer work.
