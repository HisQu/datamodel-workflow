import { useEffect, useMemo, useState } from "react";
import { getRoleItem } from "../../../api/content/itemsApi";
import { toUiError } from "../../../errors/uiError";
import { NO_VIEW_PROFILE, viewProfileOf, type AboxViewProfile } from "./aboxViewModel";

/** The role a project binds its document view to (PG-5, document-view.md DV-2). */
const ABOX_VIEW_ROLE = "abox_view";

/**
 * The document view a result reads with (document-view.md DV-4, DV-5): `generic` where neither its
 * release nor the project binds one, a normal state; `unreadable` where the bound item is no
 * document view or could not be read, which reads generically too but says so once.
 */
export type ViewRead =
  | { readonly kind: "generic" }
  | { readonly kind: "bound"; readonly reference: string; readonly profile: AboxViewProfile }
  | { readonly kind: "unreadable" };

/** The views of a page's releases, by model version, and the project's current one. */
export interface AboxViews {
  readonly releases: ReadonlyMap<string, ViewRead>;
  /** `undefined` while it loads. */
  readonly current: ViewRead | undefined;
}

const GENERIC: ViewRead = { kind: "generic" };
const read = new Map<string, Promise<ViewRead>>();

/**
 * The view bound at `commit` (`null`: the project's latest content), read once a session. A read
 * that failed otherwise than "not bound" is tried again by the next view that asks.
 */
function boundAt(projectId: string, commit: string | null): Promise<ViewRead> {
  const key = `${projectId} ${commit ?? ""}`;
  let view = read.get(key);
  if (view === undefined) {
    view = getRoleItem(projectId, ABOX_VIEW_ROLE, commit).then(
      (item): ViewRead => {
        const profile = viewProfileOf(item.definition);
        return profile === null ? { kind: "unreadable" } : { kind: "bound", reference: item.reference, profile };
      },
      (caught: unknown): ViewRead => {
        const error = toUiError(caught);
        if (error.kind === "problem" && error.problem.code === "resource_not_found" && error.problem.details["resource_kind"] === "role") return GENERIC;
        read.delete(key);
        return { kind: "unreadable" };
      },
    );
    read.set(key, view);
  }
  return view;
}

/**
 * The view a result of the release `commit` reads with: the one its release binds; for a release
 * that binds none, or whose view can't be read, the project's current one, as results read before
 * views had releases (a recorded departure from DV-4: no stored result looks different; the generic
 * view stays for a project that binds none). Unreadable only where no view can be read at all.
 */
async function viewOf(projectId: string, commit: string): Promise<ViewRead> {
  const own = await boundAt(projectId, commit);
  if (own.kind === "bound") return own;
  const current = await boundAt(projectId, null);
  return own.kind === "unreadable" && current.kind !== "bound" ? own : current;
}

/**
 * The views of `projectId`, the project the statements shown belong to, for each content version
 * `commits` their results were written at, and its current one (DV-4). A version still loading is
 * missing; without a project everything reads generically.
 */
export function useAboxViews(projectId: string | null, commits: readonly string[]): AboxViews {
  const versions = [...new Set(commits)].sort().join(" ");
  const key = `${projectId ?? ""} ${versions}`;
  const [loaded, setLoaded] = useState<{ readonly key: string; readonly views: AboxViews }>({ key: "", views: NO_VIEWS });
  useEffect(() => {
    const [project = "", ...wanted] = key.split(" ");
    if (project === "") return;
    let current = true;
    const found = new Map<string, ViewRead>();
    let latest: ViewRead | undefined;
    const settle = () => { if (current) setLoaded({ key, views: { releases: new Map(found), current: latest } }); };
    void boundAt(project, null).then((view) => { latest = view; settle(); });
    for (const commit of wanted.filter((each) => each !== "")) {
      void viewOf(project, commit).then((view) => { found.set(commit, view); settle(); });
    }
    return () => { current = false; };
  }, [key]);
  const generic = useMemo((): AboxViews => ({ releases: new Map(versions.split(" ").filter((each) => each !== "").map((commit) => [commit, GENERIC] as const)), current: GENERIC }), [versions]);
  if (projectId === null) return generic;
  return loaded.key === key ? loaded.views : NO_VIEWS;
}

const NO_VIEWS: AboxViews = { releases: new Map(), current: undefined };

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
