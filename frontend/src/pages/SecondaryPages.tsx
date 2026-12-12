import {
  Activity,
  ArrowUpRight,
  Cpu,
  Gamepad2,
  HardDrive,
  Pause,
  Play,
  Search,
  Wifi,
} from "lucide-react";
import type { ControllerSnapshot } from "../types";
import type { PageKey } from "../components/Sidebar";
import { Button, Panel, SectionHeading, StatusPill } from "../components/Primitives";
import { PageHeader } from "../components/PageHeader";
import { ResourceControls, type WriteKind } from "../components/ResourceControls";
import type { TransportState } from "../useController";
import { connectionLabel, runStateLabel } from "./DashboardPage";

export function ConnectionPage({
  snapshot,
  transport,
  lastSyncAt,
  refreshBusy,
  onRefresh,
}: {
  snapshot: ControllerSnapshot | null;
  transport: TransportState;
  lastSyncAt: number | null;
  refreshBusy: boolean;
  onRefresh: () => void;
}) {
  const gameState = snapshot?.emulator;
  const stateTone = transport === "online" && snapshot?.connected ? "green" : transport === "online" ? "gold" : "red";
  return (
    <>
      <PageHeader icon={Wifi} title="Conexión PCSX2" subtitle="Estado, información del juego y sincronización de memoria." trail="Dashboard" />
      <Panel className="connection-detail-panel">
        <div className="connection-detail-top">
          <div>
            <p className="eyebrow">Conexión del emulador</p>
            <h2>{connectionLabel(snapshot, transport)}</h2>
            <div className="connection-state-line">
              <StatusPill tone={stateTone} pulse={transport === "online" && snapshot?.connected === true}>{connectionLabel(snapshot, transport)}</StatusPill>
              <span><span className="tiny-separator" />{runStateLabel(snapshot)}</span>
            </div>
          </div>
          <Button onClick={onRefresh} disabled={refreshBusy || transport !== "online"}><Wifi size={16} /> {refreshBusy ? "Actualizando…" : "Conectar / actualizar"}</Button>
        </div>
        <div className="connection-detail-grid">
          <InfoTile icon={HardDrive} label="Emulador" title={gameState?.version ?? "No disponible"} subtitle="Consulta mediante PINE" />
          <InfoTile icon={Gamepad2} label="Juego detectado" title={gameState?.game_title ?? "No disponible"} subtitle={gameState?.state === "running" ? "Sesión activa" : gameState?.state === "paused" ? "Sesión pausada" : "Sin juego en ejecución"} accent="gold" />
          <InfoTile label="Serial del juego" title={gameState?.game_serial ?? "No disponible"} subtitle="Identificador informado por PINE" />
          <InfoTile label="Código CRC" title={gameState?.game_crc ?? "No disponible"} subtitle="Validado por los casos de uso" mono />
        </div>
        <div className={`memory-sync ${snapshot?.read_state === "read_ok" ? "memory-sync-good" : ""}`}>
          <div className="memory-sync-icon"><Activity size={18} /></div>
          <div className="memory-sync-copy">
            <strong>{memorySyncLabel(snapshot)}</strong>
            <span>{snapshot?.message ?? "Todavía no hay una respuesta del backend."}</span>
          </div>
          <div className="memory-sync-time">
            <span>Última respuesta</span>
            <strong>{lastSyncAt ? formatDateTime(lastSyncAt) : "No disponible"}</strong>
          </div>
        </div>
        <div className="connection-checklist">
          <CheckLine done={snapshot?.connected === true} label="Proceso PCSX2" detail={snapshot?.connected ? "Detectado" : "Sin confirmar"} />
          <CheckLine done={snapshot?.read_state === "read_ok" || snapshot?.read_state === "game_paused"} label="Enlace PINE / lectura" detail={snapshot?.message ?? "Pendiente"} />
          <CheckLine done={snapshot?.read_state === "read_ok"} label="CRC y recursos" detail={snapshot?.resources.game_crc ?? "Sin lectura validada"} />
        </div>
      </Panel>
    </>
  );
}

export function ResourcesPage({
  snapshot,
  busy,
  onWrite,
}: {
  snapshot: ControllerSnapshot | null;
  busy: boolean;
  onWrite: (kind: WriteKind, amount?: number) => void;
}) {
  return (
    <>
      <PageHeader icon={Gamepad2} title="Controles de recursos" subtitle="Operaciones confirmadas y verificadas por el backend." trail="Dashboard" />
      <ResourceControls snapshot={snapshot} busy={busy} onRequestWrite={onWrite} />
      <div className="operation-note">
        <span className="note-led" />
        <span>{snapshot?.read_state === "read_ok" ? "Lectura correcta · valores reales recibidos del backend." : snapshot?.message ?? "Los recursos estarán disponibles tras una lectura validada."}</span>
      </div>
    </>
  );
}

export function ScanPage({
  snapshot,
  lastSyncAt,
  busy,
  onScan,
}: {
  snapshot: ControllerSnapshot | null;
  lastSyncAt: number | null;
  busy: boolean;
  onScan: (active: boolean) => void;
}) {
  const active = snapshot?.scan.active ?? false;
  return (
    <>
      <PageHeader icon={Activity} title="Estado del escaneo" subtitle="Monitoreo automático del dashboard mediante el worker compartido." trail="Dashboard" />
      <Panel className="scan-monitor-panel">
        <SectionHeading title="Monitor de escaneo automático" description="El estado se deriva de las respuestas reales del worker." />
        <div className={`scan-status-banner ${active ? "scan-banner-active" : "scan-banner-paused"}`}>
          <div className="scan-banner-symbol"><Activity size={27} /></div>
          <div className="scan-banner-copy">
            <span className="eyebrow">Estado actual</span>
            <h2>{active ? "Escaneo activo" : "Escaneo pausado"}</h2>
            <p>{active ? `Consultas programadas cada ${snapshot?.scan.interval_ms ?? 250} ms.` : "No se harán lecturas automáticas mientras esté pausado."}</p>
          </div>
          <div className="scan-banner-actions">
            <Button tone="secondary" onClick={() => onScan(false)} disabled={!active || busy || !snapshot}><Pause size={15} /> Pausar</Button>
            <Button onClick={() => onScan(true)} disabled={active || busy || !snapshot}><Play size={15} /> Iniciar / reanudar</Button>
          </div>
        </div>

        <div className="scan-facts-grid">
          <FactCard label="Intervalo configurado" value={snapshot ? `${snapshot.scan.interval_ms} ms` : "No disponible"} detail={snapshot ? "Configuración del worker" : "Esperando respuesta del backend"} />
          <FactCard label="Estado de lectura" value={readStateLabel(snapshot?.read_state)} detail={snapshot?.message ?? "Sin respuesta recibida"} positive={snapshot?.read_state === "read_ok"} />
          <FactCard label="Origen de memoria" value="PCSX2 · EEmem" detail="Acceso directo administrado por Python" />
          <FactCard label="Última respuesta" value={lastSyncAt ? formatDateTime(lastSyncAt) : "No disponible"} detail="Hora local de recepción en esta interfaz" />
        </div>

        <div className="scan-honesty-panel">
          <div className="scan-honesty-icon"><Activity size={20} /></div>
          <div><strong>Sin actividad gráfica simulada</strong><p>El backend no transmite una serie temporal; esta pantalla muestra solo el intervalo y el último estado comunicado.</p></div>
        </div>
      </Panel>
    </>
  );
}

export function ToolsPage({ onNavigate }: { onNavigate: (page: PageKey) => void }) {
  return (
    <>
      <PageHeader icon={Cpu} title="Herramientas" subtitle="Diagnóstico de solo lectura y utilidades disponibles." trail="Dashboard" />
      <div className="tools-page-grid">
        <article className="tool-feature-card tool-feature-pending">
          <div className="tool-art tool-art-search"><Search size={70} strokeWidth={1.1} /></div>
          <div className="tool-feature-content">
            <span className="status-pill status-gold"><span className="status-dot" />Pendiente</span>
            <h2>Escáner de memoria</h2>
            <p>La búsqueda general de valores aún no está implementada. Esta sección no accede a memoria.</p>
            <Button tone="secondary" disabled><Search size={16} /> Función pendiente <ArrowUpRight size={15} /></Button>
          </div>
        </article>
        <article className="tool-feature-card">
          <div className="tool-art tool-art-diagnostic"><Cpu size={70} strokeWidth={1.1} /></div>
          <div className="tool-feature-content">
            <span className="status-pill status-green"><span className="status-dot" />Solo lectura</span>
            <h2>Diagnóstico de memoria</h2>
            <p>Captura muestras Float32 en direcciones EE que indiques y conserva sus resultados en esta sesión.</p>
            <Button onClick={() => onNavigate("diagnostic")}><Cpu size={16} /> Abrir diagnóstico <ArrowUpRight size={15} /></Button>
          </div>
        </article>
      </div>
    </>
  );
}

function InfoTile({
  icon: Icon,
  label,
  title,
  subtitle,
  accent,
  mono = false,
}: {
  icon?: typeof HardDrive;
  label: string;
  title: string;
  subtitle: string;
  accent?: "gold";
  mono?: boolean;
}) {
  return (
    <article className={`info-tile ${accent === "gold" ? "info-tile-gold" : ""}`}>
      <div className="info-tile-label">{label}{Icon && <Icon size={17} />}</div>
      <strong className={mono ? "font-mono" : ""}>{title}</strong>
      <span>{subtitle}</span>
    </article>
  );
}

function CheckLine({ done, label, detail }: { done: boolean; label: string; detail: string }) {
  return (
    <div className="check-line">
      <span className={`check-mark ${done ? "check-mark-done" : ""}`}>{done ? "✓" : "·"}</span>
      <span className="check-label">{label}</span>
      <span className="check-detail">{detail}</span>
    </div>
  );
}

function FactCard({
  label,
  value,
  detail,
  positive = false,
}: {
  label: string;
  value: string;
  detail: string;
  positive?: boolean;
}) {
  return (
    <article className="scan-fact-card">
      <span>{label}</span>
      <strong className={positive ? "text-emerald-300" : ""}>{value}</strong>
      <small>{detail}</small>
    </article>
  );
}

function readStateLabel(state: ControllerSnapshot["read_state"] | undefined) {
  const labels: Record<ControllerSnapshot["read_state"], string> = {
    not_read: "Esperando primera lectura",
    no_connection: "Sin conexión PINE",
    emulator_closed: "PCSX2 cerrado",
    game_not_started: "Juego no iniciado",
    game_paused: "Juego pausado",
    unsupported_game: "CRC no compatible",
    read_ok: "Lectura correcta · valores reales",
    read_error: "Error de lectura",
    cancelled: "Lectura cancelada",
  };
  return state ? labels[state] : "No disponible";
}

function memorySyncLabel(snapshot: ControllerSnapshot | null) {
  if (!snapshot) return "Enlace de memoria sin estado";
  if (snapshot.read_state === "read_ok") return "Enlace de memoria activo · sincronizado";
  if (snapshot.read_state === "game_paused") return "Juego pausado · se conserva la última lectura";
  return readStateLabel(snapshot.read_state);
}

function formatDateTime(timestamp: number) {
  return new Intl.DateTimeFormat("es", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  }).format(timestamp);
}
