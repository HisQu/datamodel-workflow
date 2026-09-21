import React from "react";
import Editor, { BeforeMount } from "@monaco-editor/react";
import { useTheme } from "../../theme/ThemeContext";
import { classNames } from "../ui/classNames";

const TTL_LANGUAGE_ID = "ttl";
const TTL_LIGHT_THEME = "app-ttl-light";
const TTL_RETRO_THEME = "app-ttl-retro";
const TTL_DARK_THEME = "app-ttl-dark";
const TTL_NEON_THEME = "app-ttl-neon";

interface TtlMonacoEditorProps {
  rawTtl?: string;
  rawEditable?: boolean;
  rawValue?: string;
  onRawChange?: (nextValue: string) => void;
  className?: string;
  height?: string | number;
}

const registerTtlLanguage: BeforeMount = (monaco) => {
  const hasTtlLanguage = monaco.languages
    .getLanguages()
    .some((language) => language.id === TTL_LANGUAGE_ID);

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

  monaco.editor.defineTheme(TTL_LIGHT_THEME, {
    base: "vs",
    inherit: true,
    rules: [
      { token: "comment", foreground: "6b7280", fontStyle: "italic" },
      { token: "keyword", foreground: "3f5d86", fontStyle: "bold" },
      { token: "namespace", foreground: "7c3aed" },
      { token: "string", foreground: "2f6b52" },
      { token: "string.uri", foreground: "2f547a" },
      { token: "string.escape", foreground: "8c6a24" },
      { token: "type.identifier", foreground: "9f3a3a" },
      { token: "number", foreground: "8c6a24" },
      { token: "delimiter", foreground: "4b5563" },
      { token: "delimiter.bracket", foreground: "4b5563" },
    ],
    colors: {
      "editor.background": "#f6f8fb",
      "editor.foreground": "#1f2937",
      "editorLineNumber.foreground": "#6b7280",
      "editorCursor.foreground": "#4f6f9a",
      "editor.selectionBackground": "#dbe8f8",
      "editor.lineHighlightBackground": "#eef3f9",
      "editorIndentGuide.background1": "#d8dee8",
    },
  });

  monaco.editor.defineTheme(TTL_RETRO_THEME, {
    base: "vs",
    inherit: true,
    rules: [
      { token: "comment", foreground: "6b7280", fontStyle: "italic" },
      { token: "keyword", foreground: "3f5d86", fontStyle: "bold" },
      { token: "namespace", foreground: "7c3aed" },
      { token: "string", foreground: "2f6b52" },
      { token: "string.uri", foreground: "2f547a" },
      { token: "string.escape", foreground: "8c6a24" },
      { token: "type.identifier", foreground: "9f3a3a" },
      { token: "number", foreground: "8c6a24" },
      { token: "delimiter", foreground: "4b5563" },
      { token: "delimiter.bracket", foreground: "4b5563" },
    ],
    colors: {
      "editor.background": "#ebe3cc",
      "editor.foreground": "#3f382b",
      "editorLineNumber.foreground": "#7b7262",
      "editorCursor.foreground": "#768f59",
      "editor.selectionBackground": "#d2d8c4",
      "editor.lineHighlightBackground": "#fbf7ea",
      "editorIndentGuide.background1": "#b8ad8e",
    },
  });

  monaco.editor.defineTheme(TTL_DARK_THEME, {
    base: "vs-dark",
    inherit: true,
    rules: [
      { token: "comment", foreground: "8b99ab", fontStyle: "italic" },
      { token: "keyword", foreground: "8ab8ff", fontStyle: "bold" },
      { token: "namespace", foreground: "c9a7ff" },
      { token: "string", foreground: "82c79f" },
      { token: "string.uri", foreground: "9ec6ef" },
      { token: "string.escape", foreground: "dec27a" },
      { token: "type.identifier", foreground: "e89c9c" },
      { token: "number", foreground: "dec27a" },
      { token: "delimiter", foreground: "b2bfcd" },
      { token: "delimiter.bracket", foreground: "b2bfcd" },
    ],
    colors: {
      "editor.background": "#161c24",
      "editor.foreground": "#e6edf3",
      "editorLineNumber.foreground": "#8b99ab",
      "editorCursor.foreground": "#8fb8ff",
      "editor.selectionBackground": "#26384f",
      "editor.lineHighlightBackground": "#1b222c",
      "editorIndentGuide.background1": "#2a3340",
    },
  });

  monaco.editor.defineTheme(TTL_NEON_THEME, {
    base: "vs-dark",
    inherit: true,
    rules: [
      { token: "comment", foreground: "8b99ab", fontStyle: "italic" },
      { token: "keyword", foreground: "8ab8ff", fontStyle: "bold" },
      { token: "namespace", foreground: "c9a7ff" },
      { token: "string", foreground: "82c79f" },
      { token: "string.uri", foreground: "9ec6ef" },
      { token: "string.escape", foreground: "dec27a" },
      { token: "type.identifier", foreground: "e89c9c" },
      { token: "number", foreground: "dec27a" },
      { token: "delimiter", foreground: "b2bfcd" },
      { token: "delimiter.bracket", foreground: "b2bfcd" },
    ],
    colors: {
      "editor.background": "#1a1033",
      "editor.foreground": "#f7f3ff",
      "editorLineNumber.foreground": "#a996e6",
      "editorCursor.foreground": "#ff56d8",
      "editor.selectionBackground": "#36485f",
      "editor.lineHighlightBackground": "#201047",
      "editorIndentGuide.background1": "#4f2fa3",
    },
  });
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
  const editorTheme = theme === "dark" ? TTL_DARK_THEME : (theme === "neon" ? TTL_NEON_THEME : (theme === "retro" ? TTL_RETRO_THEME : TTL_LIGHT_THEME));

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
