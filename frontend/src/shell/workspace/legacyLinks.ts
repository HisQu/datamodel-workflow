import { matchPath } from "react-router";
import { ONTOLOGY_QUERY_KEYS, readOntologySelectionFromQuery, withOntologyView } from "../../features/ontology/ontologySelection";
import { parseContentAddress, parseDocumentAddress } from "../../shared/references/contentReferences";
import { appPaths, pathOfRenamedSection, ROUTE_PATTERNS } from "../../shared/routing/appPaths";
import { addressFrom, mainPathOf, pathnameOf, pathParts, sidePathOf, SPLIT_PARAMETER, type AddressParts } from "./workspaceAddress";
import type { AppPath } from "./workspaceTypes";

/**
 * Old links that named two pages, translated once into a pair of routes (WA-10, SB-03, F90):
 * the workspace opens the main route as a tab and the second one beside it. The pinned
 * version, the segment and the entry anchor stay in the main route.
 *
 * - `<page>?split=<path>` (the split view before tabs) → the page, and the path beside it;
 * - `/documents/<ref>?beside=thread&thread=<id>` → the document, and the Thread beside it;
 * - `…?beside=ontology` with the ontology's keys → the page, and the ontology route beside it;
 * - `/threads/<id>?beside=source` → the Thread, and its subject document beside it, which
 *   only the server knows (`subjectOfThread`).
 *
 * This file is the only code that reads `beside` and `split`. It also says where an address
 * from before the project was part of every address (Q-37) opens: `projectForPlace`, for
 * `ProjectlessPlacePage`, which reads what the address names. The redirect stays (NFR-16).
 */
const BESIDE_PARAMETER = "beside";
const BESIDE_THREAD_PARAMETER = "thread";

export type LegacyLinkTranslation =
  | { readonly kind: "pair"; readonly main: AppPath; readonly side: AppPath | null }
  | { readonly kind: "subjectOfThread"; readonly main: AppPath; readonly threadId: string };

function pathWith(address: AddressParts, query: URLSearchParams): AppPath {
  const search = query.toString();
  return `${address.pathname}${search === "" ? "" : `?${search}`}${address.hash}`;
}

function ontologyRoute(query: URLSearchParams): AppPath {
  const selection = readOntologySelectionFromQuery(query);
  const path = selection.version === null ? appPaths.ontology() : appPaths.ontology({ version: selection.version, termIri: selection.termIri });
  const view = withOntologyView(new URLSearchParams(), selection).toString();
  return view === "" ? path : `${path}?${view}`;
}

/** The pair an old link names, or `null` for an address that names one page. */
export function translateLegacyLink(address: AddressParts): LegacyLinkTranslation | null {
  const query = new URLSearchParams(address.search);
  const beside = query.get(BESIDE_PARAMETER);
  // A `split` wins over `beside`: it is the newer layout.
  const existingSide = sidePathOf(address.search);
  if (beside === null) {
    return query.has(SPLIT_PARAMETER) ? { kind: "pair", main: mainPathOf(address), side: existingSide } : null;
  }
  query.delete(BESIDE_PARAMETER);
  query.delete(SPLIT_PARAMETER);
  // The route table names the Thread, and decodes its ID (a malformed one stays as it is).
  const threadRoute = matchPath(ROUTE_PATTERNS.thread, address.pathname) ?? matchPath(ROUTE_PATTERNS.threadHostOffer, address.pathname);
  const onThread = threadRoute !== null;
  const threadId = query.get(BESIDE_THREAD_PARAMETER);

  if (beside === "ontology") {
    const side = ontologyRoute(query);
    for (const key of Object.values(ONTOLOGY_QUERY_KEYS)) query.delete(key);
    return { kind: "pair", main: pathWith(address, query), side: existingSide ?? side };
  }
  if (beside === "thread" && !onThread) {
    query.delete(BESIDE_THREAD_PARAMETER);
    return { kind: "pair", main: pathWith(address, query), side: existingSide ?? (threadId === null ? null : appPaths.thread(threadId)) };
  }
  const main = pathWith(address, query);
  const routeThreadId = threadRoute?.params["threadId"];
  if (beside === "source" && routeThreadId !== undefined && existingSide === null) {
    return { kind: "subjectOfThread", main, threadId: routeThreadId };
  }
  return { kind: "pair", main, side: existingSide };
}

/**
 * What an address from before Q-37 names that knows its own project: a Run (its entries, its
 * graph, a host offer, a result of it), a batch, a change set under review, an import
 * proposal, a release or a document. `null` for a place that names none (a section, a term, an item at a version):
 * that place opens in the project last worked in.
 */
export type ThingNamed =
  | { readonly kind: "run"; readonly threadId: string }
  | { readonly kind: "batch"; readonly batchId: string }
  | { readonly kind: "review"; readonly changeSetId: string }
  | { readonly kind: "importProposal"; readonly changeSetId: string }
  | { readonly kind: "release"; readonly datasetId: string }
  | { readonly kind: "document"; readonly documentId: string; readonly version: string | null };

/** The place an address from before Q-37 names, after the renamed sections' redirects (`/sources/…` is `/documents/…`). */
export function currentPlaceOf(address: AddressParts): AppPath {
  const renamed = [ROUTE_PATTERNS.legacySources, ROUTE_PATTERNS.legacyOntology, ROUTE_PATTERNS.legacyData].some((pattern) => matchPath(pattern, address.pathname) !== null);
  return renamed ? pathOfRenamedSection(address.pathname, address.search, address.hash) : `${address.pathname}${address.search}${address.hash}`;
}

/** The thing `pathname` names that knows its project, or `null`. */
export function thingNamedBy(pathname: string): ThingNamed | null {
  // Work in preparation is no Run yet: its page finds its project in its intent.
  if (pathname === ROUTE_PATTERNS.threadPreparation) return null;
  for (const pattern of [ROUTE_PATTERNS.thread, ROUTE_PATTERNS.runGraph, ROUTE_PATTERNS.threadHostOffer, ROUTE_PATTERNS.extraction]) {
    const threadId = matchPath(pattern, pathname)?.params["threadId"];
    if (threadId !== undefined) return { kind: "run", threadId };
  }
  for (const pattern of [ROUTE_PATTERNS.batch, ROUTE_PATTERNS.batchVita]) {
    const batchId = matchPath(pattern, pathname)?.params["batchId"];
    if (batchId !== undefined) return { kind: "batch", batchId };
  }
  const changeSetId = matchPath(ROUTE_PATTERNS.review, pathname)?.params["changeSetId"];
  if (changeSetId !== undefined) return { kind: "review", changeSetId };
  const proposalId = matchPath(ROUTE_PATTERNS.importProposal, pathname)?.params["changeSetId"];
  if (proposalId !== undefined) return { kind: "importProposal", changeSetId: proposalId };
  const datasetId = matchPath(ROUTE_PATTERNS.release, pathname)?.params["datasetId"];
  if (datasetId !== undefined) return { kind: "release", datasetId };
  const document = parseDocumentAddress(matchPath(ROUTE_PATTERNS.sourceDocument, pathname)?.params["documentAddress"]);
  if (document !== null && pathname !== ROUTE_PATTERNS.sourcesImport) return { kind: "document", documentId: document.documentId, version: document.version };
  return null;
}

/**
 * A route saved before Q-37 (a tab, a recently closed tab) showed the project then chosen,
 * `lastProject`, and opens in it again; one that names a thing knowing its own project stays
 * without one, for its page to find (`ProjectlessPlacePage`). Without a project last worked
 * in, every route stays as it is.
 */
export function placeSavedRoute(lastProject: string | null, route: AppPath): AppPath {
  const place = currentPlaceOf(pathParts(route));
  return thingNamedBy(pathnameOf(place)) === null ? addressFrom(lastProject, place) : place;
}

/**
 * The project an address from before Q-37 opens in, once the thing it names has said where it
 * lives (`thingProjects`: `null` when it names none or couldn't be read): the thing's own
 * project, else the project last worked in, else the one project the person can open. Never
 * a guess between two: then the person chooses among `choices`.
 */
export type PlaceProject = { readonly kind: "open"; readonly projectId: string } | { readonly kind: "choose"; readonly choices: readonly string[] };

export function projectForPlace(thingProjects: readonly string[] | null, lastProject: string | null, openable: readonly string[]): PlaceProject {
  if (thingProjects !== null) {
    const named = thingProjects.filter((projectId) => openable.includes(projectId));
    // A project the person can't open opens there all the same: its page says so, and where to ask.
    if (named.length === 0 && thingProjects.length === 1 && thingProjects[0] !== undefined) return { kind: "open", projectId: thingProjects[0] };
    if (named.length === 1 && named[0] !== undefined) return { kind: "open", projectId: named[0] };
    if (lastProject !== null && named.includes(lastProject)) return { kind: "open", projectId: lastProject };
    if (named.length > 1) return { kind: "choose", choices: named };
  }
  if (lastProject !== null && openable.includes(lastProject)) return { kind: "open", projectId: lastProject };
  if (openable.length === 1 && openable[0] !== undefined) return { kind: "open", projectId: openable[0] };
  return { kind: "choose", choices: openable };
}

/** The route of a Thread's subject, a document `VersionRef` or a `SegmentRef`, or `null` without one. */
export function subjectRoute(subject: string | null): AppPath | null {
  const address = subject === null ? null : parseContentAddress(subject);
  if (address?.document.version == null) {
    return null;
  }
  return appPaths.sourceDocument({ documentId: address.document.documentId, version: address.document.version }, address.segmentPath);
}
