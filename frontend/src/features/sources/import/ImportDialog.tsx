import { useState } from "react";
import { useTranslation } from "react-i18next";
import { chosenProjectPermits, useProjects } from "../../../projects/projectContext";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import SegmentedControl from "../../../ui/navigation/SegmentedControl";
import ModalShell from "../../../ui/overlays/ModalShell";
import CloudImportForm from "./CloudImportForm";
import LocalImportForm from "./LocalImportForm";

type ImportKind = "local" | "cloud";

/**
 * The one way in for documents (F4, web-app.md WA-9): Lokal (a file or folder from this PC)
 * or Cloud (a Git repository). Lokal needs `propose_change`; Cloud connects a source and so
 * needs `manage_curators`, as the server does.
 */
export default function ImportDialog({ onClose, onImported }: { onClose: () => void; onImported: () => void }) {
  const { t } = useTranslation();
  const projects = useProjects();
  const mayImport = chosenProjectPermits(projects, "propose_change");
  const mayConnect = chosenProjectPermits(projects, "manage_curators");
  const [kind, setKind] = useState<ImportKind>("local");
  const projectId = projects.selectedProjectId;

  return (
    <ModalShell title={t("sources.import.title")} subtitle={t("sources.import.intro")} onClose={onClose} size="2xl">
      {projectId === null || !mayImport ? (
        <StatusMessage tone="info">{t("sources.import.notPermitted")}</StatusMessage>
      ) : (
        <div className="space-y-5">
          <SegmentedControl<ImportKind>
            label={t("sources.import.kind")}
            size="regular"
            options={[
              { key: "local", label: t("sources.import.kinds.local"), title: t("sources.import.kindHints.local") },
              { key: "cloud", label: t("sources.import.kinds.cloud"), title: mayConnect ? t("sources.import.kindHints.cloud") : t("sources.import.cloudNotPermitted"), disabled: !mayConnect },
            ]}
            selected={kind}
            onSelect={setKind}
          />
          {kind === "local" ? (
            <LocalImportForm key={projectId} projectId={projectId} onImported={onImported} />
          ) : (
            <CloudImportForm key={projectId} projectId={projectId} onImported={onImported} />
          )}
        </div>
      )}
    </ModalShell>
  );
}
