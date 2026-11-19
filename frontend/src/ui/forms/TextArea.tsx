import { useCallback, useEffect, useLayoutEffect, useRef, type ChangeEvent, type ComponentPropsWithRef, type KeyboardEvent, type Ref } from "react";
import { classNames } from "../styles/classNames";

type TextAreaProps = ComponentPropsWithRef<"textarea"> & {
  /** The lines it opens at; it grows with its text from there. */
  rows: number;
  /** The most lines it grows to before it scrolls, where less than most of the window: a composer under a Run. */
  maxRows?: number;
  /**
   * One logical line, as an input field holds (a reason, a description, a change line): it wraps on screen but holds no
   * line break, and Enter does what it does in an input field, pressing the form's default button.
   */
  singleLine?: boolean;
};

/**
 * Every text area (IM-RULES, "A field fits what is typed into it", 19 Nov): it opens at its
 * `rows` and grows with its text, so a person reads back all they wrote, up to `maxRows` or most
 * of the window, then scrolls (`.app-textarea`). A browser with CSS `field-sizing` sizes it
 * itself; in one without (Firefox, Safari before 26.2) it is set to its text's height when the
 * text changes and when its width does: a pane made narrower, or a field shown that was hidden
 * (a closed disclosure) when it mounted.
 */
export default function TextArea({ rows, maxRows, singleLine = false, className, style, ref, onChange, onKeyDown, ...props }: TextAreaProps) {
  const area = useRef<HTMLTextAreaElement | null>(null);
  const attach = useCallback((node: HTMLTextAreaElement | null) => {
    area.current = node;
    handOver(ref, node);
  }, [ref]);
  useLayoutEffect(() => {
    fitToText(area.current);
  }, [props.value]);
  useEffect(() => {
    const node = area.current;
    if (node === null || sizesItself()) return;
    let width = node.clientWidth;
    // Its own height changes come back here too; only a new width rewraps the text.
    const observer = new ResizeObserver(() => {
      if (node.clientWidth === width) return;
      width = node.clientWidth;
      fitToText(node);
    });
    observer.observe(node);
    return () => { observer.disconnect(); };
  }, []);
  const sizes = { "--app-textarea-rows": rows, ...(maxRows === undefined ? {} : { "--app-textarea-max-rows": maxRows }) };
  return (
    <textarea
      {...props}
      ref={attach}
      rows={rows}
      aria-multiline={singleLine ? false : undefined}
      className={classNames("app-textarea", className)}
      style={{ ...style, ...sizes }}
      onChange={(event) => {
        if (singleLine) joinLines(event);
        onChange?.(event);
      }}
      onKeyDown={(event) => {
        onKeyDown?.(event);
        if (singleLine) pressDefaultButton(event);
      }}
    />
  );
}

/** A pasted or typed line break becomes a space, the caret kept where it was. */
function joinLines(event: ChangeEvent<HTMLTextAreaElement>): void {
  const node = event.target;
  if (!/[\r\n]/.test(node.value)) return;
  const join = (text: string) => text.replace(/\r\n|[\r\n]/g, " ");
  const caret = join(node.value.slice(0, node.selectionStart)).length;
  node.value = join(node.value);
  node.setSelectionRange(caret, caret);
}

/** Enter as in an input field: the form's default button, unless it is disabled; never a line break. */
function pressDefaultButton(event: KeyboardEvent<HTMLTextAreaElement>): void {
  if (event.key !== "Enter" || event.defaultPrevented || event.nativeEvent.isComposing) return;
  event.preventDefault();
  const form = event.currentTarget.form;
  if (form === null) return;
  const button = form.querySelector<HTMLButtonElement | HTMLInputElement>('button:not([type]), button[type="submit"], input[type="submit"]');
  if (button !== null && !button.disabled) form.requestSubmit(button);
}

/** Where the browser can't size it: its text's height and its borders, the box being sized with its border. */
function fitToText(node: HTMLTextAreaElement | null): void {
  // A hidden field has no width to wrap in; it is measured once it shows.
  if (node === null || sizesItself() || node.clientWidth === 0) return;
  node.style.height = "auto";
  node.style.height = `${node.scrollHeight + node.offsetHeight - node.clientHeight}px`;
}

function sizesItself(): boolean {
  return typeof CSS !== "undefined" && CSS.supports("field-sizing", "content");
}

function handOver(ref: Ref<HTMLTextAreaElement> | undefined, node: HTMLTextAreaElement | null): void {
  if (typeof ref === "function") ref(node);
  else if (ref !== null && ref !== undefined) ref.current = node;
}
