import {
  Activity,
  ArrowRight,
  Cpu,
  CircleDot,
  Flame,
  Gamepad2,
  HeartPulse,
  RotateCw,
  Sparkles,
} from "lucide-react";
import type { ControllerSnapshot } from "../types";
import type { PageKey } from "../components/Sidebar";
import { Button, Panel, SectionHeading, StatusPill } from "../components/Primitives";
import { PageHeader } from "../components/PageHeader";
import { ResourceCard } from "../components/ResourceCard";
import { ResourceControls, type WriteKind } from "../components/ResourceControls";
import type { TransportState } from "../useController";

export function DashboardPage({
  snapshot,
  transport,
  lastSyncAt,
  refreshBusy,
  writeBusy,
  onRefresh,
  onScan,
  onWrite,
  onNavigate,
}: {
  snapshot: ControllerSnapshot | null;
  transport: TransportState;
  lastSyncAt: number | null;
  refreshBusy: boolean;
  writeBusy: boolean;
  onRefresh: () => void;
  onScan: (active: boolean) => void;
  onWrite: (kind: WriteKind, amount?: number) => void;
  onNavigate: (page: PageKey) => void;
}) {
  const resources = snapshot?.resources;
  return (
    <>
      <PageHeader
        icon={Gamepad2}
        title="Dashboard"
        subtitle="Estado local del emulador y recursos validados."
      />
      <div className="metric-grid">
        <ResourceCard
          label="Vida"
          value={resources?.health_current ?? null}
          max={resources?.health_max ?? null}
          icon={HeartPulse}
          color="#38c98b"
          className="metric-health"
          stale={resources?.stale || transport !== "online"}
        />
        <ResourceCard
          label="Magia"
          value={resources?.magic ?? null}
          icon={Sparkles}
          color="#55a8ff"
          stale={resources?.stale || transport !== "online"}
        />
        <ResourceCard
          label="Furia de los dioses"
          value={resources?.rage ?? null}
          icon={Flame}
          color="#f19a45"
          stale={resources?.stale || transport !== "online"}
        />
        <ResourceCard
          label="Orbes rojos"
          value={resources?.red_orbs ?? null}
          icon={CircleDot}
          color="#f05d63"
          unit="orbes"
          stale={resources?.stale || transport !== "online"}
        />
      </div>

      <div className="dashboard-split">
        <Panel className="connection-card">
          <SectionHeading
            title="PCSX2"
            description="Estado obtenido mediante PINE."
            action={
              <Button className="button-small" onClick={onRefresh} disabled={refreshBusy || transport !== "online"}>
                <RotateCw size={15} /> {refreshBusy ? "Actualizando…" : "Conectar / actualizar"}
              </Button>
            }
          />
          <div className="connection-overview">
            <StatusPill
              tone={transport === "online" && snapshot?.connected ? "green" : transport === "online" ? "gold" : "red"}
              pulse={transport === "online" && snapshot?.connected === true}
            >
              {connectionLabel(snapshot, transport)}
            </StatusPill>
            <span className="connection-run-state">{runStateLabel(snapshot)}</span>
          </div>
          <div className="connection-meta-grid">
            <Meta label="Versión" value={snapshot?.emulator?.version ?? null} />
            <Meta label="Juego" value={snapshot?.emulator?.game_title ?? null} />
            <Meta label="Serial" value={snapshot?.emulator?.game_serial ?? null} />
            <Meta label="CRC" value={snapshot?.emulator?.game_crc ?? null} mono />
          </div>
          <div className={`sync-strip ${snapshot?.read_state === "read_ok" ? "sync-good" : ""}`}>
            <span className="sync-led" />
            <span>{snapshot?.message ?? "Esperando el estado del backend local."}</span>
            <span className="sync-time">{lastSyncAt ? `Respuesta ${formatTime(lastSyncAt)}` : "Sin respuesta"}</span>
          </div>
        </Panel>

        <Panel className="scan-summary-card">
          <SectionHeading
            title="Escaneo automático"
            description="Lecturas serializadas por el worker compartido."
          />
          <div className="scan-summary-state">
            <div className={`scan-orb ${snapshot?.scan.active ? "scan-orb-active" : ""}`}>
              <Activity size={23} />
            </div>
            <div>
              <strong>{snapshot ? snapshot.scan.active ? "Monitoreo activo" : "Monitoreo pausado" : "Esperando estado"}</strong>
              <p>Intervalo configurado: {snapshot ? `${snapshot.scan.interval_ms} ms` : "No disponible"}</p>
            </div>
          </div>
          <div className="scan-summary-actions">
            <Button tone="secondary" onClick={() => onScan(false)} disabled={!snapshot?.scan.active || transport !== "online"}>
              Pausar
            </Button>
            <Button onClick={() => onScan(true)} disabled={!snapshot || snapshot.scan.active || transport !== "online"}>
              Iniciar / reanudar
            </Button>
          </div>
          <button className="text-link" onClick={() => onNavigate("scan")}>
            Ver estado del escaneo <ArrowRight size={15} />
          </button>
        </Panel>
      </div>

      <ResourceControls
        snapshot={snapshot}
        busy={writeBusy}
        onRequestWrite={onWrite}
        compact
      />

      <Panel className="tools-shortcuts">
        <SectionHeading
          title="Herramientas"
          description="Diagnóstico disponible y escáner general pendiente."
        />
        <div className="shortcut-grid">
          <button className="shortcut-card shortcut-pending" onClick={() => onNavigate("scanner")}>
            <div className="shortcut-icon"><Cpu size={20} /></div>
            <div><strong>Escáner de memoria</strong><p>Función pendiente · sin lecturas generales</p></div>
            <ArrowRight size={16} />
          </button>
          <button className="shortcut-card" onClick={() => onNavigate("diagnostic")}>
            <div className="shortcut-icon"><Activity size={20} /></div>
            <div><strong>Diagnóstico de memoria</strong><p>Capturas Float32 de direcciones candidatas</p></div>
            <ArrowRight size={16} />
          </button>
        </div>
      </Panel>
    </>
  );
}

function Meta({ label, value, mono = false }: { label: string; value: string | null; mono?: boolean }) {
  return (
    <div className="meta-item">
      <span>{label}</span>
      <strong className={mono ? "font-mono" : ""}>{value ?? "No disponible"}</strong>
    </div>
  );
}

export function connectionLabel(snapshot: ControllerSnapshot | null, transport: TransportState) {
  if (transport !== "online") {
    return transport === "connecting" ? "Conectando API local" : "Canal en vivo desconectado";
  }
  if (!snapshot) return "Consultando PCSX2";
  if (snapshot.read_state === "no_connection") return "Sin conexión PINE";
  if (snapshot.read_state === "emulator_closed") return "Emulador cerrado";
  if (!snapshot.connected) return "Desconectado";
  if (snapshot.read_state === "game_not_started") return "Juego no iniciado";
  if (snapshot.read_state === "unsupported_game") return "CRC no compatible";
  if (snapshot.read_state === "game_paused") return "Juego pausado";
  return "Conectado";
}

export function runStateLabel(snapshot: ControllerSnapshot | null): string {
  if (!snapshot?.connected || !snapshot.emulator) return "Estado del emulador no disponible";
  if (snapshot.emulator.state === "running") return "Ejecutándose";
  if (snapshot.emulator.state === "paused") return "Pausado";
  return "Apagado";
}

function formatTime(timestamp: number) {
  return new Intl.DateTimeFormat("es", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  }).format(timestamp);
}
