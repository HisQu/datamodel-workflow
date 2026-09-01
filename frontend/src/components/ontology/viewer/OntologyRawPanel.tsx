import React from "react";

interface OntologyRawPanelProps {
  rawTtl?: string;
  rawEditable?: boolean;
  rawValue?: string;
  onRawChange?: (nextValue: string) => void;
}

export default function OntologyRawPanel({
  rawTtl = "",
  rawEditable = false,
  rawValue,
  onRawChange,
}: OntologyRawPanelProps) {
  const value = rawValue ?? rawTtl;

  if (rawEditable) {
    return (
      <textarea
        className="app-code-panel min-h-[560px] w-full resize-y overflow-auto whitespace-pre p-4 font-mono text-xs"
        value={value}
        onChange={(event) => onRawChange?.(event.target.value)}
        spellCheck={false}
      />
    );
  }

  return (
    <pre className="app-code-panel min-h-[560px] overflow-auto whitespace-pre-wrap p-4 font-mono text-xs">
      {value}
    </pre>
  );
}
