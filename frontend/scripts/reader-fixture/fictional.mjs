// A fictional regest of a dense Run's shape, for measuring the reader (measure.mjs): a head and nine subentries of
// invented words, about 2,500 characters, and as many statements as asked, each a recorded worked example's statement
// (export_example.py) with its names, labels and words replaced by invented ones. Copy n of the example renames every
// individual (`fictional-i_n`), so the copies share no entity, and draws its two regests' spans on two other
// subentries, scaled to their length. Only the shape is the example's: no name, label or word of it is kept.
const SYLLABLES = [
  "ar",
  "be",
  "ci",
  "do",
  "el",
  "fa",
  "gu",
  "hi",
  "lo",
  "ma",
  "ne",
  "or",
  "pa",
  "qui",
  "ra",
  "si",
  "tu",
  "ve",
];
const SUBENTRY_LENGTH = 270;
const SUBENTRIES = 9;

/** Invented words, the same for the same seed. */
function words(seed, length) {
  let text = "",
    state = seed + 1;
  const next = () => {
    state = (state * 1103515245 + 12345) % 2147483648;
    return state;
  };
  while (text.length < length) {
    const word = Array.from({ length: 1 + (next() % 3) }, () => SYLLABLES[next() % SYLLABLES.length]).join("");
    text += (text === "" ? "" : " ") + word;
  }
  return text.slice(0, length);
}

/**
 * `example`: export_example.py's JSON of one worked example whose part 1 and part 2 are regests; `count`: how many
 * statements. Answers the same JSON's shape: texts, offsets, statements, terms.
 */
export function fictionalRegest(example, count) {
  const texts = [words(0, 60), ...Array.from({ length: SUBENTRIES }, (_, index) => words(index + 1, SUBENTRY_LENGTH))];
  const offsets = texts.map((_, index) => texts.slice(0, index).reduce((sum, text) => sum + text.length + 1, 0));
  const labels = new Map();
  // Each distinct text keeps its place among the literals; a name's note the view strips ("(proxy, vita …)") stays.
  const invented = (text) => {
    if (!labels.has(text))
      labels.set(
        text,
        `${words(labels.size + 100, 18)}${/\((proxy|Proxy), [^)]*\)$/.test(text) ? " (proxy, vita RG X 00000)" : ""}`,
      );
    return labels.get(text);
  };
  const names = new Map();
  const individual = (name) => {
    if (!names.has(name)) names.set(name, `fictional-${String(names.size)}`);
    return names.get(name);
  };
  const templates = example.statements;
  const statements = Array.from({ length: count }, (_, index) => {
    const copy = Math.floor(index / templates.length),
      template = templates[index % templates.length];
    const parts = [0, 1 + ((2 * copy) % SUBENTRIES), 1 + ((2 * copy + 1) % SUBENTRIES)];
    const triples = template.triples.map((line) =>
      line
        .replace(
          /<urn:dmw:entity:([^>]+)>/g,
          (_, name) => `<urn:dmw:entity:${individual(name)}${copy === 0 ? "" : `_${String(copy)}`}>`,
        )
        // A typed value (a date, a flag) keeps its value; a text, tagged, plain or typed as a string, is invented.
        .replace(
          /"((?:[^"\\]|\\.)*)"(@[a-z-]+|\^\^<http:\/\/www\.w3\.org\/2001\/XMLSchema#string>)?(?!\^\^)/g,
          (_, text, suffix) => `"${invented(text)}"${suffix ?? ""}`,
        ),
    );
    const evidence = template.evidence.map((span) => {
      const from = Number(/#(\d+)$/.exec(span.segment)[1]),
        to = parts[from] ?? 1;
      const scale = (offset) =>
        Math.min(
          texts[to].length,
          Math.round(((offset - example.offsets[from]) * texts[to].length) / example.texts[from].length),
        );
      const start = scale(span.start),
        end = Math.max(scale(span.end), start + 1);
      return {
        ...span,
        segment: `doc@v#${String(to)}`,
        start: offsets[to] + start,
        end: offsets[to] + end,
        quote: texts[to].slice(start, end),
      };
    });
    return { ...template, number: index + 1, triples, evidence };
  });
  return { texts, offsets, statements, terms: example.terms };
}
