import type { TFunction } from "i18next";

/** What a save makes: a copy of an item the project doesn't hold, a new item, or a change of the project's own. */
export type SaveKind = "copy" | "new" | "change";

/**
 * How a form's save panel names what it saves and where (E3 visual review, round 2): its heading
 * and its button say "copy into ‹project›" or "new in ‹project›", as the change set's title does;
 * a change of the project's own item keeps the plain wording, as while the project's name is read.
 */
/** An item's name in its change set's title: "unnamed" until it has one, never an empty name after a colon. */
export function changeSetName(t: TFunction, name: string): string {
  return name.trim() || t("authoring.changeSet.unnamed");
}

export function saveWording(
  t: TFunction,
  kind: SaveKind,
  project: string | undefined,
): { heading?: string; addLabel?: string } {
  if (kind === "change" || project === undefined) return {};
  return kind === "copy"
    ? { heading: t("authoring.changeSet.copyInto", { project }), addLabel: t("authoring.changeSet.addCopy") }
    : { heading: t("authoring.changeSet.newIn", { project }), addLabel: t("authoring.changeSet.addNew") };
}
