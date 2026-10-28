import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { listConnectors, type ListedConnector } from "../../../api/connectorsApi";
import { listRouteOptions } from "../../../api/threads/routeOptions";
import type { AgentRoute, ApiKeyRoute } from "../../../api/threads/liveMessages";
import { appPaths } from "../../../shared/routing/appPaths";
import { useLoad } from "../../../shared/loading/useLoad";
import AppButton from "../../../ui/buttons/AppButton";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import { FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import PairCommand from "../../connectors/PairCommand";
import ContextSizeField from "../../connectors/models/ContextSizeField";
import ConnectorSetupButton from "../../connectors/setup/ConnectorSetupButton";
import FallbackRoutesField from "./FallbackRoutesField";
import HostPaysSwitch from "./HostPaysSwitch";
import RefreshFactsButton from "./RefreshFactsButton";
import RouteCapabilityDetails from "./RouteCapabilityDetails";
import RouteFitNotice from "./RouteFitNotice";
import { routeFitSuffix } from "./routeFitText";
import { hasOnlyDefaultReplyTools, onlineConnectors, opensWorkspaceToTools, optionOf, replyLacksTools, routeChoicesOf, routeFitOf, routeOf, sameRoute, type HostingChoice, type TurnRoute } from "./routeChoices";
import Field from "../../../ui/forms/Field";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import ButtonLink from "../../../ui/buttons/ButtonLink";

interface HostingChoiceFormProps {
  /** The Thread that goes live: the server checks each model against its turns (Q-63). */
  threadId: string;
  /** The route, fallbacks and profile the Thread has now, preselected where the connector offers them. */
  current: { route: AgentRoute | ApiKeyRoute | null; fallbackRoutes: readonly TurnRoute[]; permissionProfile: string; connectorId: string | null; replyTools: readonly string[]; hostPaysServerKeys: boolean };
  submitLabel: string;
  submitting: boolean;
  onSubmit: (choice: HostingChoice) => void;
  onCancel: () => void;
}

/**
 * Choose the connector a Thread runs on, and the agent or API route, model and permission
 * profile on it (FR-THREAD-4, FR-CONN-2). Without an online connector it says why nothing
 * can be chosen and how to pair one.
 */
export default function HostingChoiceForm(props: HostingChoiceFormProps) {
  return (
    <div className="space-y-4">
      <ConnectorSetupButton />
      <HostingChoices {...props} />
    </div>
  );
}

function HostingChoices(props: HostingChoiceFormProps) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listConnectors(signal), []);
  const { state, reload } = useLoad(load);

  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("threads.hosting.loadingConnectors")} onRetry={reload} />;
  const online = onlineConnectors(state.value);
  if (online.length === 0) {
    const paired = state.value.some((connector) => connector.state === "active");
    return (
      <div className="space-y-3">
        <StatusMessage tone="info" title={t(paired ? "threads.hosting.noneOnlineTitle" : "threads.hosting.nonePairedTitle")}>
          <p>{t(paired ? "threads.hosting.noneOnlineBody" : "threads.hosting.nonePairedBody")}</p>
          {paired ? (
            <code className="app-code-line mt-2 block w-fit px-2 py-1 font-mono text-xs">dmw-connector run</code>
          ) : (
            <PairCommand className="mt-2" />
          )}
        </StatusMessage>
        <div className="flex flex-wrap gap-2">
          <ButtonLink to={appPaths.connectorPairing()} variant="primary" size="xs">{t("threads.hosting.pairLink")}</ButtonLink>
          <ButtonLink to={appPaths.profileConnectors()} size="xs">{t("threads.hosting.connectorsLink")}</ButtonLink>
          <AppButton variant="secondary" size="xs" onClick={reload}>{t("threads.hosting.checkAgain")}</AppButton>
        </div>
      </div>
    );
  }
  return <ChoiceFields {...props} connectors={online} />;
}

function ChoiceFields({ connectors, current, ...rest }: HostingChoiceFormProps & { connectors: readonly ListedConnector[] }) {
  const { t } = useTranslation();
  const [connectorId, setConnectorId] = useState(
    connectors.find((connector) => connector.connectorId === current.connectorId)?.connectorId ?? connectors[0]?.connectorId ?? "",
  );
  const connector = connectors.find((candidate) => candidate.connectorId === connectorId) ?? connectors[0];
  if (connector === undefined) {
    return null;
  }
  return (
    <div className="space-y-4">
      <Field label={t("threads.hosting.connector")}>
        {(control) => (
          <select {...control} className={FORM_SELECT_CLASS} value={connector.connectorId} onChange={(event) => { setConnectorId(event.target.value); }}>
            {connectors.map((candidate) => (
              <option key={candidate.connectorId} value={candidate.connectorId}>
                {candidate.device.label} · {t("threads.hosting.online")}
              </option>
            ))}
          </select>
        )}
      </Field>
      <RouteFields key={connector.connectorId} connector={connector} current={current} {...rest} />
    </div>
  );
}

/** Agent or API route, model and profile on one connector; starts over when it changes. */
function RouteFields({ threadId, connector, current, submitLabel, submitting, onSubmit, onCancel }: HostingChoiceFormProps & { connector: ListedConnector }) {
  const { t } = useTranslation();
  const choices = routeChoicesOf(connector);
  const loadOptions = useCallback((signal: AbortSignal) => listRouteOptions(threadId, connector.connectorId, signal), [threadId, connector.connectorId]);
  const { state: optionsState, refresh: reloadOptions } = useLoad(loadOptions);
  const options = optionsState.status === "loaded" ? optionsState.value.options : null;
  const workspaceFileSteps = optionsState.status === "loaded" ? optionsState.value.workspaceFileSteps : [];
  // The server suggests the profile (Q-81), as it decides the automatic host's (BA12-02);
  // until it has, or if it can't, nothing is chosen for the host.
  const suggestedProfile = optionsState.status === "loaded" ? optionsState.value.suggestedPermissionProfile : null;
  const currentKey = current.route === null ? null : current.route.kind === "agent" ? `agent:${current.route.agent_id}` : `api:${current.route.route_id}`;
  const firstUsable = choices.find((choice) => choice.unavailableBecause === null);
  const [routeKey, setRouteKey] = useState(choices.find((choice) => choice.key === currentKey && choice.unavailableBecause === null)?.key ?? firstUsable?.key ?? "");
  const routeChoice = choices.find((choice) => choice.key === routeKey);
  const [modelId, setModelId] = useState<string | null>(current.route?.model_id ?? null);
  const model = routeChoice?.models.some((candidate) => candidate.modelId === modelId) ? modelId : routeChoice?.kind === "api_key" ? (routeChoice.models[0]?.modelId ?? null) : null;
  const profiles = connector.status.permissionProfiles;
  // `null` until the host picks one: then the suggestion follows the server's answer.
  const [chosenProfile, setProfile] = useState<string | null>(null);
  const profile = chosenProfile ?? suggestedProfile;
  const profileLacksWorkspace = workspaceFileSteps.length > 0 && !opensWorkspaceToTools(profiles.find((candidate) => candidate.name === profile));
  const route = routeChoice === undefined ? null : routeOf(routeChoice, model);
  // Only the default memory tools make reply turns need tools: a route without them starts without those tools.
  const onlyDefaultTools = hasOnlyDefaultReplyTools(current.replyTools);
  const dropsDefaultTools = onlyDefaultTools && replyLacksTools(optionOf(options, route));
  const fit = routeFitOf(options, route, onlyDefaultTools);
  // Only a server route whose key allows it can have the host pay for others (ADR-0023); elsewhere the setting is off.
  const [hostPays, setHostPays] = useState(current.hostPaysServerKeys);
  const hostPaysAllowed = optionOf(options, route)?.hostPaysAllowed === true;
  const [fallbackRoutes, setFallbackRoutes] = useState(current.fallbackRoutes);

  return (
    <>
      <Field label={t("threads.hosting.agent")}>
        {(control) => (
          <select {...control} className={FORM_SELECT_CLASS} value={routeKey} onChange={(event) => { setRouteKey(event.target.value); setModelId(null); }}>
            {choices.length === 0 ? <option value="">{t("threads.hosting.noAgents")}</option> : null}
            {choices.map((choice) => (
              <option key={choice.key} value={choice.key} disabled={choice.unavailableBecause !== null}>
                {choice.title}
                {choice.unavailableBecause === null ? "" : ` · ${t(`threads.hosting.unavailable.${choice.unavailableBecause}`)}`}
              </option>
            ))}
          </select>
        )}
      </Field>
      {routeChoice === undefined ? null : (
        <Field label={t("threads.hosting.model")}>
          {(control) => (
            <select {...control} className={FORM_SELECT_CLASS} value={model ?? ""} onChange={(event) => { setModelId(event.target.value === "" ? null : event.target.value); }}>
              {routeChoice.kind === "agent" ? (
                <option value="">
                  {t("threads.turn.defaultModel")}
                  {routeFitSuffix(t, routeFitOf(options, routeOf(routeChoice, null)))}
                </option>
              ) : null}
              {routeChoice.models.map((candidate) => (
                <option key={candidate.modelId} value={candidate.modelId}>
                  {candidate.displayName}
                  {routeFitSuffix(t, routeFitOf(options, routeOf(routeChoice, candidate.modelId)))}
                </option>
              ))}
            </select>
          )}
        </Field>
      )}
      <Field label={t("threads.hosting.profile")}>
        {(control) => (
          <select {...control} className={FORM_SELECT_CLASS} value={profile ?? ""} onChange={(event) => { setProfile(event.target.value); }}>
            {profile === null ? <option value="" /> : null}
            {(profiles.length === 0 && profile !== null ? [profile] : profiles.map((candidate) => candidate.name)).map((name) => (
              <option key={name} value={name}>{name}</option>
            ))}
          </select>
        )}
      </Field>
      {workspaceFileSteps.length > 0 ? (
        <p className={profileLacksWorkspace ? "app-status-text-warning text-xs" : "app-help-text text-xs"}>
          {t(profileLacksWorkspace ? "threads.hosting.workspaceProfileMissing" : "threads.hosting.workspaceProfileChosen", { steps: workspaceFileSteps.join(", ") })}
        </p>
      ) : null}
      <RouteFitNotice fit={fit} failed={optionsState.status === "failed"} />
      {dropsDefaultTools ? <p className="app-help-text text-xs">{t("threads.hosting.fit.defaultToolsDropped")}</p> : null}
      <RouteCapabilityDetails option={optionOf(options, route)} />
      <ContextSizeField option={optionOf(options, route)} />
      {optionsState.status === "loaded" ? (
        <RefreshFactsButton connectorId={connector.connectorId} route={route} reportReceivedAt={optionsState.value.reportReceivedAt} onReload={reloadOptions} />
      ) : null}
      {hostPaysAllowed ? <HostPaysSwitch checked={hostPays} onChange={setHostPays} /> : null}
      <FallbackRoutesField choices={choices} own={route} value={fallbackRoutes} onChange={setFallbackRoutes} />
      <div className="flex justify-end gap-2">
        <AppButton variant="secondary" size="sm" onClick={onCancel} disabled={submitting}>{t("common.cancel")}</AppButton>
        <AppButton
          variant="primary"
          size="sm"
          disabled={submitting || route === null || profile === null || fit.kind === "lacks"}
          onClick={() => {
            if (route !== null && profile !== null) onSubmit({ connectorId: connector.connectorId, route, permissionProfile: profile, fallbackRoutes: fallbackRoutes.filter((fallback) => !sameRoute(fallback, route)), dropsDefaultReplyTools: dropsDefaultTools, hostPaysServerKeys: hostPaysAllowed && hostPays });
          }}
        >
          {submitLabel}
        </AppButton>
      </div>
    </>
  );
}
