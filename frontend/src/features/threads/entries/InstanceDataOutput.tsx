import { useCallback, useEffect, useRef } from "react";
import { Trans, useTranslation } from "react-i18next";
import { entryResultKey, getExtraction } from "../../../api/knowledgeData/knowledgeDataApi";
import { useLoad } from "../../../shared/loading/useLoad";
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
export default function InstanceDataOutput({
  output,
  entry,
  entryThread,
}: {
  output: InstanceDataSet;
  entry: number | undefined;
  entryThread: string | undefined;
}) {
  const { overview, threadId } = useThreadContext();
  // Only output D recorded can be cited by a data model issue, by D's key (J-XD1). D may record it after the output is
  // shown, so it is asked again as the Run grows (`lastEntryNumber`, as other Run reads are), until it is recorded.
  const stored = entry === undefined ? null : entryResultKey(entryThread ?? threadId, entry);
  const load = useCallback(
    (signal: AbortSignal) =>
      stored === null
        ? Promise.resolve(null)
        : getExtraction(stored, signal).then(
            (result) => (result.source === stored ? stored : null),
            () => null,
          ),
    [stored],
  );
  const { state, refresh } = useLoad(load);
  const recordedAs = state.status === "loaded" ? state.value : null;
  const askedAt = useRef(overview.lastEntryNumber);
  useEffect(() => {
    if (recordedAs !== null || askedAt.current === overview.lastEntryNumber) return;
    askedAt.current = overview.lastEntryNumber;
    refresh();
  }, [recordedAs, refresh, overview.lastEntryNumber]);
  return (
    <div className="space-y-2">
      <p className="text-sm">
        <Trans
          i18nKey="threads.output.instanceDataAbout"
          components={{
            document: <DocumentVersionName reference={output.document} />,
            model: <ContentVersionName projectId={overview.projectId} reference={output.model} />,
          }}
        />
      </p>
      <ProposedInstanceData set={output} entry={stored} projectId={overview.projectId} recordedAs={recordedAs} />
    </div>
  );
}

/**
 * A set not recorded as a result, as the instance-data view draws it: D serves it by the entry that holds it, which a
 * question about it names. A set no entry holds has nothing to serve it by. `recordedAs`: D's key where D recorded this
 * very set, which a data model issue cites (J-XD1).
 */
export function ProposedInstanceData({
  set,
  entry,
  projectId,
  recordedAs,
}: {
  set: InstanceDataSet;
  entry: string | null;
  projectId: string;
  recordedAs: string | null;
}) {
  const { t } = useTranslation();
  if (entry === null) return <p>{t("data.abox.sourceUnavailable")}</p>;
  return (
    <ABoxView
      subject={{
        project: projectId,
        document: set.document,
        sources: [entry],
        accepted: false,
        askInProject: projectId,
        recordedAs,
      }}
    />
  );
}
