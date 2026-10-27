import { useTranslation } from "react-i18next";
import { gainNewProjectLibraries } from "../../../api/content/workflowsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";

/**
 * "Add the DMW library" beside the reason a project without content has no import
 * Workflow (F16): the project gains the installation's libraries for new projects, as a
 * new project does at its creation, and the form reads its Workflows again.
 */
export default function GainLibrariesButton({ projectId, onGained }: { projectId: string; onGained: () => void }) {
  const { t } = useTranslation();
  const { state, submit } = useSubmission();
  return (
    <>
      <AppButton type="button" variant="secondary" size="sm" disabled={state.status === "submitting"}
        onClick={() => { submit(async () => { await gainNewProjectLibraries(projectId); onGained(); }); }}>
        {t("sources.import.gainLibraries")}
      </AppButton>
      {state.status === "failed" ? <ErrorNotice error={state.error} compact className="basis-full" /> : null}
    </>
  );
}
