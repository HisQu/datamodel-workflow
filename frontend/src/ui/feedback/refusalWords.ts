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
  return kind === undefined
    ? t(`access.permissions.${permission}`)
    : t("access.chips.curateOne", { kind: itemKindText(kind, t) });
}

/** A group that gives a missing permission, as the access screens name it: DMW's own in the
 * user's language (walk 4 of 17 Nov), others by their own name. */
export function remedyGroupName(t: TFunction, group: RemedyGroup): string {
  return group.system === null ? group.name : systemGroupName(t, group.system);
}

/**
 * Why another person may not take an action, with what would open it, in one line: the host reading a request for their
 * role that the hand-over would refuse (Sol on 09cfe156d, P2 3). `BlockedState` says it to the person themselves.
 */
export function personDecisionReason(
  t: TFunction,
  language: string | undefined,
  name: string,
  decision: Decision,
): string {
  const { remedy } = decision;
  if (decision.refusal === null) return "";
  if (decision.refusal !== "missing_permission" || remedy === null) return t("refusals.person.refused", { name });
  const list = (names: readonly string[], type: "conjunction" | "disjunction") =>
    new Intl.ListFormat(language, { type }).format(names);
  return [
    t("refusals.person.need", { name, permission: needText(t, remedy.needs) }),
    remedy.holders.length === 0
      ? null
      : t("refusals.blocked.haveIt", {
          groups: list(
            remedy.holders.map((group) => remedyGroupName(t, group)),
            "conjunction",
          ),
        }),
    remedy.deciders.length === 0
      ? t("refusals.person.administrator")
      : t("refusals.person.canAdd", { count: remedy.deciders.length, names: list(remedy.deciders, "disjunction") }),
  ]
    .filter((line) => line !== null)
    .join(" ");
}

/** Why a refused action can't be taken, in one line: a missing permission by its name where the remedy names it. */
export function decisionReason(t: TFunction, decision: Decision): string {
  if (decision.refusal === null) return "";
  if (decision.refusal === "missing_permission" && decision.remedy !== null)
    return t("refusals.blocked.need", { permission: needText(t, decision.remedy.needs) });
  return refusalText(t, decision.refusal);
}
