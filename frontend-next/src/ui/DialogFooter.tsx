import React from "react";

interface DialogFooterProps {
  left?: React.ReactNode;
  right?: React.ReactNode;
  className?: string;
}

export default function DialogFooter({ left, right, className = "" }: DialogFooterProps) {
  const justifyClass = left && right ? "justify-between" : right ? "justify-end" : "justify-start";
  return (
    <div
      className={`app-modal-footer flex items-center ${justifyClass} px-6 py-4 ${className}`}
    >
      {left ? <div className="flex items-center gap-3">{left}</div> : null}
      {right ? <div className="flex items-center gap-2">{right}</div> : null}
    </div>
  );
}
