import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { commitItemEdits, readChangeSetDependents } from "../../../api/content/changeSetsApi";
import type { Review } from "../../../api/content/reviewDecoders";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import { allows } from "../state/decisionRules";

/**
 * The items that still run an older version of what an open change changes, and one click that moves them, and the
 * Workflows that run them, into this change set (#282: on 18 Dec the extraction step still ran the skill's old version
 * after the skill changed). Its parent keys it by the head, so each head reads it again; it says nothing when nothing
 * pins an older version.
 */
export default function OlderPins({ review, onChanged }: { review: Review; onChanged: () => void }) {
  const { t } = useTranslation();
  const changeSetId = review.changeSet.changeSetId;
  const load = useCallback((signal: AbortSignal) => readChangeSetDependents(changeSetId, signal), [changeSetId]);
  const dependents = useLoad(load);
  const move = useSubmission();
  if (dependents.state.status === "failed") return <ErrorNotice error={dependents.state.error} compact={true} />;
  if (dependents.state.status !== "loaded" || dependents.state.value.names.length === 0) return null;
  const { names, edits, head: readOn } = dependents.state.value;
  return (
    <div className="space-y-1 text-sm">
      <p className="[overflow-wrap:anywhere]">
        {t("reviews.firstLines.dependents.olderPins", { names: names.join(", ") })}
      </p>
      {allows(review, "edit") ? (
        <>
          <AppButton
            size="xs"
            variant="secondary"
            disabled={move.state.status === "submitting"}
            onClick={() => {
              move.submit(async () => {
                await commitItemEdits(changeSetId, readOn, edits);
                onChanged();
              });
            }}
          >
            {t("reviews.firstLines.dependents.moveOlderPins")}
          </AppButton>
          <p className="app-text-muted text-xs">{t("reviews.firstLines.dependents.moveOlderPinsExplained")}</p>
        </>
      ) : null}
      {move.state.status === "failed" ? <ErrorNotice error={move.state.error} compact={true} /> : null}
    </div>
  );
}
