import React from "react";
import { XMarkIcon } from "@heroicons/react/24/outline";

type ModalSize = "md" | "lg" | "xl" | "2xl" | "4xl" | "5xl";

interface ModalShellProps {
  title: string;
  subtitle?: string;
  onClose: () => void;
  closeDisabled?: boolean;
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
};

export default function ModalShell({
  title,
  subtitle,
  onClose,
  closeDisabled = false,
  size = "2xl",
  zIndexClassName = "z-50",
  overlayClassName = "bg-black/40",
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
        className={`relative max-h-[92vh] w-full ${SIZE_CLASS[size]} overflow-hidden rounded-xl bg-white shadow-xl ${containerClassName}`}
      >
        <div className="flex items-center justify-between border-b border-gray-200 px-6 py-4">
          <div>
            <h2 className="text-xl font-semibold text-gray-900">{title}</h2>
            {subtitle ? <p className="text-sm text-gray-600">{subtitle}</p> : null}
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={closeDisabled}
            className="rounded-md p-2 text-gray-500 hover:bg-gray-100 hover:text-gray-700 disabled:cursor-not-allowed disabled:opacity-40"
          >
            <XMarkIcon className="h-5 w-5" />
          </button>
        </div>
        <div className={bodyClassName}>{children}</div>
        {footer ? <div className="border-t border-gray-200 px-6 py-4">{footer}</div> : null}
      </div>
    </div>
  );
}

