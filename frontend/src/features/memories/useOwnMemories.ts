import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { ProjectSummary } from "../../api/projectsApi";
import { listOwnMemories, type Memory, type MemoryState } from "../../api/threads/memoriesApi";
import { useProjectList } from "../../projects/projectContext";
import { useLoad, type LoadState } from "../../shared/loading/useLoad";
import { onMemoriesChanged } from "./memoryEvents";

interface OwnMemories {
  readonly memories: readonly Memory[];
  /** The projects the window believes open now, in its list's order. */
  readonly projects: readonly ProjectSummary[];
}

/**
 * The person's own memories in `view`, with the projects to show them under. Two reads answer at their own time, and
 * one rule joins them: a memories read counts for a project only if it was sent after the window last learned that
 * the project is open. So a project that opens, or opens again, is read for once, whatever came before; until then
 * the memories shown stay, and a failure of that read leaves them. A project the window learns is refused leaves at
 * once. While the window's list is read again, or fails to be, its last answer stands, less what was refused since.
 */
export function useOwnMemories(view: MemoryState): {
  readonly state: LoadState<OwnMemories>;
  readonly retry: () => void;
  readonly refresh: () => void;
} {
  const { projects, believed, reloadProjects } = useProjectList();
  const [listed, setListed] = useState<readonly ProjectSummary[] | null>(null);
  if (projects.status === "loaded" && projects.value !== listed) setListed(projects.value);
  const open = useMemo(
    () => listed?.filter(({ projectId }) => believed(projectId)?.kind === "open") ?? null,
    [listed, believed],
  );

  /** How many times a project opened, and at which count each open one last did. */
  const openings = useRef({ count: 0, of: new Map<string, number>() });
  // Before the read below, so that one sent in the same step already counts for the projects open by then.
  useEffect(() => {
    if (open === null) return;
    const known = openings.current;
    const ids = new Set(open.map(({ projectId }) => projectId));
    for (const id of [...known.of.keys()]) if (!ids.has(id)) known.of.delete(id);
    for (const id of ids) if (!known.of.has(id)) known.of.set(id, (known.count += 1));
  }, [open]);

  const load = useCallback(
    async (signal: AbortSignal) => {
      const sentAt = openings.current.count;
      return { sentAt, memories: await listOwnMemories(view, signal) };
    },
    [view],
  );
  const { state: read, reload, refresh, poll } = useLoad(load);
  useEffect(() => onMemoriesChanged(refresh), [refresh]);
  useEffect(() => {
    if (read.status !== "loaded" || open === null) return;
    if ([...openings.current.of.values()].some((openedAt) => openedAt > read.value.sentAt)) poll();
  }, [read, open, poll]);

  if (open === null)
    return {
      state: projects.status === "failed" ? projects : { status: "loading" },
      retry: reloadProjects,
      refresh,
    };
  return {
    state:
      read.status === "loaded" ? { status: "loaded", value: { memories: read.value.memories, projects: open } } : read,
    retry: reload,
    refresh,
  };
}
