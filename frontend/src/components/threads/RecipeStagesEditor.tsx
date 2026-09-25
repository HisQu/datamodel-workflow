import React, { useRef } from "react";
import { useTranslation } from "react-i18next";
import { RecipeSet, RecipeStage, RecipeStageType } from "../../threads/recipes";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS, FORM_SELECT_CLASS } from "../ui/formStyles";

interface Props { recipe: RecipeSet; types: RecipeStageType[]; busy: boolean;
  onChange: (recipe: RecipeSet) => void; onAdd: (type: RecipeStage["parser"]) => void }

export function validOrder(stages: RecipeStage[]): boolean {
  if (stages[stages.length - 1]?.parser !== "model") return false;
  const earlier = new Set<string>();
  for (const stage of stages) {
    if (Object.values(stage.inputs ?? {}).some(id => !earlier.has(id))) return false;
    earlier.add(stage.id);
  }
  return true;
}

export default function RecipeStagesEditor({ recipe, types, busy, onChange, onAdd }: Props) {
  const { t } = useTranslation();
  const rowIdentity = useRef({ next: 0, keys: new Map<string, number>() });
  const rowKey = (id: string) => {
    if (!rowIdentity.current.keys.has(id)) rowIdentity.current.keys.set(id, ++rowIdentity.current.next);
    return rowIdentity.current.keys.get(id)!;
  };
  const changeStage = (index: number, next: RecipeStage) => onChange({ ...recipe,
    stages: recipe.stages.map((stage, position) => position === index ? next : stage) });
  const renameStage = (index: number, id: string) => {
    const oldId = recipe.stages[index].id;
    if (id !== oldId && recipe.stages.some((stage, position) => position !== index && stage.id === id)) return;
    const key = rowKey(oldId);
    rowIdentity.current.keys.delete(oldId);
    rowIdentity.current.keys.set(id, key);
    onChange({ ...recipe, stages: recipe.stages.map((stage, position) => ({ ...stage,
      id: position === index ? id : stage.id,
      inputs: Object.fromEntries(Object.entries(stage.inputs ?? {}).map(([port, producer]) =>
        [port, producer === oldId ? id : producer])),
    })) });
  };
  const move = (index: number, direction: -1 | 1) => {
    const target = index + direction;
    const stages = [...recipe.stages];
    [stages[index], stages[target]] = [stages[target], stages[index]];
    if (validOrder(stages)) onChange({ ...recipe, stages });
  };
  const remove = (index: number) => {
    const stages = recipe.stages.filter((_, position) => position !== index);
    if (validOrder(stages)) onChange({ ...recipe, stages });
  };
  const bind = (index: number, port: string, producer: string) => {
    const stage = recipe.stages[index];
    const marker = `{input.${port}}`;
    const inputs = { ...(stage.inputs ?? {}) };
    if (producer) inputs[port] = producer;
    else delete inputs[port];
    const messages = producer ? stage.messages.some(message => message.template.includes(marker)) ? stage.messages :
      [...stage.messages, { role: "user" as const, template: marker }] :
      stage.messages.map(message => ({ ...message, template: message.template.replaceAll(marker, "") }))
        .filter(message => message.template.trim());
    changeStage(index, { ...stage, inputs, messages });
  };
  return <div className="threads-recipe-stages">
    {recipe.stages.map((stage, index) => {
      const definition = types.find(item => item.type === stage.parser);
      const canRemove = validOrder(recipe.stages.filter((_, position) => position !== index));
      const canUp = index > 0 && validOrder(recipe.stages.map((item, position) =>
        position === index ? recipe.stages[index - 1] : position === index - 1 ? stage : item));
      const canDown = index < recipe.stages.length - 1 && validOrder(recipe.stages.map((item, position) =>
        position === index ? recipe.stages[index + 1] : position === index + 1 ? stage : item));
      return <details key={rowKey(stage.id)} className="threads-model-detail">
        <summary>{index + 1}. {stage.id} · {t(`threads.recipeStageType.${stage.parser}`)}</summary>
        <div className="threads-actions">
          <AppButton size="xs" disabled={busy || !canUp} onClick={() => move(index, -1)}>{t("threads.recipeMoveUp")}</AppButton>
          <AppButton size="xs" disabled={busy || !canDown} onClick={() => move(index, 1)}>{t("threads.recipeMoveDown")}</AppButton>
          <AppButton size="xs" disabled={busy || !canRemove} onClick={() => remove(index)}>{t("threads.recipeRemoveStage")}</AppButton>
        </div>
        <label className={FORM_LABEL_CLASS} htmlFor={`threads-stage-id-${index}`}>{t("threads.recipeStageId")}</label>
        <input id={`threads-stage-id-${index}`} className={FORM_CONTROL_CLASS} value={stage.id} disabled={busy}
          onChange={event => renameStage(index, event.target.value)} />
        {definition?.inputs.map(port => {
          const producers = recipe.stages.slice(0, index).filter(item =>
            types.find(candidate => candidate.type === item.parser)?.output === port.accepts);
          return <div key={port.name}>
            <label className={FORM_LABEL_CLASS} htmlFor={`threads-stage-${index}-${port.name}`}>
              {t("threads.recipeInput", { name: t(`threads.recipePort.${port.name}`) })}{port.required ? " *" : ""}</label>
            <select id={`threads-stage-${index}-${port.name}`} className={FORM_SELECT_CLASS}
              value={stage.inputs?.[port.name] ?? ""} disabled={busy}
              onChange={event => bind(index, port.name, event.target.value)}>
              <option value="">{t("threads.recipeNoProducer")}</option>
              {producers.map(item => <option key={item.id} value={item.id}>{item.id}</option>)}
            </select>
          </div>;
        })}
        {definition?.tools.length ? <fieldset className="threads-source-selection"><legend>{t("threads.recipeTools")}</legend>
          {definition.tools.map(tool => <label key={tool}><input type="checkbox" checked={(stage.tools ?? []).includes(tool)}
            disabled={busy} onChange={event => changeStage(index, { ...stage,
              tools: event.target.checked ? [...(stage.tools ?? []), tool] : (stage.tools ?? []).filter(value => value !== tool) })} />
            {t(`threads.recipeTool.${tool}`, { defaultValue: tool })}</label>)}
        </fieldset> : null}
        {stage.messages.map((message, messageIndex) => <div key={messageIndex} className="threads-recipe-message">
          <label className={FORM_LABEL_CLASS} htmlFor={`threads-recipe-${index}-${messageIndex}`}>
            {t("threads.recipePromptSection", { role: message.role })}</label>
          <textarea id={`threads-recipe-${index}-${messageIndex}`} className={FORM_CONTROL_CLASS} rows={5}
            value={message.template} disabled={busy}
            onChange={event => changeStage(index, { ...stage, messages: stage.messages.map((part, position) =>
              position === messageIndex ? { ...part, template: event.target.value } : part) })} />
        </div>)}
      </details>;
    })}
    <div className="threads-actions">{types.map(type => <AppButton key={type.type} size="sm" disabled={busy}
      onClick={() => onAdd(type.type)}>{t("threads.recipeAddType", { type: t(`threads.recipeStageType.${type.type}`) })}</AppButton>)}</div>
  </div>;
}
