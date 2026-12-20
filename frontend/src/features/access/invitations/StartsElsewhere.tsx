import { useTranslation } from "react-i18next";
import type { ListedGroup } from "../../../api/access/accessModel";
import { FORM_HELP_TEXT_CLASS } from "../../../ui/styles/formStyles";
import type { GroupNamer } from "../model/groupNames";
import { defaultGroupForNewMembers } from "../model/newMembers";

/**
 * Why a newcomer starts at another group than the one asked for (walk 5 of 17 Nov: the fallback
 * was silent): the viewer may not give `asked`, the project's new-member group or the group a
 * link is made from, so Add people and a new join link start at the least powerful group
 * `offered`. One line; nothing where `asked` is offered or nothing is.
 */
export default function StartsElsewhere({
  asked,
  offered,
  namer,
}: {
  asked: string | undefined;
  offered: readonly ListedGroup[];
  namer: GroupNamer;
}) {
  const { t } = useTranslation();
  const start = defaultGroupForNewMembers(offered, asked);
  if (asked === undefined || start === undefined || start.groupId === asked) return null;
  return (
    <p className={FORM_HELP_TEXT_CLASS}>
      {t("access.newMembers.startsElsewhere", { group: namer.name(asked), start: namer.name(start.groupId) })}
    </p>
  );
}
