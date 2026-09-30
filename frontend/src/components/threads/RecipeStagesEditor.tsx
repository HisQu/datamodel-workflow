import React, { useId, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { recipeMessagesUseBlockMarker, recipeMessagesUseMarker, recipeTemplateUsesMarker, removeRecipeMarker,
  rewriteRecipeMarker, savedInputAliases, RecipeSet, RecipeStage, RecipeStageType } from "../../threads/recipes";
import { briefDocumentRevision, DocumentRef, sameDocumentRef } from "../../types/documentRef";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS, FORM_SELECT_CLASS } from "../ui/formStyles";
import WorkflowOverview from "./WorkflowOverview";
import RecipeMessagesEditor from "./RecipeMessagesEditor";
import RecipeMarkerPalette from "./RecipeMarkerPalette";

interface Props { recipe: RecipeSet; types: RecipeStageType[]; busy: boolean;
  onChange: (recipe: RecipeSet) => void; onAdd: (type: RecipeStage["parser"]) => void }

function usedExternalInputs(stages: RecipeStage[], declared: RecipeSet["external_inputs"]): RecipeSet["external_inputs"] {
  const used = savedInputAliases(stages);
  const inputs = Object.fromEntries(Object.entries(declared ?? {}).filter(([alias]) => used.has(alias)));
  return Object.keys(inputs).length ? inputs : undefined;
}

export function validOrder(stages: RecipeStage[], types: RecipeStageType[] = [],
  externalInputs: RecipeSet["external_inputs"] = {}): boolean {
  if (!(["model", "cq", "tbox", "abox", "shacl", "verify_abox", "ai_review"] as Array<RecipeStage["parser"]>).includes(
    stages[stages.length - 1]?.parser)) return false;
  const earlier = new Set<string>();
  for (const stage of stages) {
    const definition = types.find(item => item.type === stage.parser);
    if (Object.entries(stage.inputs ?? {}).some(([port, id]) => !earlier.has(id) &&
      !definition?.inputs.find(input => input.name === port)?.external_sources?.some(source => source.id === id) &&
      !(id.startsWith("external.") && externalInputs?.[id.slice(9)] ===
        definition?.inputs.find(input => input.name === port)?.accepts))) return false;
    earlier.add(stage.id);
  }
  return true;
}

export default function RecipeStagesEditor({ recipe, types, busy, onChange, onAdd }: Props) {
  const { t } = useTranslation();
  const fieldPrefix = useId();
  const [selectedId, setSelectedId] = useState(recipe.stages[0]?.id ?? "");
  const [palette, setPalette] = useState("");
  const [blockNames, setBlockNames] = useState<Record<string, string>>({});
  const blockTextareas = useRef<Record<string, HTMLTextAreaElement | null>>({});
  const blockCaret = useRef({ id: "", start: 0, end: 0 });
  const index = Math.max(0, recipe.stages.findIndex(stage => stage.id === selectedId));
  const stage = recipe.stages[index];
  const definition = types.find(item => item.type === stage?.parser);
  const changeStage = (next: RecipeStage) => onChange({ ...recipe,
    stages: recipe.stages.map((item, position) => position === index ? next : item) });
  const renameStage = (id: string) => {
    const oldId = stage.id;
    if (id !== oldId && recipe.stages.some((item, position) => position !== index && item.id === id)) return;
    setSelectedId(id);
    onChange({ ...recipe, stages: recipe.stages.map((item, position) => ({ ...item,
      id: position === index ? id : item.id,
      inputs: Object.fromEntries(Object.entries(item.inputs ?? {}).map(([port, producer]) =>
        [port, producer === oldId ? id : producer])),
    })) });
  };
  const move = (direction: -1 | 1) => {
    const target = index + direction;
    const stages = [...recipe.stages];
    [stages[index], stages[target]] = [stages[target], stages[index]];
    if (validOrder(stages, types, recipe.external_inputs)) onChange({ ...recipe, stages });
  };
  const remove = () => {
    const stages = recipe.stages.filter((_, position) => position !== index);
    if (validOrder(stages, types, recipe.external_inputs)) {
      setSelectedId(stages[Math.min(index, stages.length - 1)].id);
      onChange({ ...recipe, stages, external_inputs: usedExternalInputs(stages, recipe.external_inputs) });
    }
  };
  const bind = (port: string, producer: string) => {
    let externalInputs = recipe.external_inputs;
    if (producer === "saved-output") {
      const kind = definition?.inputs.find(input => input.name === port)?.accepts;
      if (!kind) return;
      let alias = `saved_${kind}`;
      let number = 2;
      while (externalInputs?.[alias]) alias = `saved_${kind}_${number++}`;
      externalInputs = { ...externalInputs, [alias]: kind };
      producer = `external.${alias}`;
    }
    const marker = `{input.${port}}`;
    if (!producer && recipeMessagesUseBlockMarker(stage.messages, recipe.blocks, marker)) return;
    const inputs = { ...(stage.inputs ?? {}) };
    if (producer) inputs[port] = producer;
    else delete inputs[port];
    const messages = definition?.execution_mode === "deterministic" ? stage.messages :
      producer ? recipeMessagesUseMarker(stage.messages, recipe.blocks, marker) ? stage.messages :
      [...stage.messages, { role: "user" as const, template: marker }] :
      stage.messages.map(message => ({ ...message, template: removeRecipeMarker(message.template, marker) }))
        .filter(message => message.template.trim());
    const stages = recipe.stages.map((item, position) => position === index ?
      { ...stage, inputs, messages } : item);
    onChange({ ...recipe, stages, external_inputs: usedExternalInputs(stages, externalInputs) });
  };
  const addBlock = () => {
    let number = 1;
    while (recipe.blocks?.[`block_${number}`] !== undefined) number += 1;
    onChange({ ...recipe, blocks: { ...recipe.blocks, [`block_${number}`]: "" } });
  };
  const insertIntoBlock = (marker: string) => {
    const id = recipe.blocks?.[blockCaret.current.id] !== undefined ? blockCaret.current.id :
      Object.keys(recipe.blocks ?? {})[0];
    if (!id) return;
    const body = recipe.blocks?.[id] ?? "";
    const start = Math.min(blockCaret.current.start, body.length);
    const end = Math.min(blockCaret.current.end, body.length);
    onChange({ ...recipe, blocks: { ...recipe.blocks,
      [id]: body.slice(0, start) + marker + body.slice(end) } });
    const position = start + marker.length;
    blockCaret.current = { id, start: position, end: position };
    queueMicrotask(() => { blockTextareas.current[id]?.focus(); blockTextareas.current[id]?.setSelectionRange(position, position); });
  };
  const renameBlock = (oldId: string, nextId: string) => {
    if (!/^[a-z][a-z0-9_]{0,39}$/.test(nextId) ||
      (nextId !== oldId && (Object.hasOwn(recipe.blocks ?? {}, nextId) || Object.hasOwn(recipe.block_sources ?? {}, nextId)))) return;
    const blocks = { ...recipe.blocks };
    const body = blocks[oldId];
    delete blocks[oldId];
    blocks[nextId] = body;
    if (blockCaret.current.id === oldId) blockCaret.current.id = nextId;
    const before = `{block.${oldId}}`;
    const after = `{block.${nextId}}`;
    onChange({ ...recipe, blocks, stages: recipe.stages.map(item => ({ ...item,
      messages: item.messages.map(message => ({ ...message,
        template: rewriteRecipeMarker(message.template, before, after) })),
      feedback: item.feedback?.map(message => ({ ...message,
        template: rewriteRecipeMarker(message.template, before, after) })),
      finish: item.finish?.map(message => ({ ...message,
        template: rewriteRecipeMarker(message.template, before, after) })) })) });
    setBlockNames(previous => { const names = { ...previous }; delete names[oldId]; return names; });
  };
  const addMaterial = (ref: DocumentRef, messageIndex: number, from: number, to: number,
    expected: string, expectedTemplate: string) => {
    const message = stage.messages[messageIndex];
    if (!message || message.template !== expectedTemplate || message.template.slice(from, to) !== expected) return;
    const existing = Object.entries(recipe.materials ?? {}).find(([, item]) => sameDocumentRef(item, ref));
    let alias = existing?.[0];
    if (!alias) {
      let number = 1;
      while (recipe.materials?.[`material_${number}`]) number += 1;
      alias = `material_${number}`;
    }
    const marker = `{material.${alias}}`;
    const messages = stage.messages.map((item, position) => position === messageIndex ? { ...item,
      template: item.template.slice(0, from) + marker + item.template.slice(to) } : item);
    onChange({ ...recipe, materials: { ...recipe.materials, [alias]: ref },
      stages: recipe.stages.map((item, position) => position === index ? { ...item, messages } : item) });
  };
  const addFromPalette = () => {
    if (palette.startsWith("stage:")) onAdd(palette.slice(6) as RecipeStage["parser"]);
    if (palette.startsWith("tool:")) changeStage({ ...stage, tools: [...(stage.tools ?? []), palette.slice(5)] });
    setPalette("");
  };
  const canRemove = validOrder(recipe.stages.filter((_, position) => position !== index), types, recipe.external_inputs);
  const canUp = index > 0 && validOrder(recipe.stages.map((item, position) =>
    position === index ? recipe.stages[index - 1] : position === index - 1 ? stage : item), types, recipe.external_inputs);
  const canDown = index < recipe.stages.length - 1 && validOrder(recipe.stages.map((item, position) =>
    position === index ? recipe.stages[index + 1] : position === index + 1 ? stage : item), types, recipe.external_inputs);
  return <div className="threads-recipe-stages">
    <div className="threads-actions">
      <select className={FORM_SELECT_CLASS} aria-label={t("threads.recipeAddPalette")} value={palette}
        disabled={busy} onChange={event => setPalette(event.target.value)}>
        <option value="">{t("threads.recipeAddPalette")}</option>
        <optgroup label={t("threads.recipeStages")}>{types.map(type =>
          <option key={type.type} value={`stage:${type.type}`}>{t(`threads.recipeStageType.${type.type}`)}</option>)}</optgroup>
        {definition?.tools.length ? <optgroup label={t("threads.recipeTools")}>{definition.tools
          .filter(tool => !(stage.tools ?? []).includes(tool)).map(tool =>
            <option key={tool} value={`tool:${tool}`}>{t(`threads.recipeTool.${tool}`, { defaultValue: tool })}</option>)}
        </optgroup> : null}
      </select>
      <AppButton size="sm" disabled={busy || !palette} onClick={addFromPalette}>{t("threads.recipeAdd")}</AppButton>
    </div>
    <WorkflowOverview recipe={recipe} selectedId={stage.id} onSelect={setSelectedId} types={types} />
    <section aria-label={t("threads.recipeSelectedStep")}>
      <div className="threads-actions">
        <strong>{index + 1}. {t(`threads.recipeStageType.${stage.parser}`)}</strong>
        <AppButton size="xs" disabled={busy || !canUp} onClick={() => move(-1)}>{t("threads.recipeMoveUp")}</AppButton>
        <AppButton size="xs" disabled={busy || !canDown} onClick={() => move(1)}>{t("threads.recipeMoveDown")}</AppButton>
        <AppButton size="xs" disabled={busy || !canRemove} onClick={remove}>{t("threads.recipeRemoveStage")}</AppButton>
      </div>
      {stage.parser === "cq" && !recipe.stages.slice(index + 1).some(item => Object.values(item.inputs ?? {}).includes(stage.id)) &&
        <p className="threads-hint">{t("threads.recipeCqUnbound")}</p>}
      <label className={FORM_LABEL_CLASS} htmlFor="threads-selected-stage-id">{t("threads.recipeStageId")}</label>
      <input id="threads-selected-stage-id" className={FORM_CONTROL_CLASS} value={stage.id} disabled={busy}
        onChange={event => renameStage(event.target.value)} />
      <label className={FORM_LABEL_CLASS}><input type="checkbox" checked={stage.review_after === true} disabled={busy}
        onChange={event => {
          const { review_after: _previous, ...rest } = stage;
          changeStage(event.target.checked ? { ...rest, review_after: true } : rest);
        }} /> {t("threads.recipeReviewAfter")}</label>
      {definition?.execution_mode === "deterministic" && <p className="threads-hint">{t("threads.recipeDeterministicStep")}</p>}
      {definition?.inputs.map(port => {
        const producers = recipe.stages.slice(0, index).filter(item =>
          types.find(candidate => candidate.type === item.parser)?.output === port.accepts);
        const bound = stage.inputs?.[port.name] ?? "";
        const savedAliases = Object.entries(recipe.external_inputs ?? {}).filter(([, kind]) => kind === port.accepts);
        const blockUsesPort = recipeMessagesUseBlockMarker(stage.messages, recipe.blocks, `{input.${port.name}}`);
        if (!port.required && !producers.length && !port.external_sources?.length &&
          !port.saved_artifact && !bound) return null;
        return <div key={port.name}>
          <label className={FORM_LABEL_CLASS} htmlFor={`threads-stage-${port.name}`}>
            {t("threads.recipeInput", { name: t(`threads.recipePort.${port.name}`) })}{port.required ? " *" : ""}</label>
          <select id={`threads-stage-${port.name}`} className={FORM_SELECT_CLASS}
            value={bound} disabled={busy} onChange={event => bind(port.name, event.target.value)}>
            <option value="" disabled={blockUsesPort}>{t("threads.recipeNoProducer")}</option>
            {bound && !producers.some(item => item.id === bound) &&
              !savedAliases.some(([alias]) => `external.${alias}` === bound) &&
              !port.external_sources?.some(source => source.id === bound) && <option value={bound}>{bound}</option>}
            {producers.map(item => <option key={item.id} value={item.id}>{item.id}</option>)}
            {port.external_sources?.map(source => <option key={source.id} value={source.id}>{source.label}</option>)}
            {savedAliases.map(([alias]) => <option key={alias} value={`external.${alias}`}>
              {t("threads.recipeSavedInputAlias", { alias })}</option>)}
            {port.saved_artifact && <option value="saved-output">{t("threads.recipeUseSavedOutput")}</option>}
          </select>
          {blockUsesPort && <p className="threads-hint">{t("threads.recipePortInComponent")}</p>}
        </div>;
      })}
      {definition?.execution_mode !== "deterministic" && (stage.tools ?? []).length > 0 &&
        <div className="threads-actions">{stage.tools?.map(tool =>
        <AppButton key={tool} size="xs" disabled={busy} onClick={() => changeStage({ ...stage,
          tools: (stage.tools ?? []).filter(item => item !== tool) })}>
          {t(`threads.recipeTool.${tool}`, { defaultValue: tool })} ×</AppButton>)}</div>}
      {definition?.execution_mode !== "deterministic" && <RecipeMessagesEditor key={stage.id} messages={stage.messages}
        ports={definition?.inputs.map(port => port.name)}
        blocks={Object.keys({ ...recipe.blocks, ...recipe.block_sources })} materials={Object.keys(recipe.materials ?? {})}
        busy={busy} onChange={messages => changeStage({ ...stage, messages })} onMaterialSelect={addMaterial} />}
      {definition?.execution_mode !== "deterministic" && (["feedback", "finish"] as const).map(kind => <details key={kind}
        aria-label={t(`threads.recipeFollowup.${kind}`)}>
        <summary>{t(`threads.recipeFollowup.${kind}`)}</summary>
        {!stage[kind]?.length && definition?.[`starter_${kind}`]?.length && <AppButton size="xs" disabled={busy}
          onClick={() => changeStage({ ...stage, [kind]: definition[`starter_${kind}`]?.map(message => ({ ...message })) })}>
          {t("threads.recipeUseInstalledFollowup")}</AppButton>}
        <RecipeMessagesEditor messages={stage[kind] ?? []} followup={kind} blocks={Object.keys({ ...recipe.blocks, ...recipe.block_sources })}
          busy={busy} onChange={messages => changeStage({ ...stage, [kind]: messages })} />
      </details>)}
    </section>
    <section aria-label={t("threads.recipeTextComponents")}>
      <div className="threads-actions"><strong>{t("threads.recipeTextComponents")}</strong>
        <AppButton size="xs" disabled={busy} onClick={addBlock}>{t("threads.recipeAddComponent")}</AppButton></div>
      <RecipeMarkerPalette ports={Array.from(new Set(types.flatMap(type => type.inputs.map(port => port.name))))}
        materials={Object.keys(recipe.materials ?? {})} label={t("threads.recipeInsertComponentMarker")}
        disabled={busy || !Object.keys(recipe.blocks ?? {}).length}
        onInsert={insertIntoBlock} />
      {Object.entries(recipe.blocks ?? {}).map(([id, template]) => <div key={id} className="app-card space-y-2 p-3">
        <div className="threads-actions"><label className={FORM_LABEL_CLASS} htmlFor={`${fieldPrefix}-block-name-${id}`}>
          {t("threads.recipeComponentName")}</label>
          <input id={`${fieldPrefix}-block-name-${id}`} className={FORM_CONTROL_CLASS}
            value={blockNames[id] ?? id} disabled={busy}
            onChange={event => setBlockNames(previous => ({ ...previous, [id]: event.target.value }))} />
          <AppButton size="xs" disabled={busy || !blockNames[id] || blockNames[id] === id ||
            !/^[a-z][a-z0-9_]{0,39}$/.test(blockNames[id]) || Object.hasOwn(recipe.blocks ?? {}, blockNames[id]) ||
            Object.hasOwn(recipe.block_sources ?? {}, blockNames[id])}
            onClick={() => renameBlock(id, blockNames[id])}>{t("threads.recipeRenameComponent")}</AppButton>
          <label className={FORM_LABEL_CLASS} htmlFor={`${fieldPrefix}-block-${id}`}>{id}</label>
          <AppButton size="xs" disabled={busy || recipe.stages.some(item =>
            [...item.messages, ...(item.feedback ?? []), ...(item.finish ?? [])].some(message =>
            recipeTemplateUsesMarker(message.template, `{block.${id}}`)))} onClick={() => {
              const blocks = { ...recipe.blocks }; delete blocks[id];
              onChange({ ...recipe, blocks: Object.keys(blocks).length ? blocks : undefined });
            }}>{t("threads.recipeRemoveComponent")}</AppButton></div>
        <textarea id={`${fieldPrefix}-block-${id}`} ref={element => { blockTextareas.current[id] = element; }}
          className={FORM_CONTROL_CLASS} rows={3} value={template} disabled={busy}
          onFocus={event => { blockCaret.current = { id, start: event.currentTarget.selectionStart,
            end: event.currentTarget.selectionEnd }; }}
          onSelect={event => { blockCaret.current = { id, start: event.currentTarget.selectionStart,
            end: event.currentTarget.selectionEnd }; }}
          onChange={event => onChange({ ...recipe, blocks: { ...recipe.blocks, [id]: event.target.value } })} />
      </div>)}
    </section>
    {!!Object.keys(recipe.materials ?? {}).length && <section aria-label={t("threads.recipeMaterials")}>
      <strong>{t("threads.recipeMaterials")}</strong>
      <div className="threads-actions">{Object.entries(recipe.materials ?? {}).map(([alias, ref]) =>
        <span key={alias} className="threads-hint" title={ref.revision}>{alias}: {ref.document_id} · {briefDocumentRevision(ref.revision)}
          <AppButton size="xs" disabled={busy || recipe.stages.some(item =>
            recipeMessagesUseMarker(item.messages, recipe.blocks, `{material.${alias}}`))} onClick={() => {
              const materials = { ...recipe.materials }; delete materials[alias];
              onChange({ ...recipe, materials: Object.keys(materials).length ? materials : undefined });
            }}>{t("threads.recipeRemoveMaterial")}</AppButton></span>)}</div>
      <details><summary>{t("threads.recipeExactMaterials")}</summary><pre>{JSON.stringify(recipe.materials, null, 2)}</pre></details>
    </section>}
  </div>;
}
