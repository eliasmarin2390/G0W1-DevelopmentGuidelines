import type { LucideIcon } from "lucide-react";

export function PageHeader({
  icon: Icon,
  title,
  subtitle,
  trail,
}: {
  icon: LucideIcon;
  title: string;
  subtitle: string;
  trail?: string;
}) {
  return (
    <header className="page-header">
      <div className="page-header-icon"><Icon size={20} strokeWidth={1.8} /></div>
      <div className="min-w-0">
        <div className="page-header-title-row">
          <h1>{title}</h1>
          {trail && <span className="page-trail">/ {trail}</span>}
        </div>
        <p>{subtitle}</p>
      </div>
    </header>
  );
}
