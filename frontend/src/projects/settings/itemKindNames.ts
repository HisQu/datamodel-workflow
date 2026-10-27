import type { TFunction } from "i18next";

/** The translated name of an item kind; never its internal key (accounts.md ST-3). */
export function itemKindName(t: TFunction, itemKind: string): string {
  return t(`reviews.kinds.${itemKind}`, { defaultValue: t("projects.settings.otherKind") });
}
