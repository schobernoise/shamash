/**
 * Every value in the world, as one sortable, filterable table.
 *
 * This is the tab TanStack Table actually earns: ~200 rows of ragged
 * (entity, key, value, unit) tuples, where the useful operations are "sort by
 * dimension", "show me everything unavailable" and "find every field whose
 * name contains 'tidal'". The per-entity panels stay hand-laid-out, because a
 * 20-row key/value list is not a table problem.
 */
import { useMemo, useState } from "react";
import {
  createColumnHelper,
  flexRender,
  getCoreRowModel,
  getFilteredRowModel,
  getSortedRowModel,
  useReactTable,
  type SortingState,
} from "@tanstack/react-table";
import type { Entity } from "../api/types";
import { isQuantity } from "../api/types";
import { unitSpec, isComputed } from "../api/generated/entities";
import { formatQuantityValue, formatValue, unitOf, labelOf } from "../lib/format";
import { useFlash } from "../state/useWorld";
import { docsUrl } from "../lib/docs";
import { FieldLabel } from "./FieldLabel";
import { usePreferences } from "../state/preferences";
import { convertQuantity } from "../lib/units";

interface Row {
  entity: string;
  type: string;
  key: string;
  source: "input" | "computed" | "unavailable";
  text: string;
  unit: string;
  dimension: string;
  /** Sorts numerically where there is a number to sort by. */
  numeric: number | null;
}

const HIDDEN = new Set(["type", "id", "_unavailable"]);

/** `preferredUnits` is the global per-dimension display preference
 *  (`state/preferences.ts`) -- the matrix applies it but, unlike the
 *  per-entity panel's `ReadRow`, offers no per-cell quick-switch: ~200 dense
 *  rows is not room for another interactive control per row, and the
 *  Settings page is one click away. */
export function buildRows(
  entities: Entity[],
  preferredUnits: Record<string, string> = {},
): Row[] {
  const rows: Row[] = [];
  for (const entity of entities) {
    for (const [key, value] of Object.entries(entity)) {
      if (HIDDEN.has(key)) continue;
      const spec = unitSpec(entity.type, key);
      const dimension = spec?.dimension ?? null;
      const preferred = dimension ? preferredUnits[dimension] : undefined;
      const q = isQuantity(value)
        ? preferred
          ? convertQuantity(value, dimension, preferred)
          : value
        : null;
      rows.push({
        entity: entity.id,
        type: entity.type,
        key,
        source: isComputed(entity.type, key) ? "computed" : "input",
        text: q ? formatQuantityValue(q) : formatValue(value),
        unit: q ? q.unit : unitOf(value),
        dimension: dimension ?? "",
        numeric:
          q && typeof q.value === "number"
            ? q.value
            : typeof value === "number"
              ? value
              : null,
      });
    }
    for (const [key, reason] of Object.entries(entity._unavailable ?? {})) {
      rows.push({
        entity: entity.id,
        type: entity.type,
        key,
        source: "unavailable",
        text: reason,
        unit: "",
        dimension: unitSpec(entity.type, key)?.dimension ?? "",
        numeric: null,
      });
    }
  }
  return rows;
}

function FlashCell({ text, className }: { text: string; className?: string }) {
  const flashing = useFlash(text);
  return (
    <span className={flashing ? `${className ?? ""} flash` : className}>{text}</span>
  );
}

const column = createColumnHelper<Row>();

export function MatrixTable({ entities }: { entities: Entity[] }) {
  const [filter, setFilter] = useState("");
  const [sorting, setSorting] = useState<SortingState>([]);
  const [hideUnavailable, setHideUnavailable] = useState(false);
  const preferredUnits = usePreferences((s) => s.preferredUnits);

  const data = useMemo(() => {
    const rows = buildRows(entities, preferredUnits);
    return hideUnavailable ? rows.filter((r) => r.source !== "unavailable") : rows;
  }, [entities, preferredUnits, hideUnavailable]);

  const columns = useMemo(
    () => [
      column.accessor("entity", { header: "entity" }),
      column.accessor("type", { header: "type" }),
      column.accessor("key", {
        header: "key",
        cell: (info) => {
          const { type, key } = info.row.original;
          const description = unitSpec(type, key)?.description ?? null;
          return (
            <FieldLabel
              label={labelOf(key)}
              description={description}
              docsHref={description ? docsUrl(type, key) : null}
            />
          );
        },
      }),
      column.accessor("source", { header: "src" }),
      column.accessor("text", {
        header: "value",
        cell: (info) => (
          <FlashCell
            text={info.getValue()}
            className={info.row.original.source === "unavailable" ? "dim" : undefined}
          />
        ),
        sortingFn: (a, b) => {
          const x = a.original.numeric;
          const y = b.original.numeric;
          if (x !== null && y !== null) return x - y;
          return a.original.text.localeCompare(b.original.text);
        },
      }),
      column.accessor("unit", { header: "unit" }),
      column.accessor("dimension", { header: "dimension" }),
    ],
    [],
  );

  const table = useReactTable({
    data,
    columns,
    state: { sorting, globalFilter: filter },
    onSortingChange: setSorting,
    onGlobalFilterChange: setFilter,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
  });

  const shown = table.getRowModel().rows.length;

  return (
    <>
      <div className="toolbar">
        <input
          className="filter"
          placeholder="filter — entity, key, unit, dimension…"
          value={filter}
          onChange={(event) => setFilter(event.target.value)}
        />
        <label className="check">
          <input
            type="checkbox"
            checked={hideUnavailable}
            onChange={(event) => setHideUnavailable(event.target.checked)}
          />
          hide unavailable
        </label>
        <span className="spacer" />
        <span style={{ color: "var(--fg-faint)" }}>
          {shown} / {data.length} values
        </span>
      </div>

      <div className="tablewrap">
        <table className="matrix">
          <thead>
            {table.getHeaderGroups().map((group) => (
              <tr key={group.id}>
                {group.headers.map((header) => (
                  <th key={header.id} onClick={header.column.getToggleSortingHandler()}>
                    {flexRender(header.column.columnDef.header, header.getContext())}
                    {{ asc: " ▲", desc: " ▼" }[header.column.getIsSorted() as string] ?? ""}
                  </th>
                ))}
              </tr>
            ))}
          </thead>
          <tbody>
            {table.getRowModel().rows.map((row) => (
              <tr key={row.id}>
                {row.getVisibleCells().map((cell) => (
                  <td
                    key={cell.id}
                    className={
                      cell.column.id === "text" && row.original.numeric !== null
                        ? "num"
                        : cell.column.id === "dimension" || cell.column.id === "unit"
                          ? "dim"
                          : undefined
                    }
                  >
                    {flexRender(cell.column.columnDef.cell, cell.getContext())}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
