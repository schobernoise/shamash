import { useEffect, useRef, useState } from "react";
import type { EntityValue, Quantity } from "../api/types";
import { isColorPair, isPlainRecord, isQuantity } from "../api/types";
import {
  formatNumber,
  formatQuantityValue,
  formatValue,
  labelOf,
  unitOf,
  EMPTY,
} from "../lib/format";
import { useFlash } from "../state/useWorld";
import { fieldSpec, computedSpec } from "../api/generated/entities";
import { docsUrl } from "../lib/docs";
import { FieldLabel } from "./FieldLabel";
import { usePreferences, useUnitOverrides } from "../state/preferences";
import { convertQuantity, unitOptions } from "../lib/units";

function UnitCell({
  overrideKey,
  dimension,
  currentUnit,
  defaultUnit,
}: {
  overrideKey: string;
  dimension: string;
  currentUnit: string;
  defaultUnit: string;
}) {
  const setOverride = useUnitOverrides((s) => s.setOverride);
  const clearOverride = useUnitOverrides((s) => s.clearOverride);
  const options = unitOptions(dimension);
  const overridden = currentUnit !== defaultUnit;
  return (
    <select
      className={`uselect${overridden ? " overridden" : ""}`}
      title={`Display unit for this value${overridden ? ` (picked; default is ${defaultUnit})` : ""}`}
      value={currentUnit}
      onChange={(event) => {
        const next = event.target.value;
        if (next === defaultUnit) clearOverride(overrideKey);
        else setOverride(overrideKey, next);
      }}
      onClick={(event) => event.stopPropagation()}
    >
      {options.map((opt) => (
        <option key={opt.symbol} value={opt.symbol}>
          {opt.symbol}
        </option>
      ))}
    </select>
  );
}

interface ReadRowProps {
  name: string;
  value: EntityValue | undefined;
  required?: boolean;
  computed?: boolean;
  unavailable?: string;
  errored?: boolean;
  type?: string;
  entityId?: string;
}

export function ReadRow({
  name,
  value,
  required,
  computed,
  unavailable,
  errored,
  type,
  entityId,
}: ReadRowProps) {
  const spec = type ? (computed ? computedSpec(type, name) : fieldSpec(type, name)) : undefined;
  const description = spec?.description ?? null;
  const dimension = spec?.dimension ?? null;

  const preferredUnit = usePreferences((s) =>
    dimension ? s.preferredUnits[dimension] : undefined,
  );
  const overrideKey = type && entityId ? `${type}:${entityId}:${name}` : null;
  const sessionUnit = useUnitOverrides((s) =>
    overrideKey ? s.overrides[overrideKey] : undefined,
  );

  const quantity = isQuantity(value) ? value : null;
  const options = dimension ? unitOptions(dimension) : [];
  const defaultUnit = preferredUnit ?? quantity?.unit ?? null;
  const displayUnit = sessionUnit ?? defaultUnit;
  const displayQuantity: Quantity | null =
    quantity && dimension && displayUnit ? convertQuantity(quantity, dimension, displayUnit) : quantity;

  const text = unavailable
    ? "unavailable"
    : displayQuantity
      ? formatQuantityValue(displayQuantity)
      : formatValue(value);
  const flashing = useFlash(text);
  const classes = [
    "row",
    computed ? "computed" : "",
    required ? "req" : "",
    unavailable ? "unavailable" : "",
    errored ? "errored" : "",
    flashing ? "flash" : "",
  ]
    .filter(Boolean)
    .join(" ");

  const title = unavailable ?? `${name} = ${text}`;

  return (
    <>
      <div className={classes} title={description ? undefined : title}>
        <FieldLabel
          label={labelOf(name)}
          description={description}
          docsHref={description && type ? docsUrl(type, name) : null}
        />
        <span className="v" title={description ? title : undefined}>
          {isColorPair(value) ? (
            <>
              <i className="swatch" style={{ background: value[1] }} />
              {value[1]}
            </>
          ) : (
            text
          )}
        </span>
        <span className="u">
          {unavailable ? null : displayQuantity && overrideKey && dimension && options.length > 1 ? (
            <UnitCell
              overrideKey={overrideKey}
              dimension={dimension}
              currentUnit={displayQuantity.unit}
              defaultUnit={defaultUnit ?? displayQuantity.unit}
            />
          ) : (
            unitOf(value)
          )}
        </span>
      </div>
      {isPlainRecord(value) && !isQuantity(value) ? (
        <SubMap record={value} />
      ) : null}
    </>
  );
}

export function SubMap({ record }: { record: Record<string, unknown> }) {
  const entries = Object.entries(record);
  if (entries.length === 0) return null;
  return (
    <div className="submap">
      {entries.map(([key, value]) => (
        <SubRow key={key} name={key} value={value} />
      ))}
    </div>
  );
}

function SubRow({ name, value }: { name: string; value: unknown }) {
  const text =
    typeof value === "number" ? formatNumber(value) : formatValue(value as EntityValue);
  const flashing = useFlash(text);
  return (
    <>
      <span className="sk">{labelOf(name)}</span>
      <span className={`sv ${flashing ? "flash" : ""}`}>{text}</span>
    </>
  );
}

export function ScoreRow({
  name,
  value,
  type,
}: {
  name: string;
  value: unknown;
  type?: string;
}) {
  const score = typeof value === "number" ? value : null;
  const text = score === null ? EMPTY : score.toFixed(3);
  const flashing = useFlash(text);
  const description = type ? (computedSpec(type, name)?.description ?? null) : null;
  return (
    <div className={`row computed ${flashing ? "flash" : ""}`}>
      <FieldLabel
        label={labelOf(name)}
        description={description}
        docsHref={description && type ? docsUrl(type, name) : null}
      />
      <span className="v">{text}</span>
      <span className="u">
        {score === null ? null : (
          <span className="bar">
            <i style={{ width: `${Math.max(0, Math.min(1, score)) * 100}%` }} />
          </span>
        )}
      </span>
    </div>
  );
}

export function NumInput({
  value,
  onCommit,
  title,
}: {
  value: number | null;
  onCommit: (n: number) => void;
  title?: string;
}) {
  const [text, setText] = useState(value === null ? "" : String(value));
  const focused = useRef(false);

  useEffect(() => {
    if (!focused.current) setText(value === null ? "" : String(value));
  }, [value]);

  return (
    <input
      className="num"
      value={text}
      title={title}
      inputMode="decimal"
      onFocus={() => (focused.current = true)}
      onBlur={() => {
        focused.current = false;
        setText(value === null ? "" : String(value));
      }}
      onChange={(event) => {
        const next = event.target.value;
        setText(next);
        const parsed = Number(next);
        if (next.trim() !== "" && Number.isFinite(parsed)) onCommit(parsed);
      }}
    />
  );
}

export function TextInput({
  value,
  onCommit,
}: {
  value: string;
  onCommit: (s: string) => void;
}) {
  return (
    <input
      className="txt"
      value={value}
      onChange={(event) => onCommit(event.target.value)}
    />
  );
}

export interface EditRowProps {
  name: string;
  value: EntityValue | undefined;
  required: boolean;
  dimension: string | null;
  exportUnit: string | null;
  errored?: boolean;
  onNumber: (n: number) => void;
  onText: (s: string) => void;
  onValue: (v: unknown) => void;
  onListItem: (index: number, n: number) => void;
  onMapEntry: (key: string, n: number) => void;
  type?: string;
}

export function EditRow(props: EditRowProps) {
  const { name, value, required, dimension, exportUnit, errored, type } = props;
  const unit = unitOf(value) || (dimension ? (exportUnit ?? "") : "");
  const description = type ? (fieldSpec(type, name)?.description ?? null) : null;
  const rowTitle = `${name}${dimension ? ` [${dimension}]` : ""}`;
  const classes = ["row", required ? "req" : "", errored ? "errored" : ""]
    .filter(Boolean)
    .join(" ");

  return (
    <>
      <div className={classes} title={description ? undefined : rowTitle}>
        <FieldLabel
          label={labelOf(name)}
          description={description}
          docsHref={description && type ? docsUrl(type, name) : null}
        />
        <span className="v" title={description ? rowTitle : undefined}>
          {renderControl(props)}
        </span>
        <span className="u">{unit}</span>
      </div>
      {isPlainRecord(value) && !isQuantity(value) ? (
        <div className="submap">
          {Object.entries(value).map(([key, entry]) => (
            <MapInput
              key={key}
              name={key}
              value={typeof entry === "number" ? entry : 0}
              onCommit={(n) => props.onMapEntry(key, n)}
            />
          ))}
        </div>
      ) : null}
    </>
  );
}

function MapInput({
  name,
  value,
  onCommit,
}: {
  name: string;
  value: number;
  onCommit: (n: number) => void;
}) {
  return (
    <>
      <span className="sk">{labelOf(name)}</span>
      <span className="sv">
        <NumInput value={value} onCommit={onCommit} />
      </span>
    </>
  );
}

function renderControl(props: EditRowProps) {
  const { value, dimension, onNumber, onText, onListItem } = props;

  if (isQuantity(value)) {
    if (Array.isArray(value.value)) {
      return (
        <span style={{ display: "flex", gap: 3 }}>
          {value.value.map((entry, index) => (
            <NumInput
              key={index}
              value={entry}
              onCommit={(n) => onListItem(index, n)}
            />
          ))}
        </span>
      );
    }
    return <NumInput value={value.value} onCommit={onNumber} />;
  }

  if (typeof value === "number") return <NumInput value={value} onCommit={onNumber} />;

  if (value === null || value === undefined) {
    return dimension || props.exportUnit ? (
      <NumInput value={null} onCommit={onNumber} title="not modelled" />
    ) : (
      <TextInput value="" onCommit={onText} />
    );
  }

  if (typeof value === "string") return <TextInput value={value} onCommit={onText} />;

  if (Array.isArray(value)) {
    if (value.every((entry) => typeof entry === "number")) {
      return (
        <span style={{ display: "flex", gap: 3 }}>
          {(value as number[]).map((entry, index) => (
            <NumInput key={index} value={entry} onCommit={(n) => onListItem(index, n)} />
          ))}
        </span>
      );
    }
    return (
      <TextInput
        value={(value as unknown[]).join(", ")}
        onCommit={(s) =>
          props.onValue(
            s
              .split(",")
              .map((part) => part.trim())
              .filter(Boolean),
          )
        }
      />
    );
  }

  if (typeof value === "boolean") {
    return <span>{String(value)}</span>;
  }

  return <span>{formatValue(value)}</span>;
}
