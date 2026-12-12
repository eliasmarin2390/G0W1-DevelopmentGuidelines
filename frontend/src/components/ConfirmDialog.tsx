import { useEffect } from "react";
import { AlertTriangle, X } from "lucide-react";
import { Button } from "./Primitives";
import type { WriteKind } from "./ResourceControls";

export interface WriteConfirmation {
  kind: WriteKind;
  amount?: number;
}

const descriptions: Record<WriteKind, (amount?: number) => string> = {
  health: () => "Se copiará la vida máxima actual a la vida actual.",
  orbs: (amount) => `Se añadirán ${amount?.toLocaleString("es")} orbes rojos al contador actual.`,
  magic: () => "Se restaurará la magia mediante la operación verificada del backend.",
  rage: () => "Se restaurará la Furia de los Dioses mediante la operación verificada del backend.",
};

export function ConfirmDialog({
  confirmation,
  busy,
  onCancel,
  onConfirm,
}: {
  confirmation: WriteConfirmation | null;
  busy: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  useEffect(() => {
    if (!confirmation) return;
    const handleKey = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !busy) onCancel();
    };
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [busy, confirmation, onCancel]);

  if (!confirmation) return null;
  const label = {
    health: "Restaurar vida",
    orbs: "Añadir orbes rojos",
    magic: "Restaurar magia",
    rage: "Restaurar Furia de los Dioses",
  }[confirmation.kind];
  return (
    <div className="dialog-backdrop" role="presentation" onMouseDown={(event) => {
      if (event.target === event.currentTarget && !busy) onCancel();
    }}>
      <section
        className="confirm-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="confirm-title"
        aria-describedby="confirm-description"
      >
        <div className="dialog-topline">
          <div className="dialog-alert-icon"><AlertTriangle size={20} /></div>
          <button className="icon-button" onClick={onCancel} disabled={busy} aria-label="Cerrar">
            <X size={18} />
          </button>
        </div>
        <p className="eyebrow">Confirmación requerida</p>
        <h2 id="confirm-title">{label}</h2>
        <p id="confirm-description">{descriptions[confirmation.kind](confirmation.amount)}</p>
        <div className="dialog-note">
          La operación se enviará a PCSX2 y solo se marcará como correcta si el backend
          confirma la lectura posterior.
        </div>
        <div className="dialog-actions">
          <Button tone="secondary" onClick={onCancel} disabled={busy}>Cancelar</Button>
          <Button onClick={onConfirm} disabled={busy}>
            {busy ? "Enviando…" : "Confirmar operación"}
          </Button>
        </div>
      </section>
    </div>
  );
}
