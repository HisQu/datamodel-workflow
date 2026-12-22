import { useTranslation } from "react-i18next";
import { requestsWaitingCount, useRequestsWaiting } from "../features/access";
import { openHostOffers, useHostOfferInbox } from "../features/threads";
import Chip from "../ui/feedback/Chip";

/**
 * The top bar's count of what waits for the person to decide, in any project or none (F133): host offers made to
 * them (Q-60) and requests for access they may grant (PRV-180), as the Runs sidebar's cards list them. Its title and
 * its screen-reader text name each kind.
 */
export default function ToDecideBadge() {
  const { t, i18n } = useTranslation();
  const offers = openHostOffers(useHostOfferInbox()).length;
  const requests = requestsWaitingCount(useRequestsWaiting());
  if (offers + requests === 0) return null;
  const said = new Intl.ListFormat(i18n.resolvedLanguage, { type: "conjunction" }).format([
    ...(offers === 0 ? [] : [t("threads.inbox.badge", { count: offers })]),
    ...(requests === 0 ? [] : [t("access.requests.waiting", { count: requests })]),
  ]);
  return (
    <Chip tone="info" size="compact" title={said} className="ml-1.5 font-semibold">
      {offers + requests}
      <span className="sr-only">{said}</span>
    </Chip>
  );
}
