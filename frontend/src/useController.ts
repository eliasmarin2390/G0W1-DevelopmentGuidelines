import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { LocalApi } from "./api";
import type {
  AcceptedOperation,
  ControllerSnapshot,
  DiagnosticCapture,
  DiagnosticResult,
  OperationRecord,
  OperationResult,
  PendingOperation,
  ToastMessage,
} from "./types";

export type TransportState = "connecting" | "online" | "reconnecting" | "offline";
type JsonRecord = Record<string, unknown>;

function isRecord(value: unknown): value is JsonRecord {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isSnapshot(value: unknown): value is ControllerSnapshot {
  return (
    isRecord(value) &&
    typeof value.sequence === "number" &&
    typeof value.connected === "boolean" &&
    typeof value.read_state === "string" &&
    isRecord(value.scan) &&
    isRecord(value.resources)
  );
}

function isOperationResult(value: unknown): value is OperationResult {
  return (
    isRecord(value) &&
    typeof value.action === "string" &&
    typeof value.success === "boolean" &&
    typeof value.message === "string" &&
    (typeof value.verified_value === "number" || value.verified_value === null)
  );
}

function isDiagnosticResult(value: unknown): value is DiagnosticResult {
  return (
    isRecord(value) &&
    typeof value.label === "string" &&
    typeof value.message === "string" &&
    Array.isArray(value.readings)
  );
}

export function useController() {
  const api = useMemo(() => new LocalApi(), []);
  const [snapshot, setSnapshot] = useState<ControllerSnapshot | null>(null);
  const [transport, setTransport] = useState<TransportState>("connecting");
  const [lastSyncAt, setLastSyncAt] = useState<number | null>(null);
  const [pendingOperations, setPendingOperations] = useState<
    Record<string, PendingOperation>
  >({});
  const [diagnostics, setDiagnostics] = useState<DiagnosticCapture[]>([]);
  const [toast, setToast] = useState<ToastMessage | null>(null);
  const [scanBusy, setScanBusy] = useState(false);
  const [writeBusy, setWriteBusy] = useState(false);
  const [refreshBusy, setRefreshBusy] = useState(false);
  const [diagnosticBusy, setDiagnosticBusy] = useState(false);
  const latestSequence = useRef(-1);
  const pendingRef = useRef<Record<string, PendingOperation>>({});
  const completedRef = useRef(new Set<string>());
  const activeWriteRequest = useRef(false);
  const activeRefreshRequest = useRef(false);
  const activeDiagnosticRequest = useRef(false);
  const shutdownRequested = useRef(false);
  const socketRef = useRef<WebSocket | null>(null);
  const scanRequest = useRef(false);
  const toastId = useRef(0);

  const notify = useCallback(
    (tone: ToastMessage["tone"], title: string, message: string) => {
      toastId.current += 1;
      setToast({ id: toastId.current, tone, title, message });
    },
    [],
  );

  const applySnapshot = useCallback((next: ControllerSnapshot, isRefresh = false) => {
    if (next.sequence < latestSequence.current) return;
    if (next.sequence > latestSequence.current) {
      latestSequence.current = next.sequence;
      if (isRefresh && next.sequence > 0) setLastSyncAt(Date.now());
    }
    setSnapshot(next);
  }, []);

  const addPending = useCallback((requestId: string, kind: string) => {
    if (completedRef.current.has(requestId)) return;
    const next = {
      ...pendingRef.current,
      [requestId]: { request_id: requestId, kind, status: "pending" as const },
    };
    pendingRef.current = next;
    setPendingOperations(next);
  }, []);

  const completePending = useCallback((requestId: string | null) => {
    if (requestId === null) return;
    completedRef.current.add(requestId);
    const next = { ...pendingRef.current };
    delete next[requestId];
    pendingRef.current = next;
    setPendingOperations(next);
  }, []);

  const handleOperationResult = useCallback(
    (requestId: string | null, value: unknown) => {
      if (!isOperationResult(value)) return;
      completePending(requestId);
      const valueText =
        value.verified_value === null
          ? value.message
          : `${value.message} Valor verificado: ${value.verified_value}.`;
      notify(
        value.success ? "success" : "error",
        value.success ? "Operación verificada" : "Operación fallida",
        valueText,
      );
    },
    [completePending, notify],
  );

  const handleDiagnosticResult = useCallback(
    (requestId: string | null, value: unknown) => {
      if (requestId === null || !isDiagnosticResult(value)) return;
      completePending(requestId);
      setDiagnostics((current) => {
        if (current.some((item) => item.request_id === requestId)) return current;
        return [
          {
            ...value,
            request_id: requestId,
            status: "completed" as const,
          },
          ...current,
        ].slice(0, 30);
      });
      notify("info", "Diagnóstico completado", value.message);
    },
    [completePending, notify],
  );

  const handleSocketEvent = useCallback(
    (value: unknown) => {
      if (!isRecord(value) || typeof value.type !== "string") return;
      if (value.type === "state_snapshot" || value.type === "scan_state") {
        if (isSnapshot(value.state)) applySnapshot(value.state);
        return;
      }
      const requestId = typeof value.request_id === "string" ? value.request_id : null;
      if (value.type === "operation_pending" && requestId !== null) {
        addPending(requestId, typeof value.kind === "string" ? value.kind : "operation");
        return;
      }
      if (value.type === "operation_result") {
        if (
          isSnapshot(value.state) &&
          isOperationResult(value.operation) &&
          value.operation.success
        ) {
          applySnapshot(value.state, true);
        } else if (isSnapshot(value.state)) {
          applySnapshot(value.state);
        }
        handleOperationResult(requestId, value.operation);
      } else if (value.type === "diagnostic_result") {
        if (isSnapshot(value.state)) applySnapshot(value.state);
        handleDiagnosticResult(requestId, value.diagnostic);
      } else if (value.type === "refresh_result") {
        if (isSnapshot(value.state)) applySnapshot(value.state, true);
        completePending(requestId);
      }
    },
    [
      addPending,
      applySnapshot,
      completePending,
      handleDiagnosticResult,
      handleOperationResult,
    ],
  );

  const recoverPending = useCallback(async () => {
    const operations = Object.values(pendingRef.current);
    for (const operation of operations) {
      try {
        const result: OperationRecord = await api.getOperation(operation.request_id);
        if (result.status !== "completed") continue;
        if (result.refresh !== undefined) applySnapshot(result.refresh);
        if (operation.kind === "diagnostic") {
          handleDiagnosticResult(operation.request_id, result.result);
        } else if (operation.kind !== "refresh") {
          handleOperationResult(operation.request_id, result.result);
        } else {
          completePending(operation.request_id);
        }
      } catch {
        // Keep the operation pending; a later reconnect can reconcile it.
      }
    }
  }, [api, applySnapshot, completePending, handleDiagnosticResult, handleOperationResult]);

  useEffect(() => {
    let stopped = false;
    let reconnectTimer: number | undefined;
    let socket: WebSocket | null = null;
    let reconnectCount = 0;
    let connectionWarningShown = false;

    const reconnect = () => {
      if (stopped || reconnectTimer !== undefined) return;
      setTransport("reconnecting");
      const delay = Math.min(1000 * 2 ** reconnectCount, 10_000);
      reconnectCount += 1;
      reconnectTimer = window.setTimeout(() => {
        reconnectTimer = undefined;
        void connect();
      }, delay);
    };

    const connect = async () => {
      if (stopped) return;
      setTransport(reconnectCount === 0 ? "connecting" : "reconnecting");
      try {
        await api.openSession();
        const initial = await api.getStatus();
        if (stopped) return;
        applySnapshot(initial);

        socket = api.createSocket();
        socketRef.current = socket;
        socket.onopen = () => {
          if (stopped || socket === null) {
            socket?.close();
            return;
          }
          socket.send(JSON.stringify({ token: api.socketToken() }));
          reconnectCount = 0;
          connectionWarningShown = false;
          setTransport("online");
          void recoverPending();
        };
        socket.onmessage = (event: MessageEvent<string>) => {
          try {
            const message: unknown = JSON.parse(event.data);
            handleSocketEvent(message);
          } catch {
            notify("error", "Respuesta inválida", "No se pudo interpretar un evento del backend.");
          }
        };
        socket.onerror = () => socket?.close();
        socket.onclose = () => {
          if (stopped) return;
          socket = null;
          setTransport("offline");
          if (shutdownRequested.current) return;
          reconnect();
        };
      } catch (error) {
        if (stopped) return;
        setTransport("offline");
        if (!connectionWarningShown) {
          notify(
            "error",
            "Backend no disponible",
            error instanceof Error ? error.message : "No se pudo conectar con la API local.",
          );
          connectionWarningShown = true;
        }
        reconnect();
      }
    };

    void connect();
    return () => {
      stopped = true;
      if (reconnectTimer !== undefined) window.clearTimeout(reconnectTimer);
      socket?.close();
      socketRef.current = null;
    };
  }, [api, applySnapshot, handleSocketEvent, notify, recoverPending]);

  const submitAccepted = useCallback(
    (accepted: AcceptedOperation, kind: string) => {
      addPending(accepted.operation_id, kind);
    },
    [addPending],
  );

  const refresh = useCallback(async () => {
    const refreshAlreadyPending = Object.values(pendingRef.current).some(
      (operation) => operation.kind === "refresh",
    );
    if (activeRefreshRequest.current || refreshAlreadyPending) return;
    activeRefreshRequest.current = true;
    setRefreshBusy(true);
    try {
      const accepted = await api.refresh();
      submitAccepted(accepted, "refresh");
    } catch (error) {
      notify("error", "No se pudo actualizar", errorMessage(error));
    } finally {
      activeRefreshRequest.current = false;
      setRefreshBusy(false);
    }
  }, [api, notify, submitAccepted]);

  const setScanning = useCallback(
    async (active: boolean) => {
      if (scanRequest.current) return;
      scanRequest.current = true;
      setScanBusy(true);
      try {
        applySnapshot(await api.setScanning(active));
      } catch (error) {
        notify("error", "No se pudo cambiar el escaneo", errorMessage(error));
      } finally {
        scanRequest.current = false;
        setScanBusy(false);
      }
    },
    [api, applySnapshot, notify],
  );

  const write = useCallback(
    async (path: string, body: Record<string, number | boolean>, kind: string) => {
      const writeAlreadyPending = Object.values(pendingRef.current).some(
        (operation) => operation.kind !== "refresh" && operation.kind !== "diagnostic",
      );
      if (activeWriteRequest.current || writeAlreadyPending) return;
      activeWriteRequest.current = true;
      setWriteBusy(true);
      try {
        const accepted = await api.write(path, { ...body, confirmed: true });
        submitAccepted(accepted, kind);
      } catch (error) {
        notify("error", "No se pudo enviar la operación", errorMessage(error));
      } finally {
        activeWriteRequest.current = false;
        setWriteBusy(false);
      }
    },
    [api, notify, submitAccepted],
  );

  const captureDiagnostic = useCallback(
    async (label: string, addresses: number[]) => {
      if (activeDiagnosticRequest.current) return;
      activeDiagnosticRequest.current = true;
      setDiagnosticBusy(true);
      try {
        const accepted = await api.captureDiagnostic(label, addresses);
        submitAccepted(accepted, "diagnostic");
        setDiagnostics((current) => {
          if (current.some((item) => item.request_id === accepted.operation_id)) {
            return current;
          }
          return [
            {
              request_id: accepted.operation_id,
              status: "pending" as const,
              label,
              game_crc: null,
              message: "Captura en cola.",
              readings: [],
            },
            ...current,
          ].slice(0, 30);
        });
      } catch (error) {
        notify("error", "No se pudo iniciar el diagnóstico", errorMessage(error));
      } finally {
        activeDiagnosticRequest.current = false;
        setDiagnosticBusy(false);
      }
    },
    [api, notify, submitAccepted],
  );

  const clearToast = useCallback(() => setToast(null), []);

  const shutdown = useCallback(async () => {
    if (shutdownRequested.current) return;
    try {
      await api.shutdown();
      shutdownRequested.current = true;
      socketRef.current?.close();
      setTransport("offline");
      notify(
        "success",
        "Apagado solicitado",
        "El backend cerrará el worker de forma segura. Ya puedes cerrar esta ventana.",
      );
    } catch (error) {
      notify("error", "No se pudo cerrar la aplicación", errorMessage(error));
    }
  }, [api, notify]);

  return {
    snapshot,
    transport,
    lastSyncAt,
    pendingOperations,
    diagnostics,
    toast,
    scanBusy,
    writeBusy,
    refreshBusy,
    diagnosticBusy,
    refresh,
    setScanning,
    write,
    captureDiagnostic,
    shutdown,
    clearToast,
  };
}

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Error inesperado en la API local.";
}
