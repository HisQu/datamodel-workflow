import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";
import { closeReadingRound, readingRoundExportUrl, readReadingRound, type ReadingRound } from "../../../api/knowledgeData/readingRoundsApi";
import { useSession } from "../../../session/sessionContext";
import { useLoad } from "../../../shared/loading/useLoad";
import { appPaths } from "../../../shared/routing/appPaths";
import { useTabTitle, WorkspaceLink } from "../../../shell/workspace";
import AppButton from "../../../ui/buttons/AppButton";
import ButtonLink from "../../../ui/buttons/ButtonLink";
import Chip from "../../../ui/feedback/Chip";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import ListCard from "../../../ui/layout/ListCard";
import ConfirmAction from "../../../ui/overlays/ConfirmAction";
import { usePartName } from "../../sources";
import { allJudged, unitProgress } from "./unitProgress";

/**
 * A reading round: its documents, each named as the regest view names its part, with how far a reader is (done at
 * every statement judged) and where to continue; its lead sees each reader's progress, closes the round and downloads
 * the two tables for the agreement statistics. While a blind round is open a reader's counts are their own.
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
  const me = session.status === "signedIn" ? session.session.account.userId : "";
  const reads = round.annotators.includes(me);
  // A reader's own count, or, for the lead, each reader's.
  const shown = reads ? [me] : round.annotators;
  const judgedBy = (index: number, annotator: string) => round.judged[index]?.get(annotator) ?? {};
  const done = (index: number, annotator: string) => allJudged(judgedBy(index, annotator), round.units[index] ?? {});
  const next = reads && round.open ? round.documents.findIndex((_, index) => round.erased[index] !== true && !done(index, me)) : -1;
  const progress = (index: number, annotator: string) => unitProgress(t, judgedBy(index, annotator), round.units[index] ?? {});
  return (
    <div className="mx-auto max-w-3xl space-y-4 p-4">
      <header className="flex flex-wrap items-center gap-2">
        <h2 className="app-title text-xl font-bold">{round.title}</h2>
        <Chip tone={round.open ? "info" : "neutral"}>{t(round.open ? "data.readingRounds.open" : "data.readingRounds.closed")}</Chip>
      </header>
      <p className="app-text-muted text-sm">{t(!round.seesAll ? "data.readingRounds.seesOwn" : round.open && round.blind ? "data.readingRounds.leadSeesAll" : "data.readingRounds.seesAll")}</p>
      {next < 0 ? null : <WorkspaceLink route={appPaths.readingRoundDocument(round.roundId, next + 1)} className="app-link underline">{t("data.readingRounds.continue", { position: next + 1 })}</WorkspaceLink>}
      <ListCard title={t("data.readingRounds.documents")}>
        <ol>
          {round.documents.map((document, index) => (
            <li key={`${document.document}-${String(index)}`} className="flex flex-wrap justify-between gap-2 px-3 py-2 text-sm">
              <span className="flex flex-wrap items-center gap-2">
                {round.erased[index] === true ? <><PartName reference={round.parts[index] ?? document.document} /><Chip tone="warning">{t("data.readingRounds.resultErased")}</Chip></> : (
                  <WorkspaceLink route={appPaths.readingRoundDocument(round.roundId, index + 1)} className="app-link underline"><PartName reference={round.parts[index] ?? document.document} /></WorkspaceLink>
                )}
                {document.assembled ? <Chip tone="neutral">{t("data.readingRounds.vita")}</Chip> : null}
              </span>
              <span className="app-text-muted flex flex-col items-end">
                {shown.map((annotator) => {
                  const judged = progress(index, annotator);
                  return judged === null ? null : (
                    <span key={annotator} className="flex items-center gap-1">
                      {reads ? judged : `${t("data.readingRounds.annotator", { number: round.annotators.indexOf(annotator) + 1 })}: ${judged}`}
                      {done(index, annotator) ? <Chip tone="success">{t("data.readingRounds.done")}</Chip> : null}
                    </span>
                  );
                })}
              </span>
            </li>
          ))}
        </ol>
      </ListCard>
      {round.lead === me ? <LeadActions round={round} onClosed={onClosed} /> : null}
    </div>
  );
}

function PartName({ reference }: { reference: string }) {
  return <>{usePartName(reference).name}</>;
}

function LeadActions({ round, onClosed }: { round: ReadingRound; onClosed: () => void }) {
  const { t } = useTranslation();
  const [confirming, setConfirming] = useState(false);
  return (
    <div className="flex flex-wrap items-center gap-2">
      {round.open ? <AppButton variant="primary" size="sm" onClick={() => { setConfirming(true); }}>{t("data.readingRounds.close")}</AppButton> : null}
      <ButtonLink href={readingRoundExportUrl(round.roundId, "statements")} download>{t("data.readingRounds.exportStatements")}</ButtonLink>
      <ButtonLink href={readingRoundExportUrl(round.roundId, "missing_items")} download>{t("data.readingRounds.exportMissing")}</ButtonLink>
      {confirming ? (
        <ConfirmAction title={t("data.readingRounds.closeTitle")} confirmLabel={t("data.readingRounds.close")} tone="danger"
          onConfirm={async () => { await closeReadingRound(round.roundId); onClosed(); }} onClose={() => { setConfirming(false); }}>
          <p>{t("data.readingRounds.closeConfirm")}</p>
        </ConfirmAction>
      ) : null}
    </div>
  );
}
