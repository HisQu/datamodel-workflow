import { DiffEditor, Editor } from "@monaco-editor/react";
import type * as MonacoApi from "monaco-editor/editor/editor.api";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useReportShown } from "../../../../shared/loading/shownToConfirm";
import { useTheme } from "../../../../theme/themeContext";
import AppButton from "../../../buttons/AppButton";
import SegmentedControl from "../../../navigation/SegmentedControl";
import { wrapsLines, type SourceLanguage } from "../sourceLanguage";
import { markEditableSurface } from "./editableSurface";
import { EDITOR_THEMES } from "./editorThemes";
import { EDITOR_LANGUAGES } from "./monacoSetup";

export type MonacoSourceProps =
  | {
      readonly kind: "view";
      readonly language: SourceLanguage;
      readonly label: string;
      readonly value: string;
      /** The tallest the editor grows, in pixels; shorter texts take their own height. */
      readonly maxHeight: number;
      /** Makes the text editable; without it the view is read-only. */
      readonly onChange?: (value: string) => void;
      /** While the text is invalid: the id of the message that says why. */
      readonly errorId?: string;
    }
  | {
      readonly kind: "diff";
      readonly language: SourceLanguage;
      readonly label: string;
      readonly original: string;
      readonly modified: string;
      /** The tallest the comparison grows, in pixels. */
      readonly maxHeight: number;
    };

/** The shortest an editor is, so a one-line text still shows its toolbar and gutter. */
const MIN_HEIGHT_PX = 96;

/**
 * The editor's height, following its content (wrapped lines and folded regions included)
 * between the floor and `maxHeight`; until the editor reports it, `maxHeight`.
 */
function useContentHeight(maxHeight: number): {
  height: number;
  follow: (editor: MonacoApi.editor.ICodeEditor) => void;
} {
  const [content, setContent] = useState<number | null>(null);
  const follow = (editor: MonacoApi.editor.ICodeEditor) => {
    const update = () => {
      setContent(editor.getContentHeight());
    };
    editor.onDidContentSizeChange(update);
    update();
  };
  return { height: content === null ? maxHeight : Math.min(maxHeight, Math.max(MIN_HEIGHT_PX, content + 2)), follow };
}

const FONT = 'ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace';

/** What every source editor shares: no minimap, visible scrollbars, page scroll at the ends; lines wrap unless the language is code (`wrapsLines`). */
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
};

const wordWrap = (language: SourceLanguage): MonacoApi.editor.IEditorOptions["wordWrap"] =>
  wrapsLines(language) ? "on" : "off";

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
    return <MonacoView {...props} editorTheme={editorTheme} />;
  }
  return <MonacoDiff {...props} editorTheme={editorTheme} />;
}

function MonacoView({
  language,
  label,
  value,
  maxHeight,
  onChange,
  errorId,
  editorTheme,
}: Extract<MonacoSourceProps, { kind: "view" }> & { editorTheme: string }) {
  const { height, follow } = useContentHeight(maxHeight);
  const [editor, setEditor] = useState<MonacoApi.editor.ICodeEditor | null>(null);
  useEffect(() => {
    markEditableSurface(editor?.getDomNode() ?? null, errorId);
  }, [editor, errorId]);
  return (
    <div className="app-code-panel overflow-hidden">
      <Editor
        height={height}
        language={EDITOR_LANGUAGES[language]}
        loading={null}
        theme={editorTheme}
        value={value}
        onMount={(mounted) => {
          setEditor(mounted);
          follow(mounted);
        }}
        onChange={(next) => onChange?.(next ?? "")}
        options={{
          ...COMMON_OPTIONS,
          wordWrap: wordWrap(language),
          ariaLabel: label,
          readOnly: onChange === undefined,
        }}
      />
    </div>
  );
}

function MonacoDiff({
  language,
  label,
  original,
  modified,
  maxHeight,
  editorTheme,
}: Extract<MonacoSourceProps, { kind: "diff" }> & { editorTheme: string }) {
  const { t } = useTranslation();
  const [layout, setLayout] = useState<"sideBySide" | "unified">("sideBySide");
  const [editor, setEditor] = useState<MonacoApi.editor.IStandaloneDiffEditor | null>(null);
  // A step that asks to confirm this change waits until the diff is mounted, not only imported.
  useReportShown({ status: editor === null ? "loading" : "loaded" });
  const { height, follow } = useContentHeight(maxHeight);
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
        <AppButton
          size="xs"
          variant="ghost"
          disabled={editor === null}
          onClick={() => {
            editor?.goToDiff("previous");
          }}
        >
          {t("common.source.previousChange")}
        </AppButton>
        <AppButton
          size="xs"
          variant="ghost"
          disabled={editor === null}
          onClick={() => {
            editor?.goToDiff("next");
          }}
        >
          {t("common.source.nextChange")}
        </AppButton>
      </div>
      <div className="app-code-panel overflow-hidden">
        <DiffEditor
          height={height}
          language={EDITOR_LANGUAGES[language]}
          loading={null}
          theme={editorTheme}
          original={original}
          modified={modified}
          onMount={(mounted) => {
            setEditor(mounted);
            // The modified side holds every line in the unified layout and its own in side by side.
            follow(mounted.getModifiedEditor());
          }}
          options={{
            ...COMMON_OPTIONS,
            wordWrap: wordWrap(language),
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
