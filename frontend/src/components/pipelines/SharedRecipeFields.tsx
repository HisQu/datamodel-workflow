import React, { useState } from "react";
import type { Recipe } from "../../pipeline/types";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS } from "../ui/formStyles";
import JsonField from "./JsonField";

export default function SharedRecipeFields({ recipe, onChange, onValidityChange }: {
  recipe: Recipe; onChange: (recipe: Recipe) => void; onValidityChange: (field: string, valid: boolean) => void;
}) {
  const [blockName, setBlockName] = useState("");
  const [inputName, setInputName] = useState("");
  const [inputType, setInputType] = useState("model");
  const remove = <T,>(values: Record<string, T>, name: string) => Object.fromEntries(Object.entries(values).filter(([key]) => key !== name));
  return <details className="app-card p-4"><summary>Shared blocks and inputs</summary>
    <div className="pipeline-fields">
      {Object.entries(recipe.blocks ?? {}).map(([name, text]) => <label className="pipeline-field" key={name}>
        {`{block.${name}}`}<textarea className={FORM_CONTROL_CLASS} value={text}
          onChange={event => onChange({ ...recipe, blocks: { ...recipe.blocks, [name]: event.target.value } })} />
        <AppButton size="xs" variant="ghost" onClick={() => onChange({ ...recipe, blocks: remove(recipe.blocks ?? {}, name) })}>Remove {name}</AppButton>
      </label>)}
      <div className="pipeline-toolbar"><input className={FORM_CONTROL_CLASS} aria-label="Shared block name" value={blockName}
        onChange={event => setBlockName(event.target.value)} />
        <AppButton size="xs" disabled={!/^[a-z][a-z0-9_]*$/.test(blockName) || Object.hasOwn(recipe.blocks ?? {}, blockName)}
          onClick={() => { onChange({ ...recipe, blocks: { ...recipe.blocks, [blockName]: "" } }); setBlockName(""); }}>Add block</AppButton>
      </div>
      {!!recipe.block_sources?.length && <details><summary>Pinned shared block sources</summary><pre>{JSON.stringify(recipe.block_sources, null, 2)}</pre></details>}
      {Object.entries(recipe.external_inputs ?? {}).map(([name, type]) => <label key={name} className="pipeline-field">external.{name}
        <input className={FORM_CONTROL_CLASS} value={type} aria-label={`Result type ${name}`}
          onChange={event => onChange({ ...recipe, external_inputs: { ...recipe.external_inputs, [name]: event.target.value } })} />
        <AppButton size="xs" variant="ghost" onClick={() => onChange({ ...recipe, external_inputs: remove(recipe.external_inputs ?? {}, name) })}>Remove {name}</AppButton>
      </label>)}
      <div className="pipeline-toolbar">
        <input className={FORM_CONTROL_CLASS} aria-label="Saved-result input name" value={inputName} onChange={event => setInputName(event.target.value)} />
        <input className={FORM_CONTROL_CLASS} aria-label="Saved-result input type" value={inputType} onChange={event => setInputType(event.target.value)} />
        <AppButton size="xs" disabled={!/^[a-z][a-z0-9_]*$/.test(inputName) || !inputType || Object.hasOwn(recipe.external_inputs ?? {}, inputName)}
          onClick={() => { onChange({ ...recipe, external_inputs: { ...recipe.external_inputs, [inputName]: inputType } }); setInputName(""); }}>Add saved-result input</AppButton>
      </div>
      <JsonField label="Exact document materials" value={recipe.materials ?? {}} onChange={materials => onChange({ ...recipe, materials })} onValidityChange={onValidityChange} />
      <JsonField label="Corpus applicability" value={recipe.applicability ?? { corpora: [] }}
        onChange={applicability => onChange({ ...recipe, applicability })} onValidityChange={onValidityChange} />
    </div>
  </details>;
}
