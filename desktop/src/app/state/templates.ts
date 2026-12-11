import { Injectable, signal } from "@angular/core";
import { request } from "../map/api";

const BASE = "/v1/templates";
const POLL_MS = 500;

export interface TemplateStatus {
  template: string;
  cached: boolean;
  state: "idle" | "running" | "failed";
  done_mb: number;
  total_mb: number | null;
  error: string | null;
}

@Injectable({ providedIn: "root" })
export class TemplateState {
  readonly status = signal<TemplateStatus | null>(null);

  async downloaded(template: string): Promise<boolean> {
    let { body } = await request<TemplateStatus>(`${BASE}/${template}:download`, { method: "POST" });
    this.status.set(body);
    while (!body.cached && body.state === "running") {
      await new Promise((resolve) => setTimeout(resolve, POLL_MS));
      body = (await request<TemplateStatus>(`${BASE}/${template}`)).body;
      this.status.set(body);
    }
    return body.cached;
  }
}
