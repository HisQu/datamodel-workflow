import React from "react";
import MarkdownRenderer from "./ui/MarkdownRenderer";

interface CollapsibleMarkdownProps {
  markdown: string;
}

const CollapsibleMarkdown: React.FC<CollapsibleMarkdownProps> = ({ markdown }) => {
  if (!markdown || !markdown.trim()) {
    return null;
  }

  return (
    <MarkdownRenderer
      content={markdown}
      collapsibleHeadings={true}
      className="prose prose-sm max-w-none [&_p]:my-1 [&_ul]:my-1 [&_ol]:my-1 [&_li]:my-0.5 [&_h1]:my-1.5 [&_h2]:my-1.5 [&_h3]:my-1"
    />
  );
};

export default CollapsibleMarkdown;
