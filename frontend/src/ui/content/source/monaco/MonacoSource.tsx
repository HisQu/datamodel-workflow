import { DiffEditor, Editor } from "@monaco-editor/react";
import type * as MonacoApi from "monaco-editor/editor/editor.api";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useTheme } from "../../../../theme/themeContext";
import AppButton from "../../../buttons/AppButton";
import SegmentedControl from "../../../navigation/SegmentedControl";
import type { SourceLanguage } from "../sourceLanguage";
import { EDITOR_THEMES } from "./editorThemes";
import { EDITOR_LANGUAGES } from "./monacoSetup";

export type MonacoSourceProps =
  | {
      readonly kind: "view";
      readonly language: SourceLanguage;
      readonly label: string;
      readonly value: string;
      readonly height: number;
      /** Makes the text editable; without it the view is read-only. */
      readonly onChange?: (value: string) => void;
    }
  | {
      readonly kind: "diff";
      readonly language: SourceLanguage;
      readonly label: string;
      readonly original: string;
      readonly modified: string;
      readonly height: number;
    };

const FONT = 'ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace';

/** What every source editor shares: no minimap, visible scrollbars, wrapped lines, page scroll at the ends. */
const COMMON_OPTIONS: MonacoApi.editor.IEditorOptions = {
  automaticLayout: true,
  contextmenu: true,
  fontFamily: FONT,
  fontSize: 12,
  lineNumbers: "on",
  minimap: { enabled: false },
  folding: true,
  padding: { top: 8, bottom: 8 },
  renderLineHighlight: "line",
  scrollBeyondLastLine: false,
  scrollbar: { vertical: "visible", horizontal: "auto", alwaysConsumeMouseWheel: false, verticalScrollbarSize: 12 },
  wordWrap: "on",
};

/**
 * The full source view and comparison, on the bundled Monaco (loaded lazily by SourceView
 * and SourceDiff): line numbers, find (Ctrl+F), folding, go to line (Ctrl+G); for a
 * comparison side by side or unified, unchanged regions folded and reopenable, and
 * previous/next change.
 */
export default function MonacoSource(props: MonacoSourceProps) {
  const { theme } = useTheme();
  const editorTheme = EDITOR_THEMES[theme];
  if (props.kind === "view") {
    return (
      <div className="app-code-panel overflow-hidden">
        <Editor
          height={props.height}
          language={EDITOR_LANGUAGES[props.language]}
          loading={null}
          theme={editorTheme}
          value={props.value}
          onChange={(next) => props.onChange?.(next ?? "")}
          options={{ ...COMMON_OPTIONS, ariaLabel: props.label, readOnly: props.onChange === undefined }}
        />
      </div>
    );
  }
  return <MonacoDiff {...props} editorTheme={editorTheme} />;
}

function MonacoDiff({ language, label, original, modified, height, editorTheme }: Extract<MonacoSourceProps, { kind: "diff" }> & { editorTheme: string }) {
  const { t } = useTranslation();
  const [layout, setLayout] = useState<"sideBySide" | "unified">("sideBySide");
  const [editor, setEditor] = useState<MonacoApi.editor.IStandaloneDiffEditor | null>(null);
  return (
    <div className="space-y-1">
      <div className="flex flex-wrap items-center gap-2">
        <SegmentedControl
          label={t("common.source.layout")}
          options={[
            { key: "sideBySide", label: t("common.source.sideBySide") },
            { key: "unified", label: t("common.source.unified") },
          ]}
          selected={layout}
          onSelect={setLayout}
        />
        <AppButton size="xs" variant="ghost" disabled={editor === null} onClick={() => { editor?.goToDiff("previous"); }}>{t("common.source.previousChange")}</AppButton>
        <AppButton size="xs" variant="ghost" disabled={editor === null} onClick={() => { editor?.goToDiff("next"); }}>{t("common.source.nextChange")}</AppButton>
      </div>
      <div className="app-code-panel overflow-hidden">
        <DiffEditor
          height={height}
          language={EDITOR_LANGUAGES[language]}
          loading={null}
          theme={editorTheme}
          original={original}
          modified={modified}
          onMount={(mounted) => { setEditor(mounted); }}
          options={{
            ...COMMON_OPTIONS,
            ariaLabel: label,
            readOnly: true,
            originalEditable: false,
            renderSideBySide: layout === "sideBySide",
            useInlineViewWhenSpaceIsLimited: true,
            hideUnchangedRegions: { enabled: true, contextLineCount: 3, minimumLineCount: 4, revealLineCount: 20 },
            renderOverviewRuler: true,
          }}
        />
      </div>
    </div>
  );
}
