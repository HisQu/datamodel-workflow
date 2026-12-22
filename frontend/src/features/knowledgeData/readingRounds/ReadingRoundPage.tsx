import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate, useParams } from "react-router";
import { listProjectPeople } from "../../../api/access/accessApi";
import {
  closeReadingRound,
  deleteReadingRound,
  readingRoundExportUrl,
  readReadingRound,
  type ReadingRound,
  type RoundDocument,
} from "../../../api/knowledgeData/readingRoundsApi";
import { useSession } from "../../../session/sessionContext";
import { useLoad } from "../../../shared/loading/useLoad";
import ErrorNotice from "../../../errors/ErrorNotice";
import { appPaths } from "../../../shared/routing/appPaths";
import { useTabTitle, WorkspaceLink } from "../../../shell/workspace";
import AppButton from "../../../ui/buttons/AppButton";
import ButtonLink from "../../../ui/buttons/ButtonLink";
import Chip from "../../../ui/feedback/Chip";
import EmptyState from "../../../ui/feedback/EmptyState";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import ExpandableSection from "../../../ui/layout/ExpandableSection";
import ListCard from "../../../ui/layout/ListCard";
import ConfirmAction from "../../../ui/overlays/ConfirmAction";
import { usePartName } from "../../sources";
import AddDocuments from "./AddDocuments";
import RoundPeople from "./RoundPeople";
import { documentOf, documentsToGoThrough, outOfReading } from "./roundReading";
import { allJudged, unitProgress } from "./unitProgress";
import { useRoundChange, type RoundChange } from "./useRoundChange";

/**
 * A reading round: its documents, each named as the regest view names its part, with how far a reader is (done at
 * every statement judged) and where to continue; a reader sees the documents they read. A named lead opens every
 * document with each of its readers' progress, closes the round and downloads the two tables for the agreement
 * statistics. Who holds the project's right to run reading rounds adds documents, takes them out of the reading and
 * puts them back while it is open, changes who reads and who leads, deletes it while nobody judged, and, leading it
 * not, is offered to lead it. The documents nobody reads are folded away below the others. While a blind
 * round is open a reader's counts are their own.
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
  // A person's own count on the documents they read, or, for a lead, each reader's of each document.
  const shown = ({ readers }: RoundDocument) => (lead ? readers : readers.filter((reader) => reader === me));
  const counts = ({ progress }: RoundDocument, annotator: string) =>
    [progress?.judged.get(annotator) ?? {}, progress?.units ?? {}] as const;
  const done = (document: RoundDocument, annotator: string) => allJudged(...counts(document, annotator));
  const mine = documentsToGoThrough(round, me);
  const waits = (number: number) => {
    const document = documentOf(round, number);
    return document?.readers.includes(me) === true && !done(document, me);
  };
  const next = round.open ? mine.findIndex(waits) : -1;
  const out = outOfReading(round);
  const changes = useRoundChange(round, onChanged);
  const { change, busy } = changes;
  const failed = changes.failed("documents");
  const edits = round.holdsRight && round.open;
  return (
    <div className="mx-auto max-w-3xl space-y-4 p-4">
      <header className="flex flex-wrap items-center gap-2">
        <h2 className="app-title text-xl font-bold">{round.title}</h2>
        <Chip tone={round.open ? "info" : "neutral"}>
          {t(round.open ? "data.readingRounds.open" : "data.readingRounds.closed")}
        </Chip>
      </header>
      {round.sees === "none" ? (
        <LeadYourself me={me} changes={changes} />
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
        <WorkspaceLink
          route={appPaths.readingRoundDocument(round.roundId, mine[next] ?? 1)}
          className="app-link underline"
        >
          {t("data.readingRounds.continue", { position: next + 1 })}
        </WorkspaceLink>
      )}
      <ListCard title={t("data.readingRounds.documents")}>
        {edits && round.annotators.length === 0 ? (
          <EmptyState size="small" className="px-3">
            {t("data.readingRounds.noReaders")}
          </EmptyState>
        ) : null}
        <ol>
          {round.documents.map(
            (document) =>
              !out.has(document.number) && (
                <li key={document.number} className="flex flex-wrap justify-between gap-2 px-3 py-2 text-sm">
                  <DocumentName round={round} document={document} />
                  <span className="flex items-start gap-2">
                    <span className="app-text-muted flex flex-col items-end">
                      {shown(document).map((annotator) => {
                        const judged = unitProgress(t, ...counts(document, annotator));
                        return judged === null ? null : (
                          <span key={annotator} className="flex items-center gap-1">
                            {lead ? `${nameOf(annotator)}: ${judged}` : judged}
                            {done(document, annotator) ? (
                              <Chip tone="success">{t("data.readingRounds.done")}</Chip>
                            ) : null}
                          </span>
                        );
                      })}
                    </span>
                    {edits && round.annotators.length > 0 ? (
                      <AppButton
                        size="xs"
                        variant="ghost"
                        disabled={busy}
                        onClick={() => {
                          change({ kind: "takeOut", document: document.number }, "documents");
                        }}
                      >
                        {t("data.readingRounds.takeOut")}
                      </AppButton>
                    ) : null}
                  </span>
                </li>
              ),
          )}
        </ol>
      </ListCard>
      {failed === null ? null : <ErrorNotice error={failed} compact={true} />}
      {named && out.size > 0 ? (
        <OutOfReading
          round={round}
          out={round.documents.filter(({ number }) => out.has(number))}
          busy={busy}
          onPutBack={
            edits
              ? (number) => {
                  change({ kind: "putBack", document: number }, "documents");
                }
              : null
          }
        />
      ) : null}
      {edits ? <AddDocuments round={round} onChanged={onChanged} /> : null}
      {round.holdsRight && people.status === "loaded" ? (
        <RoundPeople
          round={round}
          people={people.value}
          nameOf={nameOf}
          documentName={(document) => <DocumentName round={round} document={document} linked={false} />}
          changes={changes}
        />
      ) : null}
      {named ? <RoundActions round={round} lead={lead} onChanged={onChanged} /> : null}
    </div>
  );
}

/** The documents nobody reads, folded away: what was given on them stays, and one can be put back. */
function OutOfReading({
  round,
  out,
  busy,
  onPutBack,
}: {
  round: ReadingRound;
  out: readonly RoundDocument[];
  busy: boolean;
  /** `null` for who may not put one back. */
  onPutBack: ((number: number) => void) | null;
}) {
  const { t } = useTranslation();
  const [unfolded, setUnfolded] = useState(false);
  return (
    <ExpandableSection
      title={t("data.readingRounds.nobodyReads", { count: out.length })}
      expanded={unfolded}
      onToggle={() => {
        setUnfolded(!unfolded);
      }}
      bodyClassName="space-y-2 text-sm"
    >
      <p className="app-text-muted">
        {t("data.readingRounds.nobodyReadsHint")}
        {onPutBack === null ? null : <> {t("data.readingRounds.putBackHint")}</>}
      </p>
      <ul className="space-y-1">
        {out.map((document) => (
          <li key={document.number} className="flex flex-wrap items-center justify-between gap-2">
            <DocumentName round={round} document={document} />
            {onPutBack === null ? null : (
              <AppButton
                size="xs"
                variant="ghost"
                disabled={busy}
                onClick={() => {
                  onPutBack(document.number);
                }}
              >
                {t("data.readingRounds.putBack")}
              </AppButton>
            )}
          </li>
        ))}
      </ul>
    </ExpandableSection>
  );
}

/** A document as the round's list names it: its part, linked for who opens it, and "vita" for an assembled one. */
function DocumentName({
  round,
  document,
  linked = true,
}: {
  round: ReadingRound;
  document: RoundDocument;
  linked?: boolean;
}) {
  const { t } = useTranslation();
  const opens = linked && document.progress !== null;
  const erased = document.progress?.erased === true;
  const name = <PartName reference={document.part} />;
  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      {opens && !erased ? (
        <WorkspaceLink
          route={appPaths.readingRoundDocument(round.roundId, document.number)}
          className="app-link underline"
        >
          {name}
        </WorkspaceLink>
      ) : (
        name
      )}
      {opens && erased ? <Chip tone="warning">{t("data.readingRounds.resultErased")}</Chip> : null}
      {document.assembled ? <Chip tone="neutral">{t("data.readingRounds.vita")}</Chip> : null}
    </span>
  );
}

function PartName({ reference }: { reference: string }) {
  return <>{usePartName(reference).name}</>;
}

/** For who manages a round they do not lead (P-B): why its verdicts are not shown, and the way to lead it. */
function LeadYourself({ me, changes }: { me: string; changes: RoundChange }) {
  const { t } = useTranslation();
  const failed = changes.failed("lead");
  return (
    <div className="space-y-2">
      <p className="app-text-muted flex flex-wrap items-center gap-2 text-sm">
        {t("data.readingRounds.managesOnly")}
        <AppButton
          size="xs"
          disabled={changes.busy}
          onClick={() => {
            changes.change({ kind: "addLead", userId: me }, "lead");
          }}
        >
          {t("data.readingRounds.leadYourself")}
        </AppButton>
      </p>
      {failed === null ? null : <ErrorNotice error={failed} compact={true} />}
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
