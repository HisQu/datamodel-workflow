import React from "react";
import TtlMonacoEditor from "../TtlMonacoEditor";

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
  return (
    <TtlMonacoEditor
      rawTtl={rawTtl}
      rawEditable={rawEditable}
      rawValue={rawValue}
      onRawChange={onRawChange}
      className="min-h-[560px]"
      height={560}
    />
  );
}
