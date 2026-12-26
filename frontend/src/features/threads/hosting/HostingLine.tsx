import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { listConnectors } from "../../../api/connectorsApi";
import type { ThreadOverview } from "../../../api/threads/threadDecoders";
import { approveHostRequest, declineHostOffer, readAutomaticHost } from "../../../api/threads/threadHostingApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import { useRefreshWhileVisible } from "../../../shared/loading/useRefreshWhileVisible";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import { personDecisionReason, refusalText } from "../../../ui/feedback/refusalWords";
import ConnectorSetupButton from "../../connectors/setup/ConnectorSetupButton";
import { isAnotherPc, readThisPcMark } from "../../connectors/thisPc/thisPc";
import { notifyThreadListChanged } from "../data/threadListEvents";
import { useThreadContext } from "../page/threadPageContext";
import { actionDecision, actionOffer, allows } from "../page/viewerActions";
import AttachConnectorDialog from "./AttachConnectorDialog";
import { runOnOwnConnector } from "./automaticHosting";
import HostingRow from "./HostingRow";
import { hostRoleText } from "./hostRoleWords";
import { hostOfferDecided, openHostOffers, useHostOfferInbox } from "./incomingHostOffers";
import { onlineConnectors } from "./routeChoices";
import TakeOver from "./TakeOver";

/**
 * Where the Thread runs, in one line (F55): it replaces the "Saved" and "Live" chips and "On
 * your connector". It says only where (F55 (a), 29 Oct): your own Thread "Runs on: ‹PC›" with
 * Change for the PC; not running, "Run on ‹PC›" in one click, or the hosting form when there is
 * a choice to make. What it runs with is the "Runs with" row's (W-07);
 * with no connector of yours online, Set up my PC; a request for your role, to approve or
 * decline. Someone else's Thread: `TakeOver`. Where it runs (the PC, Run on, Change, Set up my PC) it says only where a
 * step runs on a DMW Connector (module C's `needs`, package run-needs-honest); the host role's own controls, asking for
 * it and answering a request for it, show on every Run, as the viewer's decisions offer them (the orchestrator, 17 Nov:
 * on a release Run nobody could ask for the role, and its host couldn't answer a request).
 */
export default function HostingLine({ lastEntryNumber }: { lastEntryNumber: number }) {
  const { overview, currentUserId, viewerIsHost } = useThreadContext();
  const placed = overview.needs.connector;
  // Who hosts it chooses the view; module C's decisions for this viewer (W-22 slice 4) decide each control in it: someone
  // else may ask to host it; the host answers a request for the role even without Propose changes, which only running it
  // on a PC needs (Sol on 09cfe156d, P2 2).
  if (!viewerIsHost) {
    return actionOffer(overview.viewer, "request_hosting") === null ? null : (
      <TakeOver overview={overview} lastEntryNumber={lastEntryNumber} placed={placed} />
    );
  }
  return (
    <>
      {placed && allows(overview.viewer, "attach") ? (
        <OwnHosting overview={overview} currentUserId={currentUserId} />
      ) : null}
      <RequestsForYourRole threadId={overview.threadId} lastEntryNumber={lastEntryNumber} />
    </>
  );
}

/** How often a Thread that doesn't run looks for your connectors again: the setup guide's idle pace. */
const NOT_RUNNING_POLL_MILLISECONDS = 15_000;

function OwnHosting({ overview, currentUserId }: { overview: ThreadOverview; currentUserId: string | null }) {
  const { t } = useTranslation();
  const threadId = overview.threadId;
  // The PCs by name, and where the server would run the Thread without asking (F55, BA12-02).
  const load = useCallback(
    (signal: AbortSignal) => Promise.all([listConnectors(signal), readAutomaticHost(threadId, signal)]),
    [threadId],
  );
  const { state: loaded, refresh, poll } = useLoad(load);
  // Read again when the Thread goes live or saved, or its LLM changes (Sol R1 S4), so the line
  // names the PC it runs on now and offers where it would run.
  const hosting = `${overview.state}:${overview.attachedConnector ?? ""}:${JSON.stringify(overview.settings.route)}`;
  const shownFor = useRef(hosting);
  useEffect(() => {
    if (shownFor.current !== hosting) {
      shownFor.current = hosting;
      refresh();
    }
  }, [hosting, refresh]);
  // While it doesn't run, a PC connected meanwhile shows up, as in the setup guide's idle check.
  // A failed look takes no open dialog with what is typed in it.
  useRefreshWhileVisible(poll, overview.state === "live" ? null : NOT_RUNNING_POLL_MILLISECONDS);
  const [changing, setChanging] = useState(false);
  const { state: running, submit } = useSubmission();
  if (loaded.status !== "loaded") return null;
  const [connectors, host] = loaded.value;
  const pcOf = (connectorId: string | null) =>
    connectors.find((connector) => connector.connectorId === connectorId)?.name ?? t("threads.header.yourPc");
  const dialog = changing ? (
    <AttachConnectorDialog
      onClose={() => {
        setChanging(false);
      }}
    />
  ) : null;

  if (overview.state === "live") {
    // Plainly when it is another PC than this browser's, as far as the person said which (TA-6).
    const elsewhere =
      currentUserId !== null &&
      overview.attachedConnector !== null &&
      isAnotherPc(connectors, readThisPcMark(currentUserId), overview.attachedConnector);
    return (
      <HostingRow>
        <span>
          {t(elsewhere ? "threads.header.runsOnAnotherPc" : "threads.header.runsOn", {
            place: pcOf(overview.attachedConnector),
          })}
        </span>
        <AppButton
          variant="secondary"
          size="xs"
          onClick={() => {
            setChanging(true);
          }}
        >
          {t("threads.header.change")}
        </AppButton>
        {dialog}
      </HostingRow>
    );
  }
  if (onlineConnectors(connectors).length === 0) {
    return (
      <HostingRow>
        <span>{t("threads.header.noConnector")}</span>
        <ConnectorSetupButton inline={true} />
      </HostingRow>
    );
  }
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
          {t("threads.header.runOn", { place: pcOf(host.connectorId) })}
        </AppButton>
      )}
      <AppButton
        variant="secondary"
        size="xs"
        onClick={() => {
          setChanging(true);
        }}
      >
        {t(host === null ? "threads.header.chooseWhere" : "threads.header.change")}
      </AppButton>
      {running.status === "failed" ? (
        <ErrorNotice error={running.error} compact={true} className="w-full text-xs" />
      ) : null}
      {dialog}
    </HostingRow>
  );
}

/**
 * Someone asks for your role in this Thread (F55): it would then run on their PC. One click
 * hands it over (T-9); or decline. The requests come with the inbox (Q-60).
 */
function RequestsForYourRole({ threadId, lastEntryNumber }: { threadId: string; lastEntryNumber: number }) {
  const { t, i18n } = useTranslation();
  const { overview } = useThreadContext();
  const requests = openHostOffers(useHostOfferInbox()).filter(
    (offer) => offer.threadId === threadId && offer.state === "requested",
  );
  // Module C's decision (W-22 slice 4): the role changes hands only with no turn open, and says so.
  const approving = actionDecision(overview.viewer, "approve_hosting");
  const { state, submit } = useSubmission();
  const busy = state.status === "submitting";
  const decide = (offerId: string, action: () => Promise<unknown>) => {
    submit(async () => {
      await action();
      hostOfferDecided(offerId);
      notifyThreadListChanged();
    });
  };
  // Module A's admission of each person asking, served with the request (Sol on 09cfe156d, P2 3): the hand-over would refuse them.
  const handOverRefusal = (request: (typeof requests)[number]) =>
    approving.refusal !== null
      ? refusalText(t, approving.refusal)
      : request.takerRefusal === null
        ? undefined
        : personDecisionReason(t, i18n.resolvedLanguage, request.toDisplayName, request.takerRefusal);
  return requests.map((request) => (
    <HostingRow key={request.offerId}>
      <span className="app-text">{t(hostRoleText(overview, "requestFrom"), { name: request.toDisplayName })}</span>
      <AppButton
        variant="primary"
        size="xs"
        disabled={busy}
        unavailable={handOverRefusal(request)}
        onClick={() => {
          decide(request.offerId, () => approveHostRequest(request.offerId, lastEntryNumber));
        }}
      >
        {t("threads.header.handOver")}
      </AppButton>
      <AppButton
        variant="secondary"
        size="xs"
        disabled={busy}
        onClick={() => {
          decide(request.offerId, () => declineHostOffer(request.offerId));
        }}
      >
        {t("threads.header.decline")}
      </AppButton>
      {state.status === "failed" ? <ErrorNotice error={state.error} compact={true} className="w-full text-xs" /> : null}
    </HostingRow>
  ));
}
