import type { TFunction } from "i18next";
import type { Decision, RefusalCode, RemedyGroup } from "../../api/access/decisions";
import { systemGroupName } from "../../api/access/systemGroupWords";
import { itemKindText } from "../../api/content/processTermWords";

/**
 * The one wording of every module's refusals (SOT-02, accounts.md GS-8): each code once, in
 * `refusals.<code>`, and a missing permission by the name the access screens give it.
 */

export function refusalText(t: TFunction, refusal: RefusalCode): string {
  return t(`refusals.${refusal}`);
}

/** A grant as module A names it (`propose`, `curate:artifact`), in words: "Propose changes", "Curate Artifacts". */
export function needText(t: TFunction, needs: string): string {
  const [permission = needs, kind] = needs.split(":");
  return kind === undefined ? t(`access.permissions.${permission}`) : t("access.chips.curateOne", { kind: itemKindText(kind, t) });
}

/** A group that gives a missing permission, as the access screens name it: DMW's own in the
 * user's language (walk 4 of 17 Nov), others by their own name. */
export function remedyGroupName(t: TFunction, group: RemedyGroup): string {
  return group.system === null ? group.name : systemGroupName(t, group.system);
}

/** Why a refused action can't be taken, in one line: a missing permission by its name where the remedy names it. */
export function decisionReason(t: TFunction, decision: Decision): string {
  if (decision.refusal === null) return "";
  if (decision.refusal === "missing_permission" && decision.remedy !== null) return t("refusals.blocked.need", { permission: needText(t, decision.remedy.needs) });
  return refusalText(t, decision.refusal);
}
