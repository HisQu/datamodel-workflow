import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { itemIdOf } from "../../../../api/content/processDefinitions";
import type { WorkflowListing, WorkflowSummary } from "../../../../api/content/workflowsApi";
import { appPaths } from "../../../../shared/routing/appPaths";
import AppButton from "../../../../ui/buttons/AppButton";
import EmptyState from "../../../../ui/feedback/EmptyState";
import StatusMessage from "../../../../ui/feedback/StatusMessage";
import ChoiceCard from "../../../../ui/forms/ChoiceCard";
import FieldGroup from "../../../../ui/forms/FieldGroup";

interface WorkflowChoiceProps {
  /** The content version's Workflows; `null` before the project's first content version. */
  listing: WorkflowListing | null;
  /** The chosen Workflow, or `null` for a free Thread. */
  workflow: WorkflowSummary | null;
  /** The person came with this Workflow chosen ("Run this Workflow…"). */
  cameWithWorkflow: boolean;
  requestKey: string;
  disabled: boolean;
  /** A Workflow's item ID, or `""` for a free Thread. */
  onPick: (item: string) => void;
}

/**
 * Which Workflow the run follows (F52). A chosen Workflow, chosen here or before ("Run this
 * Workflow…"), closes the list to its card, so the focus moves on to its inputs (F98);
 * "Choose another Workflow…" opens the list again: the content version's Workflows and a free
 * Thread (`""`).
 */
export default function WorkflowChoice({ listing, workflow, cameWithWorkflow, requestKey, disabled, onPick }: WorkflowChoiceProps) {
  const { t } = useTranslation();
  const [listOpen, setListOpen] = useState(false);
  const workflows = listing?.workflows ?? [];

  if (workflow !== null && !listOpen) {
    return (
      <section className="space-y-2" aria-labelledby={`${requestKey}-workflow`}>
        <h3 id={`${requestKey}-workflow`} className="app-title text-sm font-semibold">{t("threads.prepare.run.workflow")}</h3>
        <div className="app-choice-card app-choice-card-selected flex items-start gap-3 p-3">
          <span className="min-w-0 space-y-0.5">
            <span className="app-choice-title block text-sm">{`${workflow.name} · ${t("threads.prepare.run.steps", { count: workflow.stepCount })}`}</span>
            {workflow.description === "" ? null : <span className="app-choice-description block text-xs">{workflow.description}</span>}
          </span>
          <Link to={appPaths.workflow(workflow.reference)} className="app-link ml-auto shrink-0 text-xs">{t("threads.prepare.run.openWorkflow")}</Link>
        </div>
        <AppButton variant="secondary" size="xs" disabled={disabled} onClick={() => { setListOpen(true); }}>{t("threads.prepare.run.chooseAnother")}</AppButton>
      </section>
    );
  }
  // Chosen before, but not among this content version's Workflows: say so, never fall back to a free Thread unseen.
  const missing = cameWithWorkflow && workflow === null && !listOpen;
  return (
    <FieldGroup legend={t("threads.prepare.run.workflow")} className="space-y-2" disabled={disabled}>
      {missing ? (
        <StatusMessage tone="warning" title={t("threads.prepare.run.chosenMissingTitle")}>
          <p>{t("threads.prepare.run.chosenMissingBody")}</p>
        </StatusMessage>
      ) : null}
      {workflows.map((candidate) => (
        <ChoiceCard
          key={candidate.reference}
          name={`${requestKey}-workflow`}
          checked={workflow?.reference === candidate.reference}
          onChoose={() => { setListOpen(false); onPick(itemIdOf(candidate.reference)); }}
          title={`${candidate.name} · ${t("threads.prepare.run.steps", { count: candidate.stepCount })}`}
          description={candidate.description}
          aside={<Link to={appPaths.workflow(candidate.reference)} className="app-link text-xs">{t("threads.prepare.run.openWorkflow")}</Link>}
        />
      ))}
      <ChoiceCard
        name={`${requestKey}-workflow`}
        checked={workflow === null && !missing}
        onChoose={() => { setListOpen(true); onPick(""); }}
        title={t("threads.prepare.run.free")}
        description={t("threads.prepare.run.freeHint")}
      />
      {listing === null ? (
        <StatusMessage tone="info" title={t("threads.prepare.run.noContentTitle")}>
          <p>{t("threads.prepare.run.noContentBody")}</p>
        </StatusMessage>
      ) : workflows.length === 0 ? (
        <EmptyState size="small">{t("threads.prepare.run.noWorkflows")}</EmptyState>
      ) : null}
    </FieldGroup>
  );
}
