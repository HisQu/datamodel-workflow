/**
 * A remark plugin: a heading ending in `{#id}` gets that id, and the marker is dropped
 * (the syntax Docusaurus uses for headings that keep their address across translations).
 * `rehype-slug` leaves an id it finds alone.
 */
interface MarkdownNode {
  type: string;
  value?: string;
  children?: MarkdownNode[];
  data?: { hProperties?: Record<string, unknown> };
}

const SECTION_ID = /\s*\{#([a-z0-9-]+)\}\s*$/;

export default function remarkSectionIds() {
  return (tree: MarkdownNode) => {
    for (const node of tree.children ?? []) {
      const last = node.type === "heading" ? node.children?.at(-1) : undefined;
      const match = last?.type === "text" ? SECTION_ID.exec(last.value ?? "") : null;
      if (last === undefined || match === null) continue;
      last.value = (last.value ?? "").slice(0, match.index);
      node.data = { ...node.data, hProperties: { ...node.data?.hProperties, id: match[1] } };
    }
  };
}
