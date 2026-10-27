import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { listConnectors } from "../../../api/connectorsApi";
import type { ThreadOverview } from "../../../api/threads/threadDecoders";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import ConnectorSetupButton from "../../connectors/setup/ConnectorSetupButton";
import { notifyThreadListChanged } from "../data/threadListEvents";
import { routeLabel } from "../entries/routeLabels";
import { useThreadContext } from "../page/threadPageContext";
import AttachConnectorDialog from "./AttachConnectorDialog";
import { chooseAutomaticHost, readLastHost, runOnOwnConnector } from "./automaticHosting";
import HostOfferPanel from "./HostOfferPanel";
import { openHostOffers, useHostOfferInbox } from "./incomingHostOffers";
import { onlineConnectors } from "./routeChoices";

/**
 * Where the Thread runs, in one line (F55): it replaces the "Saved" and "Live" chips and "On
 * your connector". Your own Thread: "Runs on: ‹PC› · ‹agent›" with Change; not running,
 * "Run on ‹PC› · ‹agent›" in one click, or the hosting form when there is a choice to make;
 * with no connector of yours online, Set up my PC. Someone else's Thread: whose PC it runs
 * on, and Take over when its host offers you the role (T-9).
 */
export default function HostingLine({ lastEntryNumber }: { lastEntryNumber: number }) {
  const { overview, viewerIsHost } = useThreadContext();
  if (overview.state === "closed") return null;
  return viewerIsHost ? <OwnHosting overview={overview} lastEntryNumber={lastEntryNumber} /> : <OthersHosting overview={overview} lastEntryNumber={lastEntryNumber} />;
}

/** How often a Thread that doesn't run looks for your connectors again: the setup guide's idle pace. */
const NOT_RUNNING_POLL_MILLISECONDS = 15_000;

function OwnHosting({ overview, lastEntryNumber }: { overview: ThreadOverview; lastEntryNumber: number }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listConnectors(signal), []);
  const { state: connectors, refresh } = useLoad(load);
  // Read again when the Thread goes live or saved, so the line names the PC it runs on now.
  const hosting = `${overview.state}:${overview.attachedConnector ?? ""}`;
  const shownFor = useRef(hosting);
  useEffect(() => {
    if (shownFor.current !== hosting) {
      shownFor.current = hosting;
      refresh();
    }
  }, [hosting, refresh]);
  // While it doesn't run, a PC connected meanwhile shows up, as in the setup guide's idle check.
  const live = overview.state === "live";
  useEffect(() => {
    if (live) return undefined;
    const timer = window.setInterval(() => {
      if (!document.hidden) refresh();
    }, NOT_RUNNING_POLL_MILLISECONDS);
    return () => {
      window.clearInterval(timer);
    };
  }, [live, refresh]);
  const [changing, setChanging] = useState(false);
  const { state: running, submit } = useSubmission();
  if (connectors.status !== "loaded") return null;
  const pcOf = (connectorId: string | null) => connectors.value.find((connector) => connector.connectorId === connectorId)?.device.label ?? t("threads.header.yourPc");
  const dialog = changing ? <AttachConnectorDialog lastEntryNumber={lastEntryNumber} onClose={() => { setChanging(false); }} /> : null;

  if (overview.state === "live") {
    const route = overview.settings.route;
    return (
      <Line>
        <span>{t("threads.header.runsOn", { place: route === null ? pcOf(overview.attachedConnector) : `${pcOf(overview.attachedConnector)} · ${routeLabel(route, t)}` })}</span>
        <AppButton variant="secondary" size="xs" onClick={() => { setChanging(true); }}>{t("threads.header.change")}</AppButton>
        {dialog}
      </Line>
    );
  }
  if (onlineConnectors(connectors.value).length === 0) {
    return (
      <Line>
        <span>{t("threads.header.noConnector")}</span>
        <ConnectorSetupButton inline={true} />
      </Line>
    );
  }
  const host = chooseAutomaticHost(connectors.value, readLastHost());
  return (
    <Line>
      <span>{t("threads.header.notRunning")}</span>
      {host === null ? null : (
        <AppButton
          variant="primary"
          size="xs"
          disabled={running.status === "submitting"}
          onClick={() => {
            submit(async () => {
              if (!(await runOnOwnConnector(overview.threadId))) setChanging(true);
              notifyThreadListChanged();
            });
          }}
        >
          {t("threads.header.runOn", { place: `${pcOf(host.connectorId)} · ${routeLabel(host.route, t)}` })}
        </AppButton>
      )}
      <AppButton variant="secondary" size="xs" onClick={() => { setChanging(true); }}>{t(host === null ? "threads.header.chooseWhere" : "threads.header.change")}</AppButton>
      {running.status === "failed" ? <ErrorNotice error={running.error} compact={true} className="w-full text-xs" /> : null}
      {dialog}
    </Line>
  );
}

function OthersHosting({ overview, lastEntryNumber }: { overview: ThreadOverview; lastEntryNumber: number }) {
  const { t } = useTranslation();
  const { nameOf } = useThreadContext();
  const inbox = useHostOfferInbox();
  const offer = openHostOffers(inbox).find((candidate) => candidate.threadId === overview.threadId) ?? null;
  const [confirming, setConfirming] = useState(false);
  const host = nameOf(overview.host);
  const route = overview.settings.route;
  const where =
    overview.state === "live"
      ? t("threads.header.runsOn", { place: route === null ? t("threads.header.theirPc", { host }) : `${t("threads.header.theirPc", { host })} · ${routeLabel(route, t)}` })
      : t("threads.header.notRunningTheirs", { host });
  return (
    <>
      <Line>
        <span>{where}</span>
        {offer === null || confirming ? null : (
          <AppButton variant="primary" size="xs" onClick={() => { setConfirming(true); }}>{t("threads.header.takeOver")}</AppButton>
        )}
      </Line>
      {offer !== null && confirming ? <HostOfferPanel offerId={offer.offerId} lastEntryNumber={lastEntryNumber} onClose={() => { setConfirming(false); }} /> : null}
    </>
  );
}

function Line({ children }: { children: ReactNode }) {
  return <p className="app-text-muted flex flex-wrap items-center gap-x-2 gap-y-1 text-xs">{children}</p>;
}
