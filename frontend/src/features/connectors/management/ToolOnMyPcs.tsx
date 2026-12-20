import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { listConnectors, setSwitchedOffTools, type ListedConnector } from "../../../api/connectorsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import { useSubmission } from "../../../shared/state/useSubmission";
import ToggleSwitch from "../../../ui/forms/ToggleSwitch";
import { isSwitchedOff, withTool } from "./switchedOffTools";

/**
 * Whether a tool runs on each of the reader's own PCs: on by default, switched off there ahead of
 * any Run (Johannes, 14 Dec 13:20: people "opt in and out of tools under their preferences"; a
 * preference, never a prompt). Every version of the tool follows it. Nothing shows without a PC
 * of one's own; a list that can't be read shows nothing either, since the tool page is not where
 * PCs are managed.
 */
export default function ToolOnMyPcs({ itemId, name }: { itemId: string; name: string }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listConnectors(signal), []);
  const { state, reload } = useLoad(load);
  const { state: saving, submit } = useSubmission();
  if (state.status !== "loaded") return null;
  const pcs = state.value.filter((connector) => connector.state === "active" && !connector.hostedByServer);
  if (pcs.length === 0) return null;
  const tool = { itemId, name };
  const change = (connector: ListedConnector, on: boolean) => {
    submit(async () => {
      await setSwitchedOffTools(connector.connectorId, withTool(connector, tool, on));
      reload();
    });
  };
  return (
    <div className="space-y-1">
      <p className="app-text-muted">{t("authoring.toolPage.onMyPcs")}</p>
      <ul className="space-y-1">
        {pcs.map((connector) => (
          <li key={connector.connectorId} className="flex items-center gap-2">
            <ToggleSwitch
              checked={!isSwitchedOff(connector, itemId)}
              disabled={saving.status === "submitting"}
              label={t("authoring.toolPage.runsOn", { tool: name, pc: connector.name })}
              onChange={(on) => {
                change(connector, on);
              }}
            />
            <span className="text-sm">{connector.name}</span>
          </li>
        ))}
      </ul>
      {saving.status === "failed" ? <ErrorNotice error={saving.error} compact /> : null}
    </div>
  );
}
