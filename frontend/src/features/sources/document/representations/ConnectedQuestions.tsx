import { useTranslation } from "react-i18next";
import type { DocumentQuestion } from "../../../../api/content/documentQuestionsApi";
import { appPaths } from "../../../../shared/routing/appPaths";
import { WorkspaceLink } from "../../../../shell/workspace";

/**
 * The competency questions connected to the document, beside its text (document-view.md §1): each opens its item, and
 * names the part its example comes from where that is a part, not the whole document.
 */
export default function ConnectedQuestions({ questions }: { questions: readonly DocumentQuestion[] }) {
  const { t } = useTranslation();
  return (
    <ul aria-label={t("sources.document.added.questionsBeside")} className="space-y-1 text-sm">
      {questions.map((item) => {
        const part = item.source.split("#")[1];
        return (
          <li key={item.reference}>
            <WorkspaceLink route={appPaths.item(item.reference)} placement="content" className="app-link">{item.question}</WorkspaceLink>
            {part === undefined ? null : <span className="app-text-muted ml-2 text-xs">{part}</span>}
          </li>
        );
      })}
    </ul>
  );
}
