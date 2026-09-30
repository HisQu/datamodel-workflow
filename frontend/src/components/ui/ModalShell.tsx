import React from "react";
import DialogHeader from "./DialogHeader";

type ModalSize = "md" | "lg" | "xl" | "2xl" | "4xl" | "5xl" | "6xl" | "screen";

interface ModalShellProps {
  title: string;
  subtitle?: string;
  onClose: () => void;
  closeDisabled?: boolean;
  headerActions?: React.ReactNode;
  size?: ModalSize;
  zIndexClassName?: string;
  overlayClassName?: string;
  containerClassName?: string;
  bodyClassName?: string;
  footer?: React.ReactNode;
  children: React.ReactNode;
}

const SIZE_CLASS: Record<ModalSize, string> = {
  md: "max-w-md",
  lg: "max-w-lg",
  xl: "max-w-xl",
  "2xl": "max-w-2xl",
  "4xl": "max-w-4xl",
  "5xl": "max-w-5xl",
  "6xl": "max-w-6xl",
  screen: "max-w-[calc(100vw-10.5rem)]",
};

export default function ModalShell({
  title,
  subtitle,
  onClose,
  closeDisabled = false,
  headerActions,
  size = "2xl",
  zIndexClassName = "z-50",
  overlayClassName = "app-modal-overlay",
  containerClassName = "",
  bodyClassName = "max-h-[calc(90vh-138px)] overflow-y-auto px-6 py-5",
  footer,
  children,
}: ModalShellProps) {
  return (
    <div
      className={`fixed inset-0 ${zIndexClassName} flex items-center justify-center ${overlayClassName} p-4`}
    >
      <div
        className={`app-modal-container relative max-h-[92vh] w-full ${SIZE_CLASS[size]} overflow-hidden flex flex-col ${containerClassName}`}
      >
        <DialogHeader
          title={title}
          subtitle={subtitle}
          onClose={onClose}
          closeDisabled={closeDisabled}
          actions={headerActions}
          className="px-6 py-4"
        />
        <div className={bodyClassName}>{children}</div>
        {footer ? <div className="app-modal-footer px-6 py-4">{footer}</div> : null}
      </div>
    </div>
  );
}
