import { useTranslation } from "react-i18next";
import { useCopyDestination } from "./useCopyDestination";

/**
 * Where a change to an item this project doesn't hold, such as one of the DMW library, is saved
 * (IM-PROJECTS, 24 Nov: DMW items are taken as the start of new ones; audit E3): as this
 * project's own copy, named, the source left as it is. Nothing for the project's own item, or
 * while that is read; the save decides by the same rule (`itemEditAt`).
 */
export default function CopyDestination({ projectId, reference }: { projectId: string; reference: string }) {
  const { t } = useTranslation();
  const project = useCopyDestination(projectId, reference);
  if (project === null) return null;
  return (
    <p className="text-sm" role="note">
      <strong>{t("authoring.edit.copyLead", { project })}</strong> {t("authoring.edit.copyInProject", { project })}
    </p>
  );
}
