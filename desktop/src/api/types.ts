export interface Quantity {
  value: number | number[];
  unit: string;
}

export type EntityValue =
  | Quantity
  | number
  | string
  | boolean
  | null
  | unknown[]
  | Record<string, unknown>;

import type { SpanSpec } from "./generated/entities";

export interface Entity {
  type: string;
  id: string;
  _unavailable?: Record<string, string>;
  _spans?: Record<string, SpanSpec>;
  [key: string]: EntityValue | undefined;
}

export interface World {
  name: string;
  description: string;
  entities: Entity[];
}

export interface Envelope {
  world: World;
}

export interface ErrorDetail {
  message: string;
  code: string;
  category: number;
  status: number;
  details: Record<string, unknown>;
}

export interface ErrorBody {
  error: ErrorDetail;
}

export interface BuildStep {
  name: string;
  label: string;
}

export interface Job {
  id: number;
  steps: string[] | null;
  state: "running" | "succeeded" | "failed" | "cancelled";
  exit_code: number | null;
  started: number;
  ended: number | null;
  events: number;
}

export interface JobStep {
  type: "step";
  number: number;
  total: number;
  label: string;
}

export interface JobProgress {
  type: "progress";
  done: number;
  total: number;
  label?: string;
}

export interface JobLog {
  type: "log";
  level: "DEBUG" | "INFO" | "WARNING" | "ERROR" | "CRITICAL";
  message: string;
}

export interface JobDone {
  type: "done";
  state: Job["state"];
  exit_code: number;
}

export function isQuantity(v: unknown): v is Quantity {
  return (
    typeof v === "object" &&
    v !== null &&
    !Array.isArray(v) &&
    "value" in v &&
    "unit" in v &&
    typeof (v as Quantity).unit === "string"
  );
}

export function isColorPair(v: unknown): v is [number[], string] {
  return (
    Array.isArray(v) &&
    v.length === 2 &&
    Array.isArray(v[0]) &&
    typeof v[1] === "string" &&
    v[1].startsWith("#")
  );
}

export function isPlainRecord(v: unknown): v is Record<string, unknown> {
  return (
    typeof v === "object" && v !== null && !Array.isArray(v) && !isQuantity(v)
  );
}
