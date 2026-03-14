import React from "react";
import { XMarkIcon } from "@heroicons/react/24/outline";
import IconButton from "./IconButton";

interface DialogHeaderProps {
  title: string;
  subtitle?: string;
  onClose: () => void;
  closeDisabled?: boolean;
  className?: string;
}

export default function DialogHeader({
  title,
  subtitle,
  onClose,
  closeDisabled = false,
  className = "",
}: DialogHeaderProps) {
  return (
    <div className={`app-modal-header flex items-center justify-between px-6 py-4 ${className}`}>
      <div>
        <h2 className="app-modal-title text-xl font-semibold">{title}</h2>
        {subtitle ? <p className="app-modal-subtitle text-sm">{subtitle}</p> : null}
      </div>
      <IconButton type="button" onClick={onClose} disabled={closeDisabled}>
        <XMarkIcon className="h-6 w-6" />
      </IconButton>
    </div>
  );
}
