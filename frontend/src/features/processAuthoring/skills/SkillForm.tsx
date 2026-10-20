import { useCallback, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { newItemId } from "../../../shared/references/itemIds";
import AppButton from "../../../ui/buttons/AppButton";
import { FORM_COMPACT_CONTROL_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import type { CommitBuilder } from "../../changeSets/changeSetChoice";
import AskTheAgentDialog from "../agent/AskTheAgentDialog";
import AddToChangeSet from "../draft/AddToChangeSet";
import { itemsOfKind, listedItem, type AuthoringOptions } from "../draft/authoringOptions";
import DefinitionPanel from "../draft/DefinitionPanel";
import FieldProblems from "../draft/FieldProblems";
import { itemEditAt } from "../draft/itemEdits";
import { useDefinitionCheck } from "../draft/useDefinitionCheck";
import UnsavedDraftGuard from "../draft/UnsavedDraftGuard";
import SimilarItemsPanel from "../similar/SimilarItemsPanel";
import { CONTROL_ROW_CLASS } from "../shared/authoringStyles";
import MarkdownField from "../shared/MarkdownField";
import FormSection from "../steps/FormSection";
import { bundledFileRow, MAXIMUM_BUNDLED_FILES, MAXIMUM_DESCRIPTION_LENGTH, MAXIMUM_SKILL_NAME_LENGTH, NEW_SKILL, skillContent, skillDraftProblems, type BundledFileRow, type SkillDraft } from "./skillDraft";

/**
 * The form for a new skill (processes.md P-4, Johannes 2026-10-19: "not only create
 * workflows but also skills"): name, description, the SKILL.md body, and files bundled
 * from reviewed tools and artifacts. It is saved into a change set like a step or an
 * artifact; curators of skills review its text before agents can use it.
 */
export default function SkillForm({ projectId, options }: { projectId: string; options: AuthoringOptions }) {
  const { t } = useTranslation();
  const [draft, setDraft] = useState<SkillDraft>(NEW_SKILL);
  const [itemId] = useState(newItemId);
  const [saved, setSaved] = useState(false);
  const [asking, setAsking] = useState(false);
  const content = useMemo(() => skillContent(draft), [draft]);
  const check = useDefinitionCheck(projectId, content, null);
  const problems = skillDraftProblems(draft);
  const commits = useCallback((): readonly CommitBuilder[] => [async (head) => [await itemEditAt(projectId, head, { itemId, base: null }, content)]], [projectId, itemId, content]);
  const setFiles = (files: readonly BundledFileRow[]) => { setDraft({ ...draft, files }); };

  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
      <div className="space-y-4">
        <div className="flex justify-end">
          <AppButton variant="ghost" size="sm" onClick={() => { setAsking(true); }}>{t("authoring.skill.withAgent")}</AppButton>
        </div>
        <FormSection title={t("authoring.skill.about")}>
          <label className="block space-y-1 text-sm">
            <span className="app-label">{t("authoring.skill.name")}</span>
            <input className={`${FORM_COMPACT_CONTROL_CLASS} font-mono`} value={draft.name} maxLength={MAXIMUM_SKILL_NAME_LENGTH} placeholder="report-navigation" onChange={(event) => { setDraft({ ...draft, name: event.target.value.trim().toLowerCase() }); }} />
            <span className="app-help-text text-xs">{t("authoring.skill.nameHelp")}</span>
          </label>
          <FieldProblems check={check} path="name" />
          <label className="block space-y-1 text-sm">
            <span className="app-label">{t("authoring.skill.description")}</span>
            <input className={FORM_COMPACT_CONTROL_CLASS} value={draft.description} maxLength={MAXIMUM_DESCRIPTION_LENGTH} onChange={(event) => { setDraft({ ...draft, description: event.target.value.replace(/[\r\n]+/g, " ") }); }} />
            <span className="app-help-text text-xs">{t("authoring.skill.descriptionHelp")}</span>
          </label>
          <FieldProblems check={check} path="description" />
        </FormSection>
        <FormSection title={t("authoring.skill.body")}>
          <p className="app-help-text text-xs">{t("authoring.skill.bodyHelp")}</p>
          <MarkdownField label={t("authoring.skill.body")} value={draft.body} rows={18} onChange={(body) => { setDraft({ ...draft, body }); }} />
          <FieldProblems check={check} path="body" />
        </FormSection>
        <FormSection title={t("authoring.skill.files")}>
          <BundledFiles rows={draft.files} options={options} onChange={setFiles} />
          <FieldProblems check={check} path="files" />
        </FormSection>
      </div>
      <div className="space-y-4">
        <SimilarItemsPanel projectId={projectId} kind="skill" name={draft.name} description={draft.description} />
        <DefinitionPanel content={content} base={null} check={check} />
        <AddToChangeSet
          projectId={projectId}
          defaultTitle={t("authoring.skill.addTitle", { name: draft.name || t("authoring.skill.unnamed") })}
          commits={commits}
          blockedBy={problems[0] === undefined ? null : t(`authoring.skill.problems.${problems[0]}`)}
          onAdded={() => { setSaved(true); }}
          notice={<p className="app-help-text text-xs">{t("authoring.skill.newNotice")}</p>}
        />
      </div>
      {asking ? <AskTheAgentDialog projectId={projectId} subject={{ kind: "draft", itemKind: "skill", name: draft.name, draft: content }} onClose={() => { setAsking(false); }} /> : null}
      <UnsavedDraftGuard changed={!saved && JSON.stringify(draft) !== JSON.stringify(NEW_SKILL)} />
    </div>
  );
}

/** Files the skill bundles: each a reviewed tool version or an artifact, at a path the agent reads. */
function BundledFiles({ rows, options, onChange }: { rows: readonly BundledFileRow[]; options: AuthoringOptions; onChange: (rows: readonly BundledFileRow[]) => void }) {
  const { t } = useTranslation();
  const bundled = new Set(rows.map((row) => row.item));
  const candidates = [...itemsOfKind(options, "tool"), ...itemsOfKind(options, "artifact")].filter((item) => !bundled.has(item.reference) && !bundled.has(item.itemId));
  const [chosen, setChosen] = useState("");
  return (
    <div className="space-y-2">
      <p className="app-help-text text-xs">{t("authoring.skill.filesHelp")}</p>
      {rows.length === 0 ? <p className="app-text-muted text-xs">{t("authoring.skill.noFiles")}</p> : null}
      <ul className="space-y-1">
        {rows.map((row, index) => (
          <li key={`${row.source}:${row.item}`} className={CONTROL_ROW_CLASS}>
            <input
              className={`${FORM_COMPACT_CONTROL_CLASS} w-72 font-mono`}
              aria-label={t("authoring.skill.filePath", { position: index + 1 })}
              value={row.path}
              onChange={(event) => { onChange(rows.map((candidate, at) => (at === index ? { ...candidate, path: event.target.value.trim() } : candidate))); }}
            />
            <span>{t(`authoring.skill.source.${row.source}`)}: {listedItem(options, row.item)?.name ?? row.item}</span>
            <AppButton variant="ghost" size="xs" aria-label={t("authoring.skill.removeFile", { position: index + 1 })} onClick={() => { onChange(rows.filter((_, at) => at !== index)); }}>
              {t("authoring.skill.remove")}
            </AppButton>
          </li>
        ))}
      </ul>
      {rows.length < MAXIMUM_BUNDLED_FILES && candidates.length > 0 ? (
        <div className={CONTROL_ROW_CLASS}>
          <select className={`${FORM_SELECT_CLASS} w-auto`} aria-label={t("authoring.skill.addFile")} value={chosen} onChange={(event) => { setChosen(event.target.value); }}>
            <option value="">{t("authoring.skill.chooseItem")}</option>
            {candidates.map((item) => <option key={item.reference} value={item.reference}>{t(`authoring.skill.source.${item.kind === "tool" ? "tool" : "artifact"}`)}: {item.name}</option>)}
          </select>
          <AppButton
            variant="secondary"
            size="xs"
            disabled={chosen === ""}
            onClick={() => {
              const item = candidates.find((candidate) => candidate.reference === chosen);
              if (item !== undefined) onChange([...rows, bundledFileRow(item)]);
              setChosen("");
            }}
          >
            {t("authoring.skill.addFile")}
          </AppButton>
        </div>
      ) : null}
    </div>
  );
}
