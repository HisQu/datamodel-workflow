import { useState } from "react";
import { useTranslation } from "react-i18next";
import {
  putReading,
  sendMissingItems,
  withdrawMissingItems,
  type ReadingRound,
  type RoundRerun,
  type SentItems,
} from "../../../api/knowledgeData/readingRoundsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import Section from "../../../ui/forms/Section";
import TextArea from "../../../ui/forms/TextArea";
import EmptyState from "../../../ui/feedback/EmptyState";
import ExpandableSection from "../../../ui/layout/ExpandableSection";
import { FORM_COMPACT_CONTROL_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import { labelMeaning, type LabelListNames } from "../../annotation";
import ABoxView from "../abox/ABoxView";
import { sendable, takenBy } from "./rerunMessage";
import { documentOf } from "./roundReading";
import { GENERAL_COMMENT, type ReaderComments } from "./useReaderComments";

interface MissingEntriesProps {
  readonly round: ReadingRound;
  readonly item: number;
  /** The round's kinds of what is wrong or missing; `null` while the list loads or can't be read. */
  readonly slots: LabelListNames | null;
  /** The reader's comments, also drawn on the text. */
  readonly comments: ReaderComments;
  /** The reader's sent items, if they sent any, and the lead's reruns of them. */
  readonly sent: SentItems | null;
  readonly reruns: readonly RoundRerun[];
  /** Read the document again, after sending or taking back. */
  readonly onSent: () => void;
}

/**
 * A reader's collection of comments on the text (the owner, 15 Dec: "so we have basiaclly a scolection of comments"):
 * each the words it marks, which show it in the text, or none for a general comment; what they say; and its kind.
 * Sending passes the list to the lead, who has DMW annotate again with it; what DMW then recorded comes back here.
 */
export default function MissingEntries({ round, item, slots, comments, sent, reruns, onSent }: MissingEntriesProps) {
  const { t, i18n } = useTranslation();
  const [explained, setExplained] = useState(false);
  // Sending has its own: the click that sends blurs a field, whose save starts first.
  const sending = useSubmission();
  const { entries, chosen, choose, change, save } = comments;
  const keys = [...(slots?.labels.keys() ?? [])];
  const taken = sent === null ? undefined : takenBy(sent, reruns);
  const time = (iso: string) => formatDateTime(iso, i18n.language);
  return (
    <Section title={t("data.readingRounds.missingTitle")} hint={t("data.readingRounds.missingHint")}>
      {entries.length === 0 ? (
        <EmptyState>{t("data.readingRounds.noComments")}</EmptyState>
      ) : (
        <ul className="app-divide-y text-sm">
          {entries.map((entry, index) => (
            <li key={index} className="flex flex-wrap items-center gap-2 py-1.5">
              {entry.place === null ? (
                <span className="app-text-muted w-40 shrink-0 truncate" title={entry.quote}>
                  {entry.quote === "" ? t("data.readingRounds.generalComment") : <q>{entry.quote}</q>}
                </span>
              ) : (
                <AppButton
                  size="xs"
                  variant="ghost"
                  className="w-40 shrink-0 justify-start truncate text-left"
                  aria-pressed={chosen === index}
                  title={t("data.readingRounds.showInText")}
                  onClick={() => {
                    choose(chosen === index ? null : index);
                  }}
                >
                  <q className="truncate">{entry.quote}</q>
                </AppButton>
              )}
              <TextArea
                aria-label={t("data.readingRounds.missingDescription")}
                placeholder={t("data.readingRounds.missingDescription")}
                rows={1}
                className={`${FORM_COMPACT_CONTROL_CLASS} min-w-[14rem] flex-1`}
                value={entry.description}
                onChange={(event) => {
                  change(index, { description: event.target.value });
                }}
                onBlur={() => {
                  save(entries);
                }}
              />
              <select
                aria-label={t("data.readingRounds.slotType")}
                className={`${FORM_SELECT_CLASS} h-8 shrink-0 py-1 text-xs`}
                style={{ width: "10rem" }}
                value={entry.slotType}
                onChange={(event) => {
                  save(entries.map((other, at) => (at === index ? { ...other, slotType: event.target.value } : other)));
                }}
              >
                <option value="">{t("data.readingRounds.chooseKind")}</option>
                {keys.map((key) => (
                  <option key={key} value={key}>
                    {slots?.labels.get(key) ?? key}
                  </option>
                ))}
              </select>
              <AppButton
                size="xs"
                variant="ghost"
                onClick={() => {
                  choose(null);
                  save(entries.filter((_, other) => other !== index));
                }}
              >
                {t("data.readingRounds.remove")}
              </AppButton>
            </li>
          ))}
        </ul>
      )}
      <ExpandableSection
        title={t("data.readingRounds.kindsExplained")}
        expanded={explained}
        onToggle={() => {
          setExplained(!explained);
        }}
      >
        <dl className="space-y-1 text-sm">
          {keys.map((key) => (
            <div key={key}>
              <dt className="font-medium">
                {slots?.labels.get(key) ?? key}: {labelMeaning(slots, key)}
              </dt>
              {slots?.guidelines.has(key) ? <dd className="app-text-muted">{slots.guidelines.get(key)}</dd> : null}
            </div>
          ))}
        </dl>
      </ExpandableSection>
      <div className="flex flex-wrap items-center gap-2">
        <AppButton
          size="xs"
          variant="secondary"
          onClick={() => {
            save([...entries, GENERAL_COMMENT]);
          }}
        >
          {t("data.readingRounds.addGeneralComment")}
        </AppButton>
        <AppButton
          size="xs"
          variant="primary"
          disabled={!entries.some(sendable) || (sent !== null && taken === undefined)}
          onClick={() => {
            sending.submit(async () => {
              await putReading(round.roundId, item, comments.latest().filter(sendable), 0);
              await sendMissingItems(round.roundId, item);
              onSent();
            });
          }}
        >
          {t("data.readingRounds.sendToLead")}
        </AppButton>
      </div>
      {sent !== null && taken === undefined ? (
        <p className="flex flex-wrap items-center gap-2 text-sm">
          {t("data.readingRounds.sentWaiting", { time: time(sent.stagedAt) })}
          <AppButton
            size="xs"
            variant="ghost"
            onClick={() => {
              sending.submit(async () => {
                await withdrawMissingItems(round.roundId, item);
                onSent();
              });
            }}
          >
            {t("data.readingRounds.withdraw")}
          </AppButton>
        </p>
      ) : null}
      {[comments.saving.state, sending.state].map((state, index) =>
        state.status === "failed" ? <ErrorNotice key={index} error={state.error} compact={true} /> : null,
      )}
      {[...reruns].reverse().map((rerun) => (
        <ReturnedResult key={rerun.run} round={round} item={item} rerun={rerun} time={time(rerun.stagedAt)} />
      ))}
    </Section>
  );
}

/** What a rerun of the reader's items brought back, read as the round's result is (verdicts on it come later). */
function ReturnedResult({
  round,
  item,
  rerun,
  time,
}: {
  round: ReadingRound;
  item: number;
  rerun: RoundRerun;
  time: string;
}) {
  const { t } = useTranslation();
  const [shown, setShown] = useState(false);
  const document = documentOf(round, item);
  if (rerun.result === null) {
    return (
      <p className="text-sm app-text-muted">
        {t(rerun.working ? "data.readingRounds.rerunWorking" : "data.readingRounds.rerunStopped", { time })}
      </p>
    );
  }
  return (
    <div className="space-y-2">
      <p className="flex flex-wrap items-center gap-2 text-sm">
        {t("data.readingRounds.rerunDone", { time })}
        <AppButton
          size="xs"
          variant="secondary"
          onClick={() => {
            setShown(!shown);
          }}
        >
          {t(shown ? "data.readingRounds.hideNewResult" : "data.readingRounds.readNewResult")}
        </AppButton>
      </p>
      {shown && document !== undefined ? (
        <ABoxView
          subject={{
            project: round.projectId,
            document: document.document,
            sources: [rerun.result],
            assembled: false,
            accepted: false,
            askInProject: undefined,
            recordedAs: null,
          }}
        />
      ) : null}
    </div>
  );
}
