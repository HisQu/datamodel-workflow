import { useCallback, type CSSProperties, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { readAuthoredItem } from "../../../api/content/authoring/processAuthoringApi";
import { ITEM_KINDS, type ItemKind } from "../../../api/content/reviewDecoders";
import { useLoad } from "../../../shared/loading/useLoad";
import { appPaths } from "../../../shared/routing/appPaths";
import AppButton from "../../../ui/buttons/AppButton";
import { buttonClassName } from "../../../ui/styles/buttonStyles";
import type { AgentSubject } from "../../processAuthoring/agent/agentSubject";
import { promptSections } from "../context/stepContext";
import type { GraphNode } from "../model/workflowGraph";
import { cardDetails, type DetailContext, type DetailValue } from "./detailLines";
import { useGraphActions } from "./graphActions";
import { ArtifactLinksOf } from "./NodeControls";

/**
 * An open card's settings (P-14; design D14): readable lines in a block of fixed height
 * that scrolls inside, then what the user can do. Nothing changes the process here: Edit…
 * opens the existing form, which proposes a change set for review, and Ask the agent
 * starts the process assistant on the item.
 */
export default function CardDetails({ node, title, context, style }: { node: GraphNode; title: string; context: Omit<DetailContext, "promptSections">; style: CSSProperties }) {
  const { t } = useTranslation();
  const sections = usePromptSections(node.kind === "step" && node.step?.definition.kind === "agent" ? node.step.definition.prompt : null);
  const lines = cardDetails(node, { ...context, promptSections: sections }, t);
  return (
    <div className="app-flow-details nodrag nopan nowheel" style={style}>
      <dl className="app-flow-details-lines">
        {lines.map((line) => (
          <div key={line.key} className="contents">
            <dt>{t(`workflows.details.labels.${line.key}`)}</dt>
            <dd>
              {line.values.length === 1 ? <Value value={line.values[0] ?? { text: "" }} /> : (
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
      </dl>
      <CardActions node={node} title={title} />
    </div>
  );
}

/**
 * Open, Edit… and Ask the agent for an input that opens into a frame: in the frame's
 * header, since its chevron opens it to its steps rather than to its settings.
 */
export function FrameActions({ node, title }: { node: GraphNode; title: string }) {
  const { t } = useTranslation();
  const { askAgent } = useGraphActions();
  const actions = actionsOf(node, title);
  const linkClass = "app-link nodrag nopan relative z-10 text-xs underline";
  return (
    <>
      {askAgent === null || actions.edit === null ? null : (
        <Link to={actions.edit} className={linkClass} aria-label={t("workflows.details.editNamed", { name: title })}>
          {t("workflows.details.edit")}
        </Link>
      )}
      {askAgent === null || actions.ask === null ? null : (
        <button
          type="button"
          className={linkClass}
          aria-label={t("workflows.details.askNamed", { name: title })}
          onClick={() => {
            if (actions.ask !== null) {
              askAgent(actions.ask);
            }
          }}
        >
          {t("authoring.ask.button")}
        </button>
      )}
    </>
  );
}

function Value({ value }: { value: DetailValue }) {
  const text: ReactNode = value.code === true ? <code>{value.text}</code> : value.text;
  return (
    <>
      {value.link === undefined ? text : <Link to={value.link} className="app-link underline">{text}</Link>}
      {value.note === undefined ? null : <span className="app-text-muted"> {value.note}</span>}
    </>
  );
}

/** Open it, edit it through its form, or ask the agent about it. */
function CardActions({ node, title }: { node: GraphNode; title: string }) {
  const { t } = useTranslation();
  const { askAgent } = useGraphActions();
  const actions = actionsOf(node, title);
  // Editing proposes a change set in a project, as asking does.
  const edit = askAgent === null ? null : actions.edit;
  return (
    <div className="app-flow-details-actions">
      <div className="flex flex-wrap items-center gap-1.5">
        {node.kind === "artifact" ? <ArtifactLinksOf node={node} title={title} /> : null}
        {actions.open === null ? null : (
          <Link to={actions.open.address} className={buttonClassName("secondary", "xs")} aria-label={t(actions.open.label, { name: title })}>
            {t(actions.open.text)}
          </Link>
        )}
        {edit === null ? null : (
          <Link to={edit} className={buttonClassName("secondary", "xs")} aria-label={t("workflows.details.editNamed", { name: title })}>
            {t("workflows.details.edit")}
          </Link>
        )}
        {askAgent === null || actions.ask === null ? null : (
          <AppButton
            variant="secondary"
            size="xs"
            aria-label={t("workflows.details.askNamed", { name: title })}
            onClick={() => {
              if (actions.ask !== null) {
                askAgent(actions.ask);
              }
            }}
          >
            {t("authoring.ask.button")}
          </AppButton>
        )}
      </div>
      {edit !== null ? <p className="app-text-muted text-[11px]">{t("workflows.details.editsProposed")}</p> : null}
    </div>
  );
}

interface CardActionTargets {
  readonly open: { readonly address: string; readonly text: string; readonly label: string } | null;
  readonly edit: string | null;
  readonly ask: AgentSubject | null;
}

function actionsOf(node: GraphNode, title: string): CardActionTargets {
  const item = (itemKind: ItemKind, reference: string): AgentSubject => ({ kind: "item", itemKind, name: title, reference });
  const open = (address: string, text = "workflows.details.open") => ({ address, text, label: `${text}Named` });
  switch (node.kind) {
    case "step":
      return {
        open: open(appPaths.item(node.reference), "workflows.details.openStep"),
        edit: node.step === null ? null : appPaths.workflowEditStep(node.inWorkflow, node.stepKey),
        ask: item("step", node.reference),
      };
    case "sub_workflow":
      return { open: open(appPaths.workflow(node.reference)), edit: appPaths.workflowEdit(node.reference), ask: item("workflow", node.reference) };
    case "artifact":
      return { open: open(appPaths.item(node.artifact.reference)), edit: appPaths.itemEdit(node.artifact.reference), ask: item("artifact", node.artifact.reference) };
    case "selection": {
      const named = node.item;
      if (named === null) {
        return { open: null, edit: null, ask: null };
      }
      const kind = ITEM_KINDS.find((candidate) => candidate === named.kind);
      return { open: open(appPaths.item(named.reference)), edit: named.kind === "label_list" ? appPaths.itemEdit(named.reference) : null, ask: kind === undefined ? null : item(kind, named.reference) };
    }
    case "terms":
      return { open: open(appPaths.ontology(), "workflows.details.openOntology"), edit: null, ask: null };
    case "item": {
      const kind = ITEM_KINDS.find((candidate) => candidate === node.item.kind);
      return { open: open(appPaths.item(node.item.reference)), edit: null, ask: kind === undefined ? null : item(kind, node.item.reference) };
    }
  }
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
      count = readAuthoredItem(prompt).then((item) => (item.content?.kind === "prompt" ? promptSections(item.content.definition.text).length : 0));
      count.catch(() => sectionCounts.delete(prompt));
      sectionCounts.set(prompt, count);
    }
    return count;
  }, [prompt]);
  const { state } = useLoad(load);
  return state.status === "loaded" ? state.value : null;
}
