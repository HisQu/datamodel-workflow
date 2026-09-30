import React, { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import ExpandableSection from "../ui/ExpandableSection";
import RecipeWorkspace, { RecipeWorkspaceProps } from "./RecipeWorkspace";

type Props = Omit<RecipeWorkspaceProps, "active" | "renderSection"> &
  Required<Pick<RecipeWorkspaceProps, "onChoiceChange" | "onPendingChange">>;

/** Thread presentation stays lazy; recipe revisions and edits have one owner. */
export default function RecipeControl(props: Props) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  useEffect(() => setOpen(false), [props.task, props.ownerId, props.threadId, props.projectId, props.branch]);
  return <RecipeWorkspace {...props} active={open}
    renderSection={({ status, children }) => <ExpandableSection title={t("threads.recipeTitle")}
      expanded={open} onToggle={() => setOpen(value => !value)} headerActions={status}>
      {children}
    </ExpandableSection>} />;
}
