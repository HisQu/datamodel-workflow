import type * as MonacoApi from "monaco-editor/editor/editor.api";

/** Turtle for Monaco: brackets, comments and a Monarch tokenizer (carried from v1, CO-1). */
export function registerTurtle(monaco: typeof MonacoApi, id: string): void {
  monaco.languages.register({ id, aliases: ["Turtle", "TTL"], extensions: [".ttl"], mimetypes: ["text/turtle"] });
  monaco.languages.setLanguageConfiguration(id, {
    comments: { lineComment: "#" },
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
  monaco.languages.setMonarchTokensProvider(id, {
    defaultToken: "",
    tokenPostfix: ".ttl",
    keywords: ["a", "@base", "@prefix", "BASE", "PREFIX", "false", "true"],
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

/**
 * JSON as plain tokens: keys, strings, numbers and literals, without the JSON language
 * service and its worker. The app checks JSON itself (JsonContentEditor, DefinitionCheck).
 */
export function registerJson(monaco: typeof MonacoApi, id: string): void {
  monaco.languages.register({ id, aliases: ["JSON"], extensions: [".json"], mimetypes: ["application/json"] });
  monaco.languages.setLanguageConfiguration(id, {
    brackets: [
      ["{", "}"],
      ["[", "]"],
    ],
    autoClosingPairs: [
      { open: "{", close: "}" },
      { open: "[", close: "]" },
      { open: '"', close: '"' },
    ],
  });
  monaco.languages.setMonarchTokensProvider(id, {
    defaultToken: "",
    tokenPostfix: ".json",
    tokenizer: {
      root: [
        [/"(?:[^"\\]|\\.)*"(?=\s*:)/, "type.identifier"],
        [/"(?:[^"\\]|\\.)*"/, "string"],
        [/-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/, "number"],
        [/\b(?:true|false|null)\b/, "keyword"],
        [/[{}[\]]/, "delimiter.bracket"],
        [/[,:]/, "delimiter"],
      ],
    },
  });
}
