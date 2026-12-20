import type { Review } from "../../../api/content/reviewDecoders";
import { checkAgain } from "../../../api/content/reviewsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import { allows } from "../state/decisionRules";
import CheckAgainButton from "./CheckAgainButton";

/**
 * Check the version under review: its checks, then its conflict check (D-13). Shown where module B offers it; a version
 * no check ran on merges only after this (R-3). The decision bar's first action by default; `quiet` is the card's look.
 * `title`: what its place adds, such as the conflict rules' version.
 */
export default function CheckVersionButton({
  review,
  onChanged,
  quiet = false,
  title,
}: {
  review: Review;
  onChanged: () => void;
  quiet?: boolean;
  title?: string;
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
      {run.state.status === "failed" ? <ErrorNotice error={run.state.error} compact={true} /> : null}
    </>
  );
}
