import { useCallback, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";
import { readReadingRound, readRoundDocument, type ReadingRound, type RoundDocumentReading } from "../../../api/knowledgeData/readingRoundsApi";
import { useSession } from "../../../session/sessionContext";
import { useLoad } from "../../../shared/loading/useLoad";
import { appPaths } from "../../../shared/routing/appPaths";
import { selectedRangeIn } from "../../../shared/selection/selectedRange";
import { useTabTitle, WorkspaceLink } from "../../../shell/workspace";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Section from "../../../ui/forms/Section";
import { labelMeaning, sourceWords, useLabelListNames, type LabelListNames } from "../../annotation";
import ABoxView from "../abox/ABoxView";
import MissingEntries from "./MissingEntries";
import { takenBy } from "./rerunMessage";
import SentForRerun from "./SentForRerun";
import VerdictControl from "./VerdictControl";

/**
 * One document of a reading round, read as the regest view shows it: under each statement the
 * person's verdict (and, where they may see them, the others'), and below, what the text says
 * that no statement covers. The time the page is shown is added to the person's reading.
 */
export default function ReadingRoundDocumentPage() {
  const { roundId = "", item: itemText = "" } = useParams();
  const item = Number(itemText);
  const { t } = useTranslation();
  const load = useCallback(async (signal: AbortSignal) => {
    const [round, reading] = await Promise.all([readReadingRound(roundId, signal), readRoundDocument(roundId, item, signal)]);
    return { round, reading };
  }, [roundId, item]);
  const { state, reload } = useLoad(load);
  useTabTitle(state.status === "loaded" ? { kind: "other", name: state.value.round.title } : null);
  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />;
  return <RoundDocument key={`${roundId}/${itemText}`} round={state.value.round} item={item} reading={state.value.reading} reload={reload} />;
}

interface RoundDocumentProps {
  readonly round: ReadingRound;
  readonly item: number;
  /** The verdicts, readings, sent items and reruns the person may see; by statement, the error types that apply. */
  readonly reading: RoundDocumentReading;
  readonly reload: () => void;
}

function RoundDocument({ round, item, reading, reload }: RoundDocumentProps) {
  const { verdicts, readings, applying, sent, reruns } = reading;
  const { t } = useTranslation();
  const { session } = useSession();
  const me = session.status === "signedIn" ? session.session.account.userId : "";
  const document = round.documents[item - 1];
  const errors = useLabelListNames(round.errorTypes);
  const slots = useLabelListNames(round.slotTypes);
  // A person judges in an open round they are named in; the lead and a closed round only read.
  const judges = round.open && round.annotators.includes(me);
  const [own, setOwn] = useState(() => new Map(verdicts.filter((verdict) => verdict.annotator === me).map((verdict) => [verdict.number, verdict])));
  const annotatorName = (annotator: string) => t("data.readingRounds.annotator", { number: round.annotators.indexOf(annotator) + 1 });
  const view = useRef<HTMLDivElement>(null);
  // The lead reads a reader's sent items where they rerun them, not twice.
  const waiting = new Set(me === round.lead ? sent.filter((items) => takenBy(items, reruns) === undefined).map((items) => items.annotator) : []);
  if (document === undefined) return <p>{t("data.readingRounds.noDocument")}</p>;
  const others = (number: number) => verdicts.filter((verdict) => verdict.number === number && !(judges && verdict.annotator === me));
  const parts = (number: number) => (
    <div className="space-y-1">
      {judges ? <VerdictControl round={round} item={item} number={number} own={own.get(number) ?? null} errors={errors} offered={applying.get(number) ?? []} onSaved={(saved) => { setOwn((current) => new Map(current).set(number, saved)); }} /> : null}
      <ul className="app-text-muted text-xs">
        {others(number).map((verdict) => (
          <li key={verdict.annotator}>{annotatorName(verdict.annotator)}: {t(`data.readingRounds.verdicts.${verdict.verdict}`)}{verdict.errorType === null ? "" : ` – ${labelMeaning(errors, verdict.errorType)}`}{verdict.comment === "" ? null : <> <q>{verdict.comment}</q></>}</li>
        ))}
      </ul>
    </div>
  );
  const previous = item > 1 ? appPaths.readingRoundDocument(round.roundId, item - 1) : null;
  const next = item < round.documents.length ? appPaths.readingRoundDocument(round.roundId, item + 1) : null;
  return (
    <div ref={view} className="mx-auto max-w-5xl space-y-4 py-4">
      <nav className="flex flex-wrap items-center gap-3 text-sm">
        <WorkspaceLink route={appPaths.readingRound(round.roundId)} className="app-link underline">{round.title}</WorkspaceLink>
        <span className="app-text-muted">{t("data.readingRounds.position", { item, count: round.documents.length })}</span>
        {/* One document after another in the same tab, as a reader works through the round. */}
        {previous === null ? null : <WorkspaceLink route={previous} placement="active" className="app-link">{t("data.readingRounds.previous")}</WorkspaceLink>}
        {next === null ? null : <WorkspaceLink route={next} placement="active" className="app-link">{t("data.readingRounds.next")}</WorkspaceLink>}
      </nav>
      <ABoxView subject={{ project: round.projectId, document: document.document, sources: document.sources, assembled: document.assembled, accepted: false, askInProject: undefined, recordedAs: null }} statementParts={parts} />
      {judges ? (
        <MissingEntries round={round} item={item} slots={slots} selectedWords={() => sourceWords(selectedRangeIn(view.current))} onSent={reload}
          own={readings.find((own) => own.annotator === me)?.missing ?? []} sent={sent.find((own) => own.annotator === me) ?? null} reruns={reruns} />
      ) : null}
      {me === round.lead ? <SentForRerun round={round} item={item} slots={slots} readings={readings} sent={sent} reruns={reruns} annotatorName={annotatorName} /> : null}
      <OthersMissing slots={slots} annotatorName={annotatorName} readings={readings.filter((other) => !(judges && other.annotator === me) && !waiting.has(other.annotator))} />
    </div>
  );
}

/** What the others the person may see wrote as wrong or missing. */
function OthersMissing({ slots, readings, annotatorName }: { slots: LabelListNames | null; readings: RoundDocumentReading["readings"]; annotatorName: (annotator: string) => string }) {
  const { t } = useTranslation();
  const written = readings.filter((reading) => reading.missing.length > 0);
  if (written.length === 0) return null;
  return (
    <Section title={t("data.readingRounds.othersMissing")}>
      <ul className="app-text-muted space-y-1 text-sm">
        {written.flatMap((reading) => reading.missing.map((missing, index) => (
          <li key={`${reading.annotator}-${String(index)}`}>{annotatorName(reading.annotator)}: {labelMeaning(slots, missing.slotType)}{missing.description === "" ? null : ` – ${missing.description}`}{missing.quote === "" ? null : <> <q>{missing.quote}</q></>}</li>
        )))}
      </ul>
    </Section>
  );
}
