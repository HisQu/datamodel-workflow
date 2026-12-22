import { useState } from "react";
import { useTranslation } from "react-i18next";
import { recordOutputAgain } from "../../../api/knowledgeData/knowledgeDataApi";
import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";
import ErrorNotice from "../../../errors/ErrorNotice";
import { servedProjectDecision, useProjects } from "../../../projects/projectContext";
import { appPaths } from "../../../shared/routing/appPaths";
import { useSubmission } from "../../../shared/state/useSubmission";
import { WorkspaceLink } from "../../../shell/workspace";
import AppButton from "../../../ui/buttons/AppButton";
import { useThreadContext } from "../page/threadPageContext";
import { useUnrecordedOutput } from "./unrecordedOutputs";

/**
 * On the problem entry of a failed recording (knowledge-data.md K-2): record the output as knowledge data again, for
 * whoever may propose changes in the Run's project, as the route asks (`propose_change`; GS-8 says why to anyone else).
 * Shown only while the server lists the output as unrecorded; a recorded one says so once, with its result.
 */
export default function RecordAgain({ problemEntry }: { problemEntry: number }) {
  const { t } = useTranslation();
  const { threadId, overview } = useThreadContext();
  const proposing = servedProjectDecision(useProjects(), overview.projectId, "propose_change") ?? undefined;
  const unrecorded = useUnrecordedOutput(problemEntry);
  const submission = useSubmission();
  const [recorded, setRecorded] = useState<Extraction | null>(null);
  if (recorded !== null) {
    return (
      <span role="status" className="inline-flex flex-wrap items-center gap-x-2">
        <span>{t("threads.events.recordAgain.recorded")}</span>
        <WorkspaceLink
          route={appPaths.extraction(recorded.threadId, recorded.outputEntry)}
          className="app-link underline"
        >
          {t("threads.events.recordAgain.openResult")}
        </WorkspaceLink>
      </span>
    );
  }
  const output = unrecorded?.output ?? null;
  if (unrecorded === null || output === null) return null;
  const submitting = submission.state.status === "submitting";
  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      <AppButton
        size="xs"
        variant="secondary"
        requires={proposing}
        disabled={submitting}
        onClick={() => {
          submission.submit(async () => {
            setRecorded(await recordOutputAgain(threadId, output.outputEntry));
            unrecorded.refresh();
          });
        }}
      >
        {submitting ? t("threads.events.recordAgain.recording") : t("threads.events.recordAgain.action")}
      </AppButton>
      {submission.state.status === "failed" ? <ErrorNotice error={submission.state.error} compact={true} /> : null}
    </span>
  );
}
