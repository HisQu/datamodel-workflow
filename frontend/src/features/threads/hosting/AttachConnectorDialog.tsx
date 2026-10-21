import { createPortal } from "react-dom";
import { useTranslation } from "react-i18next";
import { attachConnector } from "../../../api/threads/threadHostingApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import ModalShell from "../../../ui/overlays/ModalShell";
import { changeThreadSettings } from "../data/settingsChanges";
import { useThreadContext } from "../page/threadPageContext";
import HostingChoiceForm from "./HostingChoiceForm";
import { settingsWithChoice, type HostingChoice } from "./routeChoices";

interface AttachConnectorDialogProps {
  lastEntryNumber: number;
  onClose: () => void;
}

/**
 * The host makes the Thread live on one of their connectors, with the agent and model it
 * runs (T-3 settings, T-8). The route is a setting, so changing it is a logged change.
 */
export default function AttachConnectorDialog({ lastEntryNumber, onClose }: AttachConnectorDialogProps) {
  const { t } = useTranslation();
  const { threadId, overview } = useThreadContext();
  const { state, submit } = useSubmission();

  const apply = (choice: HostingChoice) => {
    submit(async () => {
      const changed = settingsWithChoice(overview.settings, choice);
      if (changed !== null) {
        await changeThreadSettings(threadId, lastEntryNumber, changed, overview.bindings);
      }
      if (overview.attachedConnector !== choice.connectorId || overview.state !== "live") {
        await attachConnector(threadId, choice.connectorId);
      }
      onClose();
    });
  };

  return createPortal(
    <ModalShell title={t("threads.hosting.attachTitle")} subtitle={t("threads.hosting.attachSubtitle")} onClose={onClose} size="lg">
      <div className="space-y-3">
        {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
        <HostingChoiceForm
          threadId={threadId}
          current={{ route: overview.settings.route, fallbackRoutes: overview.settings.fallback_routes ?? [], permissionProfile: overview.settings.permission_profile, connectorId: overview.attachedConnector, replyTools: overview.settings.reply_tools.dmw, hostPaysServerKeys: overview.settings.host_pays_server_keys ?? false }}
          submitLabel={t("threads.hosting.attach")}
          submitting={state.status === "submitting"}
          onSubmit={apply}
          onCancel={onClose}
        />
      </div>
    </ModalShell>,
    document.body,
  );
}
