import { useState } from "react";
import { useTranslation } from "react-i18next";
import { chosenProjectPermits, useProjects } from "../../../projects/projectContext";
import AppButton from "../../../ui/buttons/AppButton";
import { notifyReleasesChanged } from "./releaseChanges";
import ReleaseDialog from "./ReleaseDialog";

/** "Release…" at the top right of the Ontology page (K-12, F2), for members who may
 * propose changes. */
export default function ReleaseButton() {
  const { t } = useTranslation();
  const projects = useProjects();
  const [open, setOpen] = useState(false);
  const projectId = projects.selectedProjectId;
  if (projectId === null || !chosenProjectPermits(projects, "propose_change")) return null;
  return (
    <>
      <AppButton variant="primary" size="sm" onClick={() => { setOpen(true); }}>
        {t("data.release.button")}
      </AppButton>
      {open ? <ReleaseDialog projectId={projectId} onClose={() => { setOpen(false); }} onReleased={notifyReleasesChanged} /> : null}
    </>
  );
}
