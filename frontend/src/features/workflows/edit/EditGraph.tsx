import { useMemo } from "react";
import type { InputFill } from "../../../api/content/authoring/processAuthoringApi";
import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import type { ProcessCatalogue } from "../../../api/content/processDefinitions";
import type { StepPlan } from "../../../api/content/stepPlans";
import type { WorkflowGraphDensity } from "../../../api/userPreferencesApi";
import type { CanvasEditing } from "../graph/canvasEditing";
import GraphLegend from "../graph/GraphLegend";
import WorkflowCanvas from "../graph/WorkflowCanvas";
import { placementAxes } from "../model/placementAxes";
import { workflowGraph } from "../model/workflowGraph";
import { definitionOfDraft, type Binding, type WorkflowRole } from "../model/workflowDraft";
import { paletteDrop, type PaletteItem } from "./paletteDrag";

const NO_EXPANSION = new Set<string>();
const NONE_OPEN = new Set<string>();

interface EditGraphProps {
  draft: WorkflowContent;
  /** The base version's reference: the graph's own nodes are named by it. */
  reference: string;
  catalogue: ProcessCatalogue;
  /** How much the cards show: the density of the view the editor sits in (F76). */
  density: WorkflowGraphDensity;
  selectedKey: string | null;
  problemsByKey: ReadonlyMap<string, number>;
  changedKeys: ReadonlySet<string>;
  /** Module B's plans of the draft as it stands, by flat step key; `null` while nothing is known (WD-1+3 D-6). */
  plans: ReadonlyMap<string, StepPlan> | null;
  /** What fills each step's inputs, as module B's check of the draft says; `null` while nothing is known (F102 CP-04). */
  inputFills: ReadonlyMap<string, Readonly<Record<string, InputFill>>> | null;
  onSelect: (key: string) => void;
  onBind: (key: string, slot: string, from: Binding) => void;
  canBind: (key: string, slot: string, from: Binding) => boolean;
  onMove: (key: string, before: string | null) => void;
  onDropItem: (item: PaletteItem, role: WorkflowRole) => void;
}

/**
 * The Workflow draft as an editable graph (AU-6): the read view's canvas, cards and ports
 * (`WorkflowCanvas`), with the editor's gestures and marks. The draft's own level is drawn,
 * every input closed; each card shows every part a later step could bind, `answer` too. Each
 * card marks its axes as the server plans the draft, so a default given here shows at once.
 */
export default function EditGraph({
  draft,
  reference,
  catalogue,
  density,
  selectedKey,
  problemsByKey,
  changedKeys,
  plans,
  inputFills,
  onSelect,
  onBind,
  canBind,
  onMove,
  onDropItem,
}: EditGraphProps) {
  // The editor draws its pipeline left to right: its gestures (move along the row, the drop
  // bands) read a horizontal layout. A vertical editor needs them to follow it first (F59).
  const graph = useMemo(
    () => workflowGraph(definitionOfDraft(draft, reference), catalogue, NO_EXPANSION, { allOutputs: true, inputFills }),
    [draft, reference, catalogue, inputFills],
  );
  const axes = useMemo(() => (plans === null ? undefined : placementAxes(graph, plans)), [graph, plans]);
  const editing = useMemo<CanvasEditing>(
    () => ({
      selectedKey,
      onSelect,
      problemsByKey,
      changedKeys,
      onBind,
      canBind,
      onMove,
      onDrop: (transfer, place) => {
        const dropped = paletteDrop(transfer, place);
        if (dropped !== null) {
          onDropItem(dropped.item, dropped.role);
        }
        return dropped !== null;
      },
    }),
    [selectedKey, onSelect, problemsByKey, changedKeys, onBind, canBind, onMove, onDropItem],
  );
  return (
    <div className="space-y-2">
      {/* The editor draws the same edges as the read view, so it explains them the same way. */}
      <GraphLegend />
      <WorkflowCanvas
        graph={graph}
        catalogue={catalogue}
        run={null}
        className="app-card overflow-hidden"
        sizing="content"
        density={density}
        opened={NONE_OPEN}
        editing={editing}
        axes={axes}
      />
    </div>
  );
}
