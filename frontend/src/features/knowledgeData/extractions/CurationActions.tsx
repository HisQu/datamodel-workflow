import { useState } from "react";
import { useTranslation } from "react-i18next";
import { decideOnExtraction } from "../../../api/knowledgeData/knowledgeDataApi";
import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";
import ErrorNotice from "../../../errors/ErrorNotice";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import { useMemberNames } from "../../threads/data/useMemberNames";
import MergeActions from "./MergeActions";
import EmptyState from "../../../ui/feedback/EmptyState";

/**
 * Curation of a proposed result (K-1): a curator of its label list accepts it into the
 * knowledge data, or rejects it with a reason. Decisions are listed; none is ever undone.
 */
export default function CurationActions({ extraction, onDecided }: { extraction: Extraction; onDecided: (next: Extraction) => void }) {
  const { t, i18n } = useTranslation();
  const people = useMemberNames(extraction.projectId);
  const submission = useSubmission();
  const [comment, setComment] = useState("");
  const busy = submission.state.status === "submitting";
  const decide = (kind: "accept" | "reject") => {
    submission.submit(async () => {
      onDecided(await decideOnExtraction(extraction.source, kind, comment.trim()));
      setComment("");
    });
  };

  return (
    <section className="app-card space-y-2 p-3" aria-labelledby="curation">
      <h3 id="curation" className="app-title text-base font-semibold">{t("data.curation.title")}</h3>
      {extraction.decisions.length === 0 ? <EmptyState>{t("data.curation.none")}</EmptyState> : null}
      <ul className="space-y-1 text-sm">
        {extraction.decisions.map((decision) => (
          <li key={decision.decisionId}>
            <span className="font-semibold">{t(`data.curation.kinds.${decision.kind}`)}</span>{" "}
            {t("data.curation.by", { name: people.nameOf(decision.curator), time: formatTimeAgo(decision.at, i18n.resolvedLanguage) })}
            {decision.comment !== "" ? <span> — {decision.comment}</span> : null}
          </li>
        ))}
      </ul>
      {extraction.canDecide ? (
        <div className="space-y-2">
          <textarea
            className={FORM_COMPACT_CONTROL_CLASS}
            rows={2}
            value={comment}
            aria-label={t("data.curation.comment")}
            placeholder={t("data.curation.comment")}
            onChange={(event) => {
              setComment(event.target.value);
            }}
          />
          <div className="flex gap-2">
            {extraction.labelList === null ? <MergeActions newerCount={extraction.lineage.pending.filter((p) => p.newer).length} disabled={busy} onMerge={() => { decide("accept"); }} /> : (
            <AppButton size="sm" variant="primary" disabled={busy} onClick={() => { decide("accept"); }}>
              {t("data.curation.accept")}
            </AppButton>
            )}
            <AppButton size="sm" variant="danger" disabled={busy || comment.trim() === ""} onClick={() => { decide("reject"); }}>
              {t("data.curation.reject")}
            </AppButton>
          </div>
        </div>
      ) : extraction.state === "proposed" ? (
        <p className="app-text-muted text-sm">{t(extraction.labelList === null ? "data.lineage.notCurator" : "data.curation.notCurator")}</p>
      ) : null}
      {submission.state.status === "failed" ? <ErrorNotice error={submission.state.error} compact={true} /> : null}
    </section>
  );
}
