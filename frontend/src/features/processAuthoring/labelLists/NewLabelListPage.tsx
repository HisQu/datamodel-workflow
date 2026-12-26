import { useTranslation } from "react-i18next";
import AuthoringPage from "../AuthoringPage";
import NewItemForm from "../NewItemForm";

export default function NewLabelListPage() {
  const { t } = useTranslation();
  return (
    <AuthoringPage title={t("authoring.labelList.newTitle")} intro={t("authoring.labelList.intro")}>
      {(projectId, options) => <NewItemForm item={{ kind: "label_list" }} projectId={projectId} options={options} />}
    </AuthoringPage>
  );
}
