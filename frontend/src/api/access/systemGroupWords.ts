import type { TFunction } from "i18next";
import type { SystemGroup } from "./accessModel";

/** One of DMW's own groups in the user's language (PV3-8: Administrators, Curators,
 * Contributors, Readers, Everyone), wherever a screen names it. */
export function systemGroupName(t: TFunction, system: SystemGroup): string {
  return t(`access.systemGroups.${system}`);
}
