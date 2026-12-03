import { useContext, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { DetailLevelContext, type DetailLevel } from "./detailLevel";

/**
 * A card's own "mehr" (Daniel's per-card fold), one for statement and entity cards: at the Essentials it opens this card
 * to the Details, which the page's other levels show anyway. `offered`: whether the card has more than it shows.
 */
export function useCardMore(offered: boolean): { readonly level: DetailLevel; readonly more: boolean; readonly button: ReactNode } {
  const { t } = useTranslation();
  const globalLevel = useContext(DetailLevelContext);
  const [more, setMore] = useState(false);
  const button = globalLevel !== "essentials" || !offered ? null
    : <button type="button" className="app-more-button ml-auto" aria-expanded={more} onClick={() => { setMore(!more); }}>{t("sources.document.regest.more")}</button>;
  return { level: globalLevel === "essentials" && more ? "details" : globalLevel, more, button };
}
