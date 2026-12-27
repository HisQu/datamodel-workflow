import type { TFunction } from "i18next";
import type { InvitationOffer } from "../../../api/invitationsApi";
import { systemGroupName } from "../model/groupNames";

/**
 * The groups accepting an invitation joins, wherever invitations are listed: the installation's
 * Administrators for an administrator's, which `accountRole` says apart, then those it carries.
 * `carried` names these as the host's list does; by default as the server named them.
 */
export function joinedGroups(
  t: TFunction,
  offer: InvitationOffer,
  carried: readonly string[] = offer.groupNames,
): readonly string[] {
  return [...(offer.accountRole === "administrator" ? [systemGroupName(t, "administrators")] : []), ...carried];
}
