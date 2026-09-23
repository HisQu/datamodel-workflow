import React, { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { createAnnotationLabelOptions } from "../../constants/annotationLabels";
import { AnnotationEntity } from "../../threads/types";
import { codepointToUtf16, utf16ToCodepoint } from "../../threads/offsets";
import { hasValidAnnotationSpan } from "../../utils/annotationSpans";
import AnnotationTextEditor, { EditableAnnotationEntity } from "../ner/AnnotationTextEditor";
import AppButton from "../ui/AppButton";

interface Props {
  title: string;
  text: string;
  entities: AnnotationEntity[];
  labels: string[];
  editable: boolean;
  onChange: (entities: AnnotationEntity[]) => void;
}

export default function ThreadDraftEditor({ title, text, entities, labels, editable, onChange }: Props) {
  const { t } = useTranslation();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const labelOptions = useMemo(() => createAnnotationLabelOptions(labels), [labels]);
  const spanned: Array<EditableAnnotationEntity & { start: number; end: number }> = [];
  const unplaced: Array<{ index: number; entity: AnnotationEntity }> = [];
  entities.forEach((entity, index) => {
    try {
      const start = codepointToUtf16(text, entity.start!);
      const end = codepointToUtf16(text, entity.end!);
      const converted = { ...entity, id: String(index), start, end };
      if (hasValidAnnotationSpan(text, converted)) spanned.push(converted);
      else unplaced.push({ index, entity });
    } catch { unplaced.push({ index, entity }); }
  });
  const update = (index: number, entity: AnnotationEntity | null) =>
    onChange(entity === null ? entities.filter((_, current) => current !== index) :
      entities.map((currentEntity, current) => current === index ? entity : currentEntity));
  return <section className="threads-draft-section">
    <h4>{title}</h4>
    {text ? <AnnotationTextEditor text={text} entities={spanned} labelOptions={labelOptions}
      editable={editable} selectedId={selectedId} selectLabel={t("threads.label")} addLabel={t("threads.addEntity")}
      deleteLabel={t("threads.remove")} onSelectAnnotation={setSelectedId}
      onAddAnnotation={annotation => onChange([...entities, {
        type: annotation.type, value: annotation.value,
        start: utf16ToCodepoint(text, annotation.start), end: utf16ToCodepoint(text, annotation.end),
      }])}
      onUpdateAnnotationType={(id, type) => {
        const index = Number(id); update(index, { ...entities[index], type });
      }}
      onDeleteAnnotation={id => { update(Number(id), null); setSelectedId(null); }} />
      : <p>{t("threads.sourceUnavailable")}</p>}
    {unplaced.length > 0 && <div className="threads-unplaced"><p>{t("threads.unplacedEntities")}</p>
      {unplaced.map(({ index, entity }) => <div key={index} className="threads-unplaced-row">
        <span>{entity.value} ({entity.type})</span>
        {editable && <AppButton size="xs" variant="danger" onClick={() => update(index, null)}>{t("threads.remove")}</AppButton>}
      </div>)}
    </div>}
  </section>;
}
