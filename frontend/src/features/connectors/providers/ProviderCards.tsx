import { useTranslation } from "react-i18next";
import type { ListedConnector } from "../../../api/connectorsApi";
import EmptyState from "../../../ui/feedback/EmptyState";
import Chip from "../../../ui/feedback/Chip";
import { buttonClassName } from "../../../ui/styles/buttonStyles";
import { providerCardsOf, type ProviderCard, type ProviderState } from "./providersOfConnectors";

const STATE_TONES: Readonly<Record<ProviderState, "success" | "warning" | "danger">> = {
  ready: "success",
  needs_sign_in: "warning",
  needs_key: "warning",
  not_installed: "warning",
  not_working: "danger",
  offline: "warning",
};

const COMMAND_CLASS = "app-code-line block w-fit px-2 py-1 font-mono text-xs";

/**
 * The agents and API routes on the person's PCs, one condensed card per provider (F49, as
 * T3 Code shows them): whether it works, and where to connect it. Connecting happens on the
 * PC's own page, never by editing connector.toml (F47: no console); the command stays as the
 * alternative for people who use a terminal.
 */
export default function ProviderCards({ connectors }: { connectors: readonly ListedConnector[] }) {
  const { t } = useTranslation();
  const cards = providerCardsOf(connectors);
  // With several PCs, each link names its PC: it opens only in a browser on that PC.
  const severalPcs = new Set(cards.flatMap((card) => card.pcs.map((pc) => pc.connectorId))).size > 1;
  if (cards.length === 0) return <EmptyState>{t("connectors.providers.none")}</EmptyState>;
  return (
    <ul className="grid gap-3 sm:grid-cols-2" aria-label={t("connectors.providers.title")}>
      {cards.map((card) => <ProviderCardItem key={card.key} card={card} namePcs={severalPcs} />)}
    </ul>
  );
}

function ProviderCardItem({ card, namePcs }: { card: ProviderCard; namePcs: boolean }) {
  const { t } = useTranslation();
  const severalPcs = card.pcs.length > 1;
  // The state says what is missing; only a provider that fails needs the connector's own words.
  const problem = card.state === "not_working" ? card.pcs.find((pc) => pc.problem !== null)?.problem ?? null : null;
  return (
    <li className="app-card flex flex-col gap-2 p-3" aria-label={card.name}>
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <h3 className="app-title truncate text-sm font-semibold">{card.name}</h3>
          <p className="app-text-muted text-xs">
            {t(`connectors.providers.kinds.${card.kind}`)}
            {card.models > 0 ? ` · ${t("connectors.providers.models", { count: card.models })}` : ""}
          </p>
        </div>
        <Chip tone={STATE_TONES[card.state]} className="shrink-0">{t(`connectors.providers.states.${card.state}`)}</Chip>
      </div>
      {severalPcs ? (
        <ul className="app-text-muted space-y-0.5 text-xs">
          {card.pcs.map((pc) => (
            <li key={pc.connectorId}>{t("connectors.providers.onPc", { pc: pc.pcLabel, state: t(`connectors.providers.states.${pc.state}`) })}</li>
          ))}
        </ul>
      ) : null}
      {problem === null ? null : <p className="app-text-muted text-xs">{problem}</p>}
      <ConnectAction card={card} namePcs={namePcs} />
    </li>
  );
}

/** What connects a provider that is not ready: the PC's own page, with the command as the alternative. */
function ConnectAction({ card, namePcs }: { card: ProviderCard; namePcs: boolean }) {
  const { t } = useTranslation();
  if (card.state === "ready") return null;
  if (card.state === "offline") return <p className="app-help-text text-xs">{t("connectors.providers.startConnector")}</p>;
  if (card.kind === "api_key") {
    return (
      <div className="space-y-1">
        <p className="app-help-text text-xs">{t("connectors.providers.addKey")}</p>
        <code className={COMMAND_CLASS}>dmw-connector keys set {card.routeId}</code>
      </div>
    );
  }
  return (
    <div className="mt-auto space-y-1">
      {card.connectOn.length === 0 ? null : (
        <div className="flex flex-wrap gap-2">
          {card.connectOn.map((target) => (
            // The PC's own page (TA-4): `origin` lets it check that the paired web app opened it.
            <a key={`${target.pcLabel} ${target.url}`} href={target.url} target="_blank" rel="noopener" referrerPolicy="origin" className={buttonClassName("primary", "sm")}>
              {namePcs
                ? t(card.state === "needs_sign_in" ? "connectors.providers.signInOn" : "connectors.providers.connectOn", { pc: target.pcLabel })
                : t(card.state === "needs_sign_in" ? "connectors.providers.signIn" : "connectors.providers.connect")}
            </a>
          ))}
        </div>
      )}
      <p className="app-help-text text-xs">{t(card.state === "not_installed" ? "connectors.providers.orInstall" : "connectors.providers.orTerminal")}</p>
      {card.state === "not_installed" ? null : <code className={COMMAND_CLASS}>dmw-connector agents login {card.routeId}</code>}
    </div>
  );
}
