import { Component, computed, effect, inject, input, output, signal } from "@angular/core";
import { DomSanitizer } from "@angular/platform-browser";
import { Select } from "../shell/select";
import { ApiError } from "@src/api/client";
import { ENTITY_TYPES, fieldsOf, type FieldSpec } from "@src/api/generated/entities";
import type { EntityValue } from "@src/api/types";
import { isPlainRecord, isQuantity } from "@src/api/types";
import { labelOf } from "@src/lib/format";
import { Tip } from "../shell/tooltip";
import { WorldState } from "../state/world";

interface Question {
  name: string;
  question: string;
  options?: Record<string, string>;
}

const ORBIT_FIT_ICONS: Record<string, string> = {
  add: `<svg viewBox="0 0 32 18"><circle cx="10" cy="9" r="7"/><circle cx="22" cy="9" r="7"/></svg>`,
  reuse_first: `<svg viewBox="0 0 32 18"><circle cx="16" cy="9" r="7.5"/><circle class="dot" cx="8.5" cy="9" r="2"/><circle class="dot" cx="23.5" cy="9" r="2"/></svg>`,
  regenerate: `<svg viewBox="0 0 32 18"><circle cx="16" cy="9" r="2.5"/><circle cx="16" cy="9" r="5"/><circle cx="16" cy="9" r="8.5"/></svg>`,
};

interface Entry {
  text: string;
  unit: string | null;
}

function asEntry(value: EntityValue | undefined): Entry | null {
  if (isQuantity(value) && typeof value.value === "number") return { text: String(value.value), unit: value.unit };
  const text = asText(value);
  return text === null ? null : { text, unit: null };
}

function asText(value: EntityValue | undefined): string | null {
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
  imports: [Tip, Select],
  host: { "(document:keydown.escape)": "escape()" },
  template: `
    <form (submit)="$event.preventDefault(); submit()">
      @if (head()) {
      <div class="head">
        <span class="sh-micro">new</span>
        <sh-select class="type" [options]="pairs(types())" [value]="type()" label="Type" (changed)="choose($event)" />
        @if (parent(); as p) { <span class="sh-micro">on {{ p }}</span> }
      </div>
      }
      <table>
        <tr>
          <th class="sh-micro">id</th>
          <td><input type="text" placeholder="next free one" [value]="id()" (input)="touched.set(true); id.set($any($event.target).value)" /></td>
        </tr>
        @for (name of fields(); track name) {
          <tr>
            <th class="sh-micro">{{ label(name) }}</th>
            <td>
              <span class="entry">
                <input type="text" [value]="values()[name]?.text ?? ''" (input)="set(name, $any($event.target).value)" />
                @if (unitsOf(spec(type(), name)); as units) {
                  @if (units.length > 1) {
                    <sh-select class="unit" [options]="pairs(units)" [value]="values()[name]?.unit ?? null" [label]="label(name) + ' unit'" (changed)="setUnit(name, $event)" />
                  } @else { <span class="unit sh-micro">{{ units[0] }}</span> }
                }
              </span>
              @if (errors()[name]; as e) { <span class="sh-micro bad">{{ e }}</span> }
            </td>
          </tr>
        }
        @for (q of questions(); track q.name) {
          <tr class="question">
            <th class="sh-micro">{{ questionLabel(q) }}</th>
            <td>
              @if (q.options) {
                <span class="fits sh-grid" role="group" [attr.aria-label]="q.question">
                  @for (option of optionsOf(q); track option[0]) {
                    <button type="button" class="sh-cell fit" [attr.aria-pressed]="answers()[q.name]?.text === option[0]" [attr.aria-label]="option[1]" [shTip]="option[1]"
                            (click)="answer(q.name, option[0])">
                      @if (icon(option[0]); as svg) { <span class="picto" [innerHTML]="svg"></span> } @else { {{ option[1] }} }
                    </button>
                  }
                </span>
              } @else {
                <span class="entry">
                  <input type="text" [value]="answers()[q.name]?.text ?? ''" (input)="answer(q.name, $any($event.target).value)" />
                  @if (unitsOf(questionSpec(q)); as units) {
                    @if (units.length > 1) {
                      <sh-select class="unit" [options]="pairs(units)" [value]="answerUnitOf(q)" [label]="q.name + ' unit'" (changed)="answerUnit(q.name, $event)" />
                    } @else { <span class="unit sh-micro">{{ units[0] }}</span> }
                  }
                </span>
              }
              @if (errors()["answer:" + q.name]; as e) { <span class="sh-micro bad">{{ e }}</span> }
            </td>
          </tr>
        }
      </table>
      @if (problem()) { <p class="sh-micro bad">{{ problem() }}</p> }
      @if (asking()) {
        <div class="actions">
          <span class="ask">Discard the values?</span>
          <button class="sh-button danger" type="button" (click)="closed.emit(false)">Discard</button>
          <button class="sh-button" type="button" (click)="asking.set(false)">Keep editing</button>
        </div>
      } @else {
        <div class="actions">
          <button class="sh-button go" type="submit" [disabled]="busy()">Create</button>
          <button class="sh-button" type="button" (click)="closed.emit(false)">Cancel</button>
        </div>
      }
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
    input {
      width: 100%;
      color: var(--on-field);
      background: var(--field);
      border: none;
      border-radius: 3px;
      box-shadow: var(--shadow-press);
      padding: 3px 10px;
      margin: 3px 0;
      font-size: 15px;
    }
    .entry {
      display: flex;
      gap: 8px;
      align-items: baseline;
    }
    .entry .unit {
      width: auto;
      flex: none;
      font-size: 13px;
    }
    .fits {
      display: inline-flex;
    }
    .fit .picto ::ng-deep svg {
      width: 32px;
      height: 18px;
      display: block;
    }
    .fit .picto ::ng-deep circle {
      fill: none;
      stroke: currentColor;
      stroke-width: 1.4;
    }
    .fit .picto ::ng-deep circle.dot {
      fill: currentColor;
      stroke: none;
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
      align-items: center;
      gap: 8px;
      margin-top: 18px;
    }
    .ask {
      margin-right: 6px;
    }
  `,
})
export class CreateForm {
  private readonly world = inject(WorldState);
  readonly parent = input<string | null>(null);
  readonly parentType = input<string | null>(null);
  readonly only = input<string[] | null>(null);
  readonly head = input(true);
  readonly closed = output<boolean>();

  protected readonly types = computed(() => this.only() ?? childTypes(this.parentType()));
  protected readonly type = signal("");
  protected readonly id = signal("");
  protected readonly values = signal<Record<string, Entry>>({});
  protected readonly answers = signal<Record<string, Entry>>({});
  protected readonly errors = signal<Record<string, string>>({});
  private readonly trust = inject(DomSanitizer);
  private readonly icons = Object.fromEntries(Object.entries(ORBIT_FIT_ICONS).map(([k, v]) => [k, this.trust.bypassSecurityTrustHtml(v)]));
  protected readonly questions = signal<Question[]>([]);
  protected readonly problem = signal("");
  protected readonly busy = signal(false);
  protected readonly asking = signal(false);
  protected readonly touched = signal(false);
  protected readonly fields = computed(() => Object.keys(this.values()));

  constructor() {
    effect(() => {
      const first = this.types()[0];
      if (first && !this.types().includes(this.type())) this.choose(first);
    });
  }

  protected choose(type: string): void {
    const seed = this.world.seedFor(type, this.parentType());
    const values: Record<string, Entry> = {};
    for (const field of fieldsOf(type)) {
      if (field.parents) continue;
      const entry = asEntry(seed?.[field.name]);
      if (entry !== null && field.name !== "name" && field.name !== "description") values[field.name] = entry;
      else if (field.required) values[field.name] = { text: "", unit: this.defaultUnit(field) };
    }
    this.type.set(type);
    this.values.set(values);
    this.answers.set({});
    this.questions.set([]);
    this.errors.set({});
    this.problem.set("");
  }

  protected spec(type: string, name: string): FieldSpec | undefined {
    return fieldsOf(type).find((f) => f.name === name);
  }

  protected questionSpec(q: Question): FieldSpec | undefined {
    return this.spec(q.question.split(" ")[0], q.name);
  }

  protected questionLabel(q: Question): string {
    return this.questionSpec(q) ? `${q.question.split(" ")[0]} ${labelOf(q.name)}` : q.question;
  }

  protected unitsOf(spec: FieldSpec | undefined): string[] | null {
    return spec?.units ?? null;
  }

  private defaultUnit(spec: FieldSpec | undefined): string | null {
    if (!spec?.units) return null;
    if (spec.export_unit) return spec.export_unit;
    return this.parentType() === "Star" ? "ASol" : "km";
  }

  protected answerUnitOf(q: Question): string | null {
    return this.answers()[q.name]?.unit ?? this.defaultUnit(this.questionSpec(q));
  }

  protected icon(key: string) {
    return this.icons[key] ?? null;
  }

  protected pairs(values: string[]): [string, string][] {
    return values.map((value) => [value, value]);
  }

  protected escape(): void {
    if (this.touched()) this.asking.set(true);
    else this.closed.emit(false);
  }

  protected set(name: string, text: string): void {
    this.touched.set(true);
    this.values.update((values) => ({ ...values, [name]: { text, unit: values[name]?.unit ?? null } }));
  }

  protected setUnit(name: string, unit: string): void {
    this.values.update((values) => ({ ...values, [name]: { text: values[name]?.text ?? "", unit } }));
  }

  protected answer(name: string, text: string): void {
    const q = this.questions().find((known) => known.name === name);
    const unit = q && !q.options ? this.answerUnitOf(q) : null;
    this.touched.set(true);
    this.answers.update((answers) => ({ ...answers, [name]: { text, unit } }));
  }

  protected answerUnit(name: string, unit: string): void {
    this.answers.update((answers) => ({ ...answers, [name]: { text: answers[name]?.text ?? "", unit } }));
  }

  private checked(key: string, name: string, entry: Entry | undefined, needed: boolean): string | null {
    const unit = entry?.unit ?? null;
    const text = unit === null ? (entry?.text ?? "").trim() : (entry?.text ?? "").trim().replace(",", ".");
    if (text === "") {
      if (needed) this.errors.update((errors) => ({ ...errors, [key]: `${labelOf(name)}: needs a value` }));
      return null;
    }
    if (unit === null) return text;
    if (!Number.isFinite(Number(text))) {
      this.errors.update((errors) => ({ ...errors, [key]: `${labelOf(name)}: not a number` }));
      return null;
    }
    return `${text}:${unit}`;
  }

  protected label(name: string): string {
    return labelOf(name);
  }

  protected optionsOf(q: Question): [string, string][] {
    return Object.entries(q.options ?? {});
  }

  protected async submit(): Promise<void> {
    this.errors.set({});
    const values: Record<string, string> = {};
    for (const [name, entry] of Object.entries(this.values())) {
      const text = this.checked(name, name, entry, !!this.spec(this.type(), name)?.required);
      if (text !== null) values[name] = text;
    }
    const answers: Record<string, string> = {};
    for (const q of this.questions()) {
      const entry = this.answers()[q.name];
      const text = q.options ? (entry?.text ?? null) : this.checked("answer:" + q.name, q.name, entry, true);
      if (text !== null) answers[q.name] = text;
    }
    if (Object.keys(this.errors()).length) return;
    this.busy.set(true);
    this.problem.set("");
    try {
      await this.world.create({
        type: this.type(),
        parent: this.parent() ?? undefined,
        id: this.id().trim() || undefined,
        values,
        answers,
      });
      this.closed.emit(true);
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
