import { useTranslation } from "react-i18next";
import type { ArtifactContent } from "../../../api/content/authoring/processContentDecoders";
import FindInText from "../../../ui/content/FindInText";
import MarkdownRenderer from "../../../ui/content/MarkdownRenderer";
import {
  annotationSetOf,
  checklistRows,
  editorOf,
  glossaryRows,
  wordingsText,
} from "../../processAuthoring/artifacts/artifactTables";
import AnnotationSetView from "../../annotation/AnnotationSetView";
import { readableJsonText } from "../../../shared/formatting/readableJson";
import SourceView from "../../../ui/content/source/SourceView";
import { modellingIssueOf } from "../../../api/content/workItemsApi";
import IssueFields from "../../processAuthoring/artifacts/IssueFields";
import WorkBoardView from "./WorkBoardView";

const CHECKLIST_COLUMNS = ["id", "requirement", "reference", "part_type", "labels", "xbrl_concept"] as const;

/** An artifact's content as people read it: Markdown rendered, known schemas as tables, an annotation set in the span view, an issue as its fields, a board with its cards, other JSON as stored. */
/** `currentBoard`: the reference of a board shown at its current version, whose cards are the project's now; another version shows its stored declaration. */
export default function ArtifactContentView({
  artifact,
  currentBoard,
}: {
  artifact: ArtifactContent;
  currentBoard: string | null;
}) {
  const { t } = useTranslation();
  const editor = editorOf(artifact.media_type, artifact.schema);
  if (editor === "markdown" && typeof artifact.content === "string") {
    return (
      <FindInText key={artifact.content}>
        <MarkdownRenderer content={artifact.content} className="app-markdown max-h-[75vh] overflow-auto text-sm" />
      </FindInText>
    );
  }
  const glossary = editor === "glossary" ? glossaryRows(artifact.content) : null;
  if (glossary !== null) {
    return (
      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <caption className="app-text-muted text-left">
            {t("authoring.artifactPage.terms", { count: glossary.length })}
          </caption>
          <thead>
            <tr className="app-text-muted text-left">
              <th className="px-1">{t("authoring.artifact.glossary.key")}</th>
              <th className="px-1">{t("authoring.artifact.glossary.label")}</th>
              <th className="px-1">{t("authoring.artifact.glossary.de")}</th>
              <th className="px-1">{t("authoring.artifact.glossary.en")}</th>
              <th className="px-1">{t("authoring.artifact.glossary.note")}</th>
            </tr>
          </thead>
          <tbody>
            {glossary.map((row, index) => (
              <tr key={index} className="align-top">
                <td className="px-1 font-mono">{row.key}</td>
                <td className="px-1 font-mono">{row.label}</td>
                <td className="px-1">{wordingsText(row.de)}</td>
                <td className="px-1">{wordingsText(row.en)}</td>
                <td className="px-1">{row.note}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }
  const annotationSet = editor === "annotations" ? annotationSetOf(artifact.content) : null;
  if (annotationSet !== null) {
    return <AnnotationSetView output={annotationSet} />;
  }
  const issue = editor === "issue" ? modellingIssueOf(artifact.content) : null;
  if (issue !== null) return <IssueFields issue={issue} />;
  const stored = (
    <SourceView label={t("authoring.artifact.json")} language="json" value={readableJsonText(artifact.content)} />
  );
  if (editor === "board" && currentBoard !== null) return <WorkBoardView reference={currentBoard} stored={stored} />;
  const checklist = editor === "checklist" ? checklistRows(artifact.content) : null;
  if (checklist !== null) {
    return (
      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <caption className="app-text-muted text-left">
            {t("authoring.artifactPage.items", { count: checklist.length })}
          </caption>
          <thead>
            <tr className="app-text-muted text-left">
              {CHECKLIST_COLUMNS.map((column) => (
                <th key={column} className="px-1">
                  {t(`authoring.artifact.checklist.columns.${column}`)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {checklist.map((row, index) => (
              <tr key={index} className="align-top">
                <td className="px-1 font-mono">{row.id}</td>
                <td className="px-1">{row.requirement}</td>
                <td className="px-1">{row.reference}</td>
                <td className="px-1">{row.part_type}</td>
                <td className="px-1 font-mono">{wordingsText(row.labels)}</td>
                <td className="px-1 font-mono">{row.xbrl_concept}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }
  return stored;
}
