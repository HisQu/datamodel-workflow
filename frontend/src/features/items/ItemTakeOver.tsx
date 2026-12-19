import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { readItemTakeOver } from "../../api/content/authoring/itemUsageApi";
import { useLoad } from "../../shared/loading/useLoad";
import AppButton from "../../ui/buttons/AppButton";
import { useHerePath, useNewThread, useShippedWorkflow, useThreadPreparation } from "../threads";

/** The input the take-over Workflow reads the item from. */
const ITEM_INPUT = "item";

/**
 * "Take over new versions" on an item's page (his 19 Dec 12:20 word: "runs also started on the items we want to take
 * over"): offered only where module B's planner finds pins to move at the newest model version, the item's own pins
 * to older versions or another item's pins to an older version of it. It prepares a Run of the project's take-over
 * Workflow (purpose `take_over_versions`) with this item filled in; the Run proposes the moves as one change set and
 * its review step decides, so nothing changes without a person. Starting a Run follows the tab's decision on one.
 */
export default function ItemTakeOver({ projectId, itemId, reference }: { readonly projectId: string; readonly itemId: string; readonly reference: string }) {
  const { state } = useLoad(useCallback((signal: AbortSignal) => readItemTakeOver(projectId, itemId, signal), [projectId, itemId]));
  if (state.status !== "loaded" || state.value.length === 0) return null;
  return <TakeOverOffer projectId={projectId} reference={reference} names={state.value} />;
}

function TakeOverOffer({ projectId, reference, names }: { readonly projectId: string; readonly reference: string; readonly names: readonly string[] }) {
  const { t, i18n } = useTranslation();
  const shipped = useShippedWorkflow(projectId, "take_over_versions");
  const preparation = useThreadPreparation();
  const newThread = useNewThread(projectId);
  const here = useHerePath();
  const workflow = shipped.state.status === "loaded" ? (shipped.state.value.workflow?.reference ?? null) : null;
  // DMW's own project is read-only, and a project whose library predates the Workflow has nothing to start.
  if (newThread.status === "coreReadOnly" || workflow === null) return null;
  const listed = new Intl.ListFormat(i18n.resolvedLanguage, { type: "conjunction" }).format(names);
  return (
    <div className="flex flex-wrap items-center gap-2">
      <AppButton
        size="sm"
        requires={newThread.decision}
        onClick={() => {
          preparation.prepare({ kind: "run", projectId, returnTo: here, workflow, entries: [], corpusVersion: null, inputValues: { [ITEM_INPUT]: reference } }, { placement: "newTab" });
        }}
      >
        {t("authoring.item.takeOver")}
      </AppButton>
      <span className="app-text-muted text-xs">{t("authoring.item.takeOverHint", { count: names.length, names: listed })}</span>
    </div>
  );
}
