import { useTranslation } from "react-i18next";
import { openHostOffers, useHostOfferInbox } from "./incomingHostOffers";

/** The number of host offers waiting for the user, on the Threads tab (Q-60). */
export default function HostOfferBadge() {
  const { t } = useTranslation();
  const count = openHostOffers(useHostOfferInbox()).length;
  if (count === 0) {
    return null;
  }
  return (
    <span className="app-chip app-chip-info ml-1.5 px-1.5 py-0 text-[10px] font-semibold" title={t("threads.inbox.badge", { count })}>
      {count}
      <span className="sr-only">{t("threads.inbox.badge", { count })}</span>
    </span>
  );
}
