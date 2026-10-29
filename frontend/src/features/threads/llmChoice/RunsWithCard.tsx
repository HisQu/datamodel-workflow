import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { listRouteOptions } from "../../../api/threads/routeOptions";
import { changeSettings, type ThreadStepPlan } from "../../../api/threads/threadsApi";
import { useSubmission } from "../../../shared/state/useSubmission";
import type { TurnRoute } from "../hosting/routeChoices";
import { useThreadContext } from "../page/threadPageContext";
import { picksLlm } from "./llmOptions";
import RunsWithRow from "./RunsWithRow";
import { settingsWithStepRoute } from "./stepRoutes";
import { useLlmChoices } from "./useLlmChoices";

/**
 * "Runs with" on an agent step of a Thread (F106, Design C), where the plan has
 * `llmRequirements`. The value is the plan's `runsWith`, from the Thread's settings: the step's
 * own LLM, else the Thread's default. The host changes it in the LLM picker, which writes `step_routes`.
 */
export default function RunsWithCard({ plan }: { plan: ThreadStepPlan }) {
  if (plan.llmRequirements === null || plan.runsWith === null) return null;
  return <ThreadRunsWith stepKey={plan.stepKey} route={plan.runsWith.route} own={plan.runsWith.own} picks={picksLlm(plan.llmRequirements)} />;
}

function ThreadRunsWith({ stepKey, route, own, picks }: { stepKey: string; route: TurnRoute | null; own: boolean; picks: boolean }) {
  const { t } = useTranslation();
  const { threadId, overview, viewerIsHost } = useThreadContext();
  // Only the host's own PC answers route options for them; a step runs where the Thread runs.
  const connectorId = viewerIsHost ? overview.attachedConnector : null;
  const optionsOf = useCallback((id: string, signal: AbortSignal) => listRouteOptions(threadId, id, signal, stepKey), [threadId, stepKey]);
  const { state, refresh } = useLlmChoices(connectorId === null ? [] : [connectorId], optionsOf);
  const { state: saving, submit } = useSubmission();
  const choose = (chosen: TurnRoute | null) => {
    submit(async () => {
      await changeSettings(threadId, overview.lastEntryNumber, settingsWithStepRoute(overview.settings, stepKey, chosen), overview.bindings);
    });
  };

  return (
    <RunsWithRow
      route={route}
      connectorId={connectorId}
      note={own ? null : t("threads.llm.threadDefault")}
      choices={state.status === "loaded" ? state.value : []}
      read={state.status === "loaded"}
      onRefresh={refresh}
      mayPick={picks && viewerIsHost}
      own={own}
      onChoose={(choice) => { choose(choice?.route ?? null); }}
      busy={saving.status === "submitting"}
      error={saving.status === "failed" ? saving.error : null}
    />
  );
}
