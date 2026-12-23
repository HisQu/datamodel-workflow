/**
 * The data model: its terms, their names and pages. Code outside the folder imports only what is
 * exported here (DR-A-08).
 */
/** The data model's terms at the model versions a view shows statements of (F94). */
export { declaredNamespaces, termCardsOf, termName, useTermCardsByCommit, type TermCards } from "./terms/termNames";
/** Labels in the reader's language first, for names a project gives in several (C-B7 AB-5 profile titles). */
export { orderedLabels } from "./viewer/ontologyModel";
/** The Data model's term hierarchy, narrowed to the terms a change set touches, as a review shows it (#240). */
export { buildOntologyViewerModel, narrowedTree } from "./viewer/ontologyModel";
export { default as OntologyHierarchyTree } from "./viewer/OntologyHierarchyTree";
export { ONTOLOGY_ENTITY_TYPES, compactIri } from "./viewer/types";
/** An ontology module's or shapes graph's own terms at one exact version: the item page's `data_model` viewer
 * (#287). */
export { default as ItemDataModel } from "./browse/ItemDataModel";
