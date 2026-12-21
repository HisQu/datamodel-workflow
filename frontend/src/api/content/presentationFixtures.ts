import { literalType, processTerm } from "./processTerms";
import type {
  EditView,
  InspectView,
  PickView,
  PresentationVia,
  ResolvedView,
  TypePresentation,
} from "./typePresentations";

/**
 * Tests only: a type's presentation as module B serves it (ADR-0032 D8; `presentations.py` decides,
 * its tests state the rule). A fixture names the views the server would name for the type.
 */
export function served(
  type: string,
  views: {
    readonly edit?: EditView;
    readonly pick?: PickView;
    readonly inspect?: InspectView;
    /** The class the views were built for, where it is not the type's own. */
    readonly target?: string;
    readonly via?: PresentationVia;
  },
): TypePresentation {
  const resolved = <View extends string>(view: View | undefined): ResolvedView<View> | null =>
    view === undefined ? null : { view, target: views.target ?? type, via: views.via ?? "own", tied: [] };
  return {
    type,
    edit: resolved(views.edit),
    pick: resolved(views.pick),
    inspect: resolved(views.inspect),
  };
}

/** What an agent step runs with is chosen in the LLM picker, as module B serves it. */
export const LLM_ROUTE_PICK: ResolvedView<PickView> = {
  view: "llm_route",
  target: processTerm("LlmRoute"),
  via: "own",
  tied: [],
};

/** DMW's own views of the core types tests use, as module B serves each for its own class
 * (test_presentations.py states each row). */
export const CORE_PRESENTATIONS: readonly TypePresentation[] = [
  served(literalType("boolean"), { edit: "checkbox" }),
  served(literalType("decimal"), { edit: "number" }),
  served(literalType("integer"), { edit: "integer" }),
  served(literalType("string"), { edit: "text" }),
  served(processTerm("ItemVersion"), { pick: "library", inspect: "item" }),
  served(processTerm("ResultReference"), { pick: "result" }),
  served(processTerm("Document"), { inspect: "thread_binding" }),
];
