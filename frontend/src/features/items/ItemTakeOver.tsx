import { useCallback, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { readItemTakeOver } from "../../api/content/authoring/itemUsageApi";
import ErrorNotice from "../../errors/ErrorNotice";
import type { WorkflowPurpose } from "../../api/content/workflowsApi";
import { upstreamLink } from "../sources";
import { useLoad } from "../../shared/loading/useLoad";
import AppButton from "../../ui/buttons/AppButton";
import { useHerePath, useNewThread, useShippedWorkflow, useThreadPreparation } from "../threads";

/** The input the take-over Workflow reads the item from. */
const ITEM_INPUT = "item";

/**
 * Taking an item's new versions over from its page (his 19 Dec 12:20 word: "runs also started on the items we want to
 * take over"), each offered only where it applies, at the newest model version:
 * - "Take over new versions" where module B's planner finds pins to move: the item's own pins to older versions, or
 *   another item's pins to an older version of it. It prepares a Run of the project's take-over Workflow (purpose
 *   `take_over_versions`) with this item filled in.
 * - "Check for a new version" where the project's upstream pins follow the item's file: a Run of the project's import
 *   Workflow (purpose `import_upstream`), reading the branch or tag the pins follow, as the Data model page starts it.
 * Each Run proposes one change set and its review step decides, so nothing changes without a person; starting one
 * follows the tab's decision on a new Run.
 */
export default function ItemTakeOver({
  projectId,
  itemId,
  reference,
}: {
  readonly projectId: string;
  readonly itemId: string;
  readonly reference: string;
}) {
  const { t, i18n } = useTranslation();
  const { state } = useLoad(
    useCallback((signal: AbortSignal) => readItemTakeOver(projectId, itemId, signal), [projectId, itemId]),
  );
  // A read refused with a reason (items that pin each other in a cycle) says it. An item the project doesn't hold (a
  // pinned library's) has nothing to take over here: its new versions come with the library update.
  if (state.status === "failed") {
    const notHeld = state.error.kind === "problem" && state.error.problem.code === "resource_not_found";
    return notHeld ? null : <ErrorNotice error={state.error} compact={true} className="max-w-prose text-xs" />;
  }
  if (state.status !== "loaded") return null;
  const { moves, upstream } = state.value;
  // What moves, named as the sentence reads it: this item itself, or another by its name in quotes.
  const named = moves.map((move) =>
    move.itemId === itemId ? t("authoring.item.thisItem") : t("authoring.item.quotedName", { name: move.name }),
  );
  const listed = new Intl.ListFormat(i18n.resolvedLanguage, { type: "conjunction" }).format(named);
  return (
    <>
      {moves.length === 0 ? null : (
        <ShippedRunOffer
          projectId={projectId}
          purpose="take_over_versions"
          inputValues={{ [ITEM_INPUT]: reference }}
          label={t("authoring.item.takeOver")}
        >
          {t("authoring.item.takeOverHint", { names: listed })}
        </ShippedRunOffer>
      )}
      {upstream === null ? null : (
        <ShippedRunOffer
          projectId={projectId}
          purpose="import_upstream"
          inputValues={{}}
          label={t("ontologyViewer.upstream.check")}
        >
          {t("authoring.item.importUpstreamHint", { repository: upstreamLink(upstream)?.label ?? upstream })}
        </ShippedRunOffer>
      )}
    </>
  );
}

/** One shipped job's Run, prepared in a new tab with `inputValues`; nothing where the project has no Workflow for it (its
 * library predates it) or in DMW's own read-only project. */
function ShippedRunOffer({
  projectId,
  purpose,
  inputValues,
  label,
  children,
}: {
  readonly projectId: string;
  readonly purpose: WorkflowPurpose;
  readonly inputValues: Readonly<Record<string, string>>;
  readonly label: string;
  readonly children: ReactNode;
}) {
  const shipped = useShippedWorkflow(projectId, purpose);
  const preparation = useThreadPreparation();
  const newThread = useNewThread(projectId);
  const here = useHerePath();
  const workflow = shipped.state.status === "loaded" ? (shipped.state.value.workflow?.reference ?? null) : null;
  if (newThread.status === "coreReadOnly" || workflow === null) return null;
  return (
    <div className="flex flex-wrap items-center gap-2">
      <AppButton
        size="sm"
        requires={newThread.decision}
        onClick={() => {
          preparation.prepare(
            { kind: "run", projectId, returnTo: here, workflow, entries: [], corpusVersion: null, inputValues },
            { placement: "newTab" },
          );
        }}
      >
        {label}
      </AppButton>
      <span className="app-text-muted text-xs">{children}</span>
    </div>
  );
}
