import { Handle, Position, type NodeProps } from "@xyflow/react";
import { useContext } from "react";
import { useTranslation } from "react-i18next";
import { classNames } from "../../../ui/styles/classNames";
import { HANDLES } from "../graph/flowElements";
import { stepKeyOf } from "../model/workflowGraph";
import { EditCardContext } from "./editCardContext";
import { portHandle, type EditFlowNode } from "./editFlowElements";
import Chip from "../../../ui/feedback/Chip";

/**
 * A card of the graph editor (AU-6, mockup `workflow-editor.html`): kind, title, and its
 * ports. Input slots sit on the top edge (filled when bound), output parts on the bottom
 * edge; drag from a part to a slot to bind. The card's button selects it for the
 * inspector, which offers every action by keyboard too.
 */
export function EditCard({ data }: NodeProps<EditFlowNode>) {
  const { t } = useTranslation();
  const context = useContext(EditCardContext);
  const { node, text, ports, bound, problemCount, selected, changed } = data;
  const key = stepKeyOf(node);
  const inputs = Object.entries(ports?.inputs ?? {});
  const outputs = Object.entries(ports?.outputs ?? {});
  return (
    <div
      className={classNames(
        "app-card app-flow-card relative flex h-full flex-col justify-center px-3 py-2",
        node.band === "input" ? "app-flow-input" : "",
        node.kind !== "step" ? "app-flow-collapsed" : "",
        selected ? "app-flow-selected" : "",
        problemCount > 0 ? "app-flow-problem" : "",
      )}
    >
      <Handle type="target" id={HANDLES.flowIn} position={Position.Left} isConnectable={false} className="app-flow-handle" />
      <Handle type="source" id={HANDLES.flowOut} position={Position.Right} isConnectable={false} className="app-flow-handle" />
      <Handle type="target" id={HANDLES.feedIn} position={Position.Top} isConnectable={false} className="app-flow-handle" />
      <Handle type="source" id={HANDLES.bottomOut} position={Position.Bottom} isConnectable={false} className="app-flow-handle" />
      {inputs.map(([slot, input], index) => (
        <Handle
          key={slot}
          type="target"
          id={portHandle.input(slot)}
          position={Position.Top}
          isConnectable={true}
          className={classNames("app-flow-port", bound.has(slot) ? "app-flow-port-bound" : "")}
          style={{ left: `${String(((index + 1) * 100) / (inputs.length + 1))}%` }}
          title={t("workflows.edit.inputPort", { slot, kinds: input.accepts.join(", ") })}
        />
      ))}
      {outputs.map(([part, kinds], index) => (
        <Handle
          key={part}
          type="source"
          id={portHandle.output(part)}
          position={Position.Bottom}
          isConnectable={true}
          className="app-flow-port"
          style={{ left: `${String(((index + 1) * 100) / (outputs.length + 1))}%` }}
          title={t("workflows.edit.outputPort", { part, kinds: kinds.join(", ") })}
        />
      ))}
      <span className="app-text-muted flex justify-around gap-1 truncate text-[9px]" aria-hidden={true}>
        {inputs.map(([slot]) => <span key={slot} className="truncate font-mono">{slot}</span>)}
      </span>
      <span className="flex items-center gap-2">
        <span className="app-text-muted min-w-0 flex-1 truncate text-[11px]">{text.kind}</span>
        {changed ? <Chip size="compact">{t("workflows.edit.changedChip")}</Chip> : null}
        {problemCount > 0 ? <span className="app-error-text text-[10px] font-semibold">{t("workflows.edit.problemChip", { count: problemCount })}</span> : null}
      </span>
      {key === null || context === null ? (
        <span className="app-title block truncate text-sm font-semibold" title={text.title}>{text.title}</span>
      ) : (
        <button
          type="button"
          className="nodrag app-title block truncate text-left text-sm font-semibold underline-offset-2 hover:underline"
          title={text.title}
          aria-pressed={selected}
          aria-label={t("workflows.edit.selectNamed", { name: text.title })}
          onClick={() => {
            context.select(key);
          }}
        >
          {text.title}
        </button>
      )}
      {text.detail === null ? null : <span className="app-text-muted block truncate text-[11px]">{text.detail}</span>}
      <span className="app-text-muted mt-1 flex justify-around gap-1 truncate text-[9px]" aria-hidden={true}>
        {outputs.map(([part]) => <span key={part} className="truncate font-mono">{part}</span>)}
      </span>
    </div>
  );
}
