import { useSubmission } from "../../../shared/state/useSubmission";
import { changeThreadSettings, settingsChange } from "../data/settingsChanges";
import { optionOf } from "../hosting/routeChoices";
import { useThreadContext } from "../page/threadPageContext";
import { actionOffer } from "../page/viewerActions";
import { offeredModes, withoutEffort } from "./llmOptions";
import PermissionModeChoice from "./PermissionModeChoice";
import type { RunDefaultRoute } from "./runDefaultRoute";

/**
 * The Run's permission mode in the Run view (connector.md TA-3), under its default "Runs with": one of the Run's
 * settings, which module C lets the host change, as after a hand-off (the new host sees it and may change it). Judged
 * on the PC the default is judged on; shown only for an agent route, whose agent it applies to.
 */
export default function RunPermissionMode({ run }: { run: RunDefaultRoute }) {
  const { overview } = useThreadContext();
  const { state, submit } = useSubmission();
  const { route, read } = run;
  if (route === null || route.kind !== "agent") return null;
  const shown = read.choices.find((choice) => choice.connector.connectorId === read.shownOn);
  return (
    <PermissionModeChoice
      selected={overview.settings.permission_mode ?? "auto_review"}
      // Only the host's PCs answer route options: for anyone else nothing is read, so nothing is judged.
      offered={read.choosing && read.state.status === "loaded" ? offeredModes(optionOf(shown?.listing.options ?? null, withoutEffort(route))) : undefined}
      pc={shown?.connector.name ?? null}
      mayChoose={actionOffer(overview.viewer, "change_settings") !== null}
      onChoose={(kind) => {
        submit(() => changeThreadSettings(overview, settingsChange((settings) => ({ ...settings, permission_mode: kind }))));
      }}
      busy={state.status === "submitting"}
      error={state.status === "failed" ? state.error : null}
    />
  );
}
