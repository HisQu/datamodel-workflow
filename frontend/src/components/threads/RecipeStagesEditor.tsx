import React, { useState } from "react";
import { useTranslation } from "react-i18next";
import { RecipeSet, RecipeStage, RecipeStageType } from "../../threads/recipes";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS, FORM_SELECT_CLASS } from "../ui/formStyles";
import WorkflowOverview from "./WorkflowOverview";

interface Props { recipe: RecipeSet; types: RecipeStageType[]; busy: boolean;
  onChange: (recipe: RecipeSet) => void; onAdd: (type: RecipeStage["parser"]) => void }

export function validOrder(stages: RecipeStage[], types: RecipeStageType[] = []): boolean {
  if (!(["model", "cq", "tbox", "abox", "shacl", "verify_abox", "ai_review"] as Array<RecipeStage["parser"]>).includes(
    stages[stages.length - 1]?.parser)) return false;
  const earlier = new Set<string>();
  for (const stage of stages) {
    const definition = types.find(item => item.type === stage.parser);
    if (Object.entries(stage.inputs ?? {}).some(([port, id]) => !earlier.has(id) &&
      !definition?.inputs.find(input => input.name === port)?.external_sources?.some(source => source.id === id))) return false;
    earlier.add(stage.id);
  }
  return true;
}

export default function RecipeStagesEditor({ recipe, types, busy, onChange, onAdd }: Props) {
  const { t } = useTranslation();
  const [selectedId, setSelectedId] = useState(recipe.stages[0]?.id ?? "");
  const [palette, setPalette] = useState("");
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
    if (validOrder(stages, types)) onChange({ ...recipe, stages });
  };
  const remove = () => {
    const stages = recipe.stages.filter((_, position) => position !== index);
    if (validOrder(stages, types)) { setSelectedId(stages[Math.min(index, stages.length - 1)].id); onChange({ ...recipe, stages }); }
  };
  const bind = (port: string, producer: string) => {
    const marker = `{input.${port}}`;
    const inputs = { ...(stage.inputs ?? {}) };
    if (producer) inputs[port] = producer;
    else delete inputs[port];
    const messages = definition?.execution_mode === "deterministic" ? stage.messages :
      producer ? stage.messages.some(message => message.template.includes(marker)) ? stage.messages :
      [...stage.messages, { role: "user" as const, template: marker }] :
      stage.messages.map(message => ({ ...message, template: message.template.replaceAll(marker, "") }))
        .filter(message => message.template.trim());
    changeStage({ ...stage, inputs, messages });
  };
  const addFromPalette = () => {
    if (palette.startsWith("stage:")) onAdd(palette.slice(6) as RecipeStage["parser"]);
    if (palette.startsWith("tool:")) changeStage({ ...stage, tools: [...(stage.tools ?? []), palette.slice(5)] });
    setPalette("");
  };
  const canRemove = validOrder(recipe.stages.filter((_, position) => position !== index), types);
  const canUp = index > 0 && validOrder(recipe.stages.map((item, position) =>
    position === index ? recipe.stages[index - 1] : position === index - 1 ? stage : item), types);
  const canDown = index < recipe.stages.length - 1 && validOrder(recipe.stages.map((item, position) =>
    position === index ? recipe.stages[index + 1] : position === index + 1 ? stage : item), types);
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
        if (!port.required && !producers.length && !port.external_sources?.length && !bound) return null;
        return <div key={port.name}>
          <label className={FORM_LABEL_CLASS} htmlFor={`threads-stage-${port.name}`}>
            {t("threads.recipeInput", { name: t(`threads.recipePort.${port.name}`) })}{port.required ? " *" : ""}</label>
          <select id={`threads-stage-${port.name}`} className={FORM_SELECT_CLASS}
            value={bound} disabled={busy} onChange={event => bind(port.name, event.target.value)}>
            <option value="">{t("threads.recipeNoProducer")}</option>
            {bound && !producers.some(item => item.id === bound) &&
              !port.external_sources?.some(source => source.id === bound) && <option value={bound}>{bound}</option>}
            {producers.map(item => <option key={item.id} value={item.id}>{item.id}</option>)}
            {port.external_sources?.map(source => <option key={source.id} value={source.id}>{source.label}</option>)}
          </select>
        </div>;
      })}
      {definition?.execution_mode !== "deterministic" && (stage.tools ?? []).length > 0 &&
        <div className="threads-actions">{stage.tools?.map(tool =>
        <AppButton key={tool} size="xs" disabled={busy} onClick={() => changeStage({ ...stage,
          tools: (stage.tools ?? []).filter(item => item !== tool) })}>
          {t(`threads.recipeTool.${tool}`, { defaultValue: tool })} ×</AppButton>)}</div>}
      {definition?.execution_mode !== "deterministic" && stage.messages.map((message, messageIndex) => <div key={messageIndex} className="threads-recipe-message">
        <label className={FORM_LABEL_CLASS} htmlFor={`threads-recipe-${messageIndex}`}>
          {t("threads.recipePromptSection", { role: message.role })}</label>
        <textarea id={`threads-recipe-${messageIndex}`} className={FORM_CONTROL_CLASS} rows={5}
          value={message.template} disabled={busy}
          onChange={event => changeStage({ ...stage, messages: stage.messages.map((part, position) =>
            position === messageIndex ? { ...part, template: event.target.value } : part) })} />
      </div>)}
    </section>
  </div>;
}
