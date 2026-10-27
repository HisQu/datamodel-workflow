import type { AnchorHTMLAttributes } from "react";
import { Link, type LinkProps } from "react-router";
import { buttonClassName, type ButtonSize, type ButtonVariant } from "../styles/buttonStyles";
import { classNames } from "../styles/classNames";

interface ButtonLook {
  variant?: ButtonVariant;
  size?: ButtonSize;
  className?: string;
}

/** An app route (`to`), or an address outside the router, such as a download (`href`). */
type ButtonLinkProps = ButtonLook & (Omit<LinkProps, "className"> | (Omit<AnchorHTMLAttributes<HTMLAnchorElement>, "className"> & { href: string }));

/**
 * A link that looks like a button (F48): a call to action that goes to another page, such as
 * "Continue setup", or a download. It stays a link, so it opens in a new tab like one; an
 * action that does something on the page is an `AppButton`, and a plain text link only goes
 * to a page or document, never several in a row.
 */
export default function ButtonLink({ variant = "secondary", size = "sm", className, ...props }: ButtonLinkProps) {
  const look = classNames(buttonClassName(variant, size), className);
  return "to" in props ? <Link {...props} className={look} /> : <a {...props} className={look} />;
}
