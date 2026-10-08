import React from "react";
import type { Schema } from "../../pipeline/types";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_SELECT_CLASS } from "../ui/formStyles";

export default function PromptTemplates({ title, messages, readOnly, onChange }: {
  title: string; messages: Schema["PromptMessage"][]; readOnly: boolean;
  onChange: (messages: Schema["PromptMessage"][]) => void;
}) {
  return <section className="pipeline-fields"><h4 className="app-title">{title}</h4>
    {messages.map((message, index) => <div className="pipeline-message" key={index}>
      <select className={FORM_SELECT_CLASS} aria-label={`${title} role ${index + 1}`} value={message.role} disabled={readOnly}
        onChange={event => onChange(messages.map((value, ordinal) => ordinal === index ? { ...value,
          role: event.target.value as Schema["PromptMessage"]["role"] } : value))}>
        <option value="system">System</option><option value="developer">Developer</option><option value="user">User</option>
      </select>
      <textarea className={FORM_CONTROL_CLASS} aria-label={`${title} template ${index + 1}`} value={message.template} readOnly={readOnly}
        onChange={event => onChange(messages.map((value, ordinal) => ordinal === index ? { ...value, template: event.target.value } : value))} />
      {!readOnly && <AppButton size="xs" aria-label={`Remove ${title} message ${index + 1}`}
        onClick={() => onChange(messages.filter((_value, ordinal) => ordinal !== index))}>Remove</AppButton>}
    </div>)}
    {!readOnly && <AppButton size="xs" onClick={() => onChange([...messages, { role: "user", template: "" }])}>Add {title.toLowerCase()}</AppButton>}
  </section>;
}
