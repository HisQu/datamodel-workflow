import { useCallback, useContext, useEffect, useMemo } from "react";
import { useTranslation } from "react-i18next";
import type { StepPlan } from "../../../api/content/stepPlans";
import { listStartRouteOptions, type StartRouteQuestion } from "../../../api/threads/routeOptions";
import { picksLlm } from "./llmOptions";
import RunsOnRow from "./RunsOnRow";
import { draftWithDefault, draftWithStepRoute, firstDraft, startRoutesOf, type StartRouteDraft } from "./startRouteDraft";
import { StartRoutesContext, type StartRoutesValue } from "./startRoutesContext";
import { useLlmChoices } from "./useLlmChoices";


/** The start's question, the same object while its parts are; with the draft's routes when `draft` is given. */
function useQuestion(value: StartRoutesValue, draft: StartRouteDraft | null): StartRouteQuestion {
  const { projectId, workflow, contentVersion } = value;
  return useMemo(() => ({ projectId, workflow, contentVersion, routes: draft === null ? null : startRoutesOf(draft) }), [projectId, workflow, contentVersion, draft]);
}

/** The Thread's default for the start, on any of the person's online PCs; nothing outside a start. */
export function StartRoutes() {
  const value = useContext(StartRoutesContext);
  return value === null ? null : <StartDefault value={value} />;
}

function StartDefault({ value }: { value: StartRoutesValue }) {
  const { t } = useTranslation();
  const { draft, onDraftChange } = value;
  // The steps with their own route leave the default's fit, so the question carries them.
  const question = useQuestion(value, draft);
  const optionsOf = useCallback((id: string, signal: AbortSignal) => listStartRouteOptions(question, id, signal), [question]);
  const { state, refresh } = useLlmChoices("online", optionsOf);
  const choices = state.status === "loaded" ? state.value : [];
  useEffect(() => {
    if (draft !== null || state.status !== "loaded") return;
    const first = firstDraft(state.value);
    if (first !== null) onDraftChange(first);
  }, [draft, state, onDraftChange]);
  const differ = draft === null ? 0 : Object.keys(draft.stepRoutes).length;

  return (
    <RunsOnRow
      route={draft?.route ?? null}
      connectorId={draft?.connectorId ?? null}
      note={differ === 0 ? null : t("threads.header.stepsDiffer", { count: differ })}
      choices={choices}
      read={state.status === "loaded"}
      onRefresh={refresh}
      mayPick={!value.disabled}
      own={false}
      onChoose={(choice) => { if (choice !== null) onDraftChange(draftWithDefault(draft, choice)); }}
      busy={false}
      error={state.status === "failed" ? state.error : null}
    />
  );
}

/** An agent step's own LLM for the start, on the start's PC; nothing for another step or outside a start. */
export function StartStepRoute({ plan }: { plan: StepPlan }) {
  const value = useContext(StartRoutesContext);
  if (value === null || value.draft === null || plan.runsWith === null) return null;
  return <StartStep value={value} draft={value.draft} stepKey={plan.stepKey} picks={picksLlm(plan.runsWith)} />;
}

function StartStep({ value, draft, stepKey, picks }: { value: StartRoutesValue; draft: StartRouteDraft; stepKey: string; picks: boolean }) {
  const { t } = useTranslation();
  const question = useQuestion(value, null);
  const optionsOf = useCallback((id: string, signal: AbortSignal) => listStartRouteOptions(question, id, signal, stepKey), [question, stepKey]);
  const { state, refresh } = useLlmChoices([draft.connectorId], optionsOf);
  const own = draft.stepRoutes[stepKey];

  return (
    <RunsOnRow
      route={own ?? draft.route}
      connectorId={draft.connectorId}
      note={own === undefined ? t("threads.llm.threadDefault") : null}
      choices={state.status === "loaded" ? state.value : []}
      read={state.status === "loaded"}
      onRefresh={refresh}
      mayPick={picks && !value.disabled}
      own={own !== undefined}
      onChoose={(choice) => { value.onDraftChange(draftWithStepRoute(draft, stepKey, choice?.route ?? null)); }}
      busy={false}
      error={state.status === "failed" ? state.error : null}
    />
  );
}
