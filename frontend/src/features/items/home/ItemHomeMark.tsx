import { useTranslation } from "react-i18next";
import { useProjectName } from "../../../projects/projectContext";
import Chip from "../../../ui/feedback/Chip";
import { useItemHomeText, type ItemHome } from "./itemHome";

interface ItemHomeMarkProps {
  home: ItemHome;
  /** The project the item is shown in: a page names it beside "This project", where no list heading says it. */
  projectId?: string;
}

/** An item's home as one mark, the same in a list's card and on the item's own page. */
export default function ItemHomeMark({ home, projectId }: ItemHomeMarkProps) {
  const { t } = useTranslation();
  const text = useItemHomeText(home);
  const projectName = useProjectName(projectId ?? "");
  return (
    <>
      {/* The DMW basis is the project's inherited part, not a part of its own: the hover says so (P-C). */}
      <Chip size="compact" title={home.kind === "basis" ? t("projects.basis.inheritedHint") : undefined}>
        {text}
      </Chip>
      {home.kind === "project" && projectId !== undefined && projectName !== undefined ? (
        <span className="app-title">{projectName}</span>
      ) : null}
    </>
  );
}
