import { useTranslation } from "react-i18next";
import { renameOwnAccount, type SignedInAccount } from "../../api/accountsApi";
import { useSession } from "../../session/sessionContext";
import RenameInPlace from "../../ui/forms/RenameInPlace";

/**
 * One's own name, renamed where it is shown (F82, #338). The server checks the name as at
 * sign-up and answers with the name it keeps, which the session then shows.
 */
export default function DisplayNameEdit({ account }: { account: SignedInAccount }) {
  const { t } = useTranslation();
  const { accountRenamed } = useSession();
  return (
    <div className="flex flex-wrap items-center gap-2">
      <span className="min-w-0 break-words">{account.displayName}</span>
      <RenameInPlace
        name={account.displayName}
        label={t("profile.displayName")}
        renameLabel={t("profile.rename")}
        saveLabel={t("common.settings.save")}
        save={async (typed) => {
          const renamed = await renameOwnAccount(typed);
          accountRenamed(renamed.userId, renamed.displayName);
        }}
      />
    </div>
  );
}
