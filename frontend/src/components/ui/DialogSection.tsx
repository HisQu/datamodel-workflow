import React from "react";

interface DialogSectionProps {
  title: string;
  description?: string;
  className?: string;
  children: React.ReactNode;
}

export default function DialogSection({
  title,
  description,
  className = "",
  children,
}: DialogSectionProps) {
  return (
    <section className={`app-card p-4 ${className}`}>
      <h3 className="app-modal-title mb-3 text-lg font-semibold">{title}</h3>
      {description ? <p className="app-text-muted mb-3 text-sm">{description}</p> : null}
      {children}
    </section>
  );
}
