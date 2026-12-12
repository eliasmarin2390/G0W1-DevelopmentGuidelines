export type ReadState =
  | "not_read"
  | "no_connection"
  | "emulator_closed"
  | "game_not_started"
  | "game_paused"
  | "unsupported_game"
  | "read_ok"
  | "read_error"
  | "cancelled";

export interface EmulatorSnapshot {
  version: string;
  state: "running" | "paused" | "shutdown";
  game_title: string | null;
  game_serial: string | null;
  game_crc: string | null;
}

export interface ResourceSnapshot {
  health_current: number | null;
  health_max: number | null;
  magic: number | null;
  rage: number | null;
  red_orbs: number | null;
  game_crc: string | null;
  stale: boolean;
}

export interface ControllerSnapshot {
  sequence: number;
  connected: boolean;
  emulator: EmulatorSnapshot | null;
  read_state: ReadState;
  message: string;
  scan: { active: boolean; interval_ms: number };
  resources: ResourceSnapshot;
}

export interface AcceptedOperation {
  accepted: true;
  operation_id: string;
}

export interface OperationResult {
  action: string;
  success: boolean;
  message: string;
  verified_value: number | null;
}

export interface DiagnosticReading {
  address: number;
  value: number | null;
  error: string | null;
}

export interface DiagnosticResult {
  label: string;
  game_crc: string | null;
  message: string;
  readings: DiagnosticReading[];
}

export interface DiagnosticCapture extends DiagnosticResult {
  request_id: string;
  status: "pending" | "completed";
}

export interface PendingOperation {
  request_id: string;
  kind: string;
  status: "pending" | "completed";
}

export interface OperationRecord extends PendingOperation {
  sequence?: number;
  result?: OperationResult | DiagnosticResult;
  refresh?: ControllerSnapshot;
}

export interface ToastMessage {
  id: number;
  tone: "success" | "error" | "info";
  title: string;
  message: string;
}
