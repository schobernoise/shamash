import { Component, computed, effect, input, linkedSignal, output, resource, signal } from "@angular/core";
import { fetchMainSequence, type MainSequence } from "@src/api/client";
import { formatNumber } from "@src/lib/format";
import { XyPad, type CurvePick, type PadBand, type PadPoint } from "../micro/xy-pad";

function between(a: number, b: number, t: number): number {
  return a * (b / a) ** t;
}

@Component({
  selector: "sh-hr-diagram",
  imports: [XyPad],
  template: `
    @if (sequence(); as s) {
      <sh-xy-pad
        [xSpan]="s.axes.temperature"
        [ySpan]="s.axes.luminosity"
        [xReversed]="true"
        xLabel="effective temperature · K"
        yLabel="luminosity · L☉"
        [curve]="curve()"
        [bands]="bands()"
        [references]="references()"
        [point]="point()"
        highlightLabel="life possible"
        (pickedOnCurve)="pick($event)"
        (pickedReference)="pickReference($event)"
      />
    } @else if (fetched.error()) {
      <p class="sh-micro">{{ fetched.error()?.message }}</p>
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
  readonly age = input<number | null>(null);
  readonly massChange = output<number>();

  private readonly askedAge = signal<number | undefined>(undefined);
  protected readonly fetched = resource({ params: this.askedAge, loader: ({ params }) => fetchMainSequence(params) });
  protected readonly sequence = linkedSignal<MainSequence | undefined, MainSequence | undefined>({
    source: () => (this.fetched.hasValue() ? this.fetched.value() : undefined),
    computation: (next, previous) => next ?? (this.fetched.error() ? undefined : previous?.value),
  });
  private readonly samples = computed(() => this.sequence()?.samples ?? []);

  constructor() {
    effect(() => {
      const age = this.age();
      if (!this.fetched.isLoading()) this.askedAge.set(age === null ? undefined : Math.max(0, age));
    });
  }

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
    (this.sequence()?.references ?? []).map((r) => ({
      x: r.temperature,
      y: r.luminosity,
      name: r.name,
      hollow: !r.main_sequence,
    })),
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
    this.massChange.emit(this.sequence()!.references[index].mass);
  }

  protected pick({ index, t }: CurvePick): void {
    const samples = this.samples();
    const [a, b] = [samples[index], samples[Math.min(index + 1, samples.length - 1)]];
    this.massChange.emit(Number(between(a.mass, b.mass, t).toPrecision(4)));
  }
}
