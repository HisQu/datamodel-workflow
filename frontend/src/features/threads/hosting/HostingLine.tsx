import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { listConnectors } from "../../../api/connectorsApi";
import type { ThreadOverview } from "../../../api/threads/threadDecoders";
import { approveHostRequest, declineHostOffer } from "../../../api/threads/threadHostingApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import ConnectorSetupButton from "../../connectors/setup/ConnectorSetupButton";
import { notifyThreadListChanged } from "../data/threadListEvents";
import { routeLabel } from "../entries/routeLabels";
import { useThreadContext } from "../page/threadPageContext";
import AttachConnectorDialog from "./AttachConnectorDialog";
import { chooseAutomaticHost, readLastHost, runOnOwnConnector, settleTakenOver } from "./automaticHosting";
import HostingRow from "./HostingRow";
import { hostOfferDecided, openHostOffers, useHostOfferInbox } from "./incomingHostOffers";
import { onlineConnectors } from "./routeChoices";
import TakeOver from "./TakeOver";

/**
 * Where the Thread runs, in one line (F55): it replaces the "Saved" and "Live" chips and "On
 * your connector". Your own Thread: "Runs on: ‹PC› · ‹agent›" with Change; not running,
 * "Run on ‹PC› · ‹agent›" in one click, or the hosting form when there is a choice to make;
 * with no connector of yours online, Set up my PC; a request for your role, to approve or
 * decline. Someone else's Thread: `TakeOver`.
 */
export default function HostingLine({ lastEntryNumber }: { lastEntryNumber: number }) {
  const { overview, viewerIsHost } = useThreadContext();
  if (overview.state === "closed") return null;
  if (!viewerIsHost) return <TakeOver overview={overview} lastEntryNumber={lastEntryNumber} />;
  return (
    <>
      <OwnHosting overview={overview} lastEntryNumber={lastEntryNumber} />
      <RequestsForYourRole threadId={overview.threadId} lastEntryNumber={lastEntryNumber} />
    </>
  );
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
  // You took it over by asking: set the route and profile you asked with, once.
  useEffect(() => {
    settleTakenOver(overview).catch(() => undefined);
  }, [overview]);
  const [changing, setChanging] = useState(false);
  const { state: running, submit } = useSubmission();
  if (connectors.status !== "loaded") return null;
  const pcOf = (connectorId: string | null) => connectors.value.find((connector) => connector.connectorId === connectorId)?.device.label ?? t("threads.header.yourPc");
  const dialog = changing ? <AttachConnectorDialog lastEntryNumber={lastEntryNumber} onClose={() => { setChanging(false); }} /> : null;

  if (overview.state === "live") {
    const route = overview.settings.route;
    return (
      <HostingRow>
        <span>{t("threads.header.runsOn", { place: route === null ? pcOf(overview.attachedConnector) : `${pcOf(overview.attachedConnector)} · ${routeLabel(route, t)}` })}</span>
        <AppButton variant="secondary" size="xs" onClick={() => { setChanging(true); }}>{t("threads.header.change")}</AppButton>
        {dialog}
      </HostingRow>
    );
  }
  if (onlineConnectors(connectors.value).length === 0) {
    return (
      <HostingRow>
        <span>{t("threads.header.noConnector")}</span>
        <ConnectorSetupButton inline={true} />
      </HostingRow>
    );
  }
  const host = chooseAutomaticHost(connectors.value, readLastHost());
  return (
    <HostingRow>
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
    </HostingRow>
  );
}

/**
 * Someone asks for your role in this Thread (F55): it would then run on their PC. One click
 * hands it over (T-9); or decline. The requests come with the inbox (Q-60).
 */
function RequestsForYourRole({ threadId, lastEntryNumber }: { threadId: string; lastEntryNumber: number }) {
  const { t } = useTranslation();
  const requests = openHostOffers(useHostOfferInbox()).filter((offer) => offer.threadId === threadId && offer.state === "requested");
  const { state, submit } = useSubmission();
  const busy = state.status === "submitting";
  const decide = (offerId: string, action: () => Promise<unknown>) => {
    submit(async () => {
      await action();
      hostOfferDecided(offerId);
      notifyThreadListChanged();
    });
  };
  return requests.map((request) => (
    <HostingRow key={request.offerId}>
      <span className="app-text">{t("threads.header.requestFrom", { name: request.toDisplayName })}</span>
      <AppButton variant="primary" size="xs" disabled={busy} onClick={() => { decide(request.offerId, () => approveHostRequest(request.offerId, lastEntryNumber)); }}>
        {t("threads.header.handOver")}
      </AppButton>
      <AppButton variant="secondary" size="xs" disabled={busy} onClick={() => { decide(request.offerId, () => declineHostOffer(request.offerId)); }}>
        {t("threads.header.decline")}
      </AppButton>
      {state.status === "failed" ? <ErrorNotice error={state.error} compact={true} className="w-full text-xs" /> : null}
    </HostingRow>
  ));
}
