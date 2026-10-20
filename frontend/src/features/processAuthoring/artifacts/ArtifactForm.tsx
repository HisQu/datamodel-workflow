import { useCallback, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { readAuthoredItem } from "../../../api/content/authoring/processAuthoringApi";
import type { ArtifactContent } from "../../../api/content/authoring/processContentDecoders";
import { useLoad } from "../../../shared/loading/useLoad";
import { newItemId } from "../../../shared/references/itemIds";
import AppButton from "../../../ui/buttons/AppButton";
import { FORM_COMPACT_CONTROL_CLASS, FORM_OPTION_ROW_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import type { CommitBuilder } from "../../changeSets/changeSetChoice";
import AskTheAgentDialog from "../agent/AskTheAgentDialog";
import AddToChangeSet from "../draft/AddToChangeSet";
import { itemsOfKind, type AuthoringOptions } from "../draft/authoringOptions";
import DefinitionPanel from "../draft/DefinitionPanel";
import FieldProblems from "../draft/FieldProblems";
import { itemEditAt, type ItemTarget } from "../draft/itemEdits";
import { useDefinitionCheck } from "../draft/useDefinitionCheck";
import UnsavedDraftGuard from "../draft/UnsavedDraftGuard";
import SimilarItemsPanel from "../similar/SimilarItemsPanel";
import MarkdownField from "../shared/MarkdownField";
import FormSection from "../steps/FormSection";
import { CHECKLIST_SCHEMA, checklistContent, checklistHints, checklistRows, editorOf, GLOSSARY_SCHEMA, glossaryContent, glossaryHints, glossaryRows, MARKDOWN_SCHEMA } from "./artifactTables";
import ChecklistTable from "./ChecklistTable";
import GlossaryTable from "./GlossaryTable";
import JsonContentEditor from "./JsonContentEditor";
import RowHints from "./RowHints";
import { CONTROL_ROW_CLASS, CONTROL_ROW_TEXT_CLASS } from "../shared/authoringStyles";

export interface ArtifactBase {
  readonly reference: string;
  readonly itemId: string;
  readonly content: ArtifactContent;
}

const NEW_ARTIFACT: ArtifactContent = { kind: "artifact", name: "", media_type: "application/json", schema: GLOSSARY_SCHEMA, derived_from: [], content: { terms: [] } };

/** The empty content of a schema's editor. */
function emptyContent(mediaType: ArtifactContent["media_type"], schema: string): unknown {
  switch (editorOf(mediaType, schema)) {
    case "markdown":
      return "";
    case "glossary":
      return { terms: [] };
    case "checklist":
      return { items: [] };
    case "json":
      return {};
  }
}

/**
 * The artifact form (AU-5, mockup `new-artifact.html`): name, media type, schema, and an
 * editor for the content by schema. Made by hand, so `derived_from` stays as it was; the
 * server sets it for artifacts a step proposes.
 */
export default function ArtifactForm({ projectId, options, base }: { projectId: string; options: AuthoringOptions; base: ArtifactBase | null }) {
  const { t } = useTranslation();
  const [artifact, setArtifact] = useState<ArtifactContent>(() => base?.content ?? NEW_ARTIFACT);
  const [target] = useState<ItemTarget>(() => ({ itemId: base?.itemId ?? newItemId(), base: base?.reference ?? null }));
  const [saved, setSaved] = useState(false);
  const [asking, setAsking] = useState(false);
  const labelLists = itemsOfKind(options, "label_list");
  const [labelList, setLabelList] = useState(labelLists[0]?.reference ?? "");
  const loadLabels = useCallback((signal: AbortSignal) => (labelList === "" ? Promise.resolve(null) : readAuthoredItem(labelList, signal)), [labelList]);
  const labels = useLoad(loadLabels).state;
  const labelKeys = labels.status === "loaded" && labels.value?.content?.kind === "label_list" ? labels.value.content.definition.labels.map((label) => label.key) : null;

  const check = useDefinitionCheck(projectId, artifact, base === null ? null : target.itemId);
  const editor = editorOf(artifact.media_type, artifact.schema);
  const changed = !saved && (base === null ? artifact.name !== "" : JSON.stringify(base.content) !== JSON.stringify(artifact));
  const glossary = editor === "glossary" ? glossaryRows(artifact.content) : null;
  const checklist = editor === "checklist" ? checklistRows(artifact.content) : null;
  const hints = useMemo(() => (glossary !== null ? glossaryHints(glossary, labelKeys) : checklist !== null ? checklistHints(checklist, labelKeys) : []), [glossary, checklist, labelKeys]);
  const commits = useCallback((): readonly CommitBuilder[] => [async (head) => [await itemEditAt(projectId, head, target, artifact)]], [projectId, target, artifact]);

  const setSchema = (mediaType: ArtifactContent["media_type"], schema: string) => {
    setArtifact({ ...artifact, media_type: mediaType, schema, content: editorOf(mediaType, schema) === editor ? artifact.content : emptyContent(mediaType, schema) });
  };

  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
      <div className="space-y-4">
        <div className="flex justify-end">
          <AppButton variant="ghost" size="sm" onClick={() => { setAsking(true); }}>{t("authoring.artifact.withAgent")}</AppButton>
        </div>
        <FormSection title={t("authoring.artifact.about")}>
          <label className="block space-y-1 text-sm">
            <span className="app-label">{t("authoring.artifact.name")}</span>
            <input className={FORM_COMPACT_CONTROL_CLASS} value={artifact.name} maxLength={200} onChange={(event) => { setArtifact({ ...artifact, name: event.target.value }); }} />
          </label>
          <FieldProblems check={check} path="name" />
          <div className="flex flex-wrap items-center gap-4 text-sm" role="radiogroup" aria-label={t("authoring.artifact.mediaType")}>
            <span className="app-label">{t("authoring.artifact.mediaType")}</span>
            <label className={FORM_OPTION_ROW_CLASS}>
              <input type="radio" disabled={base !== null} checked={artifact.media_type === "application/json"} onChange={() => { setSchema("application/json", GLOSSARY_SCHEMA); }} />
              JSON
            </label>
            <label className={FORM_OPTION_ROW_CLASS}>
              <input type="radio" disabled={base !== null} checked={artifact.media_type === "text/markdown"} onChange={() => { setSchema("text/markdown", MARKDOWN_SCHEMA); }} />
              Markdown
            </label>
          </div>
          {artifact.media_type === "application/json" ? (
            <SchemaChoice schema={artifact.schema} locked={base !== null} onChange={(schema) => { setSchema("application/json", schema); }} />
          ) : null}
          <FieldProblems check={check} path="schema" />
          <p className="app-help-text text-xs">{t(`authoring.artifact.editorHints.${editor}`)}</p>
        </FormSection>
        <FormSection title={t("authoring.artifact.content")}>
          {glossary !== null || checklist !== null ? (
            <label className={CONTROL_ROW_CLASS}>
              {t("authoring.artifact.labelsFrom")}
              <select className={`${FORM_SELECT_CLASS} w-auto`} value={labelList} onChange={(event) => { setLabelList(event.target.value); }}>
                <option value="">{t("authoring.artifact.noLabelList")}</option>
                {labelLists.map((list) => <option key={list.reference} value={list.reference}>{list.name}</option>)}
              </select>
            </label>
          ) : null}
          {editor === "markdown" ? (
            <MarkdownField label={t("authoring.artifact.content")} value={typeof artifact.content === "string" ? artifact.content : ""} rows={16} onChange={(content) => { setArtifact({ ...artifact, content }); }} />
          ) : null}
          {glossary !== null ? <GlossaryTable rows={glossary} labelKeys={labelKeys} onChange={(rows) => { setArtifact({ ...artifact, content: glossaryContent(rows) }); }} /> : null}
          {checklist !== null ? <ChecklistTable rows={checklist} onChange={(rows) => { setArtifact({ ...artifact, content: checklistContent(rows) }); }} /> : null}
          {editor === "json" || (editor === "glossary" && glossary === null) || (editor === "checklist" && checklist === null) ? (
            <JsonContentEditor value={artifact.content} onChange={(content) => { setArtifact({ ...artifact, content }); }} />
          ) : null}
          <RowHints hints={hints} />
          <FieldProblems check={check} path="content" />
        </FormSection>
      </div>
      <div className="space-y-4">
        <SimilarItemsPanel projectId={projectId} kind="artifact" name={artifact.name} excludeItemId={base?.itemId} />
        <DefinitionPanel content={artifact} base={base?.content ?? null} check={check} />
        <AddToChangeSet
          projectId={projectId}
          defaultTitle={t(base === null ? "authoring.artifact.addTitle" : "authoring.artifact.editTitle", { name: artifact.name.trim() || t("authoring.artifact.unnamed") })}
          commits={commits}
          blockedBy={artifact.name.trim() === "" ? t("authoring.artifact.blockedName") : null}
          onAdded={() => { setSaved(true); }}
          notice={<p className="app-help-text text-xs">{t(base === null ? "authoring.artifact.newNotice" : "authoring.artifact.versionNotice")}</p>}
        />
      </div>
      {asking ? <AskTheAgentDialog projectId={projectId} subject={base === null ? { kind: "draft", itemKind: "artifact", name: artifact.name, draft: artifact } : { kind: "item", itemKind: "artifact", name: artifact.name, reference: base.reference }} onClose={() => { setAsking(false); }} /> : null}
      <UnsavedDraftGuard changed={changed} />
    </div>
  );
}

const KNOWN_SCHEMAS = [GLOSSARY_SCHEMA, CHECKLIST_SCHEMA] as const;

function SchemaChoice({ schema, locked, onChange }: { schema: string; locked: boolean; onChange: (schema: string) => void }) {
  const { t } = useTranslation();
  const known = KNOWN_SCHEMAS.some((candidate) => candidate === schema);
  return (
    <div className={CONTROL_ROW_TEXT_CLASS}>
      <label className="flex items-center gap-2">
        <span className="app-label">{t("authoring.artifact.schema")}</span>
        <select className={`${FORM_SELECT_CLASS} w-auto`} disabled={locked} value={known ? schema : ""} onChange={(event) => { onChange(event.target.value === "" ? "" : event.target.value); }}>
          {KNOWN_SCHEMAS.map((candidate) => <option key={candidate} value={candidate}>{candidate}</option>)}
          <option value="">{t("authoring.artifact.otherSchema")}</option>
        </select>
      </label>
      {known ? null : (
        <input className={`${FORM_COMPACT_CONTROL_CLASS} w-56 font-mono`} disabled={locked} aria-label={t("authoring.artifact.schemaName")} placeholder="my-schema/1" value={schema} onChange={(event) => { onChange(event.target.value); }} />
      )}
    </div>
  );
}
