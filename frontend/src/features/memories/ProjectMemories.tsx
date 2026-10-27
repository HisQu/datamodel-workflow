import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { listMemories, type MemoryScope, type MemoryState } from "../../api/threads/memoriesApi";
import { useLoad } from "../../shared/loading/useLoad";
import { FORM_SELECT_CLASS } from "../../ui/styles/formStyles";
import { CATALOGUE_STATES } from "./memoryActions";
import MemoryRow from "./MemoryRow";
import { DEFAULT_MEMORY_VIEW } from "./memoryViews";
import SegmentedControl from "../../ui/navigation/SegmentedControl";
import LoadStatus from "../../ui/feedback/LoadStatus";

interface ProjectMemoriesProps {
  projectId: string;
  /** The state tab to open on. */
  initialView?: MemoryState;
  /** Show only this scope and leave out the scope filter and the project's controls ("My memories"). */
  onlyScope?: MemoryScope;
}

/**
 * The memory catalogue of a project (memory.md MEM-7): project memories and the reader's
 * own personal ones, by state, with what each person may do. The page around it names it.
 * The agent memory policy is in the settings (ADR-0031 D5); cleanup is the library's "Clean
 * up memories" Workflow (MEM-6).
 */
export default function ProjectMemories({ projectId, initialView = DEFAULT_MEMORY_VIEW, onlyScope }: ProjectMemoriesProps) {
  const { t } = useTranslation();
  const [view, setView] = useState<MemoryState>(initialView);
  const [chosenScope, setScope] = useState<MemoryScope | null>(null);
  const scope = onlyScope ?? chosenScope;
  const loadMemories = useCallback((signal: AbortSignal) => listMemories(projectId, view, scope, signal), [projectId, view, scope]);
  const memories = useLoad(loadMemories);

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
        {onlyScope === undefined ? (
          <div className="w-44">
            <select className={FORM_SELECT_CLASS} value={scope ?? ""} aria-label={t("memories.scopeFilter")} onChange={(event) => { setScope(event.target.value === "" ? null : (event.target.value as MemoryScope)); }}>
              <option value="">{t("memories.allScopes")}</option>
              <option value="project">{t("memories.scope.project")}</option>
              <option value="personal">{t("memories.scope.personal")}</option>
            </select>
          </div>
        ) : null}
      </div>
      <LoadStatus state={memories.state} loadingLabel={t("common.loading")} onRetry={memories.reload} />
      {memories.state.status === "loaded" && memories.state.value.length === 0 ? <p className="app-text-muted text-sm">{t("memories.empty")}</p> : null}
      {memories.state.status === "loaded" && memories.state.value.length > 0 ? (
        <ul className="space-y-3">
          {memories.state.value.map((memory) => (
            <MemoryRow key={memory.memoryId} projectId={projectId} memory={memory} onChanged={memories.refresh} />
          ))}
        </ul>
      ) : null}
    </section>
  );
}
