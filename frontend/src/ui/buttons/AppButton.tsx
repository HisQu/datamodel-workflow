import React from "react";
import { classNames } from "../styles/classNames";

type ButtonVariant = "primary" | "secondary" | "danger" | "dangerSolid" | "ghost";
type ButtonSize = "xs" | "sm" | "md";

interface AppButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  fullWidth?: boolean;
}

const VARIANT_CLASS: Record<ButtonVariant, string> = {
  primary: "app-button-primary",
  secondary: "app-button-secondary",
  danger: "app-button-danger",
  dangerSolid: "app-button-danger-solid",
  ghost: "app-button-ghost",
};

const SIZE_CLASS: Record<ButtonSize, string> = {
  xs: "app-button-xs",
  sm: "app-button-sm",
  md: "app-button-md",
};

export default function AppButton({
  variant = "secondary",
  size = "md",
  fullWidth = false,
  className,
  type = "button",
  ...props
}: AppButtonProps) {
  return (
    <button
      type={type}
      className={classNames(
        "app-button inline-flex items-center justify-center gap-1.5 focus:outline-none",
        VARIANT_CLASS[variant],
        SIZE_CLASS[size],
        fullWidth && "w-full",
        className
      )}
      {...props}
    />
  );
}
