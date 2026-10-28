import { StarIcon as StarredIcon } from "@heroicons/react/20/solid";
import { StarIcon } from "@heroicons/react/24/outline";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { TFunction } from "i18next";
import { Link } from "react-router";
import { itemIdOf } from "../../../../api/content/processDefinitions";
import { termLabel } from "../../../../api/content/processTermWords";
import type { WorkflowListing, WorkflowSummary } from "../../../../api/content/workflowsApi";
import { appPaths } from "../../../../shared/routing/appPaths";
import AppButton from "../../../../ui/buttons/AppButton";
import IconButton from "../../../../ui/buttons/IconButton";
import Chip from "../../../../ui/feedback/Chip";
import EmptyState from "../../../../ui/feedback/EmptyState";
import StatusMessage from "../../../../ui/feedback/StatusMessage";
import ChoiceCard from "../../../../ui/forms/ChoiceCard";
import FieldGroup from "../../../../ui/forms/FieldGroup";
import { changePreferences, useUserPreferences } from "../../../profile/preferences/userPreferences";
import { namesText } from "../../stepPlans/planText";
import { workflowGroups, type WorkflowGroup } from "./workflowGroups";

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
 * "Choose another Workflow…" opens the list again. The list is grouped (F97): the person's
 * favourites, the project's Workflows, the DMW basis, and the parts of other Workflows,
 * folded away; then a free Thread (`""`). A star keeps a Workflow among the favourites, in
 * the person's own settings.
 */
export default function WorkflowChoice({ listing, workflow, cameWithWorkflow, requestKey, disabled, onPick }: WorkflowChoiceProps) {
  const { t } = useTranslation();
  const [listOpen, setListOpen] = useState(false);
  const { preferences, status, saving } = useUserPreferences();
  // One star at a time, once the stars are read: each answer replaces the settings shown.
  const starsLocked = status !== "loaded" || saving;
  const groups = workflowGroups(listing?.workflows ?? [], preferences.favouriteWorkflows);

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
  const card = (candidate: WorkflowSummary, marked: boolean) => (
    <WorkflowCard
      key={candidate.reference}
      candidate={candidate}
      name={`${requestKey}-workflow`}
      checked={workflow?.reference === candidate.reference}
      favourite={preferences.favouriteWorkflows.has(itemIdOf(candidate.reference))}
      marked={marked}
      starsLocked={starsLocked}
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
      {groups.map((group) => {
        const title = groupTitle(group, t);
        const key = `${group.name}:${group.kind?.key ?? ""}`;
        const cards = group.workflows.map((candidate) => card(candidate, group.marksOrigin));
        return group.folded ? (
          <details key={key} open={group.workflows.some((candidate) => candidate.reference === workflow?.reference)}>
            <summary className="app-title cursor-pointer text-xs font-semibold">{title}</summary>
            <div className="mt-2 space-y-2">{cards}</div>
          </details>
        ) : (
          <section key={key} className="space-y-2" aria-label={title}>
            <h4 className="app-title text-xs font-semibold">{title}</h4>
            {cards}
          </section>
        );
      })}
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

/** A group's heading: its origin's, and for a kind group the kind in the server's words, the
 * general Workflow's name or its class's label (processes.md P-19). */
function groupTitle(group: WorkflowGroup, t: TFunction): string {
  const origin = t(`threads.prepare.run.groups.${group.name}`, { count: group.workflows.length });
  if (group.kind === null) {
    return origin;
  }
  const kind = "general" in group.kind
    ? group.kind.general.name ?? group.kind.general.reference
    : termLabel(group.kind.classIri, t) ?? group.kind.classIri;
  return t("threads.prepare.run.groups.kind", { origin, kind });
}

interface WorkflowCardProps {
  candidate: WorkflowSummary;
  name: string;
  checked: boolean;
  favourite: boolean;
  /** Where no group heading says where it comes from: mark the DMW basis or the project. */
  marked: boolean;
  /** The star waits: settings not read yet, or a change still saving. */
  starsLocked: boolean;
  onChoose: () => void;
}

/** One Workflow to choose: what it is part of, a star, and a link to its definition. */
function WorkflowCard({ candidate, name, checked, favourite, marked, starsLocked, onChoose }: WorkflowCardProps) {
  const { t } = useTranslation();
  const item = itemIdOf(candidate.reference);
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
          {marked ? <Chip size="compact">{t(candidate.fromBasis ? "threads.prepare.run.groups.basis" : "threads.prepare.run.groups.project")}</Chip> : null}
          <IconButton
            className="p-0.5"
            label={t(favourite ? "threads.prepare.run.unstar" : "threads.prepare.run.star", { workflow: candidate.name })}
            aria-pressed={favourite}
            disabled={starsLocked}
            onClick={(event) => {
              event.preventDefault();
              void changePreferences({ favouriteWorkflow: { workflow: item, favourite: !favourite } });
            }}
          >
            {favourite ? <StarredIcon className="h-4 w-4 text-amber-500" aria-hidden="true" /> : <StarIcon className="h-4 w-4" aria-hidden="true" />}
          </IconButton>
          <Link to={appPaths.workflow(candidate.reference)} className="app-link text-xs">{t("threads.prepare.run.openWorkflow")}</Link>
        </span>
      }
    />
  );
}
