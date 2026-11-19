import { useCallback, useLayoutEffect, useRef, type ChangeEvent, type ComponentPropsWithRef, type CSSProperties, type KeyboardEvent, type Ref } from "react";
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
 * itself; in one without (Firefox, Safari before 26.2) it is set to its text's height as the
 * text changes.
 */
export default function TextArea({ rows, maxRows, singleLine = false, className, style, ref, onChange, onKeyDown, ...props }: TextAreaProps) {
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
  const sizes = { "--app-textarea-rows": rows, ...(maxRows === undefined ? {} : { "--app-textarea-max-rows": maxRows }) };
  return (
    <textarea
      {...props}
      ref={attach}
      rows={rows}
      aria-multiline={singleLine ? false : undefined}
      className={classNames("app-textarea", className)}
      style={{ ...style, ...sizes } as CSSProperties}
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
  const button = form?.querySelector<HTMLButtonElement | HTMLInputElement>('button:not([type]), button[type="submit"], input[type="submit"]');
  if (form !== null && form !== undefined && button !== null && button !== undefined && !button.disabled) form.requestSubmit(button);
}

function sizesItself(): boolean {
  return typeof CSS !== "undefined" && CSS.supports("field-sizing", "content");
}

function handOver(ref: Ref<HTMLTextAreaElement> | undefined, node: HTMLTextAreaElement | null): void {
  if (typeof ref === "function") ref(node);
  else if (ref !== null && ref !== undefined) ref.current = node;
}
