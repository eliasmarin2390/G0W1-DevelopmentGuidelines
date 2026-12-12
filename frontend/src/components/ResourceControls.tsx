import { useState } from "react";
import {
  CirclePlus,
  Flame,
  HeartPulse,
  RotateCcw,
  Sparkles,
} from "lucide-react";
import type { ControllerSnapshot } from "../types";
import { Button, Panel, SectionHeading } from "./Primitives";
import { formatNumber } from "./ResourceCard";

export type WriteKind = "health" | "orbs" | "magic" | "rage";

export function ResourceControls({
  snapshot,
  busy,
  onRequestWrite,
  compact = false,
}: {
  snapshot: ControllerSnapshot | null;
  busy: boolean;
  onRequestWrite: (kind: WriteKind, amount?: number) => void;
  compact?: boolean;
}) {
  const [orbsAmount, setOrbsAmount] = useState("5000");
  const resources = snapshot?.resources;
  const current = (value: number | null | undefined) =>
    value === null || value === undefined ? "—" : formatNumber(value);

  return (
    <Panel className={`resource-controls ${compact ? "resource-controls-compact" : ""}`}>
      <SectionHeading
        title="Controles de recursos"
        description="Las operaciones requieren confirmación y verificación del backend."
      />
      <div
        className={`resource-read-status ${snapshot?.read_state === "read_ok" ? "resource-read-good" : ""}`}
        role="status"
      >
        <span />
        {resourceReadMessage(snapshot)}
      </div>
      <div className="control-grid">
        <article className="control-card control-health">
          <div className="control-card-heading">
            <span className="control-icon"><HeartPulse size={20} /></span>
            <div>
              <span className="control-label">Vida</span>
              <strong>
                {current(resources?.health_current)}
                {resources?.health_max !== null && resources?.health_max !== undefined
                  ? ` / ${current(resources.health_max)}`
                  : ""}
              </strong>
            </div>
          </div>
          <Button disabled={busy} onClick={() => onRequestWrite("health")}>
            <RotateCcw size={16} /> Restaurar vida
          </Button>
        </article>

        <article className="control-card control-orbs">
          <div className="control-card-heading">
            <span className="control-icon"><span className="orb-glyph">◉</span></span>
            <div>
              <span className="control-label">Orbes rojos</span>
              <strong>{current(resources?.red_orbs)}</strong>
            </div>
          </div>
          <div className="orb-input-row">
            <label htmlFor="orbs-amount">Cantidad</label>
            <input
              id="orbs-amount"
              type="number"
              min="1"
              max="2147483647"
              step="1"
              value={orbsAmount}
              onChange={(event) => setOrbsAmount(event.target.value)}
              aria-label="Cantidad de orbes rojos que se añadirán"
            />
            <Button
              disabled={
                busy ||
                !Number.isSafeInteger(Number(orbsAmount)) ||
                Number(orbsAmount) <= 0 ||
                Number(orbsAmount) > 2147483647
              }
              onClick={() => onRequestWrite("orbs", Number(orbsAmount))}
            >
              <CirclePlus size={16} /> Añadir
            </Button>
          </div>
        </article>

        <article className="control-card control-magic">
          <div className="control-card-heading">
            <span className="control-icon"><Sparkles size={20} /></span>
            <div>
              <span className="control-label">Magia</span>
              <strong>{current(resources?.magic)}</strong>
            </div>
          </div>
          <Button tone="secondary" disabled={busy} onClick={() => onRequestWrite("magic")}>
            <RotateCcw size={16} /> Restaurar magia
          </Button>
        </article>

        <article className="control-card control-rage">
          <div className="control-card-heading">
            <span className="control-icon"><Flame size={20} /></span>
            <div>
              <span className="control-label">Furia de los dioses</span>
              <strong>{current(resources?.rage)}</strong>
            </div>
          </div>
          <Button tone="secondary" disabled={busy} onClick={() => onRequestWrite("rage")}>
            <RotateCcw size={16} /> Restaurar furia
          </Button>
        </article>
      </div>
    </Panel>
  );
}

function resourceReadMessage(snapshot: ControllerSnapshot | null): string {
  if (!snapshot) return "Esperando valores reales del backend local.";
  if (snapshot.read_state === "read_ok") return "Lectura correcta · recursos reales validados.";
  if (snapshot.read_state === "game_paused") return "Juego pausado · se conservan los últimos valores reales.";
  if (snapshot.resources.stale) return snapshot.message || "Mostrando la última lectura conocida.";
  return snapshot.message;
}
