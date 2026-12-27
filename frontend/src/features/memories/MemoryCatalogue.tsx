import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import type { ProjectSummary } from "../../api/projectsApi";
import { listOwnMemories, type MemoryState } from "../../api/threads/memoriesApi";
import { readLastProject } from "../../projects/lastProject";
import { useProjectList } from "../../projects/projectContext";
import { useLoad } from "../../shared/loading/useLoad";
import { memoriesByProject } from "./memoriesByProject";
import { CATALOGUE_STATES, deferredToItsThread } from "./memoryActions";
import { onMemoriesChanged } from "./memoryEvents";
import MemoryRow from "./MemoryRow";
import Section from "../../ui/forms/Section";
import SegmentedControl from "../../ui/navigation/SegmentedControl";
import EmptyState from "../../ui/feedback/EmptyState";
import LoadStatus from "../../ui/feedback/LoadStatus";

/**
 * The signed-in person's memories of every project they can open (memory.md MEM-7), by state,
 * then by project, with what they may do with each. The page around it names it; cleanup is the
 * library's "Clean up memories" Workflow (MEM-6). A project the person lost leaves it by the
 * list's own read, which a memory changed anywhere repeats, and by the window's project list; one
 * the window learns is open is read for. While that list is read again, or fails to be, the rows
 * stay, with what a person is typing or being asked in them.
 */
export default function MemoryCatalogue() {
  const { t } = useTranslation();
  const { projects, believed, reloadProjects } = useProjectList();
  const [view, setView] = useState<MemoryState>("active");
  // Kept while the page is open, so its projects don't change places under the reader.
  const [lastProject] = useState(readLastProject);
  const loadMemories = useCallback((signal: AbortSignal) => listOwnMemories(view, signal), [view]);
  const { state: memories, reload, refresh, poll } = useLoad(loadMemories);
  useEffect(() => onMemoriesChanged(refresh), [refresh]);
  const [listed, setListed] = useState<readonly ProjectSummary[] | null>(null);
  if (projects.status === "loaded" && projects.value !== listed) setListed(projects.value);
  // The projects open when the memories were read; one opened since may hold more of them.
  const readFor = useRef<ReadonlySet<string> | null>(null);
  useEffect(() => {
    if (listed === null) return;
    const before = readFor.current;
    readFor.current = new Set(listed.map(({ projectId }) => projectId));
    if (before !== null && listed.some(({ projectId }) => !before.has(projectId))) poll();
  }, [listed, poll]);
  // Refused since that list, also while it is read again: the window's verdict says so.
  const open = listed?.filter(({ projectId }) => believed(projectId)?.kind === "open") ?? null;
  const groups =
    memories.status === "loaded" && open !== null ? memoriesByProject(memories.value, open, lastProject) : null;

  return (
    <section className="space-y-3" aria-label={t("memories.title")}>
      <div className="flex flex-wrap items-center gap-2">
        <SegmentedControl
          label={t("memories.stateFilter")}
          options={CATALOGUE_STATES.map((state) => ({ key: state, label: t(`memories.state.${state}`) }))}
          selected={view}
          onSelect={setView}
          size="regular"
        />
      </div>
      <LoadStatus
        state={open === null ? projects : memories}
        loadingLabel={t("common.loading")}
        onRetry={open === null ? reloadProjects : reload}
      />
      {groups?.length === 0 ? <EmptyState>{t("memories.empty")}</EmptyState> : null}
      {groups?.map(({ project, memories: own }) => (
        <Section key={project.projectId} title={project.name}>
          <ul className="space-y-3">
            {own.map((memory) => (
              <MemoryRow
                key={memory.memoryId}
                projectId={project.projectId}
                memory={memory}
                onChanged={refresh}
                underReview={deferredToItsThread(memory)}
              />
            ))}
          </ul>
        </Section>
      ))}
    </section>
  );
}
