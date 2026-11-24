import { useEffect, useMemo, useState } from "react";
import { getRoleItem } from "../../../api/content/itemsApi";
import { toUiError } from "../../../errors/uiError";
import { NO_VIEW_PROFILE, viewProfileOf, type AboxViewProfile } from "./aboxViewModel";

/** The role a project binds its document view to (PG-5, document-view.md DV-2). */
const ABOX_VIEW_ROLE = "abox_view";

/**
 * The document view a project binds at one content version (document-view.md DV-4, DV-5):
 * `generic` where it binds none, a normal state; `unreadable` where the bound item is no document
 * view or could not be read, which reads generically too but says so once.
 */
export type ViewRead =
  | { readonly kind: "generic" }
  | { readonly kind: "bound"; readonly reference: string; readonly profile: AboxViewProfile }
  | { readonly kind: "unreadable" };

const GENERIC: ViewRead = { kind: "generic" };
const read = new Map<string, Promise<ViewRead>>();

/**
 * The view bound at `commit`, read once a session: a content version never changes. A read that
 * failed otherwise than "not bound" is tried again by the next view that asks.
 */
function viewAt(projectId: string, commit: string): Promise<ViewRead> {
  const key = `${projectId} ${commit}`;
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
 * The view of `projectId`, the project the statements shown belong to, at each content version
 * `commits` their results were written at (DV-4): each result reads with its own release's view,
 * never the project's latest. A version still loading is missing; without a project every version
 * reads generically.
 */
export function useAboxViews(projectId: string | null, commits: readonly string[]): ReadonlyMap<string, ViewRead> {
  const versions = [...new Set(commits)].sort().join(" ");
  const key = `${projectId ?? ""} ${versions}`;
  const [loaded, setLoaded] = useState<{ readonly key: string; readonly views: ReadonlyMap<string, ViewRead> }>({ key: "", views: new Map() });
  useEffect(() => {
    const [project = "", ...wanted] = key.split(" ");
    if (project === "") return;
    let current = true;
    const found = new Map<string, ViewRead>();
    for (const commit of wanted.filter((each) => each !== "")) {
      void viewAt(project, commit).then((view) => {
        found.set(commit, view);
        if (current) setLoaded({ key, views: new Map(found) });
      });
    }
    return () => { current = false; };
  }, [key]);
  const generic = useMemo(() => new Map(versions.split(" ").filter((each) => each !== "").map((commit) => [commit, GENERIC] as const)), [versions]);
  if (projectId === null) return generic;
  return loaded.key === key ? loaded.views : NO_VIEWS;
}

const NO_VIEWS: ReadonlyMap<string, ViewRead> = new Map();

/** The profile a view read lays statements out by: the generic one unless a view is bound. */
export function profileOf(view: ViewRead | undefined): AboxViewProfile {
  return view?.kind === "bound" ? view.profile : NO_VIEW_PROFILE;
}

/**
 * The one profile a page of several results lays its shared parts out by (its header, sections and
 * cards): the view all their versions bind, the same item version; the generic one where they
 * differ or bind none. Each statement is still laid out by its own version's view.
 */
export function sharedProfile(views: ReadonlyMap<string, ViewRead>, commits: readonly string[]): AboxViewProfile {
  const reads = [...new Set(commits)].map((commit) => views.get(commit));
  const [first] = reads;
  if (first?.kind !== "bound") return NO_VIEW_PROFILE;
  return reads.every((view) => view?.kind === "bound" && view.reference === first.reference) ? first.profile : NO_VIEW_PROFILE;
}
