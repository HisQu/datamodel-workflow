import { useTranslation } from "react-i18next";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import ModalShell from "../../../ui/overlays/ModalShell";
import { useThreadContext } from "../page/threadPageContext";
import { applyHostingChoice } from "./automaticHosting";
import HostingChoiceForm from "./HostingChoiceForm";
import type { HostingChoice } from "./routeChoices";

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
  // The view's overview, at the number the host saw (T-1).
  const thread = { ...overview, lastEntryNumber };
  const { state, submit } = useSubmission();

  const apply = (choice: HostingChoice) => {
    submit(async () => {
      await applyHostingChoice(thread, choice);
      onClose();
    });
  };

  return (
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
    </ModalShell>
  );
}
