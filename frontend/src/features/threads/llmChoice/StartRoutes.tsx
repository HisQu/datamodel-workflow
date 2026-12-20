import { useCallback, useContext, useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import type { StepPlan } from "../../../api/content/stepPlans";
import { listStartRouteOptions, type StartRouteQuestion } from "../../../api/threads/routeOptions";
import { readStartAutomaticHost } from "../../../api/threads/threadHostingApi";
import { useLoad } from "../../../shared/loading/useLoad";
import { optionOf } from "../hosting/routeChoices";
import { offeredModes, permissionModeRoute, picksLlm, withoutEffort, type ConnectorOptions } from "./llmOptions";
import PermissionModeChoice from "./PermissionModeChoice";
import { chosenWithheldText } from "./permissionModeNotes";
import RunsWithRow from "./RunsWithRow";
import { draftWithDefault, draftWithStepRoute, type StartRouteDraft } from "./startRouteDraft";
import { StartRoutesContext, type StartRoutesValue } from "./startRoutesContext";
import { useLlmChoices } from "./useLlmChoices";

/**
 * The start's question, the same object while its parts are; with the draft's routes when `draft` is given. The Run's
 * permission mode changes no route's options, so choosing it reads nothing again.
 */
function useQuestion(value: StartRoutesValue, draft: StartRouteDraft | null): StartRouteQuestion {
  const { projectId, workflow, contentVersion } = value;
  const route = draft?.route ?? null;
  const stepRoutes = draft?.stepRoutes ?? null;
  return useMemo(
    () => ({
      projectId,
      workflow,
      contentVersion,
      routes: route === null ? null : { route, step_routes: stepRoutes ?? {} },
    }),
    [projectId, workflow, contentVersion, route, stepRoutes],
  );
}

/** The Thread's default for the start, on any of the person's online PCs; nothing outside a start. */
export function StartRoutes() {
  const value = useContext(StartRoutesContext);
  return value === null ? null : <StartDefault value={value} />;
}

function StartDefault({ value }: { value: StartRoutesValue }) {
  const { t, i18n } = useTranslation();
  const { draft, onDraftChange } = value;
  // The steps with their own route leave the default's fit, so the question carries them.
  const question = useQuestion(value, draft ?? null);
  const optionsOf = useCallback(
    (id: string, signal: AbortSignal) => listStartRouteOptions(question, id, signal),
    [question],
  );
  const { state, refresh } = useLlmChoices("online", optionsOf);
  // A changed choice asks again; meanwhile the last answer stays, so the chosen PC and LLM stay named (Sol r2).
  const [lastRead, setLastRead] = useState<readonly ConnectorOptions[]>([]);
  if (state.status === "loaded" && state.value !== lastRead) setLastRead(state.value);
  // A start with a settled permission profile runs only on a PC that offers it, as its admission checks (`planning.py`).
  const { profile } = value;
  const offers = useCallback(
    (choice: ConnectorOptions) =>
      profile === undefined || choice.connector.status.permissionProfiles.some((listed) => listed.name === profile),
    [profile],
  );
  const choices = (state.status === "loaded" ? state.value : lastRead).filter(offers);
  // The first choice is automatic hosting's for this start, the same owner as for a Thread;
  // the preparation holds Start until it is read, so no start runs on an LLM nobody saw.
  const { projectId, workflow, contentVersion } = value;
  const readHost = useCallback(
    (signal: AbortSignal) => readStartAutomaticHost({ projectId, workflow, contentVersion }, signal),
    [projectId, workflow, contentVersion],
  );
  const { state: host } = useLoad(readHost);
  const { firstDraft } = value;
  useEffect(() => {
    if (draft !== undefined || host.status === "loading" || (firstDraft !== undefined && state.status === "loading"))
      return;
    const chosen = host.status === "loaded" ? host.value : null;
    // A start that asks has an agent step, so hosting's choice carries a route.
    const automatic =
      chosen === null || chosen.route === null
        ? null
        : { connectorId: chosen.connectorId, route: chosen.route, stepRoutes: {} };
    const offered = (state.status === "loaded" ? state.value : []).filter(offers);
    const hosted =
      automatic === null ||
      profile === undefined ||
      offered.some((choice) => choice.connector.connectorId === automatic.connectorId)
        ? automatic
        : null;
    onDraftChange(firstDraft === undefined ? automatic : firstDraft(offered, hosted));
  }, [draft, host, onDraftChange, firstDraft, state, offers, profile]);
  const differ = draft === null || draft === undefined ? 0 : Object.keys(draft.stepRoutes).length;
  const shown = choices.find((choice) => choice.connector.connectorId === draft?.connectorId);
  const modeRoute = draft === null || draft === undefined ? null : permissionModeRoute(draft.route, draft.stepRoutes);
  const offered =
    modeRoute === null || state.status !== "loaded"
      ? undefined
      : offeredModes(optionOf(shown?.listing.options ?? null, withoutEffort(modeRoute)));
  const selectedMode = draft?.permissionMode ?? "auto_review";
  // A chosen mode the agent there doesn't offer holds Start, which says why (connector.md TA-3).
  const withheldReason = chosenWithheldText(
    t,
    i18n.resolvedLanguage,
    selectedMode,
    offered,
    shown?.connector.name ?? null,
  );
  const { onPermissionWithheld } = value;
  useEffect(() => {
    onPermissionWithheld?.(withheldReason);
    return () => {
      onPermissionWithheld?.(null);
    };
  }, [onPermissionWithheld, withheldReason]);
  // A batch runs wholly on the chosen PC, which may not be the one hosting would pick: the row names it (Sol r1).
  const pc = firstDraft === undefined ? undefined : shown?.connector.name;
  const lacking =
    profile !== undefined && state.status === "loaded" && choices.length === 0
      ? t("batches.start.noPcWithProfile", { profile })
      : null;
  const notes = [
    lacking,
    pc === undefined ? null : t("batches.start.onPc", { pc }),
    differ === 0 ? null : t("threads.header.stepsDiffer", { count: differ }),
  ].filter((note) => note !== null);

  return (
    <>
      <RunsWithRow
        route={draft?.route ?? null}
        connectorId={draft?.connectorId ?? null}
        note={notes.length === 0 ? null : notes.join(" · ")}
        choices={choices}
        read={state.status === "loaded"}
        onRefresh={refresh}
        mayPick={!value.disabled}
        own={false}
        onChoose={(choice) => {
          if (choice !== null) onDraftChange(draftWithDefault(draft ?? null, choice));
        }}
        busy={false}
        error={state.status === "failed" ? state.error : null}
      />
      {draft === null || draft === undefined || modeRoute === null ? null : (
        <PermissionModeChoice
          selected={selectedMode}
          offered={offered}
          pc={shown?.connector.name ?? null}
          mayChoose={!value.disabled}
          onChoose={(kind) => {
            onDraftChange({ ...draft, permissionMode: kind });
          }}
          busy={false}
          error={null}
          startSaysChosenWithheld={onPermissionWithheld !== undefined}
        />
      )}
    </>
  );
}

/** An agent step's own LLM for the start, on the start's PC; nothing for another step or outside a start. */
export function StartStepRoute({ plan }: { plan: StepPlan }) {
  const value = useContext(StartRoutesContext);
  if (value === null || value.draft === null || value.draft === undefined || plan.llmRequirements === null) return null;
  return <StartStep value={value} draft={value.draft} stepKey={plan.stepKey} picks={picksLlm(plan.llmRequirements)} />;
}

function StartStep({
  value,
  draft,
  stepKey,
  picks,
}: {
  value: StartRoutesValue;
  draft: StartRouteDraft;
  stepKey: string;
  picks: boolean;
}) {
  const { t } = useTranslation();
  const own = draft.stepRoutes[stepKey];
  // With the draft's routes, so the server answers this step's own route too (CP-11), as the default's question does.
  const question = useQuestion(value, draft);
  const optionsOf = useCallback(
    (id: string, signal: AbortSignal) => listStartRouteOptions(question, id, signal, stepKey),
    [question, stepKey],
  );
  const { state, refresh } = useLlmChoices([draft.connectorId], optionsOf);

  // The start's default is said once, above Start: a step says nothing more unless it differs (W-07).
  return (
    <RunsWithRow
      route={own ?? draft.route}
      connectorId={draft.connectorId}
      note={null}
      choices={state.status === "loaded" ? state.value : []}
      read={state.status === "loaded"}
      onRefresh={refresh}
      mayPick={picks && !value.disabled}
      own={own !== undefined}
      askLabel={t("threads.llm.ownForStep")}
      onChoose={(choice) => {
        value.onDraftChange(draftWithStepRoute(draft, stepKey, choice?.route ?? null));
      }}
      busy={false}
      error={state.status === "failed" ? state.error : null}
    />
  );
}
