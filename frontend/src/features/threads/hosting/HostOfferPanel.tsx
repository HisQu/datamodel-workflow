import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import { acceptHostOffer, declineHostOffer } from "../../../api/threads/threadHostingApi";
import { appPaths } from "../../../shared/routing/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import { changeThreadSettings } from "../data/settingsChanges";
import { useThreadContext } from "../page/threadPageContext";
import { hostOfferDecided } from "./incomingHostOffers";
import HostingChoiceForm from "./HostingChoiceForm";
import { settingsWithChoice, type HostingChoice } from "./routeChoices";

interface HostOfferPanelProps {
  offerId: string;
  lastEntryNumber: number;
}

/**
 * The recipient's side of a host offer (T-9), opened from their inbox (Q-60) or the link the
 * host sent. Taking the role runs the agent on the recipient's PC, so they choose their
 * connector and agent.
 */
export default function HostOfferPanel({ offerId, lastEntryNumber }: HostOfferPanelProps) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { threadId, overview, nameOf, currentUserId } = useThreadContext();
  const [accepting, setAccepting] = useState(false);
  const { state, submit } = useSubmission();
  const leave = () => {
    void navigate(appPaths.thread(threadId), { replace: true });
  };

  if (overview.host === currentUserId) {
    return null;
  }

  const accept = (choice: HostingChoice) => {
    submit(async () => {
      const taken = await acceptHostOffer(offerId, choice.connectorId, lastEntryNumber);
      hostOfferDecided(offerId);
      const changed = settingsWithChoice(taken.settings, choice);
      if (changed !== null) {
        await changeThreadSettings(threadId, taken.lastEntryNumber, changed, taken.bindings);
      }
      leave();
    });
  };

  return (
    <StatusMessage tone="info" title={t("threads.hostOffer.title", { host: nameOf(overview.host) })}>
      <div className="space-y-3">
        <p>{t("threads.hostOffer.explanation")}</p>
        {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
        {accepting ? (
          <HostingChoiceForm
            threadId={threadId}
            current={{ route: overview.settings.route, fallbackRoutes: overview.settings.fallback_routes ?? [], permissionProfile: overview.settings.permission_profile, connectorId: null, replyTools: overview.settings.reply_tools.dmw, hostPaysServerKeys: overview.settings.host_pays_server_keys ?? false }}
            submitLabel={t("threads.hostOffer.accept")}
            submitting={state.status === "submitting"}
            onSubmit={accept}
            onCancel={() => { setAccepting(false); }}
          />
        ) : (
          <div className="flex gap-2">
            <AppButton variant="primary" size="sm" onClick={() => { setAccepting(true); }}>{t("threads.hostOffer.accept")}</AppButton>
            <AppButton
              variant="secondary"
              size="sm"
              disabled={state.status === "submitting"}
              onClick={() => { submit(async () => { await declineHostOffer(offerId); hostOfferDecided(offerId); leave(); }); }}
            >
              {t("threads.hostOffer.decline")}
            </AppButton>
          </div>
        )}
      </div>
    </StatusMessage>
  );
}
