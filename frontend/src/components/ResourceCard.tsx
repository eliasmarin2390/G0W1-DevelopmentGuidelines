import type { CSSProperties } from "react";
import type { LucideIcon } from "lucide-react";
import { EmptyValue } from "./Primitives";

interface ResourceCardProps {
  label: string;
  value: number | null;
  max?: number | null;
  icon: LucideIcon;
  color: string;
  className?: string;
  unit?: string;
  stale?: boolean;
}

export function ResourceCard({
  label,
  value,
  max,
  icon: Icon,
  color,
  className = "",
  unit,
  stale = false,
}: ResourceCardProps) {
  const style = { "--resource-accent": color } as CSSProperties;
  const progress =
    value !== null && max !== null && max !== undefined && max > 0
      ? Math.max(0, Math.min(100, (value / max) * 100))
      : null;
  return (
    <article className={`resource-card ${className}`.trim()} style={style}>
      <div className="resource-card-top">
        <span className="resource-label">{label}</span>
        <div className="resource-icon-wrap">
          <Icon size={23} strokeWidth={1.8} aria-hidden="true" />
        </div>
      </div>
      <div className="resource-value-row">
        {value === null ? (
          <EmptyValue />
        ) : (
          <>
            <span className="resource-value">{formatNumber(value)}</span>
            {max !== undefined && max !== null && (
              <span className="resource-maximum">/ {formatNumber(max)}</span>
            )}
            {unit && <span className="resource-unit">{unit}</span>}
          </>
        )}
      </div>
      {progress !== null && (
        <div
          className="progress-track"
          role="progressbar"
          aria-valuenow={progress}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label={`${label}: ${formatNumber(value ?? 0)} de ${formatNumber(max ?? 0)}`}
        >
          <div className="progress-fill" style={{ width: `${progress}%` }} />
        </div>
      )}
      <div className="resource-card-foot">
        <span className="resource-live-dot" />
        {value === null
          ? "Esperando lectura validada"
          : stale
            ? "Valor real · última lectura"
            : "Valor real · lectura validada"}
      </div>
    </article>
  );
}

export function formatNumber(value: number): string {
  return new Intl.NumberFormat("es", { maximumFractionDigits: 2 }).format(value);
}
