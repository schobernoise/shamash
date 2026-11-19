import { Component, computed, effect, inject, input, output, signal } from "@angular/core";
import { ApiError } from "@web/api/client";
import { ENTITY_TYPES, fieldsOf } from "@web/api/generated/entities";
import type { EntityValue } from "@web/api/types";
import { isPlainRecord, isQuantity } from "@web/api/types";
import { labelOf } from "@web/lib/format";
import { WorldState } from "../state/world";

interface Question {
  name: string;
  question: string;
  options?: Record<string, string>;
}

function asText(value: EntityValue | undefined): string | null {
  if (isQuantity(value) && typeof value.value === "number") return `${value.value}:${value.unit}`;
  if (typeof value === "number" || typeof value === "string") return String(value);
  if (isPlainRecord(value)) return Object.entries(value).map(([k, v]) => `${k}=${v}`).join(",");
  return null;
}

export function childTypes(parentType: string | null): string[] {
  return ENTITY_TYPES.filter((type) => {
    const parents = fieldsOf(type).flatMap((f) => f.parents ?? []);
    return parentType === null ? parents.length === 0 : parents.includes(parentType);
  }).sort((a, b) => Number(a === "Orbit") - Number(b === "Orbit"));
}

@Component({
  selector: "sh-create-form",
  template: `
    <form class="bracket" (submit)="$event.preventDefault(); submit()">
      <div class="head">
        <span class="micro">new</span>
        <select (change)="choose($any($event.target).value)">
          @for (option of types(); track option) {
            <option [value]="option" [selected]="option === type()">{{ option }}</option>
          }
        </select>
        @if (parent(); as p) { <span class="micro">on {{ p }}</span> }
      </div>
      <table>
        <tr>
          <th class="micro">id</th>
          <td><input type="text" placeholder="next free one" [value]="id()" (input)="id.set($any($event.target).value)" /></td>
        </tr>
        @for (name of fields(); track name) {
          <tr>
            <th class="micro">{{ label(name) }}</th>
            <td><input type="text" [value]="values()[name] ?? ''" (input)="set(name, $any($event.target).value)" /></td>
          </tr>
        }
        @for (q of questions(); track q.name) {
          <tr class="question">
            <th class="micro">{{ q.question }}</th>
            <td>
              @if (q.options) {
                <select (change)="answer(q.name, $any($event.target).value)">
                  <option value="" disabled [selected]="!answers()[q.name]">choose</option>
                  @for (option of optionsOf(q); track option[0]) {
                    <option [value]="option[0]" [selected]="answers()[q.name] === option[0]">{{ option[1] }}</option>
                  }
                </select>
              } @else {
                <input type="text" placeholder="SI, or with a unit: 1.5:ASol" [value]="answers()[q.name] ?? ''"
                       (input)="answer(q.name, $any($event.target).value)" />
              }
            </td>
          </tr>
        }
      </table>
      <p class="micro hint">values are SI unless given a unit, as in 1.0:MSol; empty fields are left out</p>
      @if (problem()) { <p class="micro bad">{{ problem() }}</p> }
      <div class="actions">
        <button class="key-button micro" type="submit" [disabled]="busy()">create</button>
        <button class="key-button micro" type="button" (click)="closed.emit()">cancel</button>
      </div>
    </form>
  `,
  styles: `
    form {
      margin: 12px 0 18px;
      max-width: 640px;
    }
    .head {
      display: flex;
      align-items: baseline;
      gap: 10px;
      margin-bottom: 8px;
    }
    table {
      border-collapse: collapse;
      width: 100%;
    }
    th,
    td {
      border-bottom: var(--hairline) solid var(--hair);
      padding: 3px 6px 3px 0;
      text-align: left;
      font-weight: 300;
    }
    th {
      width: 45%;
    }
    .question th {
      color: var(--accent);
      text-transform: none;
      letter-spacing: 0;
    }
    input,
    select {
      width: 100%;
      background: none;
      border: none;
      border-bottom: var(--hairline) dashed var(--hair-strong);
      padding: 1px 0;
      font-size: var(--value-size);
    }
    select option {
      background: var(--ground);
    }
    .head select {
      width: auto;
      font-size: 20px;
    }
    .hint {
      margin: 8px 0;
    }
    .bad {
      color: var(--bad);
      text-transform: none;
      letter-spacing: 0;
    }
    .actions {
      display: flex;
      gap: 8px;
    }
  `,
})
export class CreateForm {
  private readonly world = inject(WorldState);
  readonly parent = input<string | null>(null);
  readonly parentType = input<string | null>(null);
  readonly only = input<string[] | null>(null);
  readonly closed = output<void>();

  protected readonly types = computed(() => this.only() ?? childTypes(this.parentType()));
  protected readonly type = signal("");
  protected readonly id = signal("");
  protected readonly values = signal<Record<string, string>>({});
  protected readonly answers = signal<Record<string, string>>({});
  protected readonly questions = signal<Question[]>([]);
  protected readonly problem = signal("");
  protected readonly busy = signal(false);
  protected readonly fields = computed(() => Object.keys(this.values()));

  constructor() {
    effect(() => {
      const first = this.types()[0];
      if (first && !this.types().includes(this.type())) this.choose(first);
    });
  }

  protected choose(type: string): void {
    const seed = this.world.seedFor(type, this.parentType());
    const values: Record<string, string> = {};
    for (const field of fieldsOf(type)) {
      if (field.parents) continue;
      const text = asText(seed?.[field.name]);
      if (text !== null && field.name !== "name" && field.name !== "description") values[field.name] = text;
      else if (field.required) values[field.name] = "";
    }
    this.type.set(type);
    this.values.set(values);
    this.answers.set({});
    this.questions.set([]);
    this.problem.set("");
  }

  protected set(name: string, value: string): void {
    this.values.update((values) => ({ ...values, [name]: value }));
  }

  protected answer(name: string, value: string): void {
    this.answers.update((answers) => ({ ...answers, [name]: value }));
  }

  protected label(name: string): string {
    return labelOf(name);
  }

  protected optionsOf(q: Question): [string, string][] {
    return Object.entries(q.options ?? {});
  }

  protected async submit(): Promise<void> {
    const values = Object.fromEntries(Object.entries(this.values()).filter(([, v]) => v.trim() !== ""));
    this.busy.set(true);
    this.problem.set("");
    try {
      await this.world.create({
        type: this.type(),
        parent: this.parent() ?? undefined,
        id: this.id().trim() || undefined,
        values,
        answers: this.answers(),
      });
      this.closed.emit();
    } catch (error) {
      const asked = error instanceof ApiError ? (error.details["questions"] as Question[] | undefined) : undefined;
      if (asked) {
        this.questions.update((known) => [...known.filter((q) => !asked.some((a) => a.name === q.name)), ...asked]);
      } else {
        this.problem.set((error as Error).message);
      }
    } finally {
      this.busy.set(false);
    }
  }
}
