import { useTranslation } from "react-i18next";
import Chip from "../ui/feedback/Chip";
import { useToDecide } from "./toDecide";

/**
 * The top bar's count of what waits for the person to decide, in any project or none (F133): host offers made to
 * them (Q-60) and requests for access they may grant (PRV-180), as the Runs sidebar's cards list them. Its title and
 * its screen-reader text name each kind; the bare number is for the eye only.
 */
export default function ToDecideBadge() {
  const { t, i18n } = useTranslation();
  const { offers, requests } = useToDecide();
  if (offers + requests === 0) return null;
  const said = new Intl.ListFormat(i18n.resolvedLanguage, { type: "conjunction" }).format([
    ...(offers === 0 ? [] : [t("threads.inbox.badge", { count: offers })]),
    ...(requests === 0 ? [] : [t("access.requests.waiting", { count: requests })]),
  ]);
  return (
    <Chip tone="info" size="compact" title={said} className="ml-1.5 font-semibold">
      <span aria-hidden="true">{offers + requests}</span>
      <span className="sr-only">{said}</span>
    </Chip>
  );
}
