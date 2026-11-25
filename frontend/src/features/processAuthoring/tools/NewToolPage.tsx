import { useTranslation } from "react-i18next";
import AuthoringPage from "../AuthoringPage";
import ToolForm from "./ToolForm";

/** `/workflows/new/tool`: a new tool written by hand, as its file (P-2). */
export default function NewToolPage() {
  const { t } = useTranslation();
  return (
    <AuthoringPage title={t("authoring.tool.newTitle")} intro={t("authoring.tool.intro")}>
      {(projectId) => <ToolForm projectId={projectId} base={null} />}
    </AuthoringPage>
  );
}
