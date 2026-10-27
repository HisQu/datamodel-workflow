import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { appPaths } from "../../../shared/routing/appPaths";
import type { ResourceKind, AccessMode } from "./resourceAccess";
import type { ContextEntry } from "./contextEntries";
import StepContextDetails from "./StepContextDetails";

const ACCESS_MODES: readonly AccessMode[] = ["whole", "selection", "search", "step_input", "session", "file"];
const RESOURCES: readonly ResourceKind[] = [
  "corpus",
  "workspace_files",
  "reference_vocabularies",
  "model",
  "examples",
  "label_list",
  "artifact",
  "earlier_step",
  "thread_history",
  "skills",
  "process_items",
  "change_sets",
  "step_output",
];

/**
 * Beside the graph: for each step of the Workflow, in run order and by the number its card
 * shows, what it reads and writes, how, and what enters an agent's context; with a legend
 * of the properties (workflows.md, As built: resources and context). It is where the
 * Workflow's steps and resources are reached from (F36, I-9): each step and each item read
 * links to its page.
 */
export default function ContextPanel({ entries }: { entries: readonly ContextEntry[] }) {
  const { t } = useTranslation();
  return (
    <aside className="app-card app-context-panel space-y-3 overflow-y-auto p-3" aria-label={t("workflows.context.panelLabel")}>
      <p className="app-text-muted text-xs">{t("workflows.context.intro")}</p>
      <ContextLegend />
      <ol className="space-y-2">
        {entries.map((entry) => (
          <li key={entry.nodeId}>
            <details className="app-context-step" open={entries.length <= 3}>
              <summary className="cursor-pointer text-sm">
                <span className="app-flow-number mr-1.5">{entry.number}</span>
                <span className="app-title font-semibold">{entry.name}</span>
              </summary>
              <div className="space-y-2 pt-2 pl-1">
                <Link to={appPaths.item(entry.reference)} className="app-link text-xs underline" aria-label={t("workflows.context.stepPageNamed", { name: entry.name })}>
                  {t("workflows.context.stepPage")}
                </Link>
                {entry.context === null ? <p className="app-text-muted text-xs">{t("workflows.context.unreadable")}</p> : <StepContextDetails context={entry.context} />}
              </div>
            </details>
          </li>
        ))}
      </ol>
    </aside>
  );
}

function ContextLegend() {
  const { t } = useTranslation();
  return (
    <details className="app-context-legend text-xs">
      <summary className="app-title cursor-pointer font-semibold">{t("workflows.context.legend.title")}</summary>
      <div className="space-y-2 pt-2">
        <section>
          <h4 className="app-title font-semibold">{t("workflows.context.legend.access")}</h4>
          <dl className="space-y-0.5">
            {ACCESS_MODES.map((mode) => (
              <div key={mode} className="flex gap-1.5">
                <dt className={`app-context-access app-context-access-${mode} shrink-0`}>{t(`workflows.context.access.${mode}`)}</dt>
                <dd className="app-text-muted">{t(`workflows.context.accessHelp.${mode}`)}</dd>
              </div>
            ))}
          </dl>
        </section>
        <section>
          <h4 className="app-title font-semibold">{t("workflows.context.legend.resources")}</h4>
          <dl className="space-y-0.5">
            {RESOURCES.map((resource) => (
              <div key={resource} className="flex gap-1.5">
                <dt className="app-title shrink-0 font-medium">{t(`workflows.context.resources.${resource}`)}</dt>
                <dd className="app-text-muted">{t(`workflows.context.resourceHelp.${resource}`)}</dd>
              </div>
            ))}
          </dl>
        </section>
        <p className="app-text-muted">{t("workflows.context.legend.tokens")}</p>
      </div>
    </details>
  );
}
