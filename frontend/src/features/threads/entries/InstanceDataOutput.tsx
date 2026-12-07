import { Trans, useTranslation } from "react-i18next";
import type { InstanceDataSet } from "../../../api/threads/liveMessages";
import { ABoxView } from "../../knowledgeData";
import { DocumentVersionName } from "../../sources";
import { ContentVersionName } from "../../versions";
import { useThreadContext } from "../page/threadPageContext";

/**
 * A step's instance data in the Run (knowledge-data.md K-9), in the one instance-data view, the
 * regest (F154), under the document and the data model version it was written against.
 */
/** `entryThread`: the Run the entry is stored in, its parent's for an entry a fork inherited. */
export default function InstanceDataOutput({ output, entry, entryThread }: { output: InstanceDataSet; entry: number | undefined; entryThread: string | undefined }) {
  const { overview, threadId } = useThreadContext();
  return (
    <div className="space-y-2">
      <p className="text-sm">
        <Trans
          i18nKey="threads.output.instanceDataAbout"
          components={{ document: <DocumentVersionName reference={output.document} />, model: <ContentVersionName projectId={overview.projectId} reference={output.model} /> }}
        />
      </p>
      <ProposedInstanceData set={output} entry={entry === undefined ? null : `${entryThread ?? threadId}#${String(entry)}`} projectId={overview.projectId} />
    </div>
  );
}

/**
 * A set not recorded as a result, as the instance-data view draws it: D serves it by the entry that holds it, which a
 * question about it names. A set no entry holds has nothing to serve it by.
 */
export function ProposedInstanceData({ set, entry, projectId }: { set: InstanceDataSet; entry: string | null; projectId: string }) {
  const { t } = useTranslation();
  if (entry === null) return <p>{t("data.abox.sourceUnavailable")}</p>;
  return <ABoxView subject={{ project: projectId, document: set.document, sources: [entry], accepted: false, askInProject: projectId }} />;
}
