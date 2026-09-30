import React, { useId, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { DocumentRef } from "../../types/documentRef";
import { RecipeMessage } from "../../threads/recipes";
import { CorpusRecord } from "../../api/corpusImports";
import SourceSuggestions from "../source/SourceSuggestions";
import SourceRevisionPicker from "../source/SourceRevisionPicker";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS, FORM_SELECT_CLASS } from "../ui/formStyles";
import RecipeMarkerPalette from "./RecipeMarkerPalette";

interface Props {
  messages: RecipeMessage[];
  followup?: "feedback" | "finish";
  ports?: string[];
  blocks?: string[];
  materials?: string[];
  busy: boolean;
  onChange: (messages: RecipeMessage[]) => void;
  onMaterialSelect?: (ref: DocumentRef, index: number, from: number, to: number,
    expected: string, expectedTemplate: string) => void;
}

const roles: RecipeMessage["role"][] = ["system", "developer", "user"];
type Caret = { index: number; start: number; end: number };
type MaterialTarget = Caret & { expected: string; expectedTemplate: string };

export default function RecipeMessagesEditor({ messages, followup, ports = [], blocks = [], materials = [], busy,
  onChange, onMaterialSelect }: Props) {
  const { t } = useTranslation();
  const fieldPrefix = useId();
  const textareas = useRef<Array<HTMLTextAreaElement | null>>([]);
  const caret = useRef<Caret>({ index: 0, start: 0, end: 0 });
  const [atTarget, setAtTarget] = useState<(MaterialTarget & { query: string }) | null>(null);
  const [revisionTarget, setRevisionTarget] = useState<MaterialTarget | null>(null);
  const [selectedRecord, setSelectedRecord] = useState<CorpusRecord | null>(null);
  const editingLocked = busy || Boolean(selectedRecord);
  const replace = (index: number, next: RecipeMessage) => onChange(messages.map((message, position) =>
    position === index ? next : message));
  const move = (index: number, target: number) => {
    const next = [...messages];
    [next[index], next[target]] = [next[target], next[index]];
    if (caret.current.index === index) caret.current.index = target;
    else if (caret.current.index === target) caret.current.index = index;
    onChange(next);
  };
  const insertAtCaret = (value: string) => {
    if (!value || !messages.length) return;
    const { start, end } = caret.current;
    const index = Math.min(caret.current.index, messages.length - 1);
    const target = messages[index];
    const from = Math.min(start, target.template.length);
    const to = Math.min(end, target.template.length);
    replace(index, { ...target, template: target.template.slice(0, from) + value + target.template.slice(to) });
    const position = from + value.length;
    caret.current = { index, start: position, end: position };
    queueMicrotask(() => { textareas.current[index]?.focus(); textareas.current[index]?.setSelectionRange(position, position); });
  };
  const trackCaret = (index: number, input: HTMLTextAreaElement) => {
    const start = input.selectionStart;
    caret.current = { index, start, end: input.selectionEnd };
    const before = input.value.slice(0, start);
    const match = /(?:^|\s)@([^\s@{}]*)$/.exec(before);
    setAtTarget(match && match[1].length <= 120 ? { index, start: start - match[1].length - 1, end: start,
      expected: `@${match[1]}`, expectedTemplate: input.value, query: match[1] } : null);
  };
  return <div className="space-y-3">
    <RecipeMarkerPalette ports={ports} blocks={blocks} materials={materials} followup={followup}
      label={t("threads.recipeInsertMessageMarker")}
      disabled={editingLocked || !messages.length} onInsert={insertAtCaret} />
    {messages.map((message, index) => <div key={index} className="app-card space-y-2 p-3">
      <div className="threads-actions">
        <label className={FORM_LABEL_CLASS} htmlFor={`${fieldPrefix}-role-${index}`}>
          {t("threads.recipeMessageRole", { number: index + 1 })}</label>
        <select id={`${fieldPrefix}-role-${index}`} className={FORM_SELECT_CLASS} value={message.role} disabled={editingLocked}
          onChange={event => replace(index, { ...message, role: event.target.value as RecipeMessage["role"] })}>
          {roles.map(role => <option key={role} value={role}>{t(`threads.recipeRole.${role}`)}</option>)}
        </select>
        <AppButton size="xs" disabled={editingLocked || index === 0} onClick={() => move(index, index - 1)}>
          {t("threads.recipeMoveMessageUp")}</AppButton>
        <AppButton size="xs" disabled={editingLocked || index === messages.length - 1} onClick={() => move(index, index + 1)}>
          {t("threads.recipeMoveMessageDown")}</AppButton>
        <AppButton size="xs" disabled={editingLocked || messages.length === 1}
          onClick={() => {
            const focused = caret.current.index;
            caret.current = focused === index ?
              { index: Math.max(0, Math.min(index, messages.length - 2)), start: 0, end: 0 } :
              { ...caret.current, index: focused > index ? focused - 1 : focused };
            setAtTarget(null);
            onChange(messages.filter((_, position) => position !== index));
          }}>
          {t("threads.recipeRemoveMessage")}</AppButton>
      </div>
      <label className={FORM_LABEL_CLASS} htmlFor={`${fieldPrefix}-template-${index}`}>
        {t("threads.recipePromptSection", { role: t(`threads.recipeRole.${message.role}`) })}</label>
      <SourceSuggestions query={atTarget?.index === index ? atTarget.query : ""}
        open={Boolean(onMaterialSelect && !busy && atTarget?.index === index)} disabled={busy || !onMaterialSelect}
        onClose={() => setAtTarget(null)} onSelect={record => {
          if (!atTarget) return false;
          setRevisionTarget(atTarget); setSelectedRecord(record); setAtTarget(null);
        }}>
        {({ comboboxProps, handleKeyDown }) => <textarea id={`${fieldPrefix}-template-${index}`}
          ref={element => { textareas.current[index] = element; }} className={FORM_CONTROL_CLASS} rows={5}
          value={message.template} disabled={editingLocked} {...comboboxProps}
          onFocus={event => trackCaret(index, event.currentTarget)}
          onSelect={event => trackCaret(index, event.currentTarget)}
          onChange={event => { replace(index, { ...message, template: event.target.value }); trackCaret(index, event.currentTarget); }}
          onKeyDown={handleKeyDown} />}
      </SourceSuggestions>
    </div>)}
    {selectedRecord && revisionTarget && onMaterialSelect && <SourceRevisionPicker record={selectedRecord}
      onCancel={() => { setSelectedRecord(null); setRevisionTarget(null); }}
      onSelect={ref => {
        onMaterialSelect(ref, revisionTarget.index, revisionTarget.start, revisionTarget.end,
          revisionTarget.expected, revisionTarget.expectedTemplate);
        setSelectedRecord(null); setRevisionTarget(null);
      }} />}
    <AppButton size="xs" disabled={editingLocked} onClick={() => {
      caret.current = { index: messages.length, start: 0, end: 0 };
      onChange([...messages, { role: "user", template: "" }]);
      queueMicrotask(() => textareas.current[messages.length]?.focus());
    }}>
      {t("threads.recipeAddMessage")}</AppButton>
  </div>;
}
