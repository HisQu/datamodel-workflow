import { useState, type ReactNode } from "react";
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
import WorkflowGroupList from "../../../workflows/list/WorkflowGroupList";
import { namesText } from "../../stepPlans/planText";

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
 * "Choose another Workflow…" opens the list again. The list is every Workflow list's
 * (`WorkflowGroupList`, F97, F111), then a free Thread (`""`).
 */
export default function WorkflowChoice({ listing, workflow, cameWithWorkflow, requestKey, disabled, onPick }: WorkflowChoiceProps) {
  const { t } = useTranslation();
  const [listOpen, setListOpen] = useState(false);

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
  const card = (candidate: WorkflowSummary, marks: ReactNode) => (
    <WorkflowCard
      key={candidate.reference}
      candidate={candidate}
      name={`${requestKey}-workflow`}
      checked={workflow?.reference === candidate.reference}
      marks={marks}
      onChoose={() => { setListOpen(false); onPick(itemIdOf(candidate.reference)); }}
    />
  );
  return (
    <FieldGroup legend={t("threads.prepare.run.workflow")} className="space-y-3" disabled={disabled}>
      {missing ? (
        <StatusMessage tone="warning" title={t("threads.prepare.run.chosenMissingTitle")}>
          <p>{t("threads.prepare.run.chosenMissingBody")}</p>
        </StatusMessage>
      ) : null}
      <WorkflowGroupList workflows={listing?.workflows ?? []} row={card} current={workflow?.reference ?? null} />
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
      ) : listing.workflows.length === 0 ? (
        <EmptyState size="small">{t("threads.prepare.run.noWorkflows")}</EmptyState>
      ) : null}
    </FieldGroup>
  );
}

interface WorkflowCardProps {
  candidate: WorkflowSummary;
  name: string;
  checked: boolean;
  /** Its origin mark and star, from the list. */
  marks: ReactNode;
  onChoose: () => void;
}

/** One Workflow to choose: what it is part of, its marks, and a link to its definition. */
function WorkflowCard({ candidate, name, checked, marks, onChoose }: WorkflowCardProps) {
  const { t } = useTranslation();
  const partOf = candidate.partOf.map((parent) => parent.name);
  return (
    <ChoiceCard
      name={name}
      checked={checked}
      onChoose={onChoose}
      title={`${candidate.name} · ${t("threads.prepare.run.steps", { count: candidate.stepCount })}`}
      description={
        <>
          {candidate.description}
          {partOf.length === 0 ? null : <span className="block">{t("threads.prepare.run.partOf", { workflows: namesText(partOf, t) })}</span>}
        </>
      }
      aside={
        <span className="flex items-center gap-2">
          {marks}
          <Link to={appPaths.workflow(candidate.reference)} className="app-link text-xs">{t("threads.prepare.run.openWorkflow")}</Link>
        </span>
      }
    />
  );
}
