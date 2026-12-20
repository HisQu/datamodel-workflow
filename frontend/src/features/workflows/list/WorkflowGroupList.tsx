import { useId, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { TFunction } from "i18next";
import { itemIdOf } from "../../../api/content/processDefinitions";
import type { WorkflowSummary } from "../../../api/content/workflowsApi";
import Chip from "../../../ui/feedback/Chip";
import EmptyState from "../../../ui/feedback/EmptyState";
import Field from "../../../ui/forms/Field";
import { classNames } from "../../../ui/styles/classNames";
import { FORM_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import SidebarShelf from "../../../ui/layout/SidebarShelf";
import { useUserPreferences } from "../../profile/preferences/userPreferences";
import { namesText } from "../../threads/stepPlans/planText";
import { classText } from "../inputCards/typeWords";
import { ItemHomeMark, itemHomeOf } from "../../items";
import { useRecentWorkflows } from "./useRecentWorkflows";
import WorkflowStar from "./WorkflowStar";
import { matchesSearch, searchWords, workflowGroups, type WorkflowGroup } from "./workflowGroups";

interface WorkflowGroupListProps {
  projectId: string;
  workflows: readonly WorkflowSummary[];
  /** One Workflow's row, as this list uses it; `marks` are its origin mark and star, to place in it. */
  row: (workflow: WorkflowSummary, marks: ReactNode) => ReactNode;
  /** The Workflow this list has open or chosen: a folded group still shows its row. */
  current: string | null;
  /** The list is the Workflows landing page (#275): the project's own categories start open there, and each category
   * keeps its open or closed state apart from the sidebar's. */
  landing?: boolean;
}

/**
 * Every list of Workflows, searched and grouped one way (F97, F111, F123): a search over names,
 * descriptions and inputs, then the person's favourites, the few used most recently in the
 * project, the project's Workflows, the DMW basis, and the parts of other Workflows; each
 * category and the parts are folded away, as the Runs sidebar's shelves are (`workflowGroups`, #251). A star keeps a Workflow among the favourites, in the person's own
 * settings. The Thread view's chooser and the Workflows sidebar each bring only their row: a
 * choice, or a link.
 */
export default function WorkflowGroupList({
  projectId,
  workflows,
  row,
  current,
  landing = false,
}: WorkflowGroupListProps) {
  const { t } = useTranslation();
  const searchId = useId();
  const [query, setQuery] = useState("");
  const { preferences } = useUserPreferences();
  // Any Workflow of the list may be recent but a starred one, which stays among the favourites.
  const candidates = workflows
    .map((workflow) => itemIdOf(workflow.reference))
    .filter((item) => !preferences.favouriteWorkflows.has(item));
  const recent = useRecentWorkflows(projectId, candidates);
  const words = searchWords(query);
  const shown = workflows.filter((workflow) => matchesSearch(workflow, words));
  const rows = (group: WorkflowGroup, listed: readonly WorkflowSummary[]) =>
    listed.map((workflow) => row(workflow, <WorkflowMarks workflow={workflow} marked={group.marksOrigin} />));
  return (
    <>
      {workflows.length === 0 ? null : (
        <Field id={searchId} labelHidden label={t("workflows.list.search")}>
          {(control) => (
            <input
              {...control}
              type="search"
              value={query}
              placeholder={t("workflows.list.search")}
              className={classNames(FORM_CONTROL_CLASS, "text-sm")}
              onChange={(event) => {
                setQuery(event.target.value);
              }}
            />
          )}
        </Field>
      )}
      {workflows.length > 0 && shown.length === 0 ? (
        <EmptyState size="small">{t("workflows.list.noMatch")}</EmptyState>
      ) : null}
      {workflowGroups(shown, preferences.favouriteWorkflows, recent, (theme) => classText(theme, t)).map((group) => {
        const title = groupTitle(group, t);
        const key = `${group.name}:${group.kind?.key ?? ""}`;
        // A folded category shows its rows once opened, during a search, so a match is never hidden, and the Workflow open here.
        return group.folded ? (
          <SidebarShelf
            key={key}
            storageKey={`dmw.workflows.${landing ? "landing" : "shelf"}.${key}`}
            title={title}
            openByDefault={landing && group.name === "project"}
          >
            {(open) => (
              <div className="space-y-2">
                {rows(
                  group,
                  open || words.length > 0
                    ? group.workflows
                    : group.workflows.filter((workflow) => workflow.reference === current),
                )}
              </div>
            )}
          </SidebarShelf>
        ) : (
          <section key={key} className="space-y-2" aria-label={title}>
            <h4 className="app-title text-xs font-semibold">{title}</h4>
            {rows(group, group.workflows)}
          </section>
        );
      })}
    </>
  );
}

/** A group's heading: its origin's, and for a work area or a kind its words from the server:
 * the area's name (`classText`, P-20), the general Workflow's name or its class's words (P-19). */
function groupTitle(group: WorkflowGroup, t: TFunction): string {
  const origin = t(`workflows.list.groups.${group.name}`, { count: group.workflows.length });
  const onlyPart = group.name === "parts" && group.workflows.length === 1 ? group.workflows[0] : undefined;
  if (onlyPart !== undefined) return `${origin} · ${onlyPart.name}`;
  if (group.kind === null) {
    return origin;
  }
  const kind =
    "theme" in group.kind
      ? classText(group.kind.theme, t)
      : "general" in group.kind
        ? group.kind.general.name
        : classText(group.kind.classIri, t);
  return t("workflows.list.groups.kind", { origin, kind });
}

interface WorkflowMarksProps {
  workflow: WorkflowSummary;
  /** Where no group heading says where it comes from: mark its home (the project, the DMW basis or a library). */
  marked: boolean;
}

/** What a Workflow is part of, its origin mark where its group's heading doesn't say it, a retired or withdrawn one's
 * state (#251), and its star.
 * A starred part still says it is one (Sol S3). */
function WorkflowMarks({ workflow, marked }: WorkflowMarksProps) {
  const { t } = useTranslation();
  const partOf = workflow.partOf.map((parent) => parent.name);
  return (
    <>
      {partOf.length === 0 ? null : (
        <Chip size="compact" className="max-w-full">
          {t("workflows.list.partOf", { workflows: namesText(partOf, t) })}
        </Chip>
      )}
      {marked ? <ItemHomeMark home={itemHomeOf(workflow)} /> : null}
      {workflow.startsNewWork ? null : (
        <Chip size="compact">{t(`reviews.lifecycle.state.${workflow.lifecycle.state}`)}</Chip>
      )}
      <WorkflowStar reference={workflow.reference} name={workflow.name} />
    </>
  );
}
