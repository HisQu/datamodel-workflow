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

/**
 * The memory catalogue of a project (memory.md MEM-7): project memories and the reader's
 * own personal ones, by state, with what each person may do, the agent memory policy, and
 * **Run cleanup now** for project administrators.
 */
export default function ProjectMemories({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const [view, setView] = useState<MemoryState>("active");
  const [scope, setScope] = useState<MemoryScope | null>(null);
  const loadMemories = useCallback((signal: AbortSignal) => listMemories(projectId, view, scope, signal), [projectId, view, scope]);
  const loadPolicy = useCallback((signal: AbortSignal) => readMemoryPolicy(projectId, signal), [projectId]);
  const memories = useLoad(loadMemories);
  const policy = useLoad(loadPolicy);

  return (
    <section className="space-y-2" aria-labelledby="project-memories">
      <h3 id="project-memories" className="app-title text-sm font-semibold">{t("memories.title")}</h3>
      <p className="app-text-muted text-xs">{t("memories.explanation")}</p>
      {policy.state.status === "loaded" ? (
        <div className="flex flex-wrap items-center justify-between gap-2">
          <MemoryPolicyControls projectId={projectId} policy={policy.state.value} onChanged={policy.refresh} />
          {policy.state.value.mayChange ? <CleanupButton projectId={projectId} onDone={memories.refresh} /> : null}
        </div>
      ) : null}
      {policy.state.status === "failed" ? <ErrorNotice error={policy.state.error} onRetry={policy.reload} compact={true} /> : null}
      <div className="flex flex-wrap items-center gap-2">
        <div role="tablist" aria-label={t("memories.stateFilter")} className="flex gap-1">
          {CATALOGUE_STATES.map((state) => (
            <AppButton key={state} role="tab" aria-selected={view === state} size="sm" variant={view === state ? "primary" : "ghost"} onClick={() => { setView(state); }}>
              {t(`memories.state.${state}`)}
            </AppButton>
          ))}
        </div>
        <select className={`${FORM_SELECT_CLASS} w-40`} value={scope ?? ""} aria-label={t("memories.scopeFilter")} onChange={(event) => { setScope(event.target.value === "" ? null : (event.target.value as MemoryScope)); }}>
          <option value="">{t("memories.allScopes")}</option>
          <option value="project">{t("memories.scope.project")}</option>
          <option value="personal">{t("memories.scope.personal")}</option>
        </select>
      </div>
      {memories.state.status === "loading" ? <LoadingIndicator label={t("common.loading")} /> : null}
      {memories.state.status === "failed" ? <ErrorNotice error={memories.state.error} onRetry={memories.reload} /> : null}
      {memories.state.status === "loaded" && memories.state.value.length === 0 ? <p className="app-text-muted text-sm">{t("memories.empty")}</p> : null}
      {memories.state.status === "loaded" && memories.state.value.length > 0 ? (
        <ul className="space-y-2">
          {memories.state.value.map((memory) => (
            <MemoryRow key={memory.memoryId} projectId={projectId} memory={memory} onChanged={memories.refresh} />
          ))}
        </ul>
      ) : null}
    </section>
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
