import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";
import { closeReadingRound, readingRoundExportUrl, readReadingRound, type ReadingRound } from "../../../api/knowledgeData/readingRoundsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSession } from "../../../session/sessionContext";
import { useLoad } from "../../../shared/loading/useLoad";
import { appPaths } from "../../../shared/routing/appPaths";
import { useSubmission } from "../../../shared/state/useSubmission";
import { parseDocumentVersionRef } from "../../../shared/references/contentReferences";
import { useTabTitle, WorkspaceLink } from "../../../shell/workspace";
import AppButton from "../../../ui/buttons/AppButton";
import ButtonLink from "../../../ui/buttons/ButtonLink";
import Chip from "../../../ui/feedback/Chip";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import ListCard from "../../../ui/layout/ListCard";
import { useDocumentName } from "../../sources";

/**
 * A reading round: its documents, each with how many statements are judged, and for its lead
 * the close and the two tables for the agreement statistics. While a blind round is open an
 * annotator's counts are their own.
 */
export default function ReadingRoundPage() {
  const { roundId = "" } = useParams();
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => readReadingRound(roundId, signal), [roundId]);
  const { state, reload } = useLoad(load);
  useTabTitle(state.status === "loaded" ? { kind: "other", name: state.value.title } : null);
  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />;
  return <RoundOverview round={state.value} onClosed={reload} />;
}

function RoundOverview({ round, onClosed }: { round: ReadingRound; onClosed: () => void }) {
  const { t } = useTranslation();
  const { session } = useSession();
  const closing = useSubmission();
  const leads = session.status === "signedIn" && session.session.account.userId === round.lead;
  return (
    <div className="mx-auto max-w-3xl space-y-4 p-4">
      <header className="flex flex-wrap items-center gap-2">
        <h2 className="app-title text-xl font-bold">{round.title}</h2>
        <Chip tone={round.open ? "info" : "neutral"}>{t(round.open ? "data.readingRounds.open" : "data.readingRounds.closed")}</Chip>
      </header>
      <p className="app-text-muted text-sm">{t(round.seesAll ? "data.readingRounds.seesAll" : "data.readingRounds.seesOwn")}</p>
      <ListCard title={t("data.readingRounds.documents")}>
        <ol>
          {round.documents.map((document, index) => (
            <li key={`${document.document}-${String(index)}`} className="flex flex-wrap justify-between gap-2 px-3 py-2 text-sm">
              {round.erased[index] === true ? (
                <span><DocumentName reference={document.document} /> <Chip tone="warning">{t("data.readingRounds.resultErased")}</Chip></span>
              ) : <WorkspaceLink route={appPaths.readingRoundDocument(round.roundId, index + 1)} className="app-link underline"><DocumentName reference={document.document} /></WorkspaceLink>}
              <span className="app-text-muted">{t("data.readingRounds.judged", { count: round.judged[index] ?? 0 })}</span>
            </li>
          ))}
        </ol>
      </ListCard>
      {leads ? <LeadActions round={round} closing={closing} onClosed={onClosed} /> : null}
    </div>
  );
}

function DocumentName({ reference }: { reference: string }) {
  return <>{useDocumentName(parseDocumentVersionRef(reference)) ?? "…"}</>;
}

function LeadActions({ round, closing, onClosed }: { round: ReadingRound; closing: ReturnType<typeof useSubmission>; onClosed: () => void }) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-wrap items-center gap-2">
      {round.open ? <AppButton variant="primary" size="sm" disabled={closing.state.status === "submitting"} onClick={() => { closing.submit(async () => { await closeReadingRound(round.roundId); onClosed(); }); }}>{t("data.readingRounds.close")}</AppButton> : null}
      <ButtonLink href={readingRoundExportUrl(round.roundId, "statements")} download>{t("data.readingRounds.exportStatements")}</ButtonLink>
      <ButtonLink href={readingRoundExportUrl(round.roundId, "missing_items")} download>{t("data.readingRounds.exportMissing")}</ButtonLink>
      {closing.state.status === "failed" ? <ErrorNotice error={closing.state.error} compact={true} /> : null}
    </div>
  );
}
