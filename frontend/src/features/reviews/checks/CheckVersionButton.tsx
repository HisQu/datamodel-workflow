import type { Review } from "../../../api/content/reviewDecoders";
import { checkAgain } from "../../../api/content/reviewsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import type { UiError } from "../../../errors/uiError";
import { useSubmission } from "../../../shared/state/useSubmission";
import { allows } from "../state/decisionRules";
import CheckAgainButton from "./CheckAgainButton";

/**
 * Check the version under review: its checks, then its conflict check (D-13). Shown where module B offers it; a version
 * no check ran on merges only after this (R-3). The decision bar's first action by default; `quiet` is the card's look.
 * `title`: what its place adds, such as the conflict rules' version. `failedStart`: why the review's own start on
 * opening failed, said at once until this button runs again.
 */
export default function CheckVersionButton({
  review,
  onChanged,
  quiet = false,
  title,
  failedStart,
}: {
  review: Review;
  onChanged: () => void;
  quiet?: boolean;
  title?: string;
  failedStart?: UiError;
}) {
  const run = useSubmission();
  if (!allows(review, "rerun_conflict_check")) return null;
  return (
    <>
      <CheckAgainButton
        quiet={quiet}
        disabled={run.state.status === "submitting"}
        title={title}
        onClick={() => {
          run.submit(async () => {
            await checkAgain(review.changeSet.changeSetId);
            onChanged();
          });
        }}
      />
      {run.state.status === "failed" ? (
        <ErrorNotice error={run.state.error} compact={true} />
      ) : run.state.status === "idle" && failedStart !== undefined ? (
        <ErrorNotice error={failedStart} compact={true} />
      ) : null}
    </>
  );
}
