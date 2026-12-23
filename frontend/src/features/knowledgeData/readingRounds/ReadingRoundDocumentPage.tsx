import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";
import {
  READING_UNITS,
  readReadingRound,
  readRoundDocument,
  type ReadingRound,
  type ReadingUnit,
  type RoundDocument as RoundDocumentEntry,
  type RoundDocumentReading,
  type RoundRerun,
  type SentItems,
  type StatementVerdict,
  type Verdict,
} from "../../../api/knowledgeData/readingRoundsApi";
import { useSession } from "../../../session/sessionContext";
import { useLoad } from "../../../shared/loading/useLoad";
import { appPaths } from "../../../shared/routing/appPaths";
import { useTabTitle, WorkspaceLink } from "../../../shell/workspace";
import Chip from "../../../ui/feedback/Chip";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Section from "../../../ui/forms/Section";
import { labelMeaning, useLabelListNames, type LabelListNames } from "../../annotation";
import { useReadingWidth } from "../../profile";
import ABoxView from "../abox/ABoxView";
import InstructionLinks from "./InstructionLinks";
import MissingEntries from "./MissingEntries";
import { takenBy } from "./rerunMessage";
import { documentOf, documentsToGoThrough, outOfReading } from "./roundReading";
import SentForRerun from "./SentForRerun";
import { placeOf, unitProgress, type UnitPlace } from "./unitProgress";
import { useReaderComments } from "./useReaderComments";
import UnreachedUnits from "./UnreachedUnits";
import VerdictControl from "./VerdictControl";

/**
 * One document of a reading round, read as the regest view shows it on a Run (the owner, 15 Dec): the entity cards
 * first, each with the person's verdict on the entity and on each of its mentions, then the claim cards with theirs
 * (and, where they may see them, the others'); below, what the text says that no statement covers. The time the page is
 * shown is added to the person's reading.
 */
export default function ReadingRoundDocumentPage() {
  const { roundId = "", item: itemText = "" } = useParams();
  const item = Number(itemText);
  const { t } = useTranslation();
  const load = useCallback(
    async (signal: AbortSignal) => {
      const round = readReadingRound(roundId, signal);
      // The document answers first: it says why someone no longer reads it, where the round may only be gone for them.
      round.catch(() => undefined);
      const reading = await readRoundDocument(roundId, item, signal);
      const told = await round;
      // Taken off it between the two answers: asked again, the document says why.
      const gone = documentOf(told, item) === undefined;
      return { round: told, reading: gone ? await readRoundDocument(roundId, item, signal) : reading };
    },
    [roundId, item],
  );
  const { state, reload } = useLoad(load);
  useTabTitle(state.status === "loaded" ? { kind: "other", name: state.value.round.title } : null);
  if (state.status !== "loaded")
    return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />;
  const { reading } = state.value;
  return (
    <RoundDocument
      key={`${roundId}/${itemText}`}
      round={state.value.round}
      item={item}
      verdicts={reading.verdicts}
      readings={reading.readings}
      readerNumbers={reading.readerNumbers}
      applying={reading.applying}
      parts={reading.parts}
      units={reading.units}
      sent={reading.sent}
      reruns={reading.reruns}
      instructions={reading.instructions}
      reload={reload}
    />
  );
}

interface RoundDocumentProps {
  readonly round: ReadingRound;
  readonly item: number;
  readonly verdicts: readonly StatementVerdict[];
  readonly readings: RoundDocumentReading["readings"];
  /** The number each reader named here goes by; none for one who reads in the round no more. */
  readonly readerNumbers: ReadonlyMap<string, number>;
  /** By statement number: the error types that apply to it, as the server decides. */
  readonly applying: ReadonlyMap<number, readonly string[]>;
  /** By statement number: the mentions an entity's own statement holds, by IRI, with the error types that apply to each. */
  readonly parts: ReadonlyMap<number, ReadonlyMap<string, readonly string[]>>;
  /** By statement number: what a reader judges it as. */
  readonly units: ReadonlyMap<number, ReadingUnit>;
  /** Sent items: a reader's own, the lead every reader's; and the lead's reruns of them. */
  readonly sent: readonly SentItems[];
  readonly reruns: readonly RoundRerun[];
  /** The exact versions of the instruction files its extraction was given. */
  readonly instructions: readonly string[];
  /** Read the document again, after sending or taking back. */
  readonly reload: () => void;
}

const RIGHT_OR_WRONG: readonly Verdict[] = ["accept", "refuse"];
/** A unit judged away from its card, named by its kind and its words. */
const UNIT_LABELS = {
  claim: "data.readingRounds.claimOf",
  entity: "data.readingRounds.entityOf",
  mention: "data.readingRounds.mentionOf",
} as const;

export function RoundDocument({
  round,
  item,
  verdicts,
  readings,
  readerNumbers,
  applying,
  parts: held,
  units,
  sent,
  reruns,
  instructions,
  reload,
}: RoundDocumentProps) {
  const { t } = useTranslation();
  const { session } = useSession();
  const me = session.status === "signedIn" ? session.session.account.userId : "";
  const width = useReadingWidth("max-w-5xl");
  const document = documentOf(round, item);
  const errors = useLabelListNames(round.errorTypes);
  const slots = useLabelListNames(round.slotTypes);
  // A person judges a document they read while the round is open, a lead too; a closed round is only read.
  const judges = round.open && document?.readers.includes(me) === true;
  const lead = round.leads.includes(me);
  const [own, setOwn] = useState(
    () =>
      new Map(
        verdicts
          .filter((verdict) => verdict.annotator === me)
          .map((verdict) => [placeOf(verdict.number, verdict.part), verdict]),
      ),
  );
  const saved = (verdict: StatementVerdict) => {
    setOwn((current) => new Map(current).set(placeOf(verdict.number, verdict.part), verdict));
  };
  const annotatorName = (annotator: string) => {
    const number = readerNumbers.get(annotator);
    return number === undefined ? t("data.readingRounds.formerReader") : t("data.readingRounds.annotator", { number });
  };
  const comments = useReaderComments(
    round,
    item,
    readings.find((reading) => reading.annotator === me)?.missing ?? [],
    slots,
  );
  // The lead reads a reader's sent items where they rerun them, not twice.
  const waiting = new Set(
    lead ? sent.filter((items) => takenBy(items, reruns) === undefined).map((items) => items.annotator) : [],
  );
  if (document === undefined) return <p>{t("data.readingRounds.noDocument")}</p>;
  const others = (number: number, part: string | null = null) =>
    verdicts.filter(
      (verdict) => verdict.number === number && verdict.part === part && !(judges && verdict.annotator === me),
    );
  // One unit's verdict: the person's own control, and the others' they may see.
  const judged = (
    number: number,
    extra: { part?: string; verdicts?: readonly Verdict[]; label?: string; marks?: readonly string[] },
    offered = applying.get(number) ?? [],
  ) => (
    <div className="space-y-1" data-reading-unit={placeOf(number, extra.part ?? null)}>
      {judges ? (
        <VerdictControl
          round={round}
          item={item}
          number={number}
          own={own.get(placeOf(number, extra.part ?? null)) ?? null}
          errors={errors}
          offered={offered}
          onSaved={saved}
          {...extra}
        />
      ) : null}
      <ul className="app-text-muted text-xs">
        {others(number, extra.part ?? null).map((verdict) => (
          <li key={verdict.annotator}>
            {annotatorName(verdict.annotator)}: {t(`data.readingRounds.verdicts.${verdict.verdict}`)}
            {verdict.errorType === null ? "" : ` – ${labelMeaning(errors, verdict.errorType)}`}
            {verdict.comment === "" ? null : (
              <>
                {" "}
                <q>{verdict.comment}</q>
              </>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
  const rule = "mt-2 border-t border-[var(--app-border)] pt-2";
  const claim = (number: number) =>
    units.get(number) === "claim" ? <div className={rule}>{judged(number, {})}</div> : null;
  const entity = {
    // The entity's own statement, the first of the result's that introduces it.
    card: (_: string, numbers: readonly number[], marks: readonly string[]) => {
      const number = numbers.find((each) => units.get(each) === "entity");
      return number === undefined ? null : (
        <div className={`${rule} space-y-1`}>
          <p className="app-text-muted text-xs">{t("data.readingRounds.wholeEntity")}</p>
          {judged(number, { label: t("data.readingRounds.entity"), marks })}
        </div>
      );
    },
    // Each mention on its own, right or wrong: a statement of its own, or one the entity's statement holds.
    mention: (number: number, words: string, mark: string) => {
      const label = t("data.readingRounds.mentionOf", { words });
      const parts = [...(held.get(number) ?? new Map<string, readonly string[]>())];
      if (units.get(number) !== "mention" && parts.length === 0) return null;
      return (
        <div className="space-y-1 pb-1">
          {units.get(number) === "mention"
            ? judged(number, { verdicts: RIGHT_OR_WRONG, label, marks: [mark] })
            : parts.map(([part, offered]) => (
                <div key={part}>
                  {judged(number, { part, verdicts: RIGHT_OR_WRONG, label, marks: [mark] }, offered)}
                </div>
              ))}
        </div>
      );
    },
  };
  // Every unit D counts, each statement's and each mention an entity's statement holds; one the view draws on no card
  // the reader reaches is judged in the list after the statements, with the same control (`UnreachedUnits`).
  const places: UnitPlace[] = [
    ...[...units.keys()].map((number) => ({ number, part: null })),
    ...[...held].flatMap(([number, parts]) => [...parts.keys()].map((part) => ({ number, part }))),
  ];
  const elsewhere = (place: UnitPlace, words: string) => {
    const label =
      place.part === null
        ? t(UNIT_LABELS[units.get(place.number) ?? "claim"], { words })
        : t("data.readingRounds.mentionOf", { words });
    const kind = place.part !== null || units.get(place.number) === "mention" ? { verdicts: RIGHT_OR_WRONG } : {};
    return (
      <div role="group" aria-label={label} className="space-y-1">
        <p className="text-sm font-medium">{label}</p>
        {judged(
          place.number,
          { ...kind, ...(place.part === null ? {} : { part: place.part }) },
          place.part === null ? undefined : (held.get(place.number)?.get(place.part) ?? []),
        )}
      </div>
    );
  };
  const counted = (each: (unit: ReadingUnit) => number) =>
    Object.fromEntries(READING_UNITS.map((unit) => [unit, each(unit)]));
  const count = counted(
    (unit) =>
      [...units.values()].filter((each) => each === unit).length +
      (unit === "mention" ? [...held.values()].reduce((sum, parts) => sum + parts.size, 0) : 0),
  );
  const done = counted(
    (unit) =>
      [...own.values()].filter((verdict) =>
        verdict.part === null ? units.get(verdict.number) === unit : unit === "mention",
      ).length,
  );
  // The person's own way through the round; a lead opens a document nobody reads beside it.
  const mine = documentsToGoThrough(round, me);
  const at = mine.findIndex(({ number }) => number === item);
  const step = (to: RoundDocumentEntry | undefined) =>
    at < 0 || to === undefined ? null : appPaths.readingRoundDocument(round.roundId, to.number);
  const previous = step(mine[at - 1]);
  const next = step(mine[at + 1]);
  return (
    <div className={`app-reading-round mx-auto ${width} space-y-4 py-4`}>
      <nav className="flex flex-wrap items-center gap-3 text-sm">
        <WorkspaceLink route={appPaths.readingRound(round.roundId)} className="app-link underline">
          {round.title}
        </WorkspaceLink>
        {at < 0 ? null : (
          <span className="app-text-muted">
            {t("data.readingRounds.position", { item: at + 1, count: mine.length })}
          </span>
        )}
        {outOfReading(round).has(item) ? <Chip tone="neutral">{t("data.readingRounds.nobodyReadsIt")}</Chip> : null}
        {/* One document after another in the same tab, as a reader works through the round. */}
        {previous === null ? null : (
          <WorkspaceLink route={previous} placement="active" className="app-link">
            {t("data.readingRounds.previous")}
          </WorkspaceLink>
        )}
        {next === null ? null : (
          <WorkspaceLink route={next} placement="active" className="app-link">
            {t("data.readingRounds.next")}
          </WorkspaceLink>
        )}
        {judges ? <span className="app-text-muted">{unitProgress(t, done, count)}</span> : null}
      </nav>
      <InstructionLinks projectId={round.projectId} references={instructions} />
      <ABoxView
        subject={{
          project: round.projectId,
          document: document.document,
          sources: document.sources,
          assembled: document.assembled,
          accepted: false,
          askInProject: undefined,
          recordedAs: null,
        }}
        statementParts={claim}
        entityParts={entity}
        comments={judges ? comments.layer : undefined}
        after={(body) => <UnreachedUnits body={body} places={places} judge={elsewhere} />}
      />
      {judges ? (
        <MissingEntries
          round={round}
          item={item}
          slots={slots}
          comments={comments}
          onSent={reload}
          sent={sent.find((own) => own.annotator === me) ?? null}
          reruns={reruns}
        />
      ) : null}
      {lead ? (
        <SentForRerun
          round={round}
          item={item}
          slots={slots}
          readings={readings}
          sent={sent}
          reruns={reruns}
          annotatorName={annotatorName}
        />
      ) : null}
      <OthersMissing
        slots={slots}
        annotatorName={annotatorName}
        readings={readings.filter((other) => !(judges && other.annotator === me) && !waiting.has(other.annotator))}
      />
    </div>
  );
}

/** What the others the person may see wrote as wrong or missing. */
function OthersMissing({
  slots,
  readings,
  annotatorName,
}: {
  slots: LabelListNames | null;
  readings: RoundDocumentReading["readings"];
  annotatorName: (annotator: string) => string;
}) {
  const { t } = useTranslation();
  const written = readings.filter((reading) => reading.missing.length > 0);
  if (written.length === 0) return null;
  return (
    <Section title={t("data.readingRounds.othersMissing")}>
      <ul className="app-text-muted space-y-1 text-sm">
        {written.flatMap((reading) =>
          reading.missing.map((missing, index) => (
            <li key={`${reading.annotator}-${String(index)}`}>
              {annotatorName(reading.annotator)}: {labelMeaning(slots, missing.slotType)}
              {missing.description === "" ? null : ` – ${missing.description}`}
              {missing.quote === "" ? null : (
                <>
                  {" "}
                  <q>{missing.quote}</q>
                </>
              )}
            </li>
          )),
        )}
      </ul>
    </Section>
  );
}
