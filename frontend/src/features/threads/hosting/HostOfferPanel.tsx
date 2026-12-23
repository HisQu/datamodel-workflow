import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import { declineHostOffer } from "../../../api/threads/threadHostingApi";
import { appPaths } from "../../../shared/routing/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import { refusalText } from "../../../ui/feedback/refusalWords";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import { useThreadContext } from "../page/threadPageContext";
import { actionDecision, lackedRunPermission } from "../page/viewerActions";
import { takeOver, takeOverAutomatically } from "./automaticHosting";
import { hostRoleText } from "./hostRoleWords";
import { hostOfferDecided, useShownHostOffer } from "./incomingHostOffers";
import HostingChoiceForm from "./HostingChoiceForm";
import type { HostingChoice } from "./routeChoices";

interface HostOfferPanelProps {
  offerId: string;
  lastEntryNumber: number;
  /** Opened by the offer's link: deciding leaves its address. From the inbox, the decided offer leaves on its own. */
  leavesAddress: boolean;
}

/**
 * The card of the offer to you that the Run's page shows (OW-09), wherever the Run runs: also on a Run that runs on no
 * DMW Connector, which has no hosting line (the orchestrator's walk 4 on 07cdaf562: Konrad's offer led to a bare Run).
 */
export function ShownHostOffer({ lastEntryNumber }: { lastEntryNumber: number }) {
  const { threadId, addressedHostOffer } = useThreadContext();
  const shown = useShownHostOffer(threadId, addressedHostOffer);
  // From the link, deciding leaves its address; from the inbox, the decided offer leaves it.
  return shown === null ? null : (
    <HostOfferPanel offerId={shown} lastEntryNumber={lastEntryNumber} leavesAddress={shown === addressedHostOffer} />
  );
}

/**
 * Taking over someone else's Thread (T-9; F55): the short confirmation of what that means for
 * everyone in it (`hostRoleText`: on your PC and subscription where its steps run on a DMW Connector). Take over accepts the host's offer
 * on your last-used or only ready connector; when that needs your choice, the hosting form
 * asks. Opened from the hosting line, the inbox (Q-60) or the link the host sent.
 */
export default function HostOfferPanel({ offerId, lastEntryNumber, leavesAddress }: HostOfferPanelProps) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { threadId, overview, nameOf, currentUserId } = useThreadContext();
  const [choosing, setChoosing] = useState(false);
  const { state, submit } = useSubmission();
  const leave = () => {
    if (leavesAddress) void navigate(appPaths.thread(threadId), { replace: true });
  };

  if (overview.host === currentUserId) {
    return null;
  }
  // Module C's decision (W-22 slice 4): accepting makes you its host, which needs permission to propose changes and
  // what the Run's Workflow needs of its host (RunAdmission), and waits for an open turn; both Accepts say why, and a
  // missing need of the Workflow shows locked with module A's remedy, as the start does.
  const accepting = actionDecision(overview.viewer, "accept_hosting");
  const acceptRefused = accepting.refusal === null ? undefined : refusalText(t, accepting.refusal);
  const acceptLocked = lackedRunPermission(accepting, overview.projectId);

  const takeOverNow = () => {
    submit(async () => {
      if (await takeOverAutomatically(offerId, overview, lastEntryNumber)) {
        leave();
      } else {
        setChoosing(true);
      }
    });
  };
  const takeOverWith = (choice: HostingChoice) => {
    submit(async () => {
      await takeOver(offerId, overview, choice);
      leave();
    });
  };

  return (
    <StatusMessage tone="info" title={t(hostRoleText(overview, "offerTitle"), { host: nameOf(overview.host) })}>
      <div className="space-y-3">
        <p>{t(hostRoleText(overview, "offerExplanation"))}</p>
        {/* The Run's permission mode goes with it (TA-3): said here; its new host changes it under "Runs with". */}
        {overview.needs.llm ? (
          <p className="app-help-text text-xs">
            {t("threads.permissionMode.handOff", {
              mode: t(`threads.permissionMode.${overview.settings.permission_mode ?? "auto_review"}`),
            })}
          </p>
        ) : null}
        {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
        {choosing ? (
          <HostingChoiceForm
            threadId={threadId}
            needs={overview.needs}
            current={{
              route: overview.settings.route,
              fallbackRoutes: overview.settings.fallback_routes ?? [],
              permissionProfile: overview.settings.permission_profile,
              connectorId: null,
            }}
            submitLabel={t(hostRoleText(overview, "accept"))}
            submitRefused={acceptRefused}
            submitting={state.status === "submitting"}
            onSubmit={takeOverWith}
            onCancel={() => {
              setChoosing(false);
            }}
          />
        ) : (
          <div className="flex gap-2">
            <AppButton
              variant="primary"
              size="sm"
              disabled={state.status === "submitting"}
              requires={acceptLocked}
              unavailable={acceptLocked === undefined ? acceptRefused : undefined}
              onClick={takeOverNow}
            >
              {t(hostRoleText(overview, "accept"))}
            </AppButton>
            <AppButton
              variant="secondary"
              size="sm"
              disabled={state.status === "submitting"}
              onClick={() => {
                submit(async () => {
                  await declineHostOffer(offerId);
                  hostOfferDecided(offerId);
                  leave();
                });
              }}
            >
              {t("threads.hostOffer.decline")}
            </AppButton>
          </div>
        )}
      </div>
    </StatusMessage>
  );
}
