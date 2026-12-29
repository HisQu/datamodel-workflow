import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { MemoryState } from "../../api/threads/memoriesApi";
import { readLastProject } from "../../projects/lastProject";
import { memoriesByProject } from "./memoriesByProject";
import { CATALOGUE_STATES, deferredToItsThread } from "./memoryActions";
import MemoryRow from "./MemoryRow";
import { useOwnMemories } from "./useOwnMemories";
import Section from "../../ui/forms/Section";
import SegmentedControl from "../../ui/navigation/SegmentedControl";
import EmptyState from "../../ui/feedback/EmptyState";
import LoadStatus from "../../ui/feedback/LoadStatus";

/**
 * The signed-in person's memories of every project they can open (memory.md MEM-7), by state,
 * then by project, with what they may do with each. The page around it names it; cleanup is the
 * library's "Clean up memories" Workflow (MEM-6). `useOwnMemories` says which projects show.
 */
export default function MemoryCatalogue() {
  const { t } = useTranslation();
  const [view, setView] = useState<MemoryState>("active");
  // Kept while the page is open, so its projects don't change places under the reader.
  const [lastProject] = useState(readLastProject);
  const { memories, projects, status, settled, retry, refresh } = useOwnMemories(view);
  const groups = memoriesByProject(memories ?? [], projects, lastProject);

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
      <LoadStatus state={status} loadingLabel={t("common.loading")} onRetry={retry} />
      {status.status === "loaded" && groups.length === 0 ? <EmptyState>{t("memories.empty")}</EmptyState> : null}
      {groups.map(({ project, memories: own }) => (
        <Section key={project.projectId} title={project.name}>
          <ul className="space-y-3">
            {own.map((memory) => (
              <MemoryRow
                key={memory.memoryId}
                projectId={project.projectId}
                memory={memory}
                settled={settled}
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
