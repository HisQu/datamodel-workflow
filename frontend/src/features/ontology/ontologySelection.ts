import {
  isOntologyDisplayMode,
  isOntologyViewerPane,
  type OntologyDisplayMode,
  type OntologyViewerPane,
} from "./viewer/types";

/**
 * What the ontology browser shows. `version` and `termIri` name the item, so they belong in
 * the path of the Ontology section; `displayMode` and `pane` are view state, so they live
 * in the query string. Beside a document, all four live in the query string.
 */
export interface OntologySelection {
  /** `null`: the newest version. */
  readonly version: string | null;
  readonly termIri: string | null;
  readonly displayMode: OntologyDisplayMode;
  readonly pane: OntologyViewerPane;
}

const DEFAULT_DISPLAY_MODE: OntologyDisplayMode = "structured";
const DEFAULT_PANE: OntologyViewerPane = "classes";

export const ONTOLOGY_QUERY_KEYS = {
  displayMode: "display",
  pane: "pane",
  version: "ontologyVersion",
  termIri: "term",
} as const;

export function readOntologyView(
  query: URLSearchParams,
): Pick<OntologySelection, "displayMode" | "pane"> {
  const displayMode = query.get(ONTOLOGY_QUERY_KEYS.displayMode);
  const pane = query.get(ONTOLOGY_QUERY_KEYS.pane);
  return {
    displayMode: isOntologyDisplayMode(displayMode) ? displayMode : DEFAULT_DISPLAY_MODE,
    pane: isOntologyViewerPane(pane) ? pane : DEFAULT_PANE,
  };
}

/** The query string with the view state of `selection`; other parameters stay. */
export function withOntologyView(query: URLSearchParams, selection: OntologySelection): URLSearchParams {
  const next = new URLSearchParams(query);
  setOrDelete(next, ONTOLOGY_QUERY_KEYS.displayMode, selection.displayMode, DEFAULT_DISPLAY_MODE);
  setOrDelete(next, ONTOLOGY_QUERY_KEYS.pane, selection.pane, DEFAULT_PANE);
  return next;
}

/** The query string with the whole selection, for the ontology beside a document. */
export function withOntologySelection(query: URLSearchParams, selection: OntologySelection): URLSearchParams {
  const next = withOntologyView(query, selection);
  setOrDelete(next, ONTOLOGY_QUERY_KEYS.version, selection.version, null);
  setOrDelete(next, ONTOLOGY_QUERY_KEYS.termIri, selection.termIri, null);
  return next;
}

export function readOntologySelectionFromQuery(query: URLSearchParams): OntologySelection {
  return {
    ...readOntologyView(query),
    version: query.get(ONTOLOGY_QUERY_KEYS.version),
    termIri: query.get(ONTOLOGY_QUERY_KEYS.termIri),
  };
}

function setOrDelete(query: URLSearchParams, key: string, value: string | null, defaultValue: string | null) {
  if (value === null || value === defaultValue) {
    query.delete(key);
  } else {
    query.set(key, value);
  }
}
