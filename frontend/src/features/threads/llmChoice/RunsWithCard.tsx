import { useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import type { ThreadSettings } from "../../../api/threads/liveMessages";
import type { ThreadStepPlan } from "../../../api/threads/threadsApi";
import { changeThreadSettings } from "../data/settingsChanges";
import { useSubmission } from "../../../shared/state/useSubmission";
import ConnectorSetupButton from "../../connectors/setup/ConnectorSetupButton";
import type { TurnRoute } from "../hosting/routeChoices";
import { useThreadContext } from "../page/threadPageContext";
import type { LlmChoice } from "./LlmPicker";
import { picksLlm } from "./llmOptions";
import RunsWithRow from "./RunsWithRow";
import { settingsWithDefaultRoute, settingsWithStepRoute, stepsWithOwnRoute } from "./stepRoutes";
import { useRunsWithOpener } from "./runsWithOpener";
import { useRunLlmChoices } from "./useRunLlmChoices";
import LoadStatus from "../../../ui/feedback/LoadStatus";

/**
 * "Runs with" for a Thread (W-07, F106 Design C): its default once, in the header and wherever
 * the composer or a problem asks for an LLM; on an agent step only where the step has its own,
 * or where the step failed, so the LLM its retry runs with is chosen right there (#234).
 * The host changes it in the one LLM picker, which writes the Thread's settings: `route`, or a
 * step's `step_routes`. "Runs on" (the hosting line) says only where.
 */
/** The Thread's default row, once, under the header: the one place it is chosen (S12, DR-C-02). */
export function ThreadDefaultRunsWith() {
  const { t } = useTranslation();
  const { overview } = useThreadContext();
  const opener = useRunsWithOpener();
  const settings = overview.settings;
  const route = settings.route;
  const { state, refresh, reload, choosing, choices, shownOn } = useRunLlmChoices(null, route);
  // The server's answer for the default leaves out the steps with their own LLM: asked again
  // whenever they change (Sol R2 S7), as the hosting line reads again when hosting changes.
  const stepRoutes = JSON.stringify(settings.step_routes);
  const readFor = useRef(stepRoutes);
  useEffect(() => {
    if (readFor.current === stepRoutes) return;
    readFor.current = stepRoutes;
    refresh();
  }, [stepRoutes, refresh]);
  const { saving, write } = useSettingsWrite();
  const differ = stepsWithOwnRoute(settings);

  if (state.status === "failed") return <LoadStatus state={state} loadingLabel={t("threads.llm.loading")} onRetry={reload} compact />;
  return (
    <RunsWithRow
      route={route}
      connectorId={shownOn}
      note={differ === 0 ? null : t("threads.header.stepsDiffer", { count: differ })}
      choices={choices}
      // Only the host's PCs answer route options: for anyone else nothing is read, so nothing is judged (Sol R1 S2).
      read={choosing && state.status === "loaded"}
      onRefresh={refresh}
      mayPick={choosing}
      own={false}
      onChoose={(choice) => { if (choice !== null) write(settingsWithDefaultRoute(settings, choice, choices)); }}
      noChoices={<ConnectorSetupButton inline={true} />}
      opener={opener}
      busy={saving.status === "submitting"}
      error={saving.status === "failed" ? saving.error : null}
    />
  );
}

/**
 * A step's own LLM, where it has one; for the host, the way to give it one. A failed step shows
 * the LLM it ran with, its own or the Run's default, so its host picks the one the retry runs
 * with right there (#234): a step's own is replaced for the step, the default for the Run, as
 * the LLM is chosen per Run (F106). Try again then runs the same step of the same pinned process
 * schema; only the Run's settings changed.
 */
export default function RunsWithCard({ plan, failed = false, onSaving }: { plan: ThreadStepPlan; failed?: boolean; onSaving?: (saving: boolean) => void }) {
  if (plan.llmRequirements === null || plan.runsWith === null) return null;
  return <ThreadRunsWith stepKey={plan.stepKey} route={plan.runsWith.route} own={plan.runsWith.own} picks={picksLlm(plan.llmRequirements)} failed={failed} onSaving={onSaving} />;
}

interface ThreadRunsWithProps {
  stepKey: string;
  route: TurnRoute | null;
  own: boolean;
  picks: boolean;
  failed: boolean;
  /** Told while a choice is being saved, so Try again waits for it and the retry runs with it (Sol r1 S3). */
  onSaving: ((saving: boolean) => void) | undefined;
}

function ThreadRunsWith({ stepKey, route, own, picks, failed, onSaving }: ThreadRunsWithProps) {
  const { t } = useTranslation();
  const { overview } = useThreadContext();
  // At a failed step on the Run's default, the default is what is replaced, judged as the default
  // is, for every turn that runs with it (Sol r1 S1); else the step's own, judged for the step.
  const replacesDefault = failed && !own;
  const { state, refresh, reload, choosing, choices, shownOn } = useRunLlmChoices(replacesDefault ? null : stepKey, route, failed);
  const { saving, write } = useSettingsWrite();
  const submitting = saving.status === "submitting";
  useEffect(() => {
    onSaving?.(submitting);
    return () => { onSaving?.(false); };
  }, [onSaving, submitting]);
  // Here, the default's picker is this step's: the header's row doesn't open a second one (Sol r1 S4).
  const opener = useRunsWithOpener();
  useEffect(() => (replacesDefault && choosing ? opener?.claim() : undefined), [opener, replacesDefault, choosing]);
  const choose = (choice: LlmChoice | null) => {
    write(replacesDefault && choice !== null ? settingsWithDefaultRoute(overview.settings, choice, choices) : settingsWithStepRoute(overview.settings, stepKey, choice?.route ?? null));
  };
  // A failed read is said with Retry (Sol S13); the default is said once, in the header, but at a failed step.
  if (state.status === "failed") return <LoadStatus state={state} loadingLabel={t("threads.llm.loading")} onRetry={reload} compact />;
  return (
    <RunsWithRow
      route={route}
      connectorId={shownOn}
      note={replacesDefault ? t("threads.llm.threadDefault") : null}
      choices={choices}
      // Only the host's PCs answer; for anyone else nothing is read, so nothing is judged (Sol R3 S9).
      read={choosing && state.status === "loaded"}
      onRefresh={refresh}
      mayPick={picks && choosing}
      own={own}
      askLabel={failed ? null : t("threads.llm.ownForStep")}
      onChoose={choose}
      busy={saving.status === "submitting"}
      error={saving.status === "failed" ? saving.error : null}
    />
  );
}

/** Writes the Thread's changed settings, through their owner, which sends once more if the log moved on (Sol R3 S8); `null` writes nothing. */
function useSettingsWrite() {
  const { threadId, overview } = useThreadContext();
  const { state: saving, submit } = useSubmission();
  const write = (changed: ThreadSettings | null) => {
    if (changed === null) return;
    submit(async () => {
      await changeThreadSettings(threadId, overview.lastEntryNumber, changed, overview.bindings);
    });
  };
  return { saving, write };
}
