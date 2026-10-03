import Editor, { BeforeMount } from "@monaco-editor/react";
import { useTheme } from "../theme/useTheme";
import { classNames } from "./classNames";
import { configureLocalMonaco } from "./editorConfig";
import type { TtlMonacoEditorProps } from "../ontology/turtleEditorTypes";
import { TURTLE_THEMES, TURTLE_THEME_NAMES } from "../theme/turtleThemes";
import type { AppTheme } from "../theme/themeTypes";

configureLocalMonaco();

const TTL_LANGUAGE_ID = "ttl";

const registerTtlLanguage: BeforeMount = (monaco) => {
  const hasTtlLanguage = monaco.languages
    .getLanguages()
    .some((language: { id: string }) => language.id === TTL_LANGUAGE_ID);

  if (!hasTtlLanguage) {
    monaco.languages.register({
      id: TTL_LANGUAGE_ID,
      aliases: ["Turtle", "TTL"],
      extensions: [".ttl"],
      mimetypes: ["text/turtle"],
    });

    monaco.languages.setLanguageConfiguration(TTL_LANGUAGE_ID, {
      comments: {
        lineComment: "#",
      },
      brackets: [
        ["<", ">"],
        ["[", "]"],
        ["(", ")"],
      ],
      autoClosingPairs: [
        { open: "<", close: ">" },
        { open: "[", close: "]" },
        { open: "(", close: ")" },
        { open: '"', close: '"' },
        { open: "'''", close: "'''" },
        { open: '"""', close: '"""' },
      ],
      surroundingPairs: [
        { open: "<", close: ">" },
        { open: "[", close: "]" },
        { open: "(", close: ")" },
        { open: '"', close: '"' },
      ],
    });

    monaco.languages.setMonarchTokensProvider(TTL_LANGUAGE_ID, {
      defaultToken: "",
      tokenPostfix: ".ttl",
      keywords: [
        "a",
        "@base",
        "@prefix",
        "BASE",
        "PREFIX",
        "false",
        "true",
      ],
      tokenizer: {
        root: [
          [/#.*$/, "comment"],
          [/@(?:base|prefix)\b/i, "keyword"],
          [/\b(?:BASE|PREFIX|a|true|false)\b/, "keyword"],
          [/[a-zA-Z_][\w.-]*:/, "namespace"],
          [/<[^>]*>/, "string.uri"],
          [/"""/, "string", "@tripleDoubleString"],
          [/'''/, "string", "@tripleSingleString"],
          [/"(?:[^"\\]|\\.)*"/, "string"],
          [/'(?:[^'\\]|\\.)*'/, "string"],
          [/\^\^[a-zA-Z_][\w.-]*:[\w.-]+/, "type.identifier"],
          [/\^\^<[^>]*>/, "type.identifier"],
          [/@[a-zA-Z]+(?:-[a-zA-Z0-9]+)*/, "string.escape"],
          [/[+-]?\d+\.\d+(?:[eE][+-]?\d+)?/, "number.float"],
          [/[+-]?\d+(?:[eE][+-]?\d+)?/, "number"],
          [/[.;,]/, "delimiter"],
          [/[()[\]]/, "delimiter.bracket"],
        ],
        tripleDoubleString: [
          [/[^"]+/, "string"],
          [/"""/, "string", "@pop"],
          [/"/, "string"],
        ],
        tripleSingleString: [
          [/[^']+/, "string"],
          [/'''/, "string", "@pop"],
          [/'/, "string"],
        ],
      },
    });
  }

  for (const theme of Object.keys(TURTLE_THEMES) as AppTheme[]) {
    monaco.editor.defineTheme(TURTLE_THEME_NAMES[theme], TURTLE_THEMES[theme]);
  }
};

export default function TtlMonacoEditor({
  rawTtl = "",
  rawEditable = false,
  rawValue,
  onRawChange,
  className,
  height = rawEditable ? 560 : 240,
}: TtlMonacoEditorProps) {
  const { theme } = useTheme();
  const value = rawValue ?? rawTtl;
  const editorTheme = TURTLE_THEME_NAMES[theme];

  return (
    <div className={classNames("app-code-panel overflow-hidden", className)}>
      <Editor
        beforeMount={registerTtlLanguage}
        height={height}
        language={TTL_LANGUAGE_ID}
        loading={null}
        onChange={(nextValue) => onRawChange?.(nextValue ?? "")}
        options={{
          automaticLayout: true,
          contextmenu: true,
          fontFamily:
            'ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace',
          fontSize: 12,
          lineNumbers: "on",
          minimap: { enabled: false },
          padding: { top: 16, bottom: 16 },
          readOnly: !rawEditable,
          renderLineHighlight: "line",
          scrollBeyondLastLine: false,
          wordWrap: "on",
        }}
        theme={editorTheme}
        value={value}
      />
    </div>
  );
}
