import { useTranslation } from "react-i18next";
import EmptyState from "../../ui/feedback/EmptyState";
import StatusMessage from "../../ui/feedback/StatusMessage";
import { NewThreadButton } from "../threads";

/**
 * The Data model page of a project without a data model of its own: no version yet, or none with an ontology
 * module of the project's own, inherited ones aside. No dead end (REV-07): a new Run builds the data model from
 * the documents or imports an existing ontology, and Run preparation offers the Workflows and asks for what they
 * need (the orchestrator, 10 Nov; built provisionally, awaiting acceptance).
 */
export default function NoDataModelYet({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  return (
    <StatusMessage tone="info" title={t("ontologyViewer.empty.title")}>
      <EmptyState action={<NewThreadButton projectId={projectId} />}>{t("ontologyViewer.empty.body")}</EmptyState>
    </StatusMessage>
  );
}
