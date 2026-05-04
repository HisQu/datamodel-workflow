import React from "react";
import AppButton from "./ui/AppButton";
import ModalShell from "./ui/ModalShell";

interface ConfirmDialogProps {
  isOpen: boolean;
  title: string;
  message: string;
  confirmText?: string;
  cancelText?: string;
  isDangerous?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
  isLoading?: boolean;
  children?: React.ReactNode;
}

const ConfirmDialog: React.FC<ConfirmDialogProps> = ({
  isOpen,
  title,
  message,
  confirmText = "Confirm",
  cancelText = "Cancel",
  isDangerous = false,
  onConfirm,
  onCancel,
  isLoading = false,
  children,
}) => {
  if (!isOpen) {
    return null;
  }

  return (
    <ModalShell
      title={title}
      onClose={onCancel}
      closeDisabled={isLoading}
      size="md"
      bodyClassName="px-6 py-4"
      footer={
        <div className="flex justify-end gap-2">
          <AppButton onClick={onCancel} disabled={isLoading} variant="secondary">
            {cancelText}
          </AppButton>
          <AppButton
            onClick={onConfirm}
            disabled={isLoading}
            variant={isDangerous ? "danger" : "primary"}
          >
            {isLoading ? "Processing..." : confirmText}
          </AppButton>
        </div>
      }
    >
      <p className="app-text-muted text-sm">{message}</p>
      {children ? <div className="mt-4">{children}</div> : null}
    </ModalShell>
  );
};

export default ConfirmDialog;
