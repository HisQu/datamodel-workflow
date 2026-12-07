import { useCallback, useMemo } from "react";
import { Trans } from "react-i18next";
import { getExtraction } from "../../../api/knowledgeData/knowledgeDataApi";
import { useLoad } from "../../../shared/loading/useLoad";
import type { InstanceDataSet } from "../../../api/threads/liveMessages";
import { ABoxView, proposedStatements, type UnrecordedInstanceData } from "../../knowledgeData";
import { DocumentVersionName } from "../../sources";
import { ContentVersionName } from "../../versions";
import { useThreadContext } from "../page/threadPageContext";

/**
 * A step's instance data in the Run (knowledge-data.md K-9), in the one instance-data view, the
 * regest (F154), under the document and the data model version it was written against.
 */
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
      <ProposedInstanceData set={output} entry={entry === undefined ? null : `${threadId}#${String(entry)}`} projectId={overview.projectId} stored={entry === undefined ? null : `${entryThread ?? threadId}#${String(entry)}`} />
    </div>
  );
}

/** A set as the instance-data view draws it, asked about as its entry. `stored`: the entry where it is stored (a fork's inherited entry is its parent's); only output D recorded there can be cited by a data model issue, by D's key (J-XD1). */
export function ProposedInstanceData({ set, entry, projectId, stored }: { set: InstanceDataSet; entry: string | null; projectId: string; stored: string | null }) {
  const load = useCallback((signal: AbortSignal) => (stored === null ? Promise.resolve(null) : getExtraction(stored, signal).then((result) => (result.source === stored ? result.source : null), () => null)), [stored]);
  const recorded = useLoad(load).state;
  const recordedAs = recorded.status === "loaded" ? recorded.value : null;
  const subject = useMemo((): UnrecordedInstanceData => ({
    source: entry ?? set.document,
    projectId: entry === null ? undefined : projectId,
    project: projectId,
    document: set.document,
    model: set.model,
    accepted: false,
    instanceStatements: proposedStatements(set),
    recordedAs,
  }), [set, entry, projectId, recordedAs]);
  return <ABoxView extraction={subject} />;
}
