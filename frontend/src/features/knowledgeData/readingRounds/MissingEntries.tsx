import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { putReading, sendMissingItems, withdrawMissingItems, type MissingItem, type ReadingRound, type RoundRerun, type SentItems } from "../../../api/knowledgeData/readingRoundsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { useSubmission } from "../../../shared/state/useSubmission";
import { useWorkspace } from "../../../shell/workspace";
import AppButton from "../../../ui/buttons/AppButton";
import Field from "../../../ui/forms/Field";
import Section from "../../../ui/forms/Section";
import TextArea from "../../../ui/forms/TextArea";
import ExpandableSection from "../../../ui/layout/ExpandableSection";
import { FORM_CONTROL_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import { labelMeaning, type LabelListNames } from "../../annotation";
import ABoxView from "../abox/ABoxView";
import { sendable, takenBy } from "./rerunMessage";
import { useShownSeconds } from "./visibleSeconds";

interface MissingEntriesProps {
  readonly round: ReadingRound;
  readonly item: number;
  /** The round's kinds of what is wrong or missing; `null` while the list loads or can't be read. */
  readonly slots: LabelListNames | null;
  readonly own: readonly MissingItem[];
  /** The reader's sent items, if they sent any, and the lead's reruns of them. */
  readonly sent: SentItems | null;
  readonly reruns: readonly RoundRerun[];
  /** The words selected in this document's view, if any. */
  readonly selectedWords: () => string;
  /** Read the document again, after sending or taking back. */
  readonly onSent: () => void;
}

const EMPTY: MissingItem = { description: "", quote: "", place: null, slotType: "" };

/**
 * A reader's list of what is wrong or missing (the owner, 15 Dec: "the reader can mark many at once by
 * describing them in a text field and select a type of error they identified for each"): each entry its own
 * text, the marked words it is about if any, and its kind, saved as the list changes. Sending passes the
 * list to the lead, who has DMW annotate again with it; what DMW then recorded comes back here.
 */
export default function MissingEntries({ round, item, slots, own, sent, reruns, selectedWords, onSent }: MissingEntriesProps) {
  const { t, i18n } = useTranslation();
  const [entries, setEntries] = useState<readonly MissingItem[]>(own.length === 0 ? [EMPTY] : own);
  const [explained, setExplained] = useState(false);
  const submission = useSubmission();
  // Sending has its own: the click that sends blurs a field, whose save starts first.
  const sending = useSubmission();
  const latest = useRef(entries);
  useEffect(() => { latest.current = entries; }, [entries]);
  // The time shown is added, with the list as it is, whenever the person stops seeing the document.
  const saveSeconds = useCallback((seconds: number) => { void putReading(round.roundId, item, latest.current.filter(sendable), seconds).catch(() => undefined); }, [round.roundId, item]);
  useShownSeconds(useWorkspace().isActive, saveSeconds);
  const save = (next: readonly MissingItem[]) => {
    setEntries(next);
    submission.submit(() => putReading(round.roundId, item, next.filter(sendable), 0));
  };
  const change = (index: number, update: Partial<MissingItem>) => entries.map((entry, other) => other === index ? { ...entry, ...update } : entry);
  const keys = [...(slots?.labels.keys() ?? [])];
  const taken = sent === null ? undefined : takenBy(sent, reruns);
  const time = (iso: string) => formatDateTime(iso, i18n.language);
  return (
    <Section title={t("data.readingRounds.missingTitle")} hint={t("data.readingRounds.missingHint")}>
      <ol className="space-y-3">
        {entries.map((entry, index) => (
          <li key={index} className="app-surface space-y-1 rounded border p-2">
            <Field label={t("data.readingRounds.missingDescription")}>
              {(control) => <TextArea {...control} className={FORM_CONTROL_CLASS} rows={2} value={entry.description} onChange={(event) => { setEntries(change(index, { description: event.target.value })); }} onBlur={() => { save(entries); }} />}
            </Field>
            <div className="flex flex-wrap items-center gap-2 text-sm">
              {entry.quote === "" ? null : <q>{entry.quote}</q>}
              <AppButton size="xs" variant="secondary" onClick={() => { const words = selectedWords(); if (words) save(change(index, { quote: words })); }}>{t("data.readingRounds.useSelection")}</AppButton>
              <select aria-label={t("data.readingRounds.slotType")} className={`${FORM_SELECT_CLASS} min-w-[16rem] flex-1`} value={entry.slotType} onChange={(event) => { save(change(index, { slotType: event.target.value })); }}>
                <option value="">{t("data.readingRounds.chooseKind")}</option>
                {keys.map((key) => <option key={key} value={key}>{labelMeaning(slots, key)}</option>)}
              </select>
              <AppButton size="xs" variant="ghost" onClick={() => { save(entries.filter((_, other) => other !== index)); }}>{t("data.readingRounds.remove")}</AppButton>
            </div>
          </li>
        ))}
      </ol>
      <ExpandableSection title={t("data.readingRounds.kindsExplained")} expanded={explained} onToggle={() => { setExplained(!explained); }}>
        <dl className="space-y-1 text-sm">
          {keys.map((key) => (
            <div key={key}><dt className="font-medium">{labelMeaning(slots, key)}</dt>{slots?.examples.has(key) ? <dd className="app-text-muted">{t("data.readingRounds.example", { example: slots.examples.get(key) })}</dd> : null}</div>
          ))}
        </dl>
      </ExpandableSection>
      <div className="flex flex-wrap items-center gap-2">
        <AppButton size="xs" variant="secondary" onClick={() => { setEntries([...entries, EMPTY]); }}>{t("data.readingRounds.addMissing")}</AppButton>
        <AppButton size="xs" variant="primary" disabled={!entries.some(sendable) || (sent !== null && taken === undefined)}
          onClick={() => { sending.submit(async () => { await putReading(round.roundId, item, entries.filter(sendable), 0); await sendMissingItems(round.roundId, item); onSent(); }); }}>
          {t("data.readingRounds.sendToLead")}
        </AppButton>
      </div>
      {sent !== null && taken === undefined ? (
        <p className="flex flex-wrap items-center gap-2 text-sm">
          {t("data.readingRounds.sentWaiting", { time: time(sent.stagedAt) })}
          <AppButton size="xs" variant="ghost" onClick={() => { sending.submit(async () => { await withdrawMissingItems(round.roundId, item); onSent(); }); }}>{t("data.readingRounds.withdraw")}</AppButton>
        </p>
      ) : null}
      {[submission.state, sending.state].map((state, index) => state.status === "failed" ? <ErrorNotice key={index} error={state.error} compact={true} /> : null)}
      {[...reruns].reverse().map((rerun) => <ReturnedResult key={rerun.run} round={round} item={item} rerun={rerun} time={time(rerun.stagedAt)} />)}
    </Section>
  );
}

/** What a rerun of the reader's items brought back, read as the round's result is (verdicts on it come later). */
function ReturnedResult({ round, item, rerun, time }: { round: ReadingRound; item: number; rerun: RoundRerun; time: string }) {
  const { t } = useTranslation();
  const [shown, setShown] = useState(false);
  const document = round.documents[item - 1];
  if (rerun.result === null) {
    return <p className="text-sm app-text-muted">{t(rerun.working ? "data.readingRounds.rerunWorking" : "data.readingRounds.rerunStopped", { time })}</p>;
  }
  return (
    <div className="space-y-2">
      <p className="flex flex-wrap items-center gap-2 text-sm">
        {t("data.readingRounds.rerunDone", { time })}
        <AppButton size="xs" variant="secondary" onClick={() => { setShown(!shown); }}>{t(shown ? "data.readingRounds.hideNewResult" : "data.readingRounds.readNewResult")}</AppButton>
      </p>
      {shown && document !== undefined ? (
        <ABoxView subject={{ project: round.projectId, document: document.document, sources: [rerun.result], assembled: false, accepted: false, askInProject: undefined, recordedAs: null }} />
      ) : null}
    </div>
  );
}
