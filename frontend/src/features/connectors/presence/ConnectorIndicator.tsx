import { ComputerDesktopIcon } from "@heroicons/react/16/solid";
import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { listConnectors } from "../../../api/connectorsApi";
import { useSession } from "../../../session/sessionContext";
import { useLoad, type LoadState } from "../../../shared/loading/useLoad";
import { appPaths } from "../../../shared/routing/appPaths";
import TopbarStatus, { type TopbarStatusTone } from "../../../ui/feedback/TopbarStatus";
import { classNames } from "../../../ui/styles/classNames";
import PcUpdate from "../management/PcUpdate";
import { FollowPcProvider, useFollowing } from "../pcPage/followPc";
import { WAITING_POLL_MILLISECONDS } from "../setup/useConnectorSetup";
import { useRefreshWhileVisible } from "../../../shared/loading/useRefreshWhileVisible";
import { readThisPcMark } from "../thisPc/thisPc";
import { useConnectorDownloads } from "../useConnectorDownloads";
import {
  connectorPresenceOf,
  presenceStatusOf,
  type ConnectorPresence,
  type PresenceStatus,
} from "./connectorPresence";

/** As often as the server's readiness check; every 3 seconds while an update it asked for runs (F161). */
const PRESENCE_POLL_MILLISECONDS = 30_000;
/** A release published while the app stays open is offered within ten minutes. */
const RELEASE_POLL_MILLISECONDS = 600_000;

const TONE: Record<PresenceStatus, TopbarStatusTone> = {
  connected: "connected",
  outdated: "degraded",
  offline: "offline",
};

/**
 * The connector's presence in the top bar, beside the server's readiness (#229): Linux has no
 * tray to say it. A click opens the Connectors page; hovering or focusing explains. Where an
 * update is offered for this PC, its Update or Get button sits beside it, the PC line's own.
 */
export default function ConnectorIndicator({ className }: { className?: string }) {
  const { session } = useSession();
  const load = useCallback((signal: AbortSignal) => listConnectors(signal), []);
  const { state, refresh } = useLoad(load);
  const { downloads, refresh: refreshRelease } = useConnectorDownloads();
  const following = useFollowing(refresh);
  useRefreshWhileVisible(
    following.tick,
    following.value.following ? WAITING_POLL_MILLISECONDS : PRESENCE_POLL_MILLISECONDS,
  );
  useRefreshWhileVisible(refreshRelease, RELEASE_POLL_MILLISECONDS);
  // A failed re-read changes nothing a person sees: the last answers stay until the next one.
  const connectors = useLastLoaded(state);
  const offered = useLastLoaded(downloads);
  if (session.status !== "signedIn" || connectors === null) return null;
  const mark = readThisPcMark(session.session.account.userId);
  const presence = connectorPresenceOf(connectors, mark, offered);
  if (presence.kind === "no_pc") return null;
  return (
    <span className={classNames("inline-flex items-center gap-1", className)}>
      <PresenceControl presence={presence} />
      {presence.kind === "this_pc" && presence.update !== null ? (
        // A narrow window has no room beside the glyph, which leads to the Connectors page and its update.
        <span className="hidden sm:inline-flex">
          <FollowPcProvider value={following.value}>
            {/* Keyed by PC: a tray's answer about one PC never carries over to another marked as this one. */}
            <PcUpdate
              key={presence.pc.connectorId}
              connectorId={presence.pc.connectorId}
              pcName={presence.pc.name}
              offer={presence.update}
              align="right"
            />
          </FollowPcProvider>
        </span>
      ) : null}
    </span>
  );
}

/** The last value `state` loaded, kept through a failed refresh; `null` before the first. */
function useLastLoaded<T>(state: LoadState<T>): T | null {
  const [last, setLast] = useState<T | null>(null);
  if (state.status === "loaded" && state.value !== last) setLast(state.value);
  return state.status === "loaded" ? state.value : last;
}

function PresenceControl({ presence }: { presence: Exclude<ConnectorPresence, { kind: "no_pc" }> }) {
  const { t } = useTranslation();
  const status = presenceStatusOf(presence);
  const label = t(`connectors.presence.status.${status}`);
  const explanation =
    presence.kind === "unknown_pc"
      ? t(
          presence.anyOnline
            ? "connectors.presence.explanation.someConnected"
            : "connectors.presence.explanation.noneConnected",
        )
      : t(`connectors.presence.explanation.${status}`, {
          pc: presence.pc.name,
          running: presence.pc.status.runningVersion,
          version: presence.update?.version,
        });
  return (
    <TopbarStatus
      icon={ComputerDesktopIcon}
      tone={TONE[status]}
      label={label}
      explanation={explanation}
      ariaLabel={t("connectors.presence.aria", { status: label })}
      action={{ to: appPaths.profileConnectors() }}
    />
  );
}
