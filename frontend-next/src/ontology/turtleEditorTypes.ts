export interface TtlMonacoEditorProps {
  rawTtl?: string;
  rawEditable?: boolean;
  rawValue?: string;
  onRawChange?: (nextValue: string) => void;
  className?: string;
  height?: string | number;
}

