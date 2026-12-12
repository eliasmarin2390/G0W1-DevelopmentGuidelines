import type { ButtonHTMLAttributes, ReactNode } from "react";
import { CheckCircle2, CircleAlert, Info, LoaderCircle, X } from "lucide-react";
import type { ToastMessage } from "../types";

export function Button({
  tone = "primary",
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  tone?: "primary" | "secondary" | "ghost" | "danger";
}) {
  return (
    <button
      className={`button button-${tone} ${className}`.trim()}
      {...props}
    />
  );
}

export function Panel({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return <section className={`panel ${className}`.trim()}>{children}</section>;
}

export function SectionHeading({
  title,
  description,
  action,
}: {
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="section-heading">
      <div>
        <h2>{title}</h2>
        {description && <p>{description}</p>}
      </div>
      {action}
    </div>
  );
}

export function StatusPill({
  tone,
  children,
  pulse = false,
}: {
  tone: "green" | "gold" | "red" | "blue" | "orange" | "muted";
  children: ReactNode;
  pulse?: boolean;
}) {
  return (
    <span className={`status-pill status-${tone}`}>
      <span className={`status-dot ${pulse ? "status-pulse" : ""}`} />
      {children}
    </span>
  );
}

export function LoadingMark() {
  return <LoaderCircle className="spin h-4 w-4" aria-hidden="true" />;
}

export function Toast({
  toast,
  onDismiss,
}: {
  toast: ToastMessage | null;
  onDismiss: () => void;
}) {
  if (!toast) return null;
  const Icon =
    toast.tone === "success"
      ? CheckCircle2
      : toast.tone === "error"
        ? CircleAlert
        : Info;
  return (
    <aside className={`toast toast-${toast.tone}`} role="status" aria-live="polite">
      <Icon className="toast-icon" size={19} aria-hidden="true" />
      <div className="min-w-0 flex-1">
        <strong>{toast.title}</strong>
        <p>{toast.message}</p>
      </div>
      <button
        className="icon-button"
        onClick={onDismiss}
        aria-label="Cerrar notificación"
      >
        <X size={16} />
      </button>
    </aside>
  );
}

export function EmptyValue({ label = "No disponible" }: { label?: string }) {
  return <span className="empty-value">{label}</span>;
}
