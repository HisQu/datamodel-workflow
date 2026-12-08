import { ArrowPathIcon } from "@heroicons/react/20/solid";
import { useTranslation } from "react-i18next";
import type { Review } from "../../../api/content/reviewDecoders";
import { checkAgain } from "../../../api/content/reviewsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import { allows } from "../state/decisionRules";

/**
 * Check the version under review: its checks, then its conflict check (D-13). Shown where module B offers it; a version
 * no check ran on merges only after this (R-3). The decision bar's first action by default; `quiet` is the card's look.
 * `title`: what its place adds, such as the conflict rules' version.
 */
export default function CheckVersionButton({ review, onChanged, quiet = false, title }: { review: Review; onChanged: () => void; quiet?: boolean; title?: string }) {
  const { t } = useTranslation();
  const run = useSubmission();
  if (!allows(review, "rerun_conflict_check")) return null;
  return (
    <>
      <AppButton
        size={quiet ? "xs" : "sm"}
        variant={quiet ? "ghost" : "primary"}
        disabled={run.state.status === "submitting"}
        title={title}
        onClick={() => {
          run.submit(async () => {
            await checkAgain(review.changeSet.changeSetId);
            onChanged();
          });
        }}
      >
        <ArrowPathIcon className="h-3.5 w-3.5" aria-hidden="true" />
        {t("reviews.checks.checkVersion")}
      </AppButton>
      {run.state.status === "failed" ? <ErrorNotice error={run.state.error} compact={true} /> : null}
    </>
  );
}
