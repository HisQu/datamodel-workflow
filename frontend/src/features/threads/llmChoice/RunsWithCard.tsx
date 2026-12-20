import type { TFunction } from "i18next";
import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import type { ThreadOverview } from "../../../api/threads/threadDecoders";
import type { ThreadStepPlan } from "../../../api/threads/threadsApi";
import { changeThreadSettings, settingsChange } from "../data/settingsChanges";
import { sameRoute, type TurnRoute } from "../hosting/routeChoices";
import { useThreadContext } from "../page/threadPageContext";
import { picksLlm, stepRouteBlocked } from "./llmOptions";
import { useRunDefaultRoute, type DefaultRouteSurface, type RunDefaultRoute } from "./runDefaultRoute";
import RunPermissionMode from "./RunPermissionMode";
import RunsWithRow, { type SharedPicker } from "./RunsWithRow";
import { settingsWithStepRoute, stepsWithOwnRoute } from "./stepRoutes";
import { useRouteSave, type RouteSave } from "./useRouteSave";
import { useRunLlmChoices, type RunLlmChoices } from "./useRunLlmChoices";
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
  const run = useRunDefaultRoute();
  if (run === null) return null;
  const differ = stepsWithOwnRoute(overview.settings);
  return (
    <>
      <DefaultRow
        run={run}
        surface="header"
        note={differ === 0 ? null : t("threads.header.stepsDiffer", { count: differ })}
      />
      <RunPermissionMode run={run} />
    </>
  );
}

/**
 * Why a failed step's Try again would not run with a usable LLM now: its new LLM is being saved,
 * or its PC doesn't run the one it has (the server's answer); `null` where nothing known stops it.
 * `choosePc`: the Run runs on no PC, so where it runs is chosen first.
 */
export type RetryBlock = { readonly reason: string; readonly choosePc: boolean } | null;

interface RunsWithCardProps {
  plan: ThreadStepPlan;
  failed?: boolean;
  /** Told what stops the failed step's retry now (#234): Try again waits until a usable LLM is saved. */
  onRetryBlock?: (block: RetryBlock) => void;
}

/**
 * A step's own LLM, where it has one; for the host, the way to give it one. A failed step shows
 * the LLM it ran with, its own or the Run's default, so its host picks the one the retry runs
 * with right there (#234): a step's own is replaced for the step, the default for the Run, as
 * the LLM is chosen per Run (F106), in the default's one picker. Try again then runs the same
 * step of the same pinned process schema; only the Run's settings changed.
 */
export default function RunsWithCard({ plan, failed = false, onRetryBlock }: RunsWithCardProps) {
  const run = useRunDefaultRoute();
  if (plan.llmRequirements === null || plan.runsWith === null) return null;
  if (failed && !plan.runsWith.own && run !== null)
    return <FailedOnDefault stepKey={plan.stepKey} run={run} onRetryBlock={onRetryBlock} />;
  return (
    <ThreadRunsWith
      stepKey={plan.stepKey}
      route={plan.runsWith.route}
      own={plan.runsWith.own}
      picks={picksLlm(plan.llmRequirements)}
      failed={failed}
      onRetryBlock={onRetryBlock}
    />
  );
}

/**
 * A failed step that ran with the Run's default: the default's row, holding its one picker while the step is shown.
 * Its retry is judged on the server's options for this step: the default may run the Run's other turns and still lack
 * what this one requires, which module C refuses (`runsEveryTurn` for the step).
 */
function FailedOnDefault({
  stepKey,
  run,
  onRetryBlock,
}: {
  stepKey: string;
  run: RunDefaultRoute;
  onRetryBlock: RunsWithCardProps["onRetryBlock"];
}) {
  const { t } = useTranslation();
  const { hold, read } = run;
  const { choosing, refresh } = read;
  useEffect(() => (choosing ? hold() : undefined), [hold, choosing]);
  // The step failed after the default's read settled: what its PC offers may have changed since, so it is read again (review R2-04).
  const [settledBefore] = useState(() => read.state.status === "loaded");
  useEffect(() => {
    if (choosing && settledBefore) refresh();
  }, [choosing, settledBefore, refresh]);
  const forStep = useRunLlmChoices(stepKey, run.route);
  useRetryBlock(onRetryBlock, { saving: run.saving, refused: run.saveError }, run.route, forStep);
  return <DefaultRow run={run} surface="step" note={t("threads.llm.threadDefault")} />;
}

/** The Run default's row where `surface` shows it; its picker and warning only where the default shows them. */
function DefaultRow({
  run,
  surface,
  note,
}: {
  run: RunDefaultRoute;
  surface: DefaultRouteSurface;
  note: string | null;
}) {
  const { t } = useTranslation();
  const { read, place, picking, setPicking, open } = run;
  const here = run.surface === surface;
  const placeHere = useCallback((scroll: () => void) => place(surface, scroll), [place, surface]);
  const shared: SharedPicker = { picking, setPicking, here, openThere: open, place: placeHere };
  // A failed read is said with Retry (Sol S13), where the default's picker shows.
  if (read.state.status === "failed" && here)
    return <LoadStatus state={read.state} loadingLabel={t("threads.llm.loading")} onRetry={read.reload} compact />;
  return (
    <RunsWithRow
      route={run.route}
      connectorId={read.shownOn}
      note={note}
      choices={read.choices}
      // Only the host's PCs answer route options: for anyone else nothing is read, so nothing is judged (Sol R1 S2).
      read={read.choosing && read.state.status === "loaded"}
      onRefresh={read.refresh}
      mayPick={read.choosing}
      own={false}
      onChoose={(choice) => {
        if (choice !== null) run.choose(choice);
      }}
      // Without a PC online, the hosting line just above offers "Connect this PC", once (F32).
      // At a step the Run's default looks like the step's own: said plainly before choosing (V234-2).
      scope={surface === "step" ? t("threads.llm.changesDefault") : null}
      shared={shared}
      busy={run.saving}
      error={run.saveError}
    />
  );
}

interface ThreadRunsWithProps {
  stepKey: string;
  route: TurnRoute | null;
  own: boolean;
  picks: boolean;
  failed: boolean;
  onRetryBlock: RunsWithCardProps["onRetryBlock"];
}

function ThreadRunsWith({ stepKey, route, own, picks, failed, onRetryBlock }: ThreadRunsWithProps) {
  const { t } = useTranslation();
  const { overview } = useThreadContext();
  const read = useRunLlmChoices(stepKey, route);
  const routeSave = useRouteSave(route);
  // Read for this step: its fit is the server's answer for the step (review R2-05).
  useRetryBlock(failed ? onRetryBlock : undefined, routeSave, route, read);
  // Back to the Run's default only where the step's PC runs it for this step, fit included (the server's answer for the step, review R2-05).
  const fallback = overview.settings.route;
  const choose = (chosen: TurnRoute | null) => {
    // The owner of settings writes this step's LLM alone, on what the Run has if the log moved on (review R2-03);
    // going back to the default holds only for the default judged here, on the PC it was judged on (Sol r1 S4, r2 S7).
    const change = settingsChange((settings) => settingsWithStepRoute(settings, stepKey, chosen));
    const judged = (current: ThreadOverview) =>
      sameRoute(current.settings.route, fallback) &&
      current.state === overview.state &&
      current.attachedConnector === overview.attachedConnector;
    routeSave.save(() => changeThreadSettings(overview, change, (current) => chosen !== null || judged(current)));
  };
  const shown = read.choices.find((choice) => choice.connector.connectorId === read.shownOn);
  const defaultUnavailable =
    fallback === null ? t("threads.llm.notChosen") : shown === undefined ? null : stepRouteBlocked(fallback, shown, t);
  // A failed read is said with Retry (Sol S13); the default is said once, in the header.
  if (read.state.status === "failed")
    return <LoadStatus state={read.state} loadingLabel={t("threads.llm.loading")} onRetry={read.reload} compact />;
  return (
    <RunsWithRow
      route={route}
      connectorId={read.shownOn}
      note={null}
      choices={read.choices}
      // Only the host's PC answers; for anyone else nothing is read, so nothing is judged (Sol R3 S9).
      read={read.choosing && read.state.status === "loaded"}
      onRefresh={read.refresh}
      mayPick={picks && read.choosing}
      own={own}
      askLabel={failed ? null : t("threads.llm.ownForStep")}
      onChoose={(choice) => {
        choose(choice?.route ?? null);
      }}
      defaultUnavailable={read.choosing && read.state.status === "loaded" ? defaultUnavailable : null}
      busy={routeSave.saving}
      error={routeSave.refused}
    />
  );
}

/**
 * Tells `onRetryBlock` what stops the retry (#234, review R2-01, R2-02): a save under way or
 * refused; for the host, everything short of the step's LLM confirmed running on the PC the Run
 * runs on, as the server's options answer it. Anyone else's Try again is the server's decision.
 */
function useRetryBlock(
  onRetryBlock: RunsWithCardProps["onRetryBlock"],
  save: Pick<RouteSave, "saving" | "refused">,
  route: TurnRoute | null,
  read: RunLlmChoices,
): void {
  const { t } = useTranslation();
  const reason = save.saving
    ? t("editing.saving")
    : save.refused !== null
      ? t("threads.llm.choiceNotSaved")
      : read.choosing
        ? readiness(route, read, t)
        : null;
  const choosePc = !save.saving && save.refused === null && read.choosing && read.runsOn === null;
  useEffect(() => {
    if (onRetryBlock === undefined) return undefined;
    onRetryBlock(reason === null ? null : { reason, choosePc });
    return () => {
      onRetryBlock(null);
    };
  }, [onRetryBlock, reason, choosePc]);
}

/** What is missing before the step's LLM runs it where the Run runs, or `null` once the server's options for the step confirmed it there. */
function readiness(route: TurnRoute | null, read: RunLlmChoices, t: TFunction): string | null {
  if (read.runsOn === null) return t("threads.current.retryNotRunning");
  if (read.state.status !== "loaded") return t("threads.llm.loading");
  if (route === null) return t("threads.llm.notChosen");
  const runsOn = read.choices.find((choice) => choice.connector.connectorId === read.runsOn);
  if (runsOn === undefined) return t("threads.stepStates.offline");
  return stepRouteBlocked(route, runsOn, t);
}
