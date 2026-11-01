import { useTranslation } from "react-i18next";
import ChangeRow from "../../../ui/content/ChangeRow";
import type { ChangeKind } from "../../../ui/styles/changeStyles";
import ItemReferenceName from "../../items/ItemReferenceName";
import type { WorkflowChange } from "../model/workflowChanges";
import { shownValue } from "../../threads/stepPlans/planText";

const KIND: Readonly<Record<WorkflowChange["kind"], ChangeKind>> = {
  stepAdded: "added",
  stepRemoved: "removed",
  stepRepinned: "changed",
  roleChanged: "changed",
  startChanged: "changed",
  stepMoved: "changed",
  bindingAdded: "added",
  bindingRemoved: "removed",
  bindingChanged: "changed",
  exportAdded: "added",
  exportRemoved: "removed",
  exportChanged: "changed",
  textsChanged: "changed",
  defaultAdded: "added",
  defaultChanged: "changed",
  defaultRemoved: "removed",
};

/** A Workflow's changes, one line each: "+ binding gather.annotations ← find.annotations" (AU-6). */
export default function WorkflowChangeList({ changes }: { changes: readonly WorkflowChange[] }) {
  const { t } = useTranslation();
  if (changes.length === 0) {
    return <p className="app-text-muted text-xs">{t("workflows.changes.none")}</p>;
  }
  return (
    <ul className="space-y-0.5 text-xs">
      {changes.map((change, index) => {
        return (
          <ChangeRow key={index} kind={KIND[change.kind]}>
            <ChangeText change={change} />
          </ChangeRow>
        );
      })}
    </ul>
  );
}

function ChangeText({ change }: { change: WorkflowChange }) {
  const { t } = useTranslation();
  switch (change.kind) {
    case "stepAdded":
      return (
        <>
          {t(change.subWorkflow ? "workflows.changes.subWorkflowAdded" : "workflows.changes.stepAdded", { key: change.key, role: t(`workflows.edit.roles.${change.role}`) })} <ItemReferenceName reference={change.reference} />
        </>
      );
    case "stepRemoved":
      return <>{t("workflows.changes.stepRemoved", { key: change.key })}</>;
    case "stepRepinned":
      return (
        <>
          {t("workflows.changes.stepRepinned", { key: change.key })} <ItemReferenceName reference={change.before} /> → <ItemReferenceName reference={change.after} />
        </>
      );
    case "roleChanged":
      return <>{t("workflows.changes.roleChanged", { key: change.key, before: t(`workflows.edit.roles.${change.before}`), after: t(`workflows.edit.roles.${change.after}`) })}</>;
    case "startChanged":
      return <>{t("workflows.changes.startChanged", { key: change.key, before: t(`workflows.edit.starts.${change.before}`), after: t(`workflows.edit.starts.${change.after}`) })}</>;
    case "stepMoved":
      return <>{t("workflows.changes.stepMoved", { key: change.key })}</>;
    case "bindingAdded":
    case "bindingRemoved":
      return <span className="font-mono">{t(`workflows.changes.${change.kind}`, { target: `${change.key}.${change.slot}`, source: `${change.from.from_step}.${change.from.part}` })}</span>;
    case "bindingChanged":
      return <span className="font-mono">{t("workflows.changes.bindingChanged", { target: `${change.key}.${change.slot}`, before: `${change.before.from_step}.${change.before.part}`, after: `${change.after.from_step}.${change.after.part}` })}</span>;
    case "exportAdded":
    case "exportRemoved":
      return <span className="font-mono">{t(`workflows.changes.${change.kind}`, { name: change.name, source: `${change.from.from_step}.${change.from.part}` })}</span>;
    case "exportChanged":
      return <span className="font-mono">{t("workflows.changes.exportChanged", { name: change.name, before: `${change.before.from_step}.${change.before.part}`, after: `${change.after.from_step}.${change.after.part}` })}</span>;
    case "textsChanged":
      return <>{t("workflows.changes.textsChanged")}</>;
    case "defaultAdded":
    case "defaultRemoved":
      return <span className="font-mono">{t(`workflows.changes.${change.kind}`, { target: change.destination, value: shownValue(change.value) })}</span>;
    case "defaultChanged":
      return <span className="font-mono">{t("workflows.changes.defaultChanged", { target: change.destination, before: shownValue(change.before), after: shownValue(change.after) })}</span>;
  }
}
