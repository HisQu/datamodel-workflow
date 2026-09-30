import React, { useState } from "react";
import { useTranslation } from "react-i18next";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_SELECT_CLASS } from "../ui/formStyles";

interface Props {
  ports?: string[];
  followup?: "feedback" | "finish";
  blocks?: string[];
  materials?: string[];
  disabled: boolean;
  label?: string;
  onInsert: (marker: string) => void;
}

/** Marker insertion is an affordance; the saved recipe is checked by server preview. */
export default function RecipeMarkerPalette({ ports = [], followup, blocks = [], materials = [], disabled, label, onInsert }: Props) {
  const { t } = useTranslation();
  const [selected, setSelected] = useState("");
  const [exampleCount, setExampleCount] = useState(1);
  const markers = followup ? [...(followup === "feedback" ? ["{issues}"] : []), ...blocks.map(id => `{block.${id}}`)] :
    ["{intent}", "{sources}", "{guidelines}", "{datamodel.relevant}", "{workflow_context}",
    ...ports.map(port => `{input.${port}}`), ...blocks.map(id => `{block.${id}}`),
    ...materials.map(alias => `{material.${alias}}`)];
  return <div className="threads-actions">
    <select className={FORM_SELECT_CLASS} aria-label={label ?? t("threads.recipeInsertMarker")} value={selected}
      disabled={disabled} onChange={event => setSelected(event.target.value)}>
      <option value="">{t("threads.recipeInsertMarker")}</option>
      {markers.map(marker => <option key={marker} value={marker}>{marker}</option>)}
      {!followup && <><option value="examples.annotation">{t("threads.recipeAnnotationExamples")}</option>
      <option value="examples.datamodel">{t("threads.recipeModelExamples")}</option></>}
    </select>
    {selected.startsWith("examples") && <label>{t("threads.recipeExampleCount")}
      <input className={FORM_CONTROL_CLASS} type="number" min={1} step={1} value={exampleCount}
        disabled={disabled} onChange={event => setExampleCount(Number(event.target.value))} /></label>}
    <AppButton size="xs" disabled={disabled || !selected ||
      (selected.startsWith("examples") && !(Number.isInteger(exampleCount) && exampleCount >= 1))}
      onClick={() => onInsert(selected.startsWith("examples") ? `{${selected}:${exampleCount}}` : selected)}>
      {t("threads.recipeInsert")}</AppButton>
  </div>;
}
