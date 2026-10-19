import { ROUTE_PATTERNS } from "../app/appPaths";

/**
 * The top-level sections of the app shell (UX review §4). Each is a route; the sidebar
 * follows the active section.
 */
export type AppSectionId = "threads" | "workflows" | "sources" | "ontology" | "reviews" | "data";

export interface AppSection {
  readonly id: AppSectionId;
  readonly path: string;
  readonly labelKey: string;
}

export const APP_SECTIONS: readonly AppSection[] = [
  { id: "threads", path: ROUTE_PATTERNS.threads, labelKey: "sections.threads" },
  { id: "workflows", path: ROUTE_PATTERNS.workflows, labelKey: "sections.workflows" },
  { id: "sources", path: ROUTE_PATTERNS.sources, labelKey: "sections.sources" },
  { id: "ontology", path: ROUTE_PATTERNS.ontology, labelKey: "sections.ontology" },
  { id: "reviews", path: ROUTE_PATTERNS.reviews, labelKey: "sections.reviews" },
  { id: "data", path: ROUTE_PATTERNS.data, labelKey: "sections.data" },
];

/** The section a path belongs to, or `null` outside the sections (for example the profile). */
export function sectionOfPath(pathname: string): AppSectionId | null {
  const section = APP_SECTIONS.find(
    ({ path }) => pathname === path || pathname.startsWith(`${path}/`),
  );
  return section?.id ?? null;
}
