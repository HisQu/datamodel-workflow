import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { listRouteOptions } from "../../../api/threads/routeOptions";
import { changeSettings, type ThreadStepPlan } from "../../../api/threads/threadsApi";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import ConnectorSetupButton from "../../connectors/setup/ConnectorSetupButton";
import { optionOf, settingsWithChoice, type TurnRoute } from "../hosting/routeChoices";
import { useThreadContext } from "../page/threadPageContext";
import type { LlmChoice } from "./LlmPicker";
import { offeredOn, picksLlm, withoutEffort } from "./llmOptions";
import RunsWithRow from "./RunsWithRow";
import { settingsWithStepRoute, stepsWithOwnRoute } from "./stepRoutes";
import { useLlmChoices } from "./useLlmChoices";

/**
 * "Runs with" for a Thread (W-07, F106 Design C): its default once, in the header and wherever
 * the composer or a problem asks for an LLM; on an agent step only where the step has its own.
 * The host changes it in the one LLM picker, which writes the Thread's settings: `route`, or a
 * step's `step_routes`. "Runs on" (the hosting line) says only where.
 */
export function ThreadDefaultRunsWith() {
  const { t } = useTranslation();
  const { threadId, overview, viewerIsHost } = useThreadContext();
  const settings = overview.settings;
  // Live, its PC's options; else every online PC's, so a saved Thread's host may choose ahead.
  const connectorId = overview.state === "live" ? overview.attachedConnector : null;
  const optionsOf = useCallback((id: string, signal: AbortSignal) => listRouteOptions(threadId, id, signal), [threadId]);
  const { state, refresh } = useLlmChoices(!viewerIsHost ? [] : connectorId === null ? "online" : [connectorId], optionsOf);
  const choices = state.status === "loaded" ? state.value : [];
  // Saved, the route is judged on a PC that offers it, never on whichever PC came first (Sol R1 S3).
  const route = settings.route;
  const shownOn = connectorId ?? (route === null ? undefined : choices.find((choice) => offeredOn(route, choice.connector))?.connector.connectorId) ?? choices[0]?.connector.connectorId ?? null;
  const { state: saving, submit } = useSubmission();
  const differ = stepsWithOwnRoute(settings);
  const choose = (choice: LlmChoice) => {
    const listing = choices.find((candidate) => candidate.connector.connectorId === choice.connectorId)?.listing;
    const drops = optionOf(listing?.options ?? null, withoutEffort(choice.route))?.dropsDefaultReplyTools ?? false;
    const changed = settingsWithChoice(settings, { connectorId: choice.connectorId, route: choice.route, permissionProfile: settings.permission_profile, fallbackRoutes: settings.fallback_routes ?? [], dropsDefaultReplyTools: drops });
    if (changed === null) return;
    submit(async () => {
      await changeSettings(threadId, overview.lastEntryNumber, changed, overview.bindings);
    });
  };

  return (
    <RunsWithRow
      route={route}
      connectorId={shownOn}
      note={differ === 0 ? null : t("threads.header.stepsDiffer", { count: differ })}
      choices={choices}
      // Only the host's PCs answer route options: for anyone else nothing is read, so nothing is judged (Sol R1 S2).
      read={viewerIsHost && state.status === "loaded"}
      onRefresh={refresh}
      mayPick={viewerIsHost}
      own={false}
      onChoose={(choice) => { if (choice !== null) choose(choice); }}
      noChoices={<ConnectorSetupButton inline={true} />}
      busy={saving.status === "submitting"}
      error={saving.status === "failed" ? saving.error : null}
    />
  );
}

/** A step's own LLM, where it has one; for the host, the way to give it one. */
export default function RunsWithCard({ plan }: { plan: ThreadStepPlan }) {
  if (plan.llmRequirements === null || plan.runsWith === null) return null;
  return <ThreadRunsWith stepKey={plan.stepKey} route={plan.runsWith.route} own={plan.runsWith.own} picks={picksLlm(plan.llmRequirements)} />;
}

function ThreadRunsWith({ stepKey, route, own, picks }: { stepKey: string; route: TurnRoute | null; own: boolean; picks: boolean }) {
  const { t } = useTranslation();
  const { threadId, overview, viewerIsHost } = useThreadContext();
  const [asking, setAsking] = useState(false);
  // Only the host's own PC answers route options for them; a step runs where the Thread runs.
  const connectorId = viewerIsHost ? overview.attachedConnector : null;
  const optionsOf = useCallback((id: string, signal: AbortSignal) => listRouteOptions(threadId, id, signal, stepKey), [threadId, stepKey]);
  const { state, refresh } = useLlmChoices(connectorId === null || !(own || asking) ? [] : [connectorId], optionsOf);
  const { state: saving, submit } = useSubmission();
  const choose = (chosen: TurnRoute | null) => {
    setAsking(false);
    submit(async () => {
      await changeSettings(threadId, overview.lastEntryNumber, settingsWithStepRoute(overview.settings, stepKey, chosen), overview.bindings);
    });
  };
  const mayPick = picks && viewerIsHost;

  // The Thread's default is said once, in the header: a step says nothing more unless it differs.
  if (!own && !asking) {
    return mayPick && connectorId !== null ? (
      <AppButton variant="ghost" size="xs" onClick={() => { setAsking(true); }}>{t("threads.llm.ownForStep")}</AppButton>
    ) : null;
  }
  return (
    <RunsWithRow
      route={route}
      connectorId={connectorId}
      note={null}
      choices={state.status === "loaded" ? state.value : []}
      read={state.status === "loaded"}
      onRefresh={refresh}
      mayPick={mayPick}
      own={true}
      startsPicking={asking}
      onChoose={(choice) => { choose(choice?.route ?? null); }}
      busy={saving.status === "submitting"}
      error={saving.status === "failed" ? saving.error : null}
    />
  );
}
