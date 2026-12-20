import type { TFunction } from "i18next";
import type { OfferedPermissionMode, PermissionModeKind } from "../../../api/threads/routeOptions";

export const PERMISSION_MODE_KINDS: readonly PermissionModeKind[] = ["standard", "auto_review", "full_access"];

/**
 * The kinds the Run's agent doesn't offer on its PC, which can't be chosen (connector.md TA-3). None while that isn't
 * known: not read, someone else's PC (`undefined`), a connector too old to apply the choice (`null`), or before a
 * session showed the agent's modes (empty).
 */
export function withheldKinds(
  offered: readonly OfferedPermissionMode[] | null | undefined,
): readonly PermissionModeKind[] {
  if (offered === undefined || offered === null || offered.length === 0) return [];
  return PERMISSION_MODE_KINDS.filter((kind) => !offered.some((mode) => mode.kind === kind));
}

/**
 * Why the Run can't run with the chosen kind on its PC, naming the kinds that can be chosen there, so nobody picks
 * another withheld one; `null` when the agent offers it. The Run page says it under the choice; the start form says
 * it as why Start is not offered.
 */
export function chosenWithheldText(
  t: TFunction,
  language: string | undefined,
  selected: PermissionModeKind,
  offered: readonly OfferedPermissionMode[] | null | undefined,
  pc: string | null,
): string | null {
  const withheld = withheldKinds(offered);
  if (!withheld.includes(selected)) return null;
  const name = (kind: PermissionModeKind) => t(`threads.permissionMode.${kind}`);
  const choosable = PERMISSION_MODE_KINDS.filter((kind) => !withheld.includes(kind)).map(name);
  return t("threads.permissionMode.chosenWithheld", {
    mode: name(selected),
    pc: pc ?? t("threads.permissionMode.thisPc"),
    offered: new Intl.ListFormat(language, { type: "disjunction" }).format(choosable),
  });
}
