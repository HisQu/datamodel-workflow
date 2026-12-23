import { useState } from "react";
import { useTranslation } from "react-i18next";
import { addRoundDocuments, type ReadingRound } from "../../../api/knowledgeData/readingRoundsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import ExpandableSection from "../../../ui/layout/ExpandableSection";
import DocumentsChoice from "./opening/DocumentsChoice";
import { alreadyInRound, documentBlocks, documentsToRead } from "./opening/roundOpening";
import { useTickedDocuments } from "./opening/useTickedDocuments";

/** Adding documents to an open round, for who runs reading rounds: chosen as at opening, in a fold. */
export default function AddDocuments({ round, onChanged }: { round: ReadingRound; onChanged: () => void }) {
  const { t } = useTranslation();
  const [unfolded, setUnfolded] = useState(false);
  const [ticked, setTicked] = useTickedDocuments(round.projectId);
  const submission = useSubmission();
  const blocks = documentBlocks(ticked);
  const there = alreadyInRound(round, ticked);
  return (
    <ExpandableSection
      title={t("data.readingRounds.adding.title")}
      expanded={unfolded}
      onToggle={() => {
        setUnfolded(!unfolded);
      }}
      bodyClassName="space-y-3"
    >
      <p className="app-text-muted text-sm">{t("data.readingRounds.adding.hint")}</p>
      <DocumentsChoice projectId={round.projectId} ticked={ticked} onChange={setTicked} />
      {blocks.map((block) => (
        <p key={block} className="app-text-muted text-xs" role="status">
          {t(`data.readingRounds.opening.blocks.${block}`)}
        </p>
      ))}
      {there.length === 0 ? null : (
        <p className="app-text-muted text-xs" role="status">
          {t("data.readingRounds.adding.there", { documents: there.join(", ") })}
        </p>
      )}
      {submission.state.status === "failed" ? <ErrorNotice error={submission.state.error} compact={true} /> : null}
      <AppButton
        variant="primary"
        size="sm"
        disabled={blocks.length > 0 || there.length > 0 || submission.state.status === "submitting"}
        onClick={() => {
          submission.submit(async () => {
            await addRoundDocuments(round.roundId, documentsToRead(ticked));
            setTicked(new Map());
            setUnfolded(false);
            onChanged();
          });
        }}
      >
        {t("data.readingRounds.adding.title")}
      </AppButton>
    </ExpandableSection>
  );
}
