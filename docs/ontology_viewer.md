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
ontology_file=rgo_geo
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

## Review Integration Plan

The next major reuse target is ontology generation review. After generation, the
user lands in `OntologyReviewPanel`, which currently shows raw generated TBox
and ABox content plus `OntologyMergeEntityCard` rows for merge decisions.

The intended direction is to embed `OntologyViewer` there as a generated-snippet
viewer while keeping merge decisions in the existing review cards. The snippet
viewer should make the generated TBox inspectable in the same structured way as
the full ontology browser, but it should not replace the source-vs-target merge
UI.

Agreed scope for the first review integration:

- The backend extends the merge-review response with `snippet_viewer_model`.
- The model represents only the generated TBox snippet, not the complete target
  ontology.
- The ABox stays outside the structured viewer for now and remains editable as
  raw TTL through `TtlMonacoEditor`.
- The generated TBox is editable from the raw TTL mode in the review flow. Saving
  a TBox edit keeps the current behavior: persist, reload the merge review, and
  recalculate decisions and match candidates.
- `OntologyMergeEntityCard` remains the source-vs-target decision surface for
  candidate ranking, add/merge/reject decisions, target selection, and
  field-level merge choices.
- If it stays small, selecting an entity in the snippet viewer should scroll to
  the corresponding merge decision card.
- If it stays small, unresolved source entities should be visibly marked in the
  snippet viewer.

### Backend Shape

The merge-review backend should reuse the existing viewer extraction logic in:

```text
src/datamodel_workflow/services/ontology_viewer.py
```

The response shape becomes:

```ts
interface OntologyMergeReviewData {
  // existing fields...
  snippet_viewer_model?: OntologyViewerModel;
}
```

`build_merge_review` already parses the generated TBox with the target ontology
graph as parsing context:

```text
snippet_graph = _parse_turtle(snippet_ttl, base_graph=target_context.graph)
```

The viewer model should be built from that same parsed graph or through a shared
parse path. This avoids having the merge cards and the snippet viewer disagree
when generated snippets depend on prefixes or context supplied by the target
ontology. A practical implementation is to split `build_ontology_viewer_model`
into:

- a public TTL-based wrapper for the full ontology viewer route
- a graph-based builder that accepts an RDFLib graph, raw TTL hash/source
  metadata, branch, and version labels

The TTL-based wrapper can keep the existing cache-by-TTL behavior. The review
path can either use the same cache key based on the generated TBox content or
skip caching initially; correctness and shared parsing behavior matter more than
micro-optimizing the review request.

Suggested review source metadata:

```text
branch: active branch slug
version: generated ontology version or "review:<regest_id>:<version>"
classification: "explicit_normalized"
warnings: viewer extraction warnings
```

### Frontend Shape

`OntologyReviewDialog` should continue to own loading, save, publish, reject,
retry, and cleanup behavior. The refactor should avoid adding more presentation
state there beyond passing saved review data and callbacks downward.

`OntologyReviewPanel` should own review-local viewer state:

- display mode: `structured | raw`
- active entity pane
- selected entity IRI

A small wrapper component can keep the review-specific wiring out of both the
dialog and the generic viewer:

```text
frontend/src/components/ontology/review/OntologyReviewSnippetViewer.tsx
```

Responsibilities:

- render `OntologyViewer` with `data.snippet_viewer_model`
- pass `rawTtl={editingTbox ? tboxDraft : data.tbox}`
- enable raw editing only in review mode
- call the existing TBox draft callback when the raw editor changes
- keep save/cancel controls in the review flow, wired to the existing TBox save
  and cancel callbacks
- expose `onSelectEntity` so the review panel can scroll to a matching
  `OntologyMergeEntityCard`
- pass unresolved source IRIs to the viewer once the highlight API exists

The ABox should be rendered separately with `TtlMonacoEditor`, using the
existing `editingAbox`, `aboxDraft`, and save/cancel flow.

### Generic Viewer Changes

The reusable `OntologyViewer` may need a few generic props rather than a
review-specific fork:

- `title?: string`
- `sourceLabel?: string`
- `compact?: boolean`
- `rawEditable?: boolean`
- `rawValue?: string`
- `onRawChange?: (value: string) => void`
- `highlightedEntityIris?: Set<string> | string[]`
- `highlightToneByIri?: Record<string, "warning" | "success" | "danger">`

The raw panel should use `TtlMonacoEditor` so the same Turtle editor is used for
review TBox and ABox editing. The full ontology browser should keep passing
`rawEditable={false}`.

Highlighting unresolved entities is best implemented in the generic hierarchy
tree as an optional visual state for entity IRIs. The merge-review wrapper can
derive unresolved IRIs from:

```text
data.rows where !isDecisionComplete(decisions[row.source.iri])
```

### Interaction Flow

1. User opens ontology review.
2. Backend returns merge rows plus `snippet_viewer_model`.
3. Review panel shows the generated TBox in `OntologyViewer`.
4. Raw TBox mode uses Monaco and can enter edit mode.
5. Saving TBox calls the existing PATCH endpoint, reloads merge review, rebuilds
   the viewer model, and resets decisions from the refreshed rows.
6. ABox is edited in a separate Monaco panel and saved through the existing ABox
   PATCH endpoint.
7. Merge cards continue to drive add/merge/reject decisions.
8. Selecting a source entity in the viewer scrolls to the matching card when the
   selected IRI exists in `data.rows`.
9. Unresolved source entities are highlighted in the viewer when that can be
   added without complicating the generic viewer API.

This keeps the first integration useful without committing to an ABox/instance
viewer yet. A future iteration can add an "Instances" pane to the viewer model
if ABox inspection needs to become structured.



# Ontology Relation Tree

The ontology relation tree provides a tree-based inspection surface for relations between ontology entities.

Unlike the existing hierarchy view, it does not represent `rdfs:subClassOf` or `rdfs:subPropertyOf`. Instead, it projects explicit property `domain` and `range` information into an expandable tree.

The relation tree is deliberately a tree projection of the ontology graph rather than a general graph visualization.

## Relation Model

For the first implementation, relations are derived exclusively from explicit property declarations already present in the ontology viewer model.

For example:

```ttl
:worksFor
    a owl:ObjectProperty ;
    rdfs:domain :Person ;
    rdfs:range :Organization .
```

is represented as:

```text
Person
└─ worksFor --> Organization
```

Only outgoing relations are considered.

## Supported Properties

Both object properties and data properties are included. Datatype IRIs are terminal nodes unless they are otherwise represented as navigable entities in the viewer model. Annotation properties are not part of the relation tree.

## Explicit Information Only

The relation tree does not perform reasoning.

Only domain and range information explicitly available in the processed ontology is used. Inherited or inferred relations may become available later if ontology reasoning is performed before the viewer model is built but reasoning should not be part of this module since we want to split concerns properly. 


## Multiple Relations

Multiple outgoing relations from the same entity are represented as independent tree entries. Different properties may point to the same target:

```text
Person
├─ bornIn -> Place
├─ livesIn -> Place
└─ worksIn -> Place
```

The property is therefore always part of the displayed relation and must not be collapsed into an entity-only tree edge.

The same property may also produce multiple relations:

```text
Person
├─ relatedTo -> Person
├─ relatedTo -> Organization
└─ relatedTo -> Document
```

Each visible `domain -> property -> range` relation is treated as its own tree entry.

## Multiple Domains And Ranges

A property may contain multiple explicit domain and range statements.

For example:

```ttl
:p
    rdfs:domain :A ;
    rdfs:domain :B ;
    rdfs:range :C ;
    rdfs:range :D .
```

RDFS semantics treat multiple domain declarations and multiple range declarations conjunctively rather than as alternatives.For the purpose of the relation tree, the viewer nevertheless projects the available domain and range values into navigable relation paths.

When inspecting `A`, only the relations originating from `A` are relevant:

```text
A
├─ p → C
└─ p → D
```
Same for `B` and so on. The full domain and range declarations remain available on the property entity itself. The relation tree therefore does not remove ontology information; it only projects the part relevant to the current traversal.

## Incomplete Relations

A property without an explicit domain cannot originate from a tree entity. A property without an explicit range has no navigable target. Such incomplete properties remain part of the ontology viewer model but do not create relation-tree edges in this implementation.

## Traversal

The relation structure is expanded lazily. Expanding a node only computes or displays its direct outgoing relations. Descendants are expanded individually by the user. The calculation can be done offline rather than on the fly but the full tree should never be shown to the user unless explicitly expanded manually by them.  

Conceptually, the traversal can start either from one selected entity or from a set of top-level entities. A selected traversal has one root:

```text
Person
├─ bornIn -> Place
├─ knows -> Person
└─ worksFor -> Organization
```

A complete overview can instead expose all entities as independent starting points:

```text
> Address
> Document
> Organization
> Person
> Place
> University
```

This is conceptually a forest rather than a single ontology hierarchy. Top-level entities do not claim any parent-child semantics. They are only available traversal entry points.


## Repeated Entities

The same entity may occur multiple times in different branches.
For example:

```text
A --p-> B
A --q-> C
B --r-> D
C --s-> D
```

is represented as:

```text
A
├─ p --> B
│  └─ r --> D
└─ q --> C
   └─ s --> D
```


## Cycles

Cycles are valid ontology relations and are represented directly in the tree.

For example:

```text
A --p--> B
B --q--> C
C --r--> A
```

becomes:

```text
A
└─ p --> B
   └─ q --> C
      └─ r --> A ↩
```

The final `A` is a cycle reference and is not expanded further. Cycle detection is based on the current ancestor path, not on whether an entity has appeared elsewhere in the tree.

Conceptually:

```text
cycle =
target entity already exists in current ancestor path
```

not:

```text
cycle =
target entity has been visited anywhere before
```

This distinction allows repeated entities in independent branches while still preventing infinite recursive expansion.
Self-relations are handled by the same mechanism.

## Sorting

Traversal entry points may be ordered by their number of explicit outgoing relations.The relation count refers to visible relation entries rather than distinct properties.


## Scope Of The Initial Implementation

The first relation-tree implementation assumes:

* explicit domain and range declarations only
* outgoing relations only
* object properties and data properties
* named ontology entities and datatypes as relation targets
* lazy user-controlled expansion
* repeated entities across independent branches
* ancestor-path-based cycle detection
* no ontology reasoning
* no recursive full-tree expansion
* no interpretation of complex OWL class expressions

Complex domains or ranges based on blank nodes, unions, intersections, restrictions, or other OWL expressions are outside the initial scope.

The relation tree is therefore a navigable presentation of the explicit property relation structure contained in the ontology viewer model, not a complete visualization of all logical consequences of the ontology.
