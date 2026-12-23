import { useTranslation } from "react-i18next";
import type { DocumentQuestion } from "../../../../api/content/documentQuestionsApi";
import { parseContentAddress } from "../../../../shared/references/contentReferences";
import { appPaths } from "../../../../shared/routing/appPaths";
import { WorkspaceLink } from "../../../../shell/workspace";

/**
 * The competency questions connected to the document, beside its text (document-view.md §1): each opens its item, and
 * its example's source opens that version of the document at the part it comes from, or whole.
 */
export default function ConnectedQuestions({ questions }: { questions: readonly DocumentQuestion[] }) {
  const { t } = useTranslation();
  return (
    <ul aria-label={t("sources.document.added.questionsBeside")} className="space-y-1 text-sm">
      {questions.map((item) => {
        const parsed = parseContentAddress(item.source);
        const address = parsed?.document ?? null;
        const part = parsed?.segmentPath ?? null;
        return (
          <li key={item.reference}>
            <WorkspaceLink route={appPaths.item(item.reference)} placement="content" className="app-link">
              {item.question}
            </WorkspaceLink>
            {address === null ? null : (
              <WorkspaceLink
                route={appPaths.sourceDocument(address, part)}
                placement="active"
                className="app-link ml-2 text-xs"
                title={item.source}
              >
                {part === null
                  ? t("sources.document.added.questionFromText")
                  : t("sources.document.added.questionFromPart", { part })}
              </WorkspaceLink>
            )}
          </li>
        );
      })}
    </ul>
  );
}
