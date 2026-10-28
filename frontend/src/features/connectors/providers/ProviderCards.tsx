import { useTranslation } from "react-i18next";
import type { ListedConnector } from "../../../api/connectorsApi";
import EmptyState from "../../../ui/feedback/EmptyState";
import Chip from "../../../ui/feedback/Chip";
import CommandLine from "../CommandLine";
import OpenOnPc from "../pcPage/OpenOnPc";
import { providerCardsOf, type ProviderCard, type ProviderOnPc, type ProviderState } from "./providersOfConnectors";

const STATE_TONES: Readonly<Record<ProviderState, "success" | "warning" | "danger">> = {
  ready: "success",
  needs_sign_in: "warning",
  needs_key: "warning",
  not_installed: "warning",
  not_working: "danger",
  offline: "warning",
};

/**
 * The agents and API routes on the person's PCs, one condensed card per provider (F49, as
 * T3 Code shows them): whether it works, and where to connect it. Connecting happens on the
 * PC's own page, opened there from here (F85), never by editing connector.toml (F47: no
 * console); the command stays the backup for people who use a terminal.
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
  // The state says what is missing; only a provider that fails needs the connector's own words.
  const problem = card.pcs.find((pc) => pc.state === "not_working" && pc.problem !== null)?.problem ?? null;
  return (
    <li className="app-card flex flex-col gap-2 p-3" aria-label={card.name}>
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <h3 className="app-title truncate text-sm font-semibold">{card.name}</h3>
          <p className="app-text-muted text-xs">
            {/* Agents lead the list; only an API key says what it is (F78). */}
            {[card.kind === "api_key" ? t("connectors.providers.apiKey") : null, card.models > 0 ? t("connectors.providers.models", { count: card.models }) : null]
              .filter((part) => part !== null)
              .join(" · ")}
          </p>
        </div>
        {card.state === null ? null : <StateChip state={card.state} />}
      </div>
      {/* Its PCs differ (F86): each says its own state; no badge speaks for all of them. */}
      {card.state === null ? (
        <ul className="space-y-1 text-xs" aria-label={t("connectors.providers.perPc")}>
          {card.pcs.map((pc) => (
            <li key={pc.connectorId} className="flex items-center justify-between gap-2">
              <span className="app-text min-w-0 truncate">{pc.pcLabel}</span>
              <StateChip state={pc.state} />
            </li>
          ))}
        </ul>
      ) : null}
      {problem === null ? null : <p className="app-text-muted text-xs">{problem}</p>}
      <ConnectAction card={card} />
    </li>
  );
}

function StateChip({ state }: { state: ProviderState }) {
  const { t } = useTranslation();
  return <Chip tone={STATE_TONES[state]} className="shrink-0">{t(`connectors.providers.states.${state}`)}</Chip>;
}

/**
 * What repairs a provider on the PCs that need it (OW-05), each named. An online PC with its own
 * page gets a button that opens that page there, through the server (F85); a PC without one,
 * or a page that couldn't open, gets the command to type there instead. An offline PC gets
 * nothing here: its line above says to start its connector (P-B).
 */
function ConnectAction({ card }: { card: ProviderCard }) {
  const { t, i18n } = useTranslation();
  const listOf = (pcs: readonly ProviderOnPc[]) => new Intl.ListFormat(i18n.resolvedLanguage, { type: "conjunction" }).format(pcs.map((onPc) => onPc.pcLabel));
  if (card.repairOn.length === 0) return null;
  if (card.kind === "api_key") {
    return (
      <div className="space-y-1">
        <p className="app-help-text text-xs">{t("connectors.providers.addKey", { pcs: listOf(card.repairOn) })}</p>
        <CommandLine command={`dmw-connector keys set ${card.routeId}`} />
      </div>
    );
  }
  const withPage = card.repairOn.filter((onPc) => onPc.hasPage);
  const withoutPage = card.repairOn.filter((onPc) => !onPc.hasPage);
  return (
    <div className="mt-auto space-y-2">
      {withPage.map((onPc) => (
        <OpenOnPc
          key={onPc.connectorId}
          connectorId={onPc.connectorId}
          pc={onPc.pcLabel}
          section="agents"
          label={t(onPc.state === "needs_sign_in" ? "connectors.providers.signInOn" : "connectors.providers.setUpOn", { pc: onPc.pcLabel })}
          command={repairCommand(card, onPc)}
        />
      ))}
      {withoutPage.length === 0 ? null : (
        <div className="space-y-1">
          <p className="app-help-text text-xs">{t("connectors.providers.inTerminal", { pcs: listOf(withoutPage) })}</p>
          <CommandLine command={repairCommand(card, withoutPage[0])} />
        </div>
      )}
    </div>
  );
}

/** The terminal's way to the same repair: a sign-in, or the PC's own page, which sets an agent up. */
function repairCommand(card: ProviderCard, onPc: ProviderOnPc | undefined): string {
  return onPc?.state === "needs_sign_in" ? `dmw-connector agents login ${card.routeId}` : "dmw-connector tools page";
}
