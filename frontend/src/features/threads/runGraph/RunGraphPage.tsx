import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { useLocation, useParams } from "react-router";
import type { ThreadOverview } from "../../../api/threads/threadDecoders";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useOpenedProject } from "../../../projects/useOpenedProject";
import { appPaths } from "../../../shared/routing/appPaths";
import { parseCollectionVersionRef } from "../../../shared/references/contentReferences";
import { useTabTitle } from "../../../shell/workspace";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import type { LoadedProcess } from "../../workflows/data/processCatalogue";
import type { ProcessScope } from "../../workflows/data/useProcess";
import { useWorkflowPlans } from "../../workflows/data/useWorkflowPlans";
import ProcessView from "../../workflows/view/ProcessView";
import { useProcessViewChoices } from "../../workflows/view/useProcessViewChoices";
import { useThreadOverview } from "../data/useThreadOverview";
import { useThreadProcess } from "../data/useThreadProcess";
import { useLiveThread } from "../live/threadLiveContext";
import RunGraphHeader from "./RunGraphHeader";

/**
 * `/threads/<id>/graph`: a Run as its Workflow's graph, live (WD-4; Johannes, 30 Oct 11:35),
 * opened beside its Run view. Module C says every step's state and what its latest attempt
 * made (W-22); the graph only shows it. It follows the Workflow the Run follows now, so a
 * switch shows the new Workflow's graph, never the old one with the new states (X09).
 */
export default function RunGraphPage() {
  const { threadId } = useParams();
  const location = useLocation();
  if (threadId === undefined) {
    return <ErrorNotice error={{ kind: "invalidAddress", address: location.pathname }} className="p-4" />;
  }
  return <RunGraph key={threadId} threadId={threadId} />;
}

function RunGraph({ threadId }: { threadId: string }) {
  const { t } = useTranslation();
  const [startAfter, setStartAfter] = useState<number | null>(null);
  const live = useLiveThread(threadId, startAfter);
  const { state: overview, reload } = useThreadOverview(threadId, live);
  // Follow from the overview's last entry: the graph shows the state, not the earlier entries.
  if (startAfter === null && overview.status === "loaded") {
    setStartAfter(overview.value.lastEntryNumber);
  }
  if (overview.status !== "loaded") {
    return <LoadStatus state={overview} loadingLabel={t("threads.page.loading")} loadingClassName="py-10" onRetry={reload} failedClassName="p-4" />;
  }
  return <LoadedRunGraph overview={overview.value} />;
}

function LoadedRunGraph({ overview }: { overview: ThreadOverview }) {
  const { t } = useTranslation();
  useOpenedProject(overview.projectId);
  useTabTitle({ kind: "thread", name: t("threads.runGraph.tabTitle", { title: overview.title }) });
  // The run reads its project items at the Run's bound content version (F103).
  const commit = parseCollectionVersionRef(overview.bindings.content_version)?.commit ?? null;
  const { state: process, reload } = useThreadProcess(overview.workflow, overview.projectId, commit);
  return (
    <div className="space-y-4 py-4">
      <RunGraphHeader overview={overview} workflowName={process.status === "loaded" ? (process.value?.workflow.name ?? null) : null} />
      {overview.workflow === null ? (
        <p className="app-text-muted text-sm">{t("threads.runGraph.noWorkflow")}</p>
      ) : (
        <>
          <LoadStatus state={process} loadingLabel={t("workflows.view.loading")} loadingClassName="py-10" onRetry={reload} />
          {/* The states are of the Workflow C names now: shown only on that Workflow's graph (X09). */}
          {process.status === "loaded" && process.value !== null && process.value.workflow.reference === overview.workflow ? (
            <RunProcessView process={process.value} overview={overview} scope={{ projectId: overview.projectId, commit }} />
          ) : null}
        </>
      )}
    </div>
  );
}

/** The graph of the Workflow the Run follows, with its cards' axes from that Workflow's plans at the Run's scope, as on the Workflow graph (WD-1+3). */
function RunProcessView({ process, overview, scope }: { process: LoadedProcess; overview: ThreadOverview; scope: ProcessScope }) {
  const choices = useProcessViewChoices();
  const plans = useWorkflowPlans(process.workflow.reference, scope);
  const { threadId } = overview;
  // A step's state opens the Run view beside, where its entries are (WD-4).
  const stepLink = useCallback(() => appPaths.thread(threadId), [threadId]);
  return (
    <ProcessView
      process={process}
      plans={plans}
      display={choices.display}
      onDisplayChange={choices.setDisplay}
      density={choices.density}
      onDensityChange={choices.setDensity}
      layout={choices.layout}
      onLayoutChange={choices.setLayout}
      run={overview.detail}
      stepLinkInThread={stepLink}
      canvas="page"
    />
  );
}
