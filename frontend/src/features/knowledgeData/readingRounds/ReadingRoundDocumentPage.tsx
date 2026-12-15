import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";
import { putReading, readReadingRound, readRoundDocument, type MissingItem, type ReadingRound, type StatementVerdict } from "../../../api/knowledgeData/readingRoundsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSession } from "../../../session/sessionContext";
import { useLoad } from "../../../shared/loading/useLoad";
import { appPaths } from "../../../shared/routing/appPaths";
import { selectedRangeIn } from "../../../shared/selection/selectedRange";
import { useSubmission } from "../../../shared/state/useSubmission";
import { useTabTitle, useWorkspace, WorkspaceLink } from "../../../shell/workspace";
import AppButton from "../../../ui/buttons/AppButton";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Field from "../../../ui/forms/Field";
import Section from "../../../ui/forms/Section";
import TextArea from "../../../ui/forms/TextArea";
import { FORM_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import { labelMeaning, sourceWords, useLabelListNames, type LabelListNames } from "../../annotation";
import ABoxView from "../abox/ABoxView";
import LabelChoice from "./LabelChoice";
import { showCard } from "./cardInView";
import VerdictControl from "./VerdictControl";
import { useShownSeconds } from "./visibleSeconds";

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
  return <RoundDocument key={`${roundId}/${itemText}`} round={state.value.round} item={item} verdicts={state.value.reading.verdicts} readings={state.value.reading.readings} applying={state.value.reading.applying} parts={state.value.reading.parts} />;
}

interface RoundDocumentProps {
  readonly round: ReadingRound;
  readonly item: number;
  readonly verdicts: readonly StatementVerdict[];
  readonly readings: readonly { readonly annotator: string; readonly missing: readonly MissingItem[] }[];
  /** By statement number: the error types that apply to it, as the server decides. */
  readonly applying: ReadonlyMap<number, readonly string[]>;
  /** By statement number: its parts an error may be reported on, by IRI, with the error types that apply to each. */
  readonly parts: ReadonlyMap<number, ReadonlyMap<string, readonly string[]>>;
}

/** A verdict's place: its statement's number, and the part of it an error was reported on. */
const placeOf = (number: number, part: string | null) => (part === null ? String(number) : `${String(number)} ${part}`);

function RoundDocument({ round, item, verdicts, readings, applying, parts: offeredParts }: RoundDocumentProps) {
  const { t } = useTranslation();
  const { session } = useSession();
  const me = session.status === "signedIn" ? session.session.account.userId : "";
  const document = round.documents[item - 1];
  const errors = useLabelListNames(round.errorTypes);
  const slots = useLabelListNames(round.slotTypes);
  // A person judges in an open round they are named in; the lead and a closed round only read.
  const judges = round.open && round.annotators.includes(me);
  const [own, setOwn] = useState(() => new Map(verdicts.filter((verdict) => verdict.annotator === me).map((verdict) => [placeOf(verdict.number, verdict.part), verdict])));
  const saved = (verdict: StatementVerdict) => { setOwn((current) => new Map(current).set(placeOf(verdict.number, verdict.part), verdict)); };
  const annotatorName = (annotator: string) => t("data.readingRounds.annotator", { number: round.annotators.indexOf(annotator) + 1 });
  const view = useRef<HTMLDivElement>(null);
  // The cards whose evidence the reader opened to report on its marked words.
  const [opened, setOpened] = useState<ReadonlySet<number>>(new Set());
  if (document === undefined) return <p>{t("data.readingRounds.noDocument")}</p>;
  const others = (number: number, part: string | null = null) => verdicts.filter((verdict) => verdict.number === number && verdict.part === part && !(judges && verdict.annotator === me));
  // The owner's image check, 15 Dec: a reader must find where to say "these marked words are wrong" in the default view.
  const openMarks = (number: number, button: HTMLElement) => {
    setOpened((current) => new Set(current).add(number));
    requestAnimationFrame(() => {
      const fold = button.closest(".app-statement-card")?.querySelector<HTMLElement>("details");
      if (fold) showCard(fold, "open");
    });
  };
  // Apart from the evidence above it, under a rule that says what it judges.
  const parts = (number: number) => (
    <div className="mt-2 space-y-1 border-t border-[var(--app-border)] pt-2">
      {judges ? (
        <div className="flex flex-wrap items-center gap-2">
          <span className="app-text-muted text-xs">{t("data.readingRounds.wholeStatement")}</span>
          {(offeredParts.get(number)?.size ?? 0) === 0 ? null : <AppButton size="xs" variant="secondary" className="ml-auto" onClick={(event) => { openMarks(number, event.currentTarget); }}>{t("data.readingRounds.reportMarks")}</AppButton>}
        </div>
      ) : null}
      {judges ? <VerdictControl round={round} item={item} number={number} own={own.get(placeOf(number, null)) ?? null} errors={errors} offered={applying.get(number) ?? []} onSaved={saved} /> : null}
      <ul className="app-text-muted text-xs">
        {others(number).map((verdict) => (
          <li key={verdict.annotator}>{annotatorName(verdict.annotator)}: {t(`data.readingRounds.verdicts.${verdict.verdict}`)}{verdict.errorType === null ? "" : ` – ${labelMeaning(errors, verdict.errorType)}`}{verdict.comment === "" ? null : <> <q>{verdict.comment}</q></>}</li>
        ))}
      </ul>
    </div>
  );
  // Under a mention or an attestation, the person's report of an error on it, and the others' they may see.
  const partReports = (number: number, part: string, words: string) => {
    const offered = offeredParts.get(number)?.get(part);
    if (offered === undefined) return null;
    return (
      <div className="space-y-1">
        {judges ? <VerdictControl round={round} item={item} number={number} part={{ iri: part, words }} own={own.get(placeOf(number, part)) ?? null} errors={errors} offered={offered} onSaved={saved} /> : null}
        <ul className="app-text-muted text-xs">
          {others(number, part).filter((verdict) => verdict.verdict === "refuse").map((verdict) => (
            <li key={verdict.annotator}>{annotatorName(verdict.annotator)}: {labelMeaning(errors, verdict.errorType ?? "")}{verdict.comment === "" ? null : <> <q>{verdict.comment}</q></>}</li>
          ))}
        </ul>
      </div>
    );
  };
  const previous = item > 1 ? appPaths.readingRoundDocument(round.roundId, item - 1) : null;
  const next = item < round.documents.length ? appPaths.readingRoundDocument(round.roundId, item + 1) : null;
  return (
    <div ref={view} className="app-reading-round mx-auto max-w-5xl space-y-4 py-4">
      <nav className="flex flex-wrap items-center gap-3 text-sm">
        <WorkspaceLink route={appPaths.readingRound(round.roundId)} className="app-link underline">{round.title}</WorkspaceLink>
        <span className="app-text-muted">{t("data.readingRounds.position", { item, count: round.documents.length })}</span>
        {/* One document after another in the same tab, as a reader works through the round. */}
        {previous === null ? null : <WorkspaceLink route={previous} placement="active" className="app-link">{t("data.readingRounds.previous")}</WorkspaceLink>}
        {next === null ? null : <WorkspaceLink route={next} placement="active" className="app-link">{t("data.readingRounds.next")}</WorkspaceLink>}
      </nav>
      <ABoxView subject={{ project: round.projectId, document: document.document, sources: document.sources, assembled: document.assembled, accepted: false, askInProject: undefined, recordedAs: null }} statementParts={parts} evidenceParts={{ show: partReports, open: opened }} />
      <MissingItems round={round} item={item} selectedWords={() => sourceWords(selectedRangeIn(view.current))} slots={slots} annotatorName={annotatorName}
        own={judges ? (readings.find((reading) => reading.annotator === me)?.missing ?? []) : null}
        others={readings.filter((reading) => !(judges && reading.annotator === me))} />
    </div>
  );
}

interface MissingItemsProps {
  readonly round: ReadingRound;
  readonly item: number;
  /** The round's kinds of what is missing; `null` while the list loads or can't be read. */
  readonly slots: LabelListNames | null;
  /** The person's own list; `null` when they don't judge here (the lead, or a closed round). */
  readonly own: readonly MissingItem[] | null;
  /** Everyone else's the person may see. */
  readonly others: readonly { readonly annotator: string; readonly missing: readonly MissingItem[] }[];
  readonly annotatorName: (annotator: string) => string;
  /** The words selected in this document's view, if any. */
  readonly selectedWords: () => string;
}

/** What the text says that no statement covers: each the words and a slot type, saved as the list changes. */
function MissingItems({ round, item, slots, own, others, annotatorName, selectedWords }: MissingItemsProps) {
  const { t } = useTranslation();
  const [items, setItems] = useState<readonly MissingItem[]>(own ?? []);
  const [quote, setQuote] = useState("");
  const [slotType, setSlotType] = useState("");
  const submission = useSubmission();
  const latest = useRef(items);
  useEffect(() => { latest.current = items; }, [items]);
  const writes = own !== null;
  // The time shown is added, with the list as it is, whenever the person stops seeing the document.
  const saveSeconds = useCallback((seconds: number) => { void putReading(round.roundId, item, latest.current, seconds).catch(() => undefined); }, [round.roundId, item]);
  useShownSeconds(useWorkspace().isActive && writes, saveSeconds);
  const save = (next: readonly MissingItem[]) => {
    setItems(next);
    submission.submit(() => putReading(round.roundId, item, next, 0));
  };
  return (
    <Section title={t("data.readingRounds.missingTitle")} hint={writes ? t("data.readingRounds.missingHint") : undefined}>
      <ul className="space-y-1 text-sm">
        {(own === null ? [] : items).map((missing, index) => (
          <li key={`${missing.quote}-${String(index)}`} className="flex flex-wrap items-center gap-2">
            <q>{missing.quote}</q><span className="app-text-muted">{labelMeaning(slots, missing.slotType)}</span>
            {writes ? <AppButton size="xs" variant="secondary" onClick={() => { save(items.filter((_, other) => other !== index)); }}>{t("data.readingRounds.remove")}</AppButton> : null}
          </li>
        ))}
        {others.flatMap((reading) => reading.missing.map((missing, index) => (
          <li key={`${reading.annotator}-${String(index)}`} className="app-text-muted">{annotatorName(reading.annotator)}: <q>{missing.quote}</q> – {labelMeaning(slots, missing.slotType)}</li>
        )))}
      </ul>
      {writes ? (
        <div className="space-y-2">
          <Field label={t("data.readingRounds.missingQuote")} actions={<AppButton size="xs" variant="secondary" onClick={() => { const words = selectedWords(); if (words) setQuote(words); }}>{t("data.readingRounds.useSelection")}</AppButton>}>
            {(control) => <TextArea {...control} className={FORM_CONTROL_CLASS} rows={1} value={quote} onChange={(event) => { setQuote(event.target.value); }} />}
          </Field>
          <LabelChoice legend={t("data.readingRounds.slotType")} labels={slots} keys={[...(slots?.labels.keys() ?? [])]} chosen={slotType} onChoose={setSlotType} />
          <AppButton size="xs" variant="primary" disabled={quote.trim() === "" || slotType === ""} onClick={() => { save([...items, { quote: quote.trim(), slotType }]); setQuote(""); }}>{t("data.readingRounds.addMissing")}</AppButton>
        </div>
      ) : null}
      {submission.state.status === "failed" ? <ErrorNotice error={submission.state.error} compact={true} /> : null}
    </Section>
  );
}
