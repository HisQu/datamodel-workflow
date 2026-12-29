import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { ProjectSummary } from "../../api/projectsApi";
import { listOwnMemories, type Memory, type MemoryState } from "../../api/threads/memoriesApi";
import type { UiError } from "../../errors/uiError";
import { useProjectList } from "../../projects/projectContext";
import { useLoad } from "../../shared/loading/useLoad";
import { onMemoriesChanged } from "./memoryEvents";

interface OwnMemories {
  /** What was read last, or `null` before the first answer; shown also while more is read or that failed. */
  readonly memories: readonly Memory[] | null;
  /** The projects the window believes open now, in its list's order. */
  readonly projects: readonly ProjectSummary[];
  /** `loaded` only once the memories of every one of `projects` were read. */
  readonly status: { readonly status: "loading" | "loaded" } | { readonly status: "failed"; readonly error: UiError };
  readonly settled: boolean;
  readonly retry: () => void;
  readonly refresh: () => void;
}

/** How many times a project opened in the window, and at which count each open one last did. */
interface Openings {
  readonly count: number;
  readonly of: ReadonlyMap<string, number>;
}

interface Answer {
  readonly memories: readonly Memory[];
  /** The openings the memories were read after. */
  readonly covers: number;
}

/**
 * The person's own memories in `view`, with the projects to show them under. Two reads answer at their own time, and
 * one rule joins them: a memories read counts for a project only if it was sent after the window last learned that
 * the project is open. So a project that opens, or opens again, is read for once, whatever came before; until that
 * read answers the list is not said to be complete, nor empty, and if it fails the failure shows, with a retry,
 * beside the memories there are; a deleted one never comes back (`MemoryRow`). A project the
 * window learns is refused leaves at once. While the window's list is read again, or fails to be, its last answer
 * stands, less what was refused since.
 */
export function useOwnMemories(view: MemoryState): OwnMemories {
  const { projects, believed, reloadProjects } = useProjectList();
  const [listed, setListed] = useState<readonly ProjectSummary[] | null>(null);
  if (projects.status === "loaded" && projects.value !== listed) setListed(projects.value);
  const open = useMemo(
    () => listed?.filter(({ projectId }) => believed(projectId)?.kind === "open") ?? null,
    [listed, believed],
  );
  const [openings, setOpenings] = useState<Openings>({ count: 0, of: new Map() });
  const now = open === null ? openings : withOpen(openings, open);
  if (now !== openings) setOpenings(now);

  // Before the read's own effect below, so that a read sent in the same step counts for the projects open by then.
  const count = useRef(0);
  useEffect(() => {
    count.current = openings.count;
  }, [openings.count]);
  const load = useCallback(
    async (signal: AbortSignal): Promise<Answer> => {
      const covers = count.current;
      return { memories: await listOwnMemories(view, signal), covers };
    },
    [view],
  );
  const { state: read, failure, settled, reload, refresh, poll } = useLoad(load, { keep: true });
  useEffect(() => onMemoriesChanged(refresh), [refresh]);
  const newest = Math.max(0, ...openings.of.values());
  // The opening still to be read for, by its number: the same one never asks twice.
  const unread = read.status === "loaded" && newest > read.value.covers ? newest : null;
  useEffect(() => {
    if (unread !== null) poll();
  }, [unread, poll]);

  if (open === null) {
    const status = projects.status === "failed" ? projects : ({ status: "loading" } as const);
    return { memories: null, projects: [], status, settled, retry: reloadProjects, refresh };
  }
  const shown = { projects: open, settled, refresh };
  if (read.status !== "loaded") return { ...shown, memories: null, status: read, retry: reload };
  const { memories } = read.value;
  if (failure !== null) return { ...shown, memories, status: { status: "failed", error: failure }, retry: refresh };
  return { ...shown, memories, status: { status: unread === null ? "loaded" : "loading" }, retry: refresh };
}

/** `openings` after the window's open projects became `open`; the same object while they are the same. */
function withOpen(openings: Openings, open: readonly ProjectSummary[]): Openings {
  const ids = open.map(({ projectId }) => projectId);
  if (ids.length === openings.of.size && ids.every((id) => openings.of.has(id))) return openings;
  let count = openings.count;
  const of = new Map(ids.map((id) => [id, openings.of.get(id) ?? (count += 1)]));
  return { count, of };
}
