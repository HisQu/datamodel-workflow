import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { listMemories, readMemoryPolicy, runMemoryCleanup, type CleanupReport, type MemoryScope, type MemoryState } from "../../api/threads/memoriesApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { useLoad } from "../../shared/loading/useLoad";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import LoadingIndicator from "../../ui/feedback/LoadingIndicator";
import { FORM_SELECT_CLASS } from "../../ui/styles/formStyles";
import { CATALOGUE_STATES } from "./memoryActions";
import MemoryPolicyControls from "./MemoryPolicyControls";
import MemoryRow from "./MemoryRow";
import { DEFAULT_MEMORY_VIEW } from "./memoryViews";

interface ProjectMemoriesProps {
  projectId: string;
  /** The state tab to open on. */
  initialView?: MemoryState;
  /** Show only this scope and leave out the scope filter and the project's controls ("My memories"). */
  onlyScope?: MemoryScope;
}

/**
 * The memory catalogue of a project (memory.md MEM-7): project memories and the reader's
 * own personal ones, by state, with what each person may do, the agent memory policy, and
 * **Run cleanup now** for project administrators. The page around it names it.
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
      {onlyScope === undefined ? <ProjectControls projectId={projectId} onCleanedUp={memories.refresh} /> : null}
      <div className="flex flex-wrap items-center gap-2">
        <div role="tablist" aria-label={t("memories.stateFilter")} className="flex gap-1">
          {CATALOGUE_STATES.map((state) => (
            <AppButton key={state} role="tab" aria-selected={view === state} size="sm" variant={view === state ? "primary" : "ghost"} onClick={() => { setView(state); }}>
              {t(`memories.state.${state}`)}
            </AppButton>
          ))}
        </div>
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
      {memories.state.status === "loading" ? <LoadingIndicator label={t("common.loading")} /> : null}
      {memories.state.status === "failed" ? <ErrorNotice error={memories.state.error} onRetry={memories.reload} /> : null}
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

/** What agents do with memories in this project, and for its administrators the cleanup. */
function ProjectControls({ projectId, onCleanedUp }: { projectId: string; onCleanedUp: () => void }) {
  const loadPolicy = useCallback((signal: AbortSignal) => readMemoryPolicy(projectId, signal), [projectId]);
  const policy = useLoad(loadPolicy);
  if (policy.state.status === "failed") {
    return <ErrorNotice error={policy.state.error} onRetry={policy.reload} compact={true} />;
  }
  if (policy.state.status !== "loaded") {
    return null;
  }
  return (
    <div className="flex flex-wrap items-center justify-between gap-2">
      <MemoryPolicyControls projectId={projectId} policy={policy.state.value} onChanged={policy.refresh} />
      {policy.state.value.mayChange ? <CleanupButton projectId={projectId} onDone={onCleanedUp} /> : null}
    </div>
  );
}

function CleanupButton({ projectId, onDone }: { projectId: string; onDone: () => void }) {
  const { t } = useTranslation();
  const { state, submit } = useSubmission();
  const [report, setReport] = useState<CleanupReport | null>(null);
  const run = () => {
    submit(async () => {
      setReport(await runMemoryCleanup(projectId));
      onDone();
    });
  };
  return (
    <div className="flex items-center gap-2 text-xs">
      {report === null ? null : <span className="app-text-muted">{t("memories.cleanupReport", { ...report })}</span>}
      <AppButton size="sm" disabled={state.status === "submitting"} onClick={run}>{t("memories.runCleanup")}</AppButton>
      {state.status === "failed" ? <ErrorNotice error={state.error} compact={true} /> : null}
    </div>
  );
}
