import React, { useState } from "react";
import { useTranslation } from "react-i18next";
import { DatamodelDraft, ModelRdfCorrection, selectedModelStage } from "../../threads/types";
import { threadErrorMessage } from "../../threads/api";
import TtlMonacoEditor from "../ontology/TtlMonacoEditor";
import AppButton from "../ui/AppButton";

interface Props {
  content: DatamodelDraft;
  busy: boolean;
  onSave: (rdf: ModelRdfCorrection) => Promise<boolean>;
}

export default function ModelDraftEditor({ content, busy, onSave }: Props) {
  const { t } = useTranslation();
  const model = selectedModelStage(content)?.proposal;
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [rdf, setRdf] = useState<ModelRdfCorrection>({ tbox: "", abox: "", shapes: "" });
  if (content.kind !== "datamodel" || typeof model?.tbox !== "string" ||
      typeof model.abox !== "string" || typeof model.shapes !== "string") return null;
  const original = { tbox: model.tbox, abox: model.abox, shapes: model.shapes };
  const changed = rdf.tbox !== original.tbox || rdf.abox !== original.abox || rdf.shapes !== original.shapes;
  const locked = busy || saving;
  const start = () => { setRdf(original); setError(null); setEditing(true); };
  const save = async () => {
    if (locked || !changed) return;
    setSaving(true);
    try {
      if (await onSave(rdf)) { setError(null); setEditing(false); }
    } catch (failure) {
      setError(threadErrorMessage(failure) || t("threads.modelRdfSaveFailed"));
    } finally {
      setSaving(false);
    }
  };
  return <div className="threads-model-correction">
    {!editing ? <div className="threads-actions">
      <AppButton type="button" onClick={start} disabled={busy}>{t("threads.editModelRdf")}</AppButton>
    </div> : <section aria-label={t("threads.editModelRdf")}>
      <p className="threads-hint">{t("threads.editModelRdfHint")}</p>
      {(["tbox", "abox", "shapes"] as const).map(field => <div key={field} role="group"
        aria-label={t(`threads.modelRdfField.${field}`)}>
        <h4>{t(`threads.modelRdfField.${field}`)}</h4>
        <TtlMonacoEditor rawEditable={!locked} rawValue={rdf[field]}
          onRawChange={value => { setError(null); setRdf(current => ({ ...current, [field]: value })); }} height={220} />
      </div>)}
      {error && <p role="alert" className="threads-error">{error}</p>}
      <div className="threads-actions">
        <AppButton type="button" variant="secondary" onClick={() => setEditing(false)} disabled={locked}>
          {t("common.cancel")}</AppButton>
        <AppButton type="button" variant="primary" onClick={() => void save()} disabled={locked || !changed}>
          {t(saving ? "threads.savingModelRdf" : "threads.saveModelRdf")}</AppButton>
      </div>
    </section>}
  </div>;
}
