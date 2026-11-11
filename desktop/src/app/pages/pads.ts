import { Component, computed, input, output, resource } from "@angular/core";
import { fetchMainSequence } from "@web/api/client";
import { fieldSpec, referencesOf } from "@web/api/generated/entities";
import { formatNumber } from "@web/lib/format";
import { XyPad, type CurvePick, type PadBand, type PadPoint } from "../micro/xy-pad";

function between(a: number, b: number, t: number): number {
  return a * (b / a) ** t;
}

@Component({
  selector: "sh-hr-diagram",
  imports: [XyPad],
  template: `
    @if (sequence.hasValue()) {
      <sh-xy-pad
        [xSpan]="sequence.value().axes.temperature"
        [ySpan]="sequence.value().axes.luminosity"
        [xReversed]="true"
        xLabel="effective temperature · K"
        yLabel="luminosity · L☉"
        [curve]="curve()"
        [bands]="bands()"
        [references]="references()"
        [point]="point()"
        (pickedOnCurve)="pick($event)"
        (pickedReference)="pickReference($event)"
      />
      <p class="micro">
        click the main sequence or use the arrow keys · the highlight is where a star can host Earth-like life
        · hollow stars are off the main sequence, which the model does not reach
      </p>
    } @else if (sequence.error()) {
      <p class="micro">{{ sequence.error()?.message }}</p>
    }
  `,
  styles: `
    p {
      margin: 6px 0 0;
    }
  `,
})
export class HrDiagram {
  readonly mass = input<number | null>(null);
  readonly massChange = output<number>();

  protected readonly sequence = resource({ loader: fetchMainSequence });
  private readonly samples = computed(() => (this.sequence.hasValue() ? this.sequence.value().samples : []));

  protected readonly curve = computed<PadPoint[]>(() =>
    this.samples().map((s) => ({
      x: s.temperature,
      y: s.luminosity,
      highlight: s.supports_life,
      label: `${formatNumber(s.mass, 3)} M☉ · ${s.star_class ?? "—"} · ${Math.round(s.temperature)} K`,
    })),
  );

  protected readonly bands = computed<PadBand[]>(() => {
    const samples = this.samples();
    const groups: { letter: string; members: typeof samples }[] = [];
    for (const sample of samples) {
      const letter = sample.star_class?.[0];
      if (!letter) continue;
      const last = groups[groups.length - 1];
      if (last?.letter === letter) last.members.push(sample);
      else groups.push({ letter, members: [sample] });
    }
    return groups.map(({ letter, members }) => ({
      from: members[0].temperature,
      to: members[members.length - 1].temperature,
      color: members[Math.floor(members.length / 2)].color,
      label: letter,
    }));
  });

  protected readonly references = computed(() =>
    this.sequence.hasValue()
      ? this.sequence.value().references.map((r) => ({
          x: r.temperature,
          y: r.luminosity,
          name: r.name,
          hollow: !r.main_sequence,
        }))
      : [],
  );

  protected readonly point = computed<PadPoint | null>(() => {
    const mass = this.mass();
    const samples = this.samples();
    const i = samples.findIndex((s, k) => k < samples.length - 1 && s.mass <= (mass ?? NaN) && (mass ?? NaN) <= samples[k + 1].mass);
    if (mass === null || i < 0) return null;
    const [a, b] = [samples[i], samples[i + 1]];
    const t = Math.log(mass / a.mass) / Math.log(b.mass / a.mass);
    return { x: between(a.temperature, b.temperature, t), y: between(a.luminosity, b.luminosity, t) };
  });

  protected pickReference(index: number): void {
    if (this.sequence.hasValue()) this.massChange.emit(this.sequence.value().references[index].mass);
  }

  protected pick({ index, t }: CurvePick): void {
    const samples = this.samples();
    const [a, b] = [samples[index], samples[Math.min(index + 1, samples.length - 1)]];
    this.massChange.emit(Number(between(a.mass, b.mass, t).toPrecision(4)));
  }
}

@Component({
  selector: "sh-body-pad",
  imports: [XyPad],
  template: `
    @if (massSpan() && densitySpan()) {
      <sh-xy-pad
        [xSpan]="massSpan()!"
        [ySpan]="densitySpan()!"
        [xLabel]="'mass · ' + massUnit()"
        [yLabel]="'density · ' + densityUnit()"
        [references]="references()"
        [point]="point()"
        [describe]="describe"
        (picked)="picked.emit({ mass: round($event.x), density: round($event.y) })"
        (pickedReference)="pickReference($event)"
      />
      <p class="micro">click to set mass and density together · dots are the solar system's own</p>
    }
  `,
  styles: `
    p {
      margin: 6px 0 0;
    }
  `,
})
export class BodyPad {
  readonly type = input.required<string>();
  readonly mass = input<number | null>(null);
  readonly density = input<number | null>(null);
  readonly picked = output<{ mass: number; density: number }>();

  protected readonly massSpan = computed(() => fieldSpec(this.type(), "mass")?.span ?? null);
  protected readonly densitySpan = computed(() => fieldSpec(this.type(), "density")?.span ?? null);
  protected readonly massUnit = computed(() => fieldSpec(this.type(), "mass")?.export_unit ?? "");
  protected readonly densityUnit = computed(() => fieldSpec(this.type(), "density")?.export_unit ?? "");
  protected readonly references = computed(() =>
    referencesOf(this.type()).map((r) => ({ x: r.mass, y: r.density, name: r.name })),
  );
  protected readonly point = computed<PadPoint | null>(() => {
    const [mass, density] = [this.mass(), this.density()];
    return mass !== null && density !== null ? { x: mass, y: density } : null;
  });
  protected readonly describe = (x: number, y: number) =>
    `${formatNumber(x, 3)} ${this.massUnit()} · ${formatNumber(y, 4)} ${this.densityUnit()}`;

  protected pickReference(index: number): void {
    const body = referencesOf(this.type())[index];
    this.picked.emit({ mass: Number(body.mass.toPrecision(4)), density: Number(body.density.toPrecision(4)) });
  }

  protected round(value: number): number {
    return Number(value.toPrecision(3));
  }
}
