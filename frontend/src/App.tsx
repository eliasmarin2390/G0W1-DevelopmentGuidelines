import { useState, type ReactNode } from "react";
import {
  Activity,
  AlertTriangle,
  Cpu,
  Gamepad2,
} from "lucide-react";
import { ConfirmDialog, type WriteConfirmation } from "./components/ConfirmDialog";
import { Button, Panel, StatusPill, Toast } from "./components/Primitives";
import { Sidebar, type PageKey } from "./components/Sidebar";
import { DiagnosticPage } from "./pages/DiagnosticPage";
import { DashboardPage } from "./pages/DashboardPage";
import { ConnectionPage, ResourcesPage, ScanPage, ToolsPage } from "./pages/SecondaryPages";
import { useController } from "./useController";
import type { WriteKind } from "./components/ResourceControls";

const writePaths: Record<WriteKind, string> = {
  health: "/resources/health/restore",
  orbs: "/resources/orbs/add",
  magic: "/resources/magic/restore",
  rage: "/resources/rage/restore",
};

const writeKinds: Record<WriteKind, string> = {
  health: "restore_health",
  orbs: "add_red_orbs",
  magic: "restore_magic",
  rage: "restore_rage",
};

const pageTitles: Record<PageKey, string> = {
  dashboard: "Dashboard",
  connection: "Conexión PCSX2",
  resources: "Controles de recursos",
  scan: "Estado del escaneo",
  tools: "Herramientas",
  scanner: "Escáner de memoria",
  diagnostic: "Diagnóstico de memoria",
};

export default function App() {
  const controller = useController();
  const [page, setPage] = useState<PageKey>("dashboard");
  const [confirmation, setConfirmation] = useState<WriteConfirmation | null>(null);
  const writeIsPending =
    controller.writeBusy ||
    Object.values(controller.pendingOperations).some(
      (operation) => operation.kind !== "refresh" && operation.kind !== "diagnostic",
    );
  const refreshIsPending =
    controller.refreshBusy ||
    Object.values(controller.pendingOperations).some((item) => item.kind === "refresh");

  function requestWrite(kind: WriteKind, amount?: number) {
    setConfirmation({ kind, amount });
  }

  function requestShutdown() {
    if (window.confirm("¿Cerrar GOW1 Local Controller y detener el backend local?")) {
      void controller.shutdown();
    }
  }

  function confirmWrite() {
    if (!confirmation) return;
    const { kind, amount } = confirmation;
    const body: Record<string, number | boolean> = { confirmed: true };
    if (kind === "orbs" && amount !== undefined) body.amount = amount;
    void controller.write(writePaths[kind], body, writeKinds[kind]);
    setConfirmation(null);
  }

  let content: ReactNode = null;
  switch (page) {
    case "dashboard":
      content = (
        <DashboardPage
          snapshot={controller.snapshot}
          transport={controller.transport}
          lastSyncAt={controller.lastSyncAt}
          refreshBusy={refreshIsPending}
          writeBusy={writeIsPending || controller.transport !== "online"}
          onRefresh={controller.refresh}
          onScan={(active) => void controller.setScanning(active)}
          onWrite={requestWrite}
          onNavigate={setPage}
        />
      );
      break;
    case "connection":
      content = (
        <ConnectionPage
          snapshot={controller.snapshot}
          transport={controller.transport}
          lastSyncAt={controller.lastSyncAt}
          refreshBusy={refreshIsPending}
          onRefresh={controller.refresh}
        />
      );
      break;
    case "resources":
      content = (
        <ResourcesPage
          snapshot={controller.snapshot}
          busy={writeIsPending || controller.transport !== "online"}
          onWrite={requestWrite}
        />
      );
      break;
    case "scan":
      content = (
        <ScanPage
          snapshot={controller.snapshot}
          lastSyncAt={controller.lastSyncAt}
          busy={controller.scanBusy || controller.transport !== "online"}
          onScan={(active) => void controller.setScanning(active)}
        />
      );
      break;
    case "scanner":
      content = <ScannerPendingPage />;
      break;
    case "tools":
      content = <ToolsPage onNavigate={setPage} />;
      break;
    case "diagnostic":
      content = (
        <DiagnosticPage
          captures={controller.diagnostics}
          busy={controller.diagnosticBusy || Object.values(controller.pendingOperations).some((item) => item.kind === "diagnostic")}
          onCapture={(label, addresses) => void controller.captureDiagnostic(label, addresses)}
        />
      );
      break;
  }

  return (
    <div className="app-shell">
      <Sidebar
        page={page}
        onNavigate={setPage}
        snapshot={controller.snapshot}
        onShutdown={requestShutdown}
      />
      <div className="main-column">
        <header className="topbar">
          <div className="topbar-crumb">
            <span className="topbar-icon"><Gamepad2 size={16} /></span>
            <span>GOW1 LOCAL CONTROLLER</span>
            <span className="crumb-divider">/</span>
            <strong>{pageTitles[page]}</strong>
          </div>
          <div className="topbar-status">
            <span className="local-only-label"><span className="local-only-led" />LOCAL</span>
            <StatusPill
              tone={controller.transport === "online" ? "green" : controller.transport === "connecting" ? "gold" : "red"}
              pulse={controller.transport === "online"}
            >
              {transportLabel(controller.transport)}
            </StatusPill>
          </div>
        </header>
        <main className="page-content">
          {controller.transport === "offline" && (
            <div className="backend-alert" role="status">
              <AlertTriangle size={17} />
              <span>Canal de eventos desconectado. Reintentando conexión automáticamente.</span>
            </div>
          )}
          {content}
          <footer className="main-footer">
            <span>GOW1 LOCAL CONTROLLER <span>·</span> PCSX2</span>
            <span>Las operaciones de memoria permanecen en el backend local.</span>
          </footer>
        </main>
      </div>
      <ConfirmDialog
        confirmation={confirmation}
        busy={controller.writeBusy}
        onCancel={() => setConfirmation(null)}
        onConfirm={confirmWrite}
      />
      <Toast toast={controller.toast} onDismiss={controller.clearToast} />
    </div>
  );
}

function ScannerPendingPage() {
  return (
    <>
      <div className="page-header">
        <div className="page-header-icon"><Cpu size={20} /></div>
        <div><h1>Escáner de memoria</h1><p>Herramienta de búsqueda general pendiente de implementación.</p></div>
      </div>
      <Panel className="scanner-pending-panel">
        <div className="scanner-pending-art"><Cpu size={58} strokeWidth={1.1} /></div>
        <StatusPill tone="gold">Función pendiente</StatusPill>
        <h2>El escáner general todavía no está disponible</h2>
        <p>Esta pantalla no realiza lecturas adicionales ni búsquedas sobre la memoria. El dashboard y el diagnóstico conservan únicamente sus operaciones actuales.</p>
        <Button tone="secondary" disabled><Activity size={16} /> Sin operación disponible</Button>
      </Panel>
    </>
  );
}

function transportLabel(transport: ReturnType<typeof useController>["transport"]) {
  if (transport === "online") return "En vivo";
  if (transport === "connecting") return "Conectando";
  if (transport === "reconnecting") return "Reconectando";
  return "Sin señal";
}
