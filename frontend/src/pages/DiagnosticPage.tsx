import { useState, type FormEvent } from "react";
import { Activity, ClipboardList, Cpu, ScanSearch } from "lucide-react";
import type { DiagnosticCapture } from "../types";
import { Button, EmptyValue, Panel, SectionHeading, StatusPill } from "../components/Primitives";
import { PageHeader } from "../components/PageHeader";
import { formatNumber } from "../components/ResourceCard";

export function DiagnosticPage({
  captures,
  busy,
  onCapture,
}: {
  captures: DiagnosticCapture[];
  busy: boolean;
  onCapture: (label: string, addresses: number[]) => void;
}) {
  const [label, setLabel] = useState("");
  const [addressesText, setAddressesText] = useState("");
  const [inputError, setInputError] = useState<string | null>(null);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setInputError(null);
    const cleanedLabel = label.trim();
    if (!cleanedLabel) {
      setInputError("Escribe una etiqueta para identificar esta muestra.");
      return;
    }
    const tokens = addressesText.split(/[\s,;]+/).filter(Boolean);
    if (tokens.length === 0) {
      setInputError("Indica al menos una dirección candidata.");
      return;
    }
    const addresses: number[] = [];
    for (const token of tokens) {
      if (!/^(?:0x[\da-f]+|\d+)$/i.test(token)) {
        setInputError(`La dirección «${token}» no es hexadecimal ni decimal válida.`);
        return;
      }
      const address = token.toLowerCase().startsWith("0x")
        ? Number.parseInt(token.slice(2), 16)
        : Number.parseInt(token, 10);
      if (!Number.isSafeInteger(address) || address < 0) {
        setInputError(`La dirección «${token}» está fuera de rango.`);
        return;
      }
      addresses.push(address);
    }
    onCapture(cleanedLabel, [...new Set(addresses)]);
  }

  return (
    <>
      <PageHeader icon={Cpu} title="Diagnóstico de memoria" subtitle="Captura Float32 de direcciones EE candidatas. Solo lectura." trail="Herramientas" />
      <div className="diagnostic-layout">
        <Panel className="diagnostic-form-panel">
          <SectionHeading title="Nueva captura" description="Etiqueta el estado de la partida y compara direcciones conocidas o candidatas." />
          <form onSubmit={submit} className="diagnostic-form">
            <label htmlFor="sample-label">Etiqueta del estado</label>
            <input
              id="sample-label"
              value={label}
              maxLength={100}
              onChange={(event) => setLabel(event.target.value)}
              placeholder="Ej. magia antes de recoger un cofre"
            />
            <label htmlFor="candidate-addresses">Direcciones candidatas</label>
            <textarea
              id="candidate-addresses"
              value={addressesText}
              onChange={(event) => setAddressesText(event.target.value)}
              placeholder="0x00302D1C, 0x00302D20"
              rows={4}
              spellCheck={false}
            />
            <p className="field-hint">Separa valores por espacios, comas o punto y coma. Se aceptan direcciones hexadecimales con 0x o decimales.</p>
            {inputError && <p className="field-error" role="alert">{inputError}</p>}
            <div className="diagnostic-form-footer">
              <span><ScanSearch size={15} /> La validación de CRC y límites se realiza en el backend.</span>
              <Button type="submit" disabled={busy}>
                <ClipboardList size={16} /> {busy ? "Captura en curso…" : "Capturar muestra"}
              </Button>
            </div>
          </form>
        </Panel>

        <Panel className="diagnostic-results-panel">
          <SectionHeading title="Resultados de sesión" description={`${captures.length} ${captures.length === 1 ? "captura recibida" : "capturas recibidas"} en esta sesión del navegador.`} />
          {captures.length === 0 ? (
            <div className="diagnostic-empty">
              <div className="empty-illustration"><Activity size={27} /></div>
              <strong>Sin muestras todavía</strong>
              <p>Los resultados aparecerán aquí cuando el backend complete una captura.</p>
            </div>
          ) : (
            <div className="capture-list">
              {captures.map((capture) => <CaptureCard key={capture.request_id} capture={capture} />)}
            </div>
          )}
        </Panel>
      </div>
    </>
  );
}

function CaptureCard({ capture }: { capture: DiagnosticCapture }) {
  return (
    <article className="capture-card">
      <div className="capture-heading">
        <div className="capture-title-wrap">
          <div className="capture-icon"><Activity size={16} /></div>
          <div><strong>{capture.label}</strong><span>CRC {capture.game_crc ?? "no confirmado"}</span></div>
        </div>
        <StatusPill tone={capture.status === "completed" ? (capture.readings.every((reading) => reading.value !== null) ? "green" : "gold") : "gold"}>
          {capture.status === "completed" ? "Completada" : "En cola"}
        </StatusPill>
      </div>
      <p className="capture-message">{capture.message}</p>
      {capture.readings.length > 0 && (
        <div className="diagnostic-table-wrap">
          <table className="diagnostic-table">
            <thead><tr><th>Dirección EE</th><th>Tipo</th><th>Valor leído</th><th>Estado</th></tr></thead>
            <tbody>
              {capture.readings.map((reading, index) => (
                <tr key={`${capture.request_id}-${reading.address}-${index}`}>
                  <td className="font-mono">0x{reading.address.toString(16).toUpperCase().padStart(8, "0")}</td>
                  <td>Float32</td>
                  <td>{reading.value === null ? <EmptyValue /> : formatNumber(reading.value)}</td>
                  <td>{reading.value !== null ? <span className="reading-ok">Válido</span> : <span className="reading-error">{reading.error ?? "Error de lectura"}</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </article>
  );
}
