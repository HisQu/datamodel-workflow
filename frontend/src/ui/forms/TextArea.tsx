import { useCallback, useLayoutEffect, useRef, type ComponentPropsWithRef, type CSSProperties, type Ref } from "react";
import { classNames } from "../styles/classNames";

type TextAreaProps = ComponentPropsWithRef<"textarea"> & {
  /** The lines it opens at; it grows with its text from there. */
  rows: number;
};

/**
 * Every text area (IM-RULES, "A field fits what is typed into it", 19 Nov): it opens at its
 * `rows` and grows with its text, so a person reads back all they wrote, up to most of the
 * window, then scrolls (`.app-textarea`). A browser with CSS `field-sizing` sizes it itself;
 * in one without (Firefox, Safari before 26.2) it is set to its text's height as it changes.
 */
export default function TextArea({ rows, className, style, ref, ...props }: TextAreaProps) {
  const area = useRef<HTMLTextAreaElement | null>(null);
  const attach = useCallback((node: HTMLTextAreaElement | null) => {
    area.current = node;
    handOver(ref, node);
  }, [ref]);
  useLayoutEffect(() => {
    const node = area.current;
    if (node === null || sizesItself()) return;
    node.style.height = "auto";
    // The text's height and the borders: the box is sized with its border.
    node.style.height = `${node.scrollHeight + node.offsetHeight - node.clientHeight}px`;
  }, [props.value]);
  return (
    <textarea
      {...props}
      ref={attach}
      rows={rows}
      className={classNames("app-textarea", className)}
      style={{ ...style, "--app-textarea-rows": rows } as CSSProperties}
    />
  );
}

function sizesItself(): boolean {
  return typeof CSS !== "undefined" && CSS.supports("field-sizing", "content");
}

function handOver(ref: Ref<HTMLTextAreaElement> | undefined, node: HTMLTextAreaElement | null): void {
  if (typeof ref === "function") ref(node);
  else if (ref !== null && ref !== undefined) ref.current = node;
}
