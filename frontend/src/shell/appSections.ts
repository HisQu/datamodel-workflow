import { ROUTE_PATTERNS } from "../shared/routing/appPaths";

/**
 * The top-level sections of the app shell (UX review §4). Each is a route; the sidebar
 * follows the active section.
 */
export type AppSectionId = "threads" | "workflows" | "sources" | "ontology" | "reviews" | "memories";

export interface AppSection {
  readonly id: AppSectionId;
  readonly path: string;
  readonly labelKey: string;
  /** Whether the section has a sidebar; a page that needs only the full width has none. */
  readonly sidebar: boolean;
}

export const APP_SECTIONS: readonly AppSection[] = [
  // The four pages of F19, in his order: Documents, Threads, Workflows, Data model.
  { id: "sources", path: ROUTE_PATTERNS.sources, labelKey: "sections.sources", sidebar: true },
  { id: "threads", path: ROUTE_PATTERNS.threads, labelKey: "sections.threads", sidebar: true },
  { id: "workflows", path: ROUTE_PATTERNS.workflows, labelKey: "sections.workflows", sidebar: true },
  // The Data model has tabs and a version picker above its content, no sidebar (F11).
  { id: "ontology", path: ROUTE_PATTERNS.ontology, labelKey: "sections.ontology", sidebar: false },
  // Reviews and Memories leave the bar once P3 has rehomed them into Threads (F19); Data now
  // lives in the Data model's Instances tab (F11).
  { id: "reviews", path: ROUTE_PATTERNS.reviews, labelKey: "sections.reviews", sidebar: true },
  { id: "memories", path: ROUTE_PATTERNS.memories, labelKey: "sections.memories", sidebar: false },
];

/** The sections whose pages sit beside a sidebar. */
export type SidebarSectionId = Extract<AppSectionId, "threads" | "workflows" | "sources" | "reviews">;

/** The section of a path if it has a sidebar, else `null`. */
export function sidebarSectionOfPath(pathname: string): SidebarSectionId | null {
  const id = sectionOfPath(pathname);
  const section = APP_SECTIONS.find((candidate) => candidate.id === id);
  return section?.sidebar === true ? (id as SidebarSectionId) : null;
}

/** The section a path belongs to, or `null` outside the sections (for example the profile). */
export function sectionOfPath(pathname: string): AppSectionId | null {
  const section = APP_SECTIONS.find(
    ({ path }) => pathname === path || pathname.startsWith(`${path}/`),
  );
  return section?.id ?? null;
}
