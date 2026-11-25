import { useTranslation } from "react-i18next";
import { appPaths } from "../../../../shared/routing/appPaths";
import { WorkspaceLink } from "../../../../shell/workspace";
import AppButton from "../../../../ui/buttons/AppButton";
import { itemIdOf } from "../../../../api/content/processDefinitions";
import { spaced } from "../../../workflows/inputCards/typeWords";
import { editIntent, useHerePath, useNewThread, useThreadPreparation } from "../../prepare";
import { useThreadContext } from "../threadPageContext";
import type { StepRead } from "../currentStep/stepUses";
import type { StepGraphNode } from "../../../workflows/model/workflowGraph";
import { stepPortLabel } from "../../../workflows/model/stepPortLabel";

interface StepReadsProps {
  readonly reads: readonly StepRead[];
  readonly node: StepGraphNode;
  /** The project's bindings artifact, where a role's item is changed; `null` when none was read. */
  readonly bindings: string | null;
  /** Items shown elsewhere as a preview of what the step's prompt reads, by item ID: no second link here (#231). */
  readonly previewed?: ReadonlySet<string>;
}

/**
 * What a step reads from the project (F103): the guideline, the label list, the corpus
 * description, each opening beside the Thread in the split view, so it can be read while the
 * step's result is reviewed (F104). Items the project's bindings choose (PG-5) are changed
 * in the bindings' edit Thread, the one place that choice is made, as the project's decision on
 * a new Thread allows (`useNewThread`).
 */
export default function StepReads({ reads, node, bindings, previewed = new Set() }: StepReadsProps) {
  const { t, i18n } = useTranslation();
  const { overview } = useThreadContext();
  const preparation = useThreadPreparation();
  const here = useHerePath();
  const changing = useNewThread(overview.projectId).decision;
  if (reads.length === 0) return null;
  const bound = reads.filter((read) => read.role !== null);
  const linked = reads.filter((read) => !previewed.has(itemIdOf(read.reference)));
  if (linked.length === 0 && (bound.length === 0 || bindings === null)) return null;
  return (
    <div className="flex flex-wrap items-center gap-x-1.5 gap-y-1 text-xs">
      {linked.length === 0 ? null : <span className="app-text-muted">{t("threads.steps.reads")}</span>}
      {linked.map((read) => {
        const label = stepPortLabel(node, read.slot, "input", t, i18n.resolvedLanguage);
        const slot = label ?? `\`${read.slot}\``;
        return (
          <WorkspaceLink
            key={`${read.slot}:${read.reference}`}
            route={appPaths.item(read.reference)}
            placement="content"
            className="app-link app-link-cue-away underline"
            title={read.role === null ? slot : t("threads.steps.boundBy", { slot, role: spaced(read.role) })}
          >
            {read.name}
          </WorkspaceLink>
        );
      })}
      {bound.length === 0 || bindings === null ? null : (
        <AppButton
          variant="ghost"
          size="xs"
          requires={changing}
          title={t("threads.steps.changeBoundHint", { items: bound.map((read) => read.name).join(", ") })}
          onClick={() => { preparation.prepare(editIntent(overview.projectId, { itemKind: "artifact", name: t("threads.steps.bindingsName"), reference: bindings }, here)); }}
        >
          {t("threads.steps.changeBound")}
        </AppButton>
      )}
    </div>
  );
}
