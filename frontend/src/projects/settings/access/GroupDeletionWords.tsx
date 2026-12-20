import { useTranslation } from "react-i18next";
import { systemGroupName } from "../../../features/access";

/**
 * What deleting one of the project's own groups does: its members lose what it gives; where it is
 * the group new members join, they join the Readers after it, as the server records (walk 6 of
 * 17 Nov: the deletion was silent about that).
 */
export default function GroupDeletionWords({
  groupId,
  newMemberGroup,
}: {
  groupId: string;
  newMemberGroup: string | null;
}) {
  const { t } = useTranslation();
  return (
    <>
      <p>{t("access.deleteExplained")}</p>
      {groupId === newMemberGroup ? (
        <p>{t("access.deleteNewMemberGroup", { readers: systemGroupName(t, "readers") })}</p>
      ) : null}
    </>
  );
}
