import {
  Activity,
  Cpu,
  Flame,
  Gamepad2,
  Grid2X2,
  HeartPulse,
  LogOut,
  Search,
  Settings2,
  Sparkles,
  Wifi,
  Wrench,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import type { ControllerSnapshot } from "../types";

export type PageKey =
  | "dashboard"
  | "connection"
  | "resources"
  | "scan"
  | "tools"
  | "scanner"
  | "diagnostic";

const navigation: { key: PageKey; label: string; icon: LucideIcon; section: string }[] = [
  { key: "dashboard", label: "Dashboard", icon: Grid2X2, section: "Workspace" },
  { key: "connection", label: "Conexión PCSX2", icon: Wifi, section: "Workspace" },
  { key: "resources", label: "Recursos", icon: Gamepad2, section: "Workspace" },
  { key: "scan", label: "Estado del escaneo", icon: Activity, section: "Monitoreo" },
  { key: "tools", label: "Herramientas", icon: Wrench, section: "Herramientas" },
  { key: "scanner", label: "Escáner de memoria", icon: Search, section: "Herramientas" },
  { key: "diagnostic", label: "Diagnóstico de memoria", icon: Cpu, section: "Herramientas" },
];

export function Sidebar({
  page,
  onNavigate,
  snapshot,
  onShutdown,
}: {
  page: PageKey;
  onNavigate: (page: PageKey) => void;
  snapshot: ControllerSnapshot | null;
  onShutdown: () => void;
}) {
  const sections = [...new Set(navigation.map((item) => item.section))];
  return (
    <aside className="sidebar">
      <div className="brand-block">
        <div className="brand-mark">
          <span className="brand-glyph">Ω</span>
        </div>
        <div>
          <div className="brand-name">GOW1</div>
          <div className="brand-caption">LOCAL CONTROLLER</div>
        </div>
      </div>

      <div className="sidebar-nav">
        {sections.map((section) => (
          <div className="nav-section" key={section}>
            <p className="nav-section-label">{section}</p>
            {navigation
              .filter((item) => item.section === section)
              .map(({ key, label, icon: Icon }) => (
                <button
                  className={`nav-item ${page === key ? "nav-item-active" : ""}`}
                  key={key}
                  onClick={() => onNavigate(key)}
                  aria-current={page === key ? "page" : undefined}
                >
                  <Icon size={17} strokeWidth={1.8} aria-hidden="true" />
                  <span>{label}</span>
                  {key === "resources" && (
                    <span className="nav-resource-icons" aria-hidden="true">
                      <HeartPulse size={12} />
                      <Sparkles size={12} />
                      <Flame size={12} />
                    </span>
                  )}
                </button>
              ))}
          </div>
        ))}
      </div>

      <div className="sidebar-footer">
        <div className="sidebar-footer-label">PCSX2 · CONTROL LOCAL</div>
        <div className="sidebar-connection">
          <span className={`connection-indicator ${snapshot?.connected ? "connected" : ""}`} />
          {snapshot?.connected ? "Emulador conectado" : "Esperando conexión"}
        </div>
        <div className="sidebar-local">
          <Settings2 size={13} />
          <span>Solo en este equipo</span>
        </div>
        <button className="sidebar-exit" onClick={onShutdown}>
          <LogOut size={14} />
          <span>Salir de la aplicación</span>
        </button>
      </div>
    </aside>
  );
}
