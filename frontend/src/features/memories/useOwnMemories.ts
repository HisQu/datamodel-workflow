import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { ProjectSummary } from "../../api/projectsApi";
import { listOwnMemories, type Memory, type MemoryState } from "../../api/threads/memoriesApi";
import { isAbortError } from "../../api/http/httpClient";
import { reportUiError, toUiError, type UiError } from "../../errors/uiError";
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
  readonly retry: () => void;
  readonly refresh: () => void;
}

/** How many times a project opened in the window, and at which count each open one last did. */
interface Openings {
  readonly count: number;
  readonly of: ReadonlyMap<string, number>;
}

interface Answer {
  readonly view: MemoryState;
  readonly memories: readonly Memory[];
  /** The openings the memories were read after, and those the newest read was sent after, had it answered or not. */
  readonly covers: number;
  readonly asked: number;
  /** The changes to memories it was read after: one read before a later change is never fallen back to. */
  readonly changes: number;
  /** Why the newest read, sent for a project that opened since `covers`, brought nothing. */
  readonly failure: UiError | null;
}

/**
 * The person's own memories in `view`, with the projects to show them under. Two reads answer at their own time, and
 * one rule joins them: a memories read counts for a project only if it was sent after the window last learned that
 * the project is open. So a project that opens, or opens again, is read for once, whatever came before; until that
 * read answers the list is not said to be complete, nor empty, and if it fails the failure shows, with a retry,
 * beside the memories there are, unless one was changed since: a deleted memory never comes back. A project the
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
  const last = useRef<Answer | null>(null);
  const changed = useRef(0);
  const load = useCallback(
    async (signal: AbortSignal): Promise<Answer> => {
      const asked = count.current;
      const changes = changed.current;
      const before = last.current?.view === view && last.current.changes === changes ? last.current : null;
      try {
        const memories = await listOwnMemories(view, signal);
        const answer = { view, memories, covers: asked, asked, changes, failure: null };
        if (!signal.aborted) last.current = answer;
        return answer;
      } catch (caught) {
        if (before === null || before.covers >= asked || signal.aborted || isAbortError(caught)) throw caught;
        const failure = toUiError(caught);
        reportUiError(failure);
        return { ...before, asked, failure };
      }
    },
    [view],
  );
  const { state: read, reload, refresh: readAgain, poll } = useLoad(load);
  const refresh = useCallback(() => {
    changed.current += 1;
    readAgain();
  }, [readAgain]);
  useEffect(() => onMemoriesChanged(refresh), [refresh]);
  const newest = Math.max(0, ...openings.of.values());
  // The opening still to be read for, by its number: the same one never asks twice.
  const unread = read.status === "loaded" && newest > read.value.asked ? newest : null;
  useEffect(() => {
    if (unread !== null) poll();
  }, [unread, poll]);

  if (open === null) {
    const status = projects.status === "failed" ? projects : ({ status: "loading" } as const);
    return { memories: null, projects: [], status, retry: reloadProjects, refresh };
  }
  if (read.status !== "loaded") return { memories: null, projects: open, status: read, retry: reload, refresh };
  const { memories, failure } = read.value;
  if (failure !== null)
    return { memories, projects: open, status: { status: "failed", error: failure }, retry: readAgain, refresh };
  return {
    memories,
    projects: open,
    status: { status: unread === null ? "loaded" : "loading" },
    retry: reload,
    refresh,
  };
}

/** `openings` after the window's open projects became `open`; the same object while they are the same. */
function withOpen(openings: Openings, open: readonly ProjectSummary[]): Openings {
  const ids = open.map(({ projectId }) => projectId);
  if (ids.length === openings.of.size && ids.every((id) => openings.of.has(id))) return openings;
  let count = openings.count;
  const of = new Map(ids.map((id) => [id, openings.of.get(id) ?? (count += 1)]));
  return { count, of };
}
