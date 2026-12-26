import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router";
import AuthoringPage from "../AuthoringPage";
import NewItemForm from "../NewItemForm";
import { draftOfQuery } from "./overrideDrafts";

/**
 * `/workflows/new/capability-overrides`: a new capability overrides item (CAP-4). The go-live
 * dialog opens it with the capability it could not find already filled in.
 */
export default function NewCapabilityOverridesPage() {
  const { t } = useTranslation();
  const [searchParams] = useSearchParams();
  const [initial] = useState(() => draftOfQuery(searchParams));
  return (
    <AuthoringPage title={t("authoring.capabilities.newTitle")} intro={t("authoring.capabilities.intro")}>
      {(projectId, options) => (
        <NewItemForm item={{ kind: "capability_overrides", initial }} projectId={projectId} options={options} />
      )}
    </AuthoringPage>
  );
}
