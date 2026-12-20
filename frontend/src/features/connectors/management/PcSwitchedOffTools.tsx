import { useTranslation } from "react-i18next";
import { setSwitchedOffTools, type ListedConnector } from "../../../api/connectorsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import { withTool } from "./switchedOffTools";

/**
 * The tools a PC's owner switched off there, each with Switch on; nothing while none is (P-C). A
 * tool is switched off on its own page; this is where the PC's owner sees and undoes it (Johannes,
 * 14 Dec 13:20: "select that they opt in and out of tools under their preferences").
 */
export default function PcSwitchedOffTools({
  connector,
  onChanged,
}: {
  connector: ListedConnector;
  onChanged: () => void;
}) {
  const { t } = useTranslation();
  const { state, submit } = useSubmission();
  if (connector.switchedOffTools.length === 0) return null;
  return (
    <div className="space-y-1">
      <p className="app-text-muted">{t("connectors.list.switchedOffTools.label")}</p>
      <ul className="space-y-1">
        {connector.switchedOffTools.map((tool) => (
          <li key={tool.itemId} className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-sm">{tool.name}</span>
            <AppButton
              type="button"
              variant="ghost"
              size="xs"
              disabled={state.status === "submitting"}
              onClick={() => {
                submit(async () => {
                  await setSwitchedOffTools(connector.connectorId, withTool(connector, tool, true));
                  onChanged();
                });
              }}
            >
              {t("connectors.list.switchedOffTools.switchOn")}
            </AppButton>
          </li>
        ))}
      </ul>
      {state.status === "failed" ? <ErrorNotice error={state.error} compact /> : null}
    </div>
  );
}
