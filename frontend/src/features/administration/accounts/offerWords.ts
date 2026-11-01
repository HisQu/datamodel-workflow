import type { TFunction } from "i18next";
import type { InvitationOffer } from "../../../api/invitationsApi";
import { systemGroupName } from "../../access/model/groupNames";
import { STARTER_GROUP_OF_ROLE } from "../../access/model/starterGroups";

/**
 * What an invitation gives, in one plain line: by whom, the installation's Administrators for
 * an administrator, into which project, and the groups the person joins there: the starter
 * group its role puts them into, then the groups it names (F133, GS-7). The same words where
 * it is listed and where it waits.
 */
export function offerLine(t: TFunction, offer: InvitationOffer): string {
  const starter = offer.projectRole === null ? [] : [systemGroupName(t, STARTER_GROUP_OF_ROLE[offer.projectRole])];
  const groups = [...starter, ...offer.groupNames];
  const parts = [
    offer.invitedBy === "" ? null : t("administration.invitations.by", { name: offer.invitedBy }),
    offer.accountRole === "administrator" ? t("administration.invitations.joins", { groups: systemGroupName(t, "administrators") }) : null,
    offer.projectName === null ? null : t("administration.invitations.into", { project: offer.projectName }),
    groups.length === 0 ? null : t("administration.invitations.joins", { groups: groups.join(", ") }),
  ];
  return parts.filter((part) => part !== null).join(" · ");
}
