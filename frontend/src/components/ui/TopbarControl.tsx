import React from "react";
import { Link, LinkProps, useNavigate } from "react-router-dom";
import { classNames } from "./classNames";
import { apiUrl } from "../../config/api";
import AppButton from "./AppButton";

type TopbarControlBaseProps = {
  className?: string;
  children: React.ReactNode;
};

type TopbarControlButtonProps = TopbarControlBaseProps &
  React.ButtonHTMLAttributes<HTMLButtonElement> & {
    as?: "button";
  };

type TopbarControlInternalLinkProps = TopbarControlBaseProps &
  Omit<LinkProps, "className"> & {
    as: "internalLink";
  };

type TopbarControlExternalLinkProps = TopbarControlBaseProps &
  Omit<LinkProps, "className"> & {
    as: "externalLink";
  };

type TopbarControlProps = TopbarControlButtonProps | TopbarControlInternalLinkProps | TopbarControlExternalLinkProps;

export default function TopbarControl(props: TopbarControlProps) {
  if (props.as === "internalLink") {
    const { className, children, as, ...linkProps } = props;
    return (
      <Link
        className={classNames("app-topbar-action app-topbar-nav-button", className)}
        {...linkProps}
      >
        {children}
      </Link>
    );
  }
  else if (props.as === "externalLink") {
    const { className, children, as, ...linkProps } = props;
    return (
      <Link
        className={classNames("app-topbar-action app-topbar-nav-button app-button-primary font-semibold", className)}
        target="_blank"
        {...linkProps}
      >
        {children}
      </Link>
    );
  }

  const { className, children, as, type = "button", ...buttonProps } = props;
  return (
    <button
      type={type}
      className={classNames("app-topbar-action app-topbar-nav-button", className)}
      {...buttonProps}
    >
      {children}
    </button>
  );
}

