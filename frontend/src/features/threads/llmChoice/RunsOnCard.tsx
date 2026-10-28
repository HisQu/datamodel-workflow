import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { processTerm } from "../../../api/content/processTerms";
import { lineageOf } from "../../../api/content/typeLineage";
import { listConnectors } from "../../../api/connectorsApi";
import { listRouteOptions } from "../../../api/threads/routeOptions";
import { changeSettings, type ThreadStepPlan } from "../../../api/threads/threadsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import { FORM_HELP_TEXT_CLASS } from "../../../ui/styles/formStyles";
import { classText } from "../../workflows/inputCards/typeWords";
import { resolvePresentation } from "../../workflows/presentation/resolvePresentation";
import { routeFitOf, type TurnRoute } from "../hosting/routeChoices";
import { gapsText } from "../hosting/routeFitText";
import { useThreadContext } from "../page/threadPageContext";
import LlmPicker from "./LlmPicker";
import { llmLabel, offeredOn, withoutEffort } from "./llmOptions";
import { settingsWithStepRoute } from "./stepRoutes";

/**
 * "Runs with" on an agent step (F106, Design C): the step's execution slot, generated from
 * the plan's `runsWith` (`dmwp:runsWith`), labelled by the ontology and shown with the view
 * the registry gives its type. The value is the Thread's settings': the step's own LLM, else
 * the Thread's default. The host changes it in the LLM picker, which writes `step_routes`. An
 * LLM the PC no longer offers stops the step: the card says so and opens the picker.
 */
export default function RunsOnCard({ plan }: { plan: ThreadStepPlan }) {
  if (plan.runsWith === null || plan.runsOn === null) return null;
  const view = resolvePresentation(lineageOf({ type: plan.runsWith.routeType, many: false, segmentType: null, holds: [] }, []), "pick")?.presentation.view;
  return <RunsOn stepKey={plan.stepKey} route={plan.runsOn.route} own={plan.runsOn.own} picks={view === "llmRoute"} />;
}

function RunsOn({ stepKey, route, own, picks }: { stepKey: string; route: TurnRoute | null; own: boolean; picks: boolean }) {
  const { t } = useTranslation();
  const { threadId, overview, viewerIsHost } = useThreadContext();
  const connectorId = overview.attachedConnector;
  const load = useCallback(
    (signal: AbortSignal) => Promise.all([listConnectors(signal), connectorId === null ? Promise.resolve(null) : listRouteOptions(threadId, connectorId, signal, stepKey)]),
    [threadId, connectorId, stepKey],
  );
  const { state } = useLoad(load);
  const { state: saving, submit } = useSubmission();
  const [picking, setPicking] = useState(false);
  const connector = state.status === "loaded" ? state.value[0].find((candidate) => candidate.connectorId === connectorId) : undefined;
  const options = state.status === "loaded" ? (state.value[1]?.options ?? null) : null;
  const offered = route === null || state.status !== "loaded" || offeredOn(route, connector);
  const fit = route === null ? null : routeFitOf(options, withoutEffort(route));
  const gaps = fit !== null && (fit.kind === "lacks" || fit.kind === "uncertain") ? gapsText(t, fit.gaps) : null;
  const choose = (chosen: TurnRoute | null) => {
    submit(async () => {
      await changeSettings(threadId, overview.lastEntryNumber, settingsWithStepRoute(overview.settings, stepKey, chosen), overview.bindings);
      setPicking(false);
    });
  };
  const mayPick = picks && viewerIsHost && connector !== undefined;
  const open = mayPick && (picking || !offered);

  return (
    <div className="space-y-1.5">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1 text-sm">
        <span className="app-label">{classText(processTerm("runsWith"), t)}</span>
        <span className="min-w-0 flex-1">
          {route === null ? t("threads.llm.notChosen") : llmLabel(route, connector, t)}
          {own || route === null ? null : <span className={`${FORM_HELP_TEXT_CLASS} ml-2`}>{t("threads.llm.threadDefault")}</span>}
        </span>
        {mayPick && !open ? (
          <AppButton variant="secondary" size="xs" onClick={() => { setPicking(true); }}>{t("threads.header.change")}</AppButton>
        ) : null}
      </div>
      {!offered ? (
        <p className="app-status-text-warning text-xs">{t("threads.llm.notOffered", { pc: connector?.device.label ?? t("threads.header.yourPc") })}</p>
      ) : gaps !== null ? (
        <p className={fit?.kind === "lacks" ? "app-status-text-warning text-xs" : `${FORM_HELP_TEXT_CLASS} text-xs`}>{gaps}</p>
      ) : null}
      {saving.status === "failed" ? <ErrorNotice error={saving.error} compact /> : null}
      {open ? (
        <div className="app-card space-y-2 p-3">
          <LlmPicker
            threadId={threadId}
            connectors={[connector]}
            stepKey={stepKey}
            value={route === null ? null : { connectorId: connector.connectorId, route }}
            onChoose={(choice) => { choose(choice.route); }}
            footer={
              <div className="flex justify-end gap-2">
                {own ? (
                  <AppButton variant="secondary" size="xs" disabled={saving.status === "submitting"} onClick={() => { choose(null); }}>{t("threads.llm.useThreadDefault")}</AppButton>
                ) : null}
                {offered ? <AppButton variant="secondary" size="xs" onClick={() => { setPicking(false); }}>{t("common.cancel")}</AppButton> : null}
              </div>
            }
          />
        </div>
      ) : null}
    </div>
  );
}
