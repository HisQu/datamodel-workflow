import { useState } from "react";
import { useTranslation } from "react-i18next";
import {
  rerunMissingItems,
  type MissingItem,
  type ReadingRound,
  type RoundRerun,
  type SentItems,
  type StartedRerun,
} from "../../../api/knowledgeData/readingRoundsApi";
import { newClientKey } from "../../../api/threads/threadsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { appPaths } from "../../../shared/routing/appPaths";
import { useSubmission } from "../../../shared/state/useSubmission";
import { useWorkspace, WorkspaceLink } from "../../../shell/workspace";
import AppButton from "../../../ui/buttons/AppButton";
import Section from "../../../ui/forms/Section";
import type { LabelListNames } from "../../annotation";
import { rerunMessage, takenBy } from "./rerunMessage";

interface SentForRerunProps {
  readonly round: ReadingRound;
  readonly item: number;
  readonly slots: LabelListNames | null;
  readonly readings: readonly { readonly annotator: string; readonly missing: readonly MissingItem[] }[];
  readonly sent: readonly SentItems[];
  readonly reruns: readonly RoundRerun[];
  readonly annotatorName: (annotator: string) => string;
}

/**
 * The lead's view of what readers sent (the owner, 15 Dec: "the admin take that and rerun it on their
 * connector and that shoudl feel seemless"): each reader's items, and one action that forks the Run that
 * made the result, on the lead's connector, sends them to its agent and opens the fork.
 */
export default function SentForRerun({ round, item, slots, readings, sent, reruns, annotatorName }: SentForRerunProps) {
  const { t, i18n } = useTranslation();
  const workspace = useWorkspace();
  const submission = useSubmission();
  const [halfStarted, setHalfStarted] = useState<StartedRerun | null>(null);
  // Taken here: the rerun is recorded whether or not its talk reached the agent.
  const [took, setTook] = useState<ReadonlySet<string>>(new Set());
  const waiting = sent.filter((items) => takenBy(items, reruns) === undefined && !took.has(items.stagedAt));
  if (waiting.length === 0 && reruns.length === 0 && halfStarted === null) return null;
  const rerun = (items: SentItems) => {
    const missing = readings.find((reading) => reading.annotator === items.annotator)?.missing ?? [];
    const message = rerunMessage(t("data.readingRounds.rerunIntro"), missing, slots);
    submission.submit(async () => {
      const started = await rerunMissingItems(round.roundId, item, items.annotator, message, newClientKey());
      setTook(new Set([...took, items.stagedAt]));
      if (started.talkSent) workspace.open(appPaths.thread(started.run));
      else setHalfStarted(started);
    });
  };
  return (
    <Section
      title={t("data.readingRounds.sentTitle")}
      hint={round.blind ? t("data.readingRounds.rerunBlind") : undefined}
    >
      <ul className="space-y-2 text-sm">
        {waiting.map((items) => (
          <li key={items.annotator} className="space-y-1">
            <p className="flex flex-wrap items-center gap-2">
              <span className="font-medium">
                {t("data.readingRounds.sentBy", {
                  reader: annotatorName(items.annotator),
                  time: formatDateTime(items.stagedAt, i18n.language),
                })}
              </span>
              <AppButton
                size="xs"
                variant="primary"
                disabled={submission.state.status === "submitting"}
                onClick={() => {
                  rerun(items);
                }}
              >
                {t("data.readingRounds.rerun")}
              </AppButton>
            </p>
            <ul className="list-disc pl-5">
              {(readings.find((reading) => reading.annotator === items.annotator)?.missing ?? []).map(
                (missing, index) => (
                  <li key={index}>
                    <span className="app-text-muted">{slots?.labels.get(missing.slotType) ?? missing.slotType}</span>{" "}
                    {missing.description}
                    {missing.quote === "" ? null : (
                      <>
                        {" "}
                        <q>{missing.quote}</q>
                      </>
                    )}
                  </li>
                ),
              )}
            </ul>
          </li>
        ))}
        {reruns.map((done) => (
          <li key={done.run} className="app-text-muted">
            {t("data.readingRounds.rerunFor", { reader: annotatorName(done.reader) })}{" "}
            <WorkspaceLink route={appPaths.thread(done.run)} className="app-link underline">
              {t("data.readingRounds.openRun")}
            </WorkspaceLink>
          </li>
        ))}
      </ul>
      {halfStarted === null ? null : (
        <p className="text-sm">
          {t("data.readingRounds.talkNotSent", { why: halfStarted.why ?? "" })}{" "}
          <WorkspaceLink route={appPaths.thread(halfStarted.run)} className="app-link underline">
            {t("data.readingRounds.openRun")}
          </WorkspaceLink>
        </p>
      )}
      {submission.state.status === "failed" ? <ErrorNotice error={submission.state.error} compact={true} /> : null}
    </Section>
  );
}
