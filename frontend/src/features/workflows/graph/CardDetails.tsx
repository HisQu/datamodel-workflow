import { WorkspaceLink } from "../../../shell/workspace";
import { useCallback, useContext, type CSSProperties, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { readAuthoredItem } from "../../../api/content/authoring/processAuthoringApi";
import { useLoad } from "../../../shared/loading/useLoad";
import { ItemReferenceName } from "../../items";
import { promptSections } from "../context/stepContext";
import type { GraphNode } from "../model/workflowGraph";
import { cardDetails, type DetailContext, type DetailValue } from "./detailLines";
import { ArtifactLinksOf } from "./NodeControls";
import { RunStepDetails } from "./runStepDetails";

/**
 * An open card's settings (P-14; design D14): readable lines in a block of fixed height
 * that scrolls inside, under an artifact's links to what made it. Viewing only (F51): the
 * card's Edit, in its header, opens the edit Thread; the card's title opens what it names.
 */
export default function CardDetails({
  node,
  title,
  context,
  style,
}: {
  node: GraphNode;
  title: string;
  context: Omit<DetailContext, "promptSections">;
  style: CSSProperties;
}) {
  const { t } = useTranslation();
  const sections = usePromptSections(
    node.kind === "step" && node.step?.definition.kind === "agent" ? node.step.definition.prompt : null,
  );
  const lines = cardDetails(node, { ...context, promptSections: sections }, t);
  // On the run graph, the step's own part of its Run (F148).
  const runDetails = useContext(RunStepDetails);
  return (
    <div className="app-flow-details nodrag nopan nowheel" style={style}>
      {node.kind === "artifact" ? (
        <div className="app-flow-details-actions flex flex-wrap items-center gap-1.5">
          <ArtifactLinksOf node={node} title={title} />
        </div>
      ) : null}
      <dl className="app-flow-details-lines">
        {lines.map((line) => (
          <div key={line.key} className="contents">
            <dt>{t(`workflows.details.labels.${line.key}`)}</dt>
            <dd>
              {line.values.length === 1 ? (
                <Value value={line.values[0] ?? { text: "" }} />
              ) : (
                <ul>
                  {line.values.map((value, index) => (
                    <li key={`${value.text}-${String(index)}`}>
                      <Value value={value} />
                    </li>
                  ))}
                </ul>
              )}
            </dd>
          </div>
        ))}
        {/* The Run's lines, in the same list: one area scrolls, so neither is cut at half the card. */}
        {runDetails === null || node.kind !== "step" || node.progressKey === null ? null : runDetails(node.progressKey)}
      </dl>
    </div>
  );
}

function Value({ value }: { value: DetailValue }) {
  const text: ReactNode = value.code === true ? <code>{value.text}</code> : value.text;
  let shown: ReactNode =
    value.link === undefined ? (
      text
    ) : (
      <WorkspaceLink route={value.link} className="app-link underline">
        {text}
      </WorkspaceLink>
    );
  if (value.item !== undefined)
    shown = <ItemReferenceName reference={value.item} showVersion={false} fallback={value.text} />;
  return (
    <>
      {shown}
      {value.note === undefined ? null : <span className="app-text-muted"> {value.note}</span>}
    </>
  );
}

/** Read once per prompt version, when its card first opens. */
const sectionCounts = new Map<string, Promise<number>>();

function usePromptSections(prompt: string | null): number | null {
  const load = useCallback(() => {
    if (prompt === null) {
      return Promise.resolve(null);
    }
    let count = sectionCounts.get(prompt);
    if (count === undefined) {
      // Not tied to one card's lifetime: every card of this prompt shares the read.
      count = readAuthoredItem(prompt).then((item) =>
        item.content?.kind === "prompt" ? promptSections(item.content.definition.text).length : 0,
      );
      count.catch(() => sectionCounts.delete(prompt));
      sectionCounts.set(prompt, count);
    }
    return count;
  }, [prompt]);
  const { state } = useLoad(load);
  return state.status === "loaded" ? state.value : null;
}
