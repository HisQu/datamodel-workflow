import { useTranslation } from "react-i18next";
import ButtonLink from "../../../ui/buttons/ButtonLink";
import type { ListedConnector } from "../../../api/connectorsApi";
import EmptyState from "../../../ui/feedback/EmptyState";
import Chip from "../../../ui/feedback/Chip";
import { connectorPageLink } from "../connectorLinks";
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
  if (cards.length === 0) return <EmptyState>{t("connectors.providers.none")}</EmptyState>;
  return (
    <ul className="grid gap-3 sm:grid-cols-2" aria-label={t("connectors.providers.title")}>
      {cards.map((card) => <ProviderCardItem key={card.key} card={card} />)}
    </ul>
  );
}

function ProviderCardItem({ card }: { card: ProviderCard }) {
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
      <ConnectAction card={card} />
    </li>
  );
}

/**
 * What repairs a provider on the PCs that need it (OW-05), named, even when another PC has it
 * ready. The button opens the DMW Connector app on the PC this browser runs on
 * (`dmw-connector://agents`, CI-4.8), so it says "on this PC", and the text names the PCs that
 * need it; the command is the alternative in a terminal on each of them.
 */
function ConnectAction({ card }: { card: ProviderCard }) {
  const { t, i18n } = useTranslation();
  if (card.repairOn.length === 0) {
    return card.state === "offline" ? <p className="app-help-text text-xs">{t("connectors.providers.startConnector")}</p> : null;
  }
  const pcs = new Intl.ListFormat(i18n.resolvedLanguage, { type: "conjunction" }).format(card.repairOn.map((onPc) => onPc.pcLabel));
  if (card.kind === "api_key") {
    return (
      <div className="space-y-1">
        <p className="app-help-text text-xs">{t("connectors.providers.addKey", { pcs })}</p>
        <code className={COMMAND_CLASS}>dmw-connector keys set {card.routeId}</code>
      </div>
    );
  }
  const installOnly = card.repairOn.every((onPc) => onPc.state === "not_installed");
  return (
    <div className="mt-auto space-y-1">
      <p className="app-help-text text-xs">{t("connectors.providers.neededOn", { pcs })}</p>
      {card.repairOn.some((onPc) => onPc.hasPage) ? (
        <ButtonLink href={connectorPageLink("agents")} variant="primary">
          {t(card.repairOn.some((onPc) => onPc.state === "needs_sign_in") ? "connectors.providers.signIn" : "connectors.providers.connect")}
        </ButtonLink>
      ) : null}
      <p className="app-help-text text-xs">{t(installOnly ? "connectors.providers.orInstall" : "connectors.providers.orTerminal")}</p>
      {installOnly ? null : <code className={COMMAND_CLASS}>dmw-connector agents login {card.routeId}</code>}
    </div>
  );
}
