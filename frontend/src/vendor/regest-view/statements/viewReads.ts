import type { AboxViews, ViewRead } from "../host";
import { NO_VIEW_PROFILE, type AboxViewProfile } from "./statementModel";

/** Which view a release reads with: results that read with the same one form one group on a page (document-view.md). */
export function viewGroup(view: ViewRead | undefined): string {
  return view?.kind === "bound" ? view.reference : (view?.kind ?? "");
}

/** The profile a view read lays statements out by: the generic one unless a view is bound. */
export function profileOf(view: ViewRead | undefined): AboxViewProfile {
  return view?.kind === "bound" ? view.profile : NO_VIEW_PROFILE;
}

/**
 * The one profile a page of several results lays its shared parts out by (its header, sections and
 * cards): the view all their releases read with, the same item version; where they differ, the
 * project's current one, as before views had releases.
 */
export function sharedProfile({ releases, current }: AboxViews, commits: readonly string[]): AboxViewProfile {
  const reads = [...new Set(commits)].map((commit) => releases.get(commit));
  const [first] = reads;
  const agree = first?.kind === "bound" && reads.every((view) => view?.kind === "bound" && view.reference === first.reference);
  return agree ? first.profile : profileOf(current);
}
