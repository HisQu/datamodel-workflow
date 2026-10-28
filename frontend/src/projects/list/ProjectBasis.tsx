import { LockClosedIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import type { ProjectSummary } from "../../api/projectsApi";
import Chip from "../../ui/feedback/Chip";

/**
 * A project's place relative to the DMW basis on the projects overview: the core itself is
 * marked as protected basis tooling (F62); every other project inherits the basis (ADR-0037
 * D2: pinned at creation, never unpinned; a newer version arrives as a reviewed change set,
 * the project's own items extend it; F63). The pinned version, and swapping it or adding
 * another basis, belong here once the project carries its basis as data (F73).
 */
export default function ProjectBasis({ project }: { project: ProjectSummary }) {
  const { t } = useTranslation();
  return project.installationOwned ? (
    <Chip tone="warning" className="shrink-0 font-normal" title={t("projects.basis.coreHint")} icon={<LockClosedIcon className="h-3 w-3" aria-hidden="true" />}>
      {t("projects.basis.core")}
    </Chip>
  ) : (
    <Chip className="shrink-0 font-normal" title={t("projects.basis.inheritedHint")}>
      {t("projects.basis.inherited")}
    </Chip>
  );
}
