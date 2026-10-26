import { useCallback, useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router";
import { listWorkflows, type WorkflowSummary } from "../../../api/content/workflowsApi";
import { appPaths } from "../../../shared/routing/appPaths";
import { useLoad } from "../../../shared/loading/useLoad";
import { classNames } from "../../../ui/styles/classNames";
import { FORM_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import Chip from "../../../ui/feedback/Chip";
import Field from "../../../ui/forms/Field";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import EmptyState from "../../../ui/feedback/EmptyState";

/**
 * The project's Workflow library at its latest model version (FR-WF-1): name, what it
 * does and how many steps it has. Each opens in the Workflow view.
 */
export default function WorkflowLibrary({ projectId, compact = false }: { projectId: string; compact?: boolean }) {
  const { t } = useTranslation();
  const filterId = useId();
  const [filter, setFilter] = useState("");
  const load = useCallback((signal: AbortSignal) => listWorkflows(projectId, null, signal), [projectId]);
  const { state, reload } = useLoad(load);
  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("workflows.library.loading")} loadingClassName={compact ? "px-4 py-3" : ""} onRetry={reload} compact={compact} />;
  const words = filter.trim().toLowerCase();
  const shown = state.value.workflows.filter((workflow) => words === "" || `${workflow.name} ${workflow.description}`.toLowerCase().includes(words));
  return (
    <div className={compact ? "space-y-2 px-2 py-2" : "space-y-3"}>
      {state.value.workflows.length > 0 ? (
        <>
          <Field id={filterId} labelHidden label={t("workflows.library.filter")}>
            {(control) => (
              <input
                {...control}
                type="search"
                value={filter}
                placeholder={t("workflows.library.filter")}
                className={classNames(FORM_CONTROL_CLASS, "text-sm")}
                onChange={(event) => {
                  setFilter(event.target.value);
                }}
              />
            )}
          </Field>
        </>
      ) : null}
      {shown.length === 0 ? (
        <EmptyState className={compact ? "px-2" : undefined}>
          {state.value.workflows.length === 0 ? t("workflows.library.empty") : t("workflows.library.noMatch")}
        </EmptyState>
      ) : (
        <ul className={compact ? "space-y-1" : "space-y-2"}>
          {shown.map((workflow) => (
            <WorkflowRow key={workflow.reference} workflow={workflow} compact={compact} />
          ))}
        </ul>
      )}
    </div>
  );
}

function WorkflowRow({ workflow, compact }: { workflow: WorkflowSummary; compact: boolean }) {
  const { t } = useTranslation();
  const { workflowAddress } = useParams();
  const current = workflowAddress === workflow.reference;
  return (
    <li>
      <Link
        to={appPaths.workflow(workflow.reference)}
        aria-current={current ? "page" : undefined}
        className={classNames("app-card block space-y-1 hover:shadow", compact ? "p-2" : "p-3", current ? "app-nav-item-active" : "")}
      >
        <span className="flex items-start gap-2">
          <span className="app-title min-w-0 flex-1 text-sm font-semibold">{workflow.name}</span>
          <Chip size="compact" className="shrink-0">{t("workflows.node.steps", { count: workflow.stepCount })}</Chip>
        </span>
        {workflow.description === "" ? null : (
          // Two lines in the sidebar, the whole text on hover; `block` would undo the clamp.
          <span className={classNames("app-text-muted text-xs", compact ? "line-clamp-2" : "block")} title={compact ? workflow.description : undefined}>{workflow.description}</span>
        )}
      </Link>
    </li>
  );
}
