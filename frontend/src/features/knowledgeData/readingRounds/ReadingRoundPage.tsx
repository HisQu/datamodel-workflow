import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate, useParams } from "react-router";
import { listProjectPeople } from "../../../api/access/accessApi";
import {
  changeRoundPeople,
  closeReadingRound,
  deleteReadingRound,
  readingRoundExportUrl,
  readReadingRound,
  type ReadingRound,
} from "../../../api/knowledgeData/readingRoundsApi";
import { useSession } from "../../../session/sessionContext";
import { useLoad } from "../../../shared/loading/useLoad";
import { useSubmission } from "../../../shared/state/useSubmission";
import ErrorNotice from "../../../errors/ErrorNotice";
import { appPaths } from "../../../shared/routing/appPaths";
import { useTabTitle, WorkspaceLink } from "../../../shell/workspace";
import AppButton from "../../../ui/buttons/AppButton";
import ButtonLink from "../../../ui/buttons/ButtonLink";
import Chip from "../../../ui/feedback/Chip";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import ListCard from "../../../ui/layout/ListCard";
import ConfirmAction from "../../../ui/overlays/ConfirmAction";
import { usePartName } from "../../sources";
import RoundPeople from "./RoundPeople";
import { roundPeopleChange } from "./peopleEdit";
import { allJudged, unitProgress } from "./unitProgress";

/**
 * A reading round: its documents, each named as the regest view names its part, with how far a reader is (done at
 * every statement judged) and where to continue; a reader sees the documents they read. A named lead opens every
 * document with each of its readers' progress, closes the round and downloads the two tables for the agreement
 * statistics. Who holds the project's right to run reading rounds changes who reads and who leads, deletes it while
 * nobody judged, and, leading it not, is offered to lead it. While a blind round is open a reader's counts are
 * their own.
 */
export default function ReadingRoundPage() {
  const { roundId = "" } = useParams();
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => readReadingRound(roundId, signal), [roundId]);
  const { state, reload, refresh } = useLoad(load);
  useTabTitle(state.status === "loaded" ? { kind: "other", name: state.value.title } : null);
  if (state.status !== "loaded")
    return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />;
  // Refreshed in place after a change, so an open fold stays open.
  return <RoundOverview round={state.value} onChanged={refresh} />;
}

function RoundOverview({ round, onChanged }: { round: ReadingRound; onChanged: () => void }) {
  const { t } = useTranslation();
  const { session } = useSession();
  const me = session.status === "signedIn" ? session.session.account.userId : "";
  const lead = round.leads.includes(me);
  const named = lead || round.holdsRight;
  // A lead and who manages the round read the people by name; a reader sees no one else.
  const loadPeople = useCallback(
    (signal: AbortSignal) => (named ? listProjectPeople(round.projectId, signal) : Promise.resolve([])),
    [named, round.projectId],
  );
  const people = useLoad(loadPeople).state;
  const names = new Map(
    people.status === "loaded" ? people.value.map((person) => [person.userId, person.displayName] as const) : [],
  );
  const nameOf = (userId: string) => names.get(userId) ?? t("data.readingRounds.formerMember");
  const reads = (index: number) => round.documents[index]?.readers.includes(me) === true;
  // A reader's own count on the documents they read, or, for a lead, each reader's of each document.
  const shown = (index: number) => (lead ? (round.documents[index]?.readers ?? []) : reads(index) ? [me] : []);
  const judgedBy = (index: number, annotator: string) => round.judged[index]?.get(annotator) ?? {};
  const done = (index: number, annotator: string) => allJudged(judgedBy(index, annotator), round.units[index] ?? {});
  const next = !round.open
    ? -1
    : round.documents.findIndex((_, index) => reads(index) && round.erased[index] !== true && !done(index, me));
  const progress = (index: number, annotator: string) =>
    unitProgress(t, judgedBy(index, annotator), round.units[index] ?? {});
  return (
    <div className="mx-auto max-w-3xl space-y-4 p-4">
      <header className="flex flex-wrap items-center gap-2">
        <h2 className="app-title text-xl font-bold">{round.title}</h2>
        <Chip tone={round.open ? "info" : "neutral"}>
          {t(round.open ? "data.readingRounds.open" : "data.readingRounds.closed")}
        </Chip>
      </header>
      {round.sees === "none" ? (
        <LeadYourself round={round} me={me} onChanged={onChanged} />
      ) : (
        <p className="app-text-muted text-sm">
          {t(
            round.sees === "own"
              ? "data.readingRounds.seesOwn"
              : !(round.open && round.blind)
                ? "data.readingRounds.seesAll"
                : round.annotators.includes(me)
                  ? "data.readingRounds.leadReads"
                  : "data.readingRounds.leadSeesAll",
          )}
        </p>
      )}
      {next < 0 ? null : (
        <WorkspaceLink route={appPaths.readingRoundDocument(round.roundId, next + 1)} className="app-link underline">
          {t("data.readingRounds.continue", { position: next + 1 })}
        </WorkspaceLink>
      )}
      <ListCard title={t("data.readingRounds.documents")}>
        <ol>
          {round.documents.map(
            (document, index) =>
              (named || reads(index)) && (
                <li
                  key={`${document.document}-${String(index)}`}
                  className="flex flex-wrap justify-between gap-2 px-3 py-2 text-sm"
                >
                  <span className="flex flex-wrap items-center gap-2">
                    {!(lead || reads(index)) ? (
                      <PartName reference={round.parts[index] ?? document.document} />
                    ) : round.erased[index] === true ? (
                      <>
                        <PartName reference={round.parts[index] ?? document.document} />
                        <Chip tone="warning">{t("data.readingRounds.resultErased")}</Chip>
                      </>
                    ) : (
                      <WorkspaceLink
                        route={appPaths.readingRoundDocument(round.roundId, index + 1)}
                        className="app-link underline"
                      >
                        <PartName reference={round.parts[index] ?? document.document} />
                      </WorkspaceLink>
                    )}
                    {document.assembled ? <Chip tone="neutral">{t("data.readingRounds.vita")}</Chip> : null}
                  </span>
                  <span className="app-text-muted flex flex-col items-end">
                    {shown(index).map((annotator) => {
                      const judged = progress(index, annotator);
                      return judged === null ? null : (
                        <span key={annotator} className="flex items-center gap-1">
                          {lead ? `${nameOf(annotator)}: ${judged}` : judged}
                          {done(index, annotator) ? <Chip tone="success">{t("data.readingRounds.done")}</Chip> : null}
                        </span>
                      );
                    })}
                  </span>
                </li>
              ),
          )}
        </ol>
      </ListCard>
      {round.holdsRight && people.status === "loaded" ? (
        <RoundPeople
          round={round}
          people={people.value}
          nameOf={nameOf}
          documentName={(index) => <DocumentName round={round} index={index} />}
          onChanged={onChanged}
        />
      ) : null}
      {named ? <RoundActions round={round} lead={lead} onChanged={onChanged} /> : null}
    </div>
  );
}

/** A document as the round's list names it: its part, and "vita" for an assembled one. */
function DocumentName({ round, index }: { round: ReadingRound; index: number }) {
  const { t } = useTranslation();
  const document = round.documents[index];
  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      <PartName reference={round.parts[index] ?? document?.document ?? ""} />
      {document?.assembled === true ? <Chip tone="neutral">{t("data.readingRounds.vita")}</Chip> : null}
    </span>
  );
}

function PartName({ reference }: { reference: string }) {
  return <>{usePartName(reference).name}</>;
}

/** For who manages a round they do not lead (P-B): why its verdicts are not shown, and the way to lead it. */
function LeadYourself({ round, me, onChanged }: { round: ReadingRound; me: string; onChanged: () => void }) {
  const { t } = useTranslation();
  const submission = useSubmission();
  return (
    <div className="space-y-2">
      <p className="app-text-muted flex flex-wrap items-center gap-2 text-sm">
        {t("data.readingRounds.managesOnly")}
        <AppButton
          size="xs"
          disabled={submission.state.status === "submitting"}
          onClick={() => {
            const { leads, readers } = roundPeopleChange(round, { kind: "addLead", userId: me });
            submission.submit(async () => {
              await changeRoundPeople(round.roundId, leads, readers);
              onChanged();
            });
          }}
        >
          {t("data.readingRounds.leadYourself")}
        </AppButton>
      </p>
      {submission.state.status === "failed" ? <ErrorNotice error={submission.state.error} compact={true} /> : null}
    </div>
  );
}

/** A lead's Close and downloads; Delete while nobody judged, for who holds the right. */
function RoundActions({ round, lead, onChanged }: { round: ReadingRound; lead: boolean; onChanged: () => void }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [confirming, setConfirming] = useState<"close" | "delete" | null>(null);
  return (
    <div className="flex flex-wrap items-center gap-2">
      {lead && round.open ? (
        <AppButton
          variant="primary"
          size="sm"
          onClick={() => {
            setConfirming("close");
          }}
        >
          {t("data.readingRounds.close")}
        </AppButton>
      ) : null}
      {lead ? (
        <>
          <ButtonLink href={readingRoundExportUrl(round.roundId, "statements")} download>
            {t("data.readingRounds.exportStatements")}
          </ButtonLink>
          <ButtonLink href={readingRoundExportUrl(round.roundId, "missing_items")} download>
            {t("data.readingRounds.exportMissing")}
          </ButtonLink>
        </>
      ) : null}
      {round.mayDelete ? (
        <AppButton
          variant="danger"
          size="sm"
          onClick={() => {
            setConfirming("delete");
          }}
        >
          {t("data.readingRounds.delete")}
        </AppButton>
      ) : round.holdsRight ? (
        <span className="app-text-muted text-xs">{t("data.readingRounds.deleteJudged")}</span>
      ) : null}
      {confirming === "close" ? (
        <ConfirmAction
          title={t("data.readingRounds.closeTitle")}
          confirmLabel={t("data.readingRounds.close")}
          tone="danger"
          onConfirm={async () => {
            await closeReadingRound(round.roundId);
            onChanged();
          }}
          onClose={() => {
            setConfirming(null);
          }}
        >
          <p>{t("data.readingRounds.closeConfirm")}</p>
        </ConfirmAction>
      ) : null}
      {confirming === "delete" ? (
        <ConfirmAction
          title={t("data.readingRounds.deleteTitle")}
          confirmLabel={t("data.readingRounds.delete")}
          tone="danger"
          onConfirm={async () => {
            await deleteReadingRound(round.roundId);
            void navigate(appPaths.sources(), { replace: true });
          }}
          onClose={() => {
            setConfirming(null);
          }}
        >
          <p>{t("data.readingRounds.deleteConfirm")}</p>
        </ConfirmAction>
      ) : null}
    </div>
  );
}
