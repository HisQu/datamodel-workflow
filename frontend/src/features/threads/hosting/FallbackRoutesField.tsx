import { useState } from "react";
import { useTranslation } from "react-i18next";
import AppButton from "../../../ui/buttons/AppButton";
import { FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import { MAXIMUM_FALLBACK_ROUTES, movedFallback, routeOf, sameRoute, withFallback, type RouteChoice, type TurnRoute } from "./routeChoices";
import FieldGroup from "../../../ui/forms/FieldGroup";
import EmptyState from "../../../ui/feedback/EmptyState";

interface FallbackRoutesFieldProps {
  /** The connector's agents and API routes; only usable ones can be added. */
  choices: readonly RouteChoice[];
  /** The Thread's own route, which is never its own fallback. */
  own: TurnRoute | null;
  value: readonly TurnRoute[];
  onChange: (next: readonly TurnRoute[]) => void;
}

/**
 * The Thread's fallback routes, in the order they are tried (Q-93, Q-96): when a turn's
 * own route has a refused key or no credit left, it runs on the first allowed one. Another
 * route may bill another account, so the host chooses each one and its place.
 */
export default function FallbackRoutesField({ choices, own, value, onChange }: FallbackRoutesFieldProps) {
  const { t } = useTranslation();
  const usable = choices.filter((choice) => choice.unavailableBecause === null);
  const [routeKey, setRouteKey] = useState("");
  const [modelId, setModelId] = useState<string | null>(null);
  const routeChoice = usable.find((choice) => choice.key === routeKey);
  const model = routeChoice?.models.some((candidate) => candidate.modelId === modelId) ? modelId : routeChoice?.kind === "api_key" ? (routeChoice.models[0]?.modelId ?? null) : null;
  const candidate = routeChoice === undefined ? null : routeOf(routeChoice, model);
  const addable = candidate !== null && withFallback(value, own, candidate) !== value;

  return (
    <FieldGroup legend={t("threads.hosting.fallback.title")} className="space-y-2 text-sm">
      <p className="app-help-text text-xs">{t("threads.hosting.fallback.help")}</p>
      {value.length === 0 ? <EmptyState size="small">{t("threads.hosting.fallback.none")}</EmptyState> : null}
      <ol className="space-y-1">
        {value.map((route, index) => (
          <li key={JSON.stringify(route)} className="flex items-center gap-2">
            <span className="app-text-muted w-5 text-right text-xs">{index + 1}.</span>
            <span className="flex-1">{routeLabel(route, choices, t("threads.turn.defaultModel"))}</span>
            <AppButton variant="ghost" size="xs" disabled={index === 0} aria-label={t("threads.hosting.fallback.up", { position: index + 1 })} onClick={() => { onChange(movedFallback(value, index, -1)); }}>↑</AppButton>
            <AppButton variant="ghost" size="xs" disabled={index === value.length - 1} aria-label={t("threads.hosting.fallback.down", { position: index + 1 })} onClick={() => { onChange(movedFallback(value, index, 1)); }}>↓</AppButton>
            <AppButton variant="ghost" size="xs" aria-label={t("threads.hosting.fallback.remove", { position: index + 1 })} onClick={() => { onChange(value.filter((_, kept) => kept !== index)); }}>
              {t("threads.hosting.fallback.removeShort")}
            </AppButton>
          </li>
        ))}
      </ol>
      {value.length < MAXIMUM_FALLBACK_ROUTES && usable.length > 0 ? (
        <div className="flex flex-wrap items-center gap-2">
          <select className={`${FORM_SELECT_CLASS} w-auto`} aria-label={t("threads.hosting.fallback.route")} value={routeKey} onChange={(event) => { setRouteKey(event.target.value); setModelId(null); }}>
            <option value="">{t("threads.hosting.fallback.chooseRoute")}</option>
            {usable.map((choice) => <option key={choice.key} value={choice.key}>{choice.title}</option>)}
          </select>
          {routeChoice === undefined ? null : (
            <select className={`${FORM_SELECT_CLASS} w-auto`} aria-label={t("threads.hosting.fallback.model")} value={model ?? ""} onChange={(event) => { setModelId(event.target.value === "" ? null : event.target.value); }}>
              {routeChoice.kind === "agent" ? <option value="">{t("threads.turn.defaultModel")}</option> : null}
              {routeChoice.models.map((offered) => <option key={offered.modelId} value={offered.modelId}>{offered.displayName}</option>)}
            </select>
          )}
          <AppButton
            variant="secondary"
            size="xs"
            disabled={!addable}
            onClick={() => {
              if (candidate !== null) onChange(withFallback(value, own, candidate));
              setRouteKey("");
              setModelId(null);
            }}
          >
            {t("threads.hosting.fallback.add")}
          </AppButton>
          {candidate !== null && sameRoute(own, candidate) ? <span className="app-help-text text-xs">{t("threads.hosting.fallback.isOwn")}</span> : null}
        </div>
      ) : null}
    </FieldGroup>
  );
}

/** The route's agent or API route and its model, as the connector names them. */
function routeLabel(route: TurnRoute, choices: readonly RouteChoice[], defaultModel: string): string {
  const key = route.kind === "agent" ? `agent:${route.agent_id}` : `api:${route.route_id}`;
  const choice = choices.find((candidate) => candidate.key === key);
  const title = choice?.title ?? (route.kind === "agent" ? route.agent_id : route.route_id);
  const model = route.model_id === null ? defaultModel : (choice?.models.find((candidate) => candidate.modelId === route.model_id)?.displayName ?? route.model_id);
  return `${title} · ${model}`;
}
