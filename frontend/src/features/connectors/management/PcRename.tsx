import { useTranslation } from "react-i18next";
import { renameConnector, type ListedConnector } from "../../../api/connectorsApi";
import AppButton from "../../../ui/buttons/AppButton";
import RenameInPlace from "../../../ui/forms/RenameInPlace";

/** The longest name the server takes, as long as a computer's own name may be. */
const MAXIMUM_NAME_LENGTH = 80;

/**
 * Renaming a PC (F78, W-06): the name its owner gives it, shown everywhere; clearing it goes
 * back to the computer's own name. The server keeps it, so every view and PC agrees.
 */
export default function PcRename({ connector, onRenamed }: { connector: ListedConnector; onRenamed: () => void }) {
  const { t } = useTranslation();
  const rename = async (given: string | null) => {
    await renameConnector(connector.connectorId, given);
  };
  return (
    <RenameInPlace
      name={connector.name}
      label={t("connectors.list.pcName")}
      renameLabel={t("connectors.list.rename")}
      saveLabel={t("connectors.list.saveName")}
      maxLength={MAXIMUM_NAME_LENGTH}
      onKept={onRenamed}
      save={(typed) => rename(typed.trim() === "" ? null : typed.trim())}
      moreActions={(run, saving) =>
        connector.givenName === null ? null : (
          <AppButton
            type="button"
            variant="ghost"
            size="xs"
            disabled={saving}
            onClick={() => {
              run(() => rename(null));
            }}
          >
            {t("connectors.list.useComputerName", { name: connector.device.label })}
          </AppButton>
        )
      }
    />
  );
}
