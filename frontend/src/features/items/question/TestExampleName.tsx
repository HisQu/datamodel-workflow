import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { getItemVersionById } from "../../../api/content/itemsApi";
import { isProblemWithCode, toUiError } from "../../../errors/uiError";
import { useReportShown } from "../../../shared/loading/shownToConfirm";
import { useLoad } from "../../../shared/loading/useLoad";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import ItemReferenceName from "../ItemReferenceName";

/** The test example a question is asked over, by its name and as a link, read at `commit` (`null`: the newest version).
 * An example that version does not hold is said to be missing, as the question's check cannot run without it; a read
 * that failed can be tried again, and a step's Confirm waits for it (`useReportShown`). */
export default function TestExampleName({
  projectId,
  itemId,
  commit,
}: {
  readonly projectId: string;
  readonly itemId: string;
  readonly commit: string | null;
}) {
  const { t } = useTranslation();
  const load = useCallback(
    async (signal: AbortSignal) => {
      try {
        return await getItemVersionById(projectId, itemId, commit, signal);
      } catch (error) {
        if (isProblemWithCode(toUiError(error), "resource_not_found")) return "missing" as const;
        throw error;
      }
    },
    [projectId, itemId, commit],
  );
  const { state, reload } = useLoad(load);
  useReportShown(state);
  if (state.status !== "loaded")
    return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact />;
  if (state.value === "missing")
    return <span className="app-status-text-warning">{t("authoring.question.missingTestExample")}</span>;
  return <ItemReferenceName reference={state.value.reference} knownName={state.value.name} showVersion={false} />;
}
