import { matchRoutes, type Params } from "react-router";
import { resultKeyAt } from "../references/threadReferences";
import { PREPARATION_INTENT_PARAMETER, ROUTE_PATTERNS } from "./appPaths";
import { ONTOLOGY_SLICE_PARAMETER, parseSliceAddress } from "./sliceAddress";

export type RouteKey = keyof typeof ROUTE_PATTERNS;

/** A thing an address names that belongs to one project, and can be asked which. */
export type ThingKind =
  | "run"
  | "hostOffer"
  | "preparation"
  | "batch"
  | "review"
  | "importProposal"
  | "result"
  | "release"
  | "document"
  | "dataModelVersion"
  | "item";

/**
 * Where a route lives (Q-37): a page outside every project, a section of a project, or a
 * thing of one kind, named by its route parameter `by` (a preparation by its query parameter,
 * a result by its whole key, a host offer by its Run and its own ID).
 * A thing is shown only in its own project's address (`PlaceGate`).
 */
export type RouteScope = "outside" | "section" | { readonly thing: ThingKind; readonly by: string };

const run = { thing: "run", by: "threadId" } as const;
const batch = { thing: "batch", by: "batchId" } as const;
const dataModelVersion = { thing: "dataModelVersion", by: "ontologyVersion" } as const;
const item = { thing: "item", by: "itemReference" } as const;

/**
 * Where every route lives (Q-37), the one authority: the work tabs' route tables are derived
 * from it (`appRoutes.tsx`). A page outside every project needs its reason in
 * `frontend/scripts/project-routes-baseline.json` (`check-project-routes.mjs`): what names a
 * place never depends on a chosen project.
 */
export const ROUTE_SCOPES: Readonly<Record<RouteKey, RouteScope>> = {
  newTab: "outside",
  landing: "outside",
  login: "outside",
  firstAdministratorSetup: "outside",
  invitationAcceptance: "outside",
  joinLink: "outside",
  verifyEmail: "outside",
  waitingApproval: "outside",
  forgotPassword: "outside",
  resetPassword: "outside",
  register: "outside",
  profile: "outside",
  profilePreferences: "outside",
  profileConnectors: "outside",
  profileMemories: "outside",
  connectorPairing: "outside",
  connectionCallback: "outside",
  connectorSetup: "outside",
  administrationAccounts: "outside",
  administrationServerKeys: "outside",
  administrationInstallation: "outside",
  administrationResearchSpace: "outside",
  administrationGroups: "outside",
  administrationGroup: "outside",
  administrationDeletedProjects: "outside",
  projects: "outside",
  projectSettings: "section",
  projectSettingsAccess: "section",
  projectSettingsGroup: "section",
  projectSettingsRules: "section",
  projectSettingsHistory: "section",
  projectSettingsGeneral: "section",
  legacyProjectSettings: "outside",
  projectIssues: "section",
  sources: "section",
  sourcesImport: "section",
  sourceDocument: { thing: "document", by: "documentAddress" },
  // A round names its project itself; its pages read it by its ID, in the tab's project.
  newReadingRound: "section",
  readingRound: "section",
  readingRoundDocument: "section",
  legacySources: "section",
  ontology: "section",
  ontologyVersion: dataModelVersion,
  ontologyTerm: dataModelVersion,
  ontologyVersionOverview: dataModelVersion,
  instances: "section",
  // Its own thing, not its Run's: whoever may read the result may not read the Run that made it.
  extraction: { thing: "result", by: "entry" },
  formerChecks: "section",
  legacyRegests: "section",
  formerReleases: "section",
  release: { thing: "release", by: "datasetId" },
  legacyOntology: "section",
  legacyData: "section",
  memories: "outside",
  threads: "section",
  threadPreparation: { thing: "preparation", by: PREPARATION_INTENT_PARAMETER },
  thread: run,
  runGraph: run,
  // Its own thing: whoever is offered a Run may not be able to open it.
  threadHostOffer: { thing: "hostOffer", by: "offerId" },
  batch,
  batchVita: batch,
  workflows: "section",
  newWorkflow: "section",
  newStep: "section",
  newTool: "section",
  newArtifact: "section",
  newSkill: "section",
  newLabelList: "section",
  newCapabilityOverrides: "section",
  workflow: { thing: "item", by: "workflowAddress" },
  reviews: "section",
  review: { thing: "review", by: "changeSetId" },
  importProposal: { thing: "importProposal", by: "changeSetId" },
  item,
  itemEdit: item,
  issueReport: "outside",
  help: "outside",
  helpPage: "outside",
  legacyGuide: "outside",
};

/** The Data model's routes, which show a Run's slice when the query names one (`?slice=`, F95): the Run is the thing the place names. */
const SLICE_ROUTES: ReadonlySet<RouteKey> = new Set<RouteKey>(["ontology", "ontologyVersion", "ontologyTerm"]);

const ROUTE_KEYS = Object.keys(ROUTE_PATTERNS) as RouteKey[];
const KEY_OF_PATTERN = new Map<string, RouteKey>(ROUTE_KEYS.map((key) => [ROUTE_PATTERNS[key], key]));
const PATTERN_ROUTES = ROUTE_KEYS.map((key) => ({ id: key, path: ROUTE_PATTERNS[key] }));

/** Where the route with path `pattern`, one of `ROUTE_PATTERNS`, lives. */
export function scopeOfPattern(pattern: string): RouteScope {
  const key = KEY_OF_PATTERN.get(pattern);
  if (key === undefined) throw new Error(`${pattern} is no route of ROUTE_PATTERNS`);
  return ROUTE_SCOPES[key];
}

/** The route `pathname` takes, ranked as a router ranks them (`/documents/import` before `/documents/:documentAddress`), with its parameters. */
function routeOf(pathname: string): { readonly key: RouteKey; readonly params: Params } | null {
  const match = matchRoutes(PATTERN_ROUTES, pathname)?.[0];
  return match === undefined ? null : { key: match.route.id, params: match.params };
}

/** Whether `pathname` is a page outside every project (signing in, the profile, administration, the projects list). */
export function isOutsideProjects(pathname: string): boolean {
  const route = routeOf(pathname);
  return route !== null && ROUTE_SCOPES[route.key] === "outside";
}

/**
 * A thing a place names: its kind and what names it (a preparation: the place's whole query; a result: its key; a host
 * offer: `<Run>/<offer>`).
 */
export interface ThingNamed {
  readonly kind: ThingKind;
  readonly id: string;
}

/** The thing `pathname` (with its query `search`) names, or `null` for a section or a page outside every project; a Data model place showing a Run's slice names that Run. */
export function thingNamedBy(pathname: string, search = ""): ThingNamed | null {
  const route = routeOf(pathname);
  const slice =
    route !== null && SLICE_ROUTES.has(route.key)
      ? parseSliceAddress(new URLSearchParams(search).get(ONTOLOGY_SLICE_PARAMETER))
      : null;
  if (slice !== null) return { kind: "run", id: slice.threadId };
  const scope = route === null ? null : ROUTE_SCOPES[route.key];
  if (route === null || scope === null || typeof scope !== "object") return null;
  if (scope.thing === "preparation")
    return new URLSearchParams(search).has(scope.by) ? { kind: "preparation", id: search } : null;
  const id = route.params[scope.by];
  if (id === undefined || id === "") return null;
  const { threadId = "" } = route.params;
  if (scope.thing === "hostOffer") return { kind: "hostOffer", id: `${threadId}/${id}` };
  if (scope.thing !== "result") return { kind: scope.thing, id };
  return { kind: "result", id: resultKeyAt(threadId, id, new URLSearchParams(search).get("revision")) };
}
