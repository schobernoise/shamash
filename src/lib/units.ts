import type { Quantity } from "../api/types";

export interface UnitOption {
  symbol: string;
  label: string;
}

interface LinearFamily {
  kind: "linear";
  toBase: Record<string, number>;
  options: UnitOption[];
}

interface TemperatureFamily {
  kind: "temperature";
  options: UnitOption[];
}

type UnitFamily = LinearFamily | TemperatureFamily;

const FAMILIES: Record<string, UnitFamily> = {
  mass: {
    kind: "linear",
    toBase: {
      kg: 1,
      MSol: 1.98847e30,
      MEarth: 5.9722e24,
      MMoon: 7.342e22,
      MJupiter: 1.8982e27,
    },
    options: [
      { symbol: "kg", label: "kg" },
      { symbol: "MSol", label: "MSol" },
      { symbol: "MEarth", label: "MEarth" },
      { symbol: "MMoon", label: "MMoon" },
      { symbol: "MJupiter", label: "MJupiter" },
    ],
  },
  length: {
    kind: "linear",
    toBase: {
      m: 1,
      km: 1000,
      ASol: 149_597_870_700,
      RSol: 696_000_000,
      REarth: 6_371_000,
      RMoon: 1_737_000,
    },
    options: [
      { symbol: "m", label: "m" },
      { symbol: "km", label: "km" },
      { symbol: "ASol", label: "ASol" },
      { symbol: "RSol", label: "RSol" },
      { symbol: "REarth", label: "REarth" },
      { symbol: "RMoon", label: "RMoon" },
    ],
  },
  time: {
    kind: "linear",
    toBase: {
      s: 1,
      h: 3600,
      day: 86400,
      year: 31_557_600,
      kyr: 1e3 * 31_558_149.504,
      Myr: 1e6 * 31_558_149.504,
      Gyr: 1e9 * 31_558_149.504,
    },
    options: [
      { symbol: "s", label: "s" },
      { symbol: "h", label: "h" },
      { symbol: "day", label: "day" },
      { symbol: "year", label: "year" },
      { symbol: "kyr", label: "kyr" },
      { symbol: "Myr", label: "Myr" },
      { symbol: "Gyr", label: "Gyr" },
    ],
  },
  angle: {
    kind: "linear",
    toBase: { rad: 1, deg: Math.PI / 180 },
    options: [
      { symbol: "rad", label: "rad" },
      { symbol: "deg", label: "deg" },
    ],
  },
  density: {
    kind: "linear",
    toBase: { "kg/m³": 1, "g/cm³": 1000 },
    options: [
      { symbol: "kg/m³", label: "kg/m³" },
      { symbol: "g/cm³", label: "g/cm³" },
    ],
  },
  velocity: {
    kind: "linear",
    toBase: { "m/s": 1, "km/s": 1000, "km/h": 1 / 3.6 },
    options: [
      { symbol: "m/s", label: "m/s" },
      { symbol: "km/s", label: "km/s" },
      { symbol: "km/h", label: "km/h" },
    ],
  },
  acceleration: {
    kind: "linear",
    toBase: { "m/s²": 1, g: 9.80665 },
    options: [
      { symbol: "m/s²", label: "m/s²" },
      { symbol: "g", label: "g (standard gravity)" },
    ],
  },
  power: {
    kind: "linear",
    toBase: { W: 1, kW: 1000, MW: 1e6 },
    options: [
      { symbol: "W", label: "W" },
      { symbol: "kW", label: "kW" },
      { symbol: "MW", label: "MW" },
    ],
  },
  pressure: {
    kind: "linear",
    toBase: { Pa: 1, bar: 1e5, atm: 101325 },
    options: [
      { symbol: "Pa", label: "Pa" },
      { symbol: "bar", label: "bar" },
      { symbol: "atm", label: "atm" },
    ],
  },
  "magnetic field": {
    kind: "linear",
    toBase: { T: 1, "µT": 1e-6, nT: 1e-9, G: 1e-4 },
    options: [
      { symbol: "T", label: "T" },
      { symbol: "µT", label: "µT" },
      { symbol: "nT", label: "nT" },
      { symbol: "G", label: "G" },
    ],
  },
  temperature: {
    kind: "temperature",
    options: [
      { symbol: "K", label: "K" },
      { symbol: "C", label: "°C" },
      { symbol: "F", label: "°F" },
    ],
  },
};

const TEMPERATURE: Record<string, Record<string, (x: number) => number>> = {
  K: {
    K: (x) => x,
    C: (x) => x - 273.15,
    F: (x) => ((x - 273.15) * 9) / 5 + 32,
  },
  C: {
    K: (x) => x + 273.15,
    C: (x) => x,
    F: (x) => (x * 9) / 5 + 32,
  },
  F: {
    K: (x) => ((x - 32) * 5) / 9 + 273.15,
    C: (x) => ((x - 32) * 5) / 9,
    F: (x) => x,
  },
};

export function unitOptions(dimension: string | null | undefined): UnitOption[] {
  if (!dimension) return [];
  return FAMILIES[dimension]?.options ?? [];
}

export function isConvertibleDimension(dimension: string | null | undefined): boolean {
  return unitOptions(dimension).length > 1;
}

export function convertUnit(
  value: number,
  fromUnit: string,
  toUnit: string,
  dimension: string,
): number | null {
  if (fromUnit === toUnit) return value;
  const family = FAMILIES[dimension];
  if (!family) return null;
  if (family.kind === "temperature") {
    return TEMPERATURE[fromUnit]?.[toUnit]?.(value) ?? null;
  }
  const fromFactor = family.toBase[fromUnit];
  const toFactor = family.toBase[toUnit];
  if (fromFactor === undefined || toFactor === undefined) return null;
  return (value * fromFactor) / toFactor;
}

export function convertQuantity(
  q: Quantity,
  dimension: string | null | undefined,
  targetUnit: string | null | undefined,
): Quantity {
  if (!targetUnit || !dimension || targetUnit === q.unit) return q;
  const convertOne = (v: number) => convertUnit(v, q.unit, targetUnit, dimension);
  if (Array.isArray(q.value)) {
    const converted = q.value.map(convertOne);
    if (converted.some((v) => v === null)) return q;
    return { value: converted as number[], unit: targetUnit };
  }
  const converted = convertOne(q.value);
  return converted === null ? q : { value: converted, unit: targetUnit };
}
