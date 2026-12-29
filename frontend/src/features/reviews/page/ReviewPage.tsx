import { useCallback, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";
import type { ReviewSubject } from "../../../api/content/reviewDecoders";
import { getDecidingStep } from "../../../api/content/reviewsApi";
import { isAbortError } from "../../../api/http/httpClient";
import { readThread } from "../../../api/threads/threadsApi";
import { usePaneQuery, usePaneRedirect } from "../../../shell/workspace";
import { useLoad } from "../../../shared/loading/useLoad";
import { appPaths } from "../../../shared/routing/appPaths";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import { runShowsReview } from "../../threads";
import ReviewWorkspace from "./ReviewWorkspace";

/**
 * `/reviews/<change set>?unit=<unit key>`: where every link to a review leads (ADR-0031 D4). It hands
 * over to the Thread step that decides the change set. The review stays here where that Run can't show it
 * to this viewer, and for a change set no step decides, until ensured review Threads exist. Asked once for
 * each visit, so nothing moves the page later.
 */
export default function ReviewPage() {
  const { t } = useTranslation();
  const { changeSetId = "" } = useParams();
  const [search] = usePaneQuery();
  const redirect = usePaneRedirect();
  const { state } = useLoad(
    useCallback((signal: AbortSignal) => stepShowingReview(changeSetId, signal), [changeSetId]),
    { once: true },
  );
  const { step, readableRun } = state.status === "loaded" ? state.value : NO_STEP;
  const unit = search.get("unit");
  useEffect(() => {
    if (step !== null) redirect(appPaths.threadStep(step.threadId, step.stepKey, unit));
  }, [step, unit, redirect]);
  if (state.status === "loading" || step !== null)
    return <LoadingIndicator label={t("common.loading")} className="py-10" />;
  // A change set that can't be read says so here, as the review does, with its own retry.
  return <ReviewWorkspace changeSetId={changeSetId} place={{ kind: "address", readableRun }} />;
}

const NO_STEP: { readonly step: ReviewSubject | null; readonly readableRun?: string } = { step: null };

/** The step whose Run shows this viewer the review, or `null`; and that Run, wherever they can read it. */
async function stepShowingReview(changeSetId: string, signal: AbortSignal): Promise<typeof NO_STEP> {
  const step = await getDecidingStep(changeSetId, signal);
  if (step === null) return NO_STEP;
  try {
    const run = await readThread(step.threadId, signal);
    const shown = runShowsReview(run, { stepKey: step.stepKey, changeSetId });
    return { step: shown ? step : null, readableRun: step.threadId };
  } catch (error) {
    if (isAbortError(error)) throw error;
    return NO_STEP;
  }
}
