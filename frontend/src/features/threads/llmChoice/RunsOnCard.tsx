import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { listRouteOptions } from "../../../api/threads/routeOptions";
import { changeSettings, type ThreadStepPlan } from "../../../api/threads/threadsApi";
import { useSubmission } from "../../../shared/state/useSubmission";
import type { TurnRoute } from "../hosting/routeChoices";
import { useThreadContext } from "../page/threadPageContext";
import { picksLlm } from "./llmOptions";
import RunsOnRow from "./RunsOnRow";
import { settingsWithStepRoute } from "./stepRoutes";
import { useLlmChoices } from "./useLlmChoices";

/**
 * "Runs with" on an agent step of a Thread (F106, Design C): generated from the plan's
 * `runsWith` (`dmwp:runsWith`). The value is the Thread's settings': the step's own LLM, else
 * the Thread's default. The host changes it in the LLM picker, which writes `step_routes`.
 */
export default function RunsOnCard({ plan }: { plan: ThreadStepPlan }) {
  if (plan.runsWith === null || plan.runsOn === null) return null;
  return <ThreadRunsOn stepKey={plan.stepKey} route={plan.runsOn.route} own={plan.runsOn.own} picks={picksLlm(plan.runsWith)} />;
}

function ThreadRunsOn({ stepKey, route, own, picks }: { stepKey: string; route: TurnRoute | null; own: boolean; picks: boolean }) {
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
    <RunsOnRow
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
