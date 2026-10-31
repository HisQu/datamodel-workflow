import type { TFunction } from "i18next";
import type { InvitationOffer } from "../../../api/invitationsApi";

/** What an invitation gives, in one plain line: by whom, administrator rights, into which
 * project and role, and the groups the person joins (F133). The same words where it is listed
 * and where it waits. */
export function offerLine(t: TFunction, offer: InvitationOffer): string {
  const parts = [
    offer.invitedBy === "" ? null : t("administration.invitations.by", { name: offer.invitedBy }),
    offer.accountRole === "administrator" ? t("administration.invitations.administrator") : null,
    offer.projectName === null || offer.projectRole === null
      ? null
      : t("administration.invitations.into", { project: offer.projectName, role: t(`permissionHistory.roles.${offer.projectRole}`) }),
    offer.groupNames.length === 0 ? null : t("administration.invitations.joins", { groups: offer.groupNames.join(", ") }),
  ];
  return parts.filter((part) => part !== null).join(" · ");
}
