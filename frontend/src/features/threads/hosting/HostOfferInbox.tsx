import { declineHostOffer } from "../../../api/threads/threadHostingApi";
import type { IncomingHostOffer } from "../../../api/threads/threadDecoders";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import { WorkspaceLink } from "../../../shell/workspace";
import { InboxArrowDownIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import { appPaths } from "../../../shared/routing/appPaths";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { hostOfferDecided, openHostOffers, useHostOfferInbox } from "./incomingHostOffers";
import SidebarInboxCard from "../../../ui/layout/SidebarInboxCard";

/**
 * What waits for the user to decide, at the top of the Threads sidebar (Q-60): host offers
 * made to them, each opening the offer to take it over or decline; and requests for their
 * role (F55), each opening the Thread, whose hosting line hands it over or declines. One about
 * a Run the user can't open has no title, leads nowhere and is declined here. Nothing shows without any.
 */
export default function HostOfferInbox() {
  const { t, i18n } = useTranslation();
  const offers = openHostOffers(useHostOfferInbox());
  if (offers.length === 0) {
    return null;
  }
  return (
    <SidebarInboxCard title={t("threads.inbox.title")} icon={InboxArrowDownIcon}>
      {offers.map((offer) => (
        <li key={offer.offerId} className="text-xs">
          {offer.threadTitle === null ? (
            t(offer.state === "requested" ? "threads.inbox.hostRequestUnopened" : "threads.inbox.hostOfferUnopened", {
              from: offer.state === "requested" ? offer.toDisplayName : offer.fromDisplayName,
            })
          ) : offer.state === "requested" ? (
            <WorkspaceLink route={appPaths.thread(offer.threadId)} className="app-action-link block">
              {t("threads.inbox.hostRequest", { from: offer.toDisplayName, title: offer.threadTitle })}
            </WorkspaceLink>
          ) : (
            <WorkspaceLink
              route={appPaths.threadHostOffer(offer.threadId, offer.offerId)}
              className="app-action-link block"
            >
              {t("threads.inbox.hostOffer", { from: offer.fromDisplayName, title: offer.threadTitle })}
            </WorkspaceLink>
          )}
          <span className="app-text-muted block text-[11px]">
            {t("threads.inbox.expires", { expires: formatDateTime(offer.expiresAt, i18n.resolvedLanguage) })}
          </span>
          {offer.threadTitle === null ? <DeclineInRow offer={offer} /> : null}
        </li>
      ))}
    </SidebarInboxCard>
  );
}

function DeclineInRow({ offer: { offerId } }: { offer: IncomingHostOffer }) {
  const { t } = useTranslation();
  const { state, submit } = useSubmission();
  return (
    <>
      <AppButton
        size="xs"
        className="mt-1"
        disabled={state.status === "submitting"}
        onClick={() => {
          submit(async () => {
            await declineHostOffer(offerId);
            hostOfferDecided(offerId);
          });
        }}
      >
        {t("threads.hostOffer.decline")}
      </AppButton>
      {state.status === "failed" ? <ErrorNotice error={state.error} compact={true} /> : null}
    </>
  );
}
