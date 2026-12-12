import type {
  AcceptedOperation,
  ControllerSnapshot,
  OperationRecord,
} from "./types";

const API_ROOT = "/api/v1";

class LocalApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "LocalApiError";
    this.status = status;
  }
}

export class LocalApi {
  private token: string | null = null;
  private sessionRequest: Promise<void> | null = null;

  openSession(): Promise<void> {
    if (this.sessionRequest !== null) return this.sessionRequest;
    const request = this.request<{ token: string }>("/session", { method: "POST" })
      .then((result) => {
        this.token = result.token;
      })
      .finally(() => {
        if (this.sessionRequest === request) this.sessionRequest = null;
      });
    this.sessionRequest = request;
    return request;
  }

  getStatus(): Promise<ControllerSnapshot> {
    return this.get<ControllerSnapshot>("/status");
  }

  async refresh(): Promise<AcceptedOperation> {
    return this.post<AcceptedOperation>("/refresh");
  }

  async shutdown(): Promise<{ accepted: boolean }> {
    return this.post<{ accepted: boolean }>("/shutdown");
  }

  async setScanning(active: boolean): Promise<ControllerSnapshot> {
    return this.post<ControllerSnapshot>(
      active ? "/scan/start" : "/scan/pause",
    );
  }

  async write(path: string, body: Record<string, number | boolean>): Promise<AcceptedOperation> {
    return this.post<AcceptedOperation>(path, body);
  }

  async captureDiagnostic(
    label: string,
    addresses: number[],
  ): Promise<AcceptedOperation> {
    return this.post<AcceptedOperation>("/diagnostics/captures", {
      label,
      addresses,
    });
  }

  async getOperation(operationId: string): Promise<OperationRecord> {
    return this.get<OperationRecord>(`/operations/${encodeURIComponent(operationId)}`);
  }

  async getDiagnostic(operationId: string): Promise<OperationRecord> {
    return this.get<OperationRecord>(
      `/diagnostics/captures/${encodeURIComponent(operationId)}`,
    );
  }

  createSocket(): WebSocket {
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    return new WebSocket(`${protocol}//${window.location.host}${API_ROOT}/events`);
  }

  socketToken(): string {
    if (this.token === null) {
      throw new Error("La sesión local no está autenticada.");
    }
    return this.token;
  }

  private async get<Result>(path: string): Promise<Result> {
    return this.request<Result>(path, { method: "GET" });
  }

  private async post<Result>(
    path: string,
    body?: Record<string, number | boolean | string | number[]>,
  ): Promise<Result> {
    await this.ensureSession();
    const send = () => this.sendPost<Result>(path, body);
    try {
      return await send();
    } catch (error) {
      if (
        !(error instanceof LocalApiError) ||
        error.status !== 403 ||
        error.message !== "Token local no válido."
      ) {
        throw error;
      }

      // A 403 token rejection occurs before the endpoint queues any operation.
      // Refresh the session once so a server restart cannot strand the UI.
      this.token = null;
      await this.openSession();
      return send();
    }
  }

  private async sendPost<Result>(
    path: string,
    body?: Record<string, number | boolean | string | number[]>,
  ): Promise<Result> {
    const token = this.token;
    if (token === null) throw new Error("La sesión local no está disponible.");
    const headers = new Headers();
    headers.set("X-GOW1-Local-Token", token);
    if (body !== undefined) {
      headers.set("Content-Type", "application/json");
    }
    return this.request<Result>(path, {
      method: "POST",
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  }

  private async ensureSession(): Promise<void> {
    if (this.token === null) await this.openSession();
  }

  private async request<Result>(path: string, init: RequestInit): Promise<Result> {
    const headers = new Headers(init.headers);
    headers.set("Accept", "application/json");
    const response = await fetch(`${API_ROOT}${path}`, {
      ...init,
      cache: "no-store",
      headers,
    });
    const payload: unknown = await response.json().catch(() => null);
    if (!response.ok) {
      const detail =
        typeof payload === "object" && payload !== null && "detail" in payload
          ? String(payload.detail)
          : `La API respondió ${response.status}.`;
      throw new LocalApiError(detail, response.status);
    }
    return payload as Result;
  }
}
