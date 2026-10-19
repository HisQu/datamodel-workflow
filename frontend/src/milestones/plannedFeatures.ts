/**
 * Features the web app already has a place for, but the v2 server does not serve yet, and
 * the milestone of the MVP build order (architecture §9) that brings each one.
 *
 * This is the only place that says when a feature arrives. When a milestone moves, or an
 * endpoint goes live, change it here; every "coming in milestone Mx" state follows.
 */
export type Milestone = "M1" | "M2" | "M3" | "M4" | "M5" | "M6";

export const PLANNED_FEATURE_MILESTONES = {
  /** Sign-in, sign-up, email verification and password reset (module A, FR-ACCESS-1). */
  accounts: "M1",
  /** Documents of an imported corpus, opened by `ID @ version` (FR-CORPUS-1 to 4). */
  sourceDocuments: "M1",
  /** The project ontology at a version (FR-MODEL-1). */
  ontology: "M2",
  /** Comments and issues attached to items (FR-VERSION-6). */
  issueReports: "M2",
  /** Annotations of a document, as outputs of annotation steps (FR-MODEL-7). */
  annotations: "M3",
  /** Threads and their entry log (FR-THREAD-1 to 9). */
  threads: "M3",
  /** Workflows and their steps (FR-WF-1 to 6). */
  workflows: "M3",
  /** Change-set review with conflict check and curators (FR-VERSION-3 to 5). */
  reviews: "M5",
} as const satisfies Record<string, Milestone>;

export type PlannedFeature = keyof typeof PLANNED_FEATURE_MILESTONES;

export const PLANNED_FEATURES = Object.keys(PLANNED_FEATURE_MILESTONES) as PlannedFeature[];

export function milestoneOf(feature: PlannedFeature): Milestone {
  return PLANNED_FEATURE_MILESTONES[feature];
}
