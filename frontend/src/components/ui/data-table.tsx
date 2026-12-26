import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export type Column<Row> = {
  key: string;
  /** The name of the column; on a phone, it stands before the value. */
  header: string;
  cell: (row: Row) => ReactNode;
  /** Figures: at the end of the column, one under the other. */
  numeric?: boolean;
  /** For a column of buttons or arrows: its name is for screen readers only. */
  hiddenHeader?: boolean;
  className?: string;
};

type DataTableProps<Row> = {
  /** What the table lists, for screen readers. */
  label: string;
  columns: Column<Row>[];
  rows: Row[];
  rowKey: (row: Row) => string | number;
  className?: string;
};

/**
 * A list with columns. On a phone, each row becomes a small card (its first column on top, then "name: value"
 * lines), so that nothing scrolls sideways. The roles are written out: a browser forgets that a table is one
 * when its display changes.
 */
export function DataTable<Row>({ label, columns, rows, rowKey, className }: DataTableProps<Row>) {
  return (
    <div className={cn("overflow-hidden rounded-lg border border-line bg-surface shadow-card", className)}>
      <table role="table" aria-label={label} className="w-full border-collapse text-sm max-md:block">
        <thead role="rowgroup" className="max-md:sr-only">
          <tr role="row">
            {columns.map((column) => (
              <th
                key={column.key}
                role="columnheader"
                scope="col"
                className={cn(
                  "h-10 border-b border-line bg-canvas px-3 text-xs font-semibold whitespace-nowrap text-muted first:ps-5 last:pe-5",
                  column.numeric ? "text-end" : "text-start",
                )}
              >
                {column.hiddenHeader ? <span className="sr-only">{column.header}</span> : column.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody role="rowgroup" className="divide-y divide-line max-md:block">
          {rows.map((row) => (
            <tr
              key={rowKey(row)}
              role="row"
              className="relative transition-colors hover:bg-canvas max-md:block max-md:px-4 max-md:py-3"
            >
              {columns.map((column, index) => (
                <td
                  key={column.key}
                  role="cell"
                  data-label={index === 0 || column.hiddenHeader ? undefined : column.header}
                  className={cn(
                    "md:h-14 md:px-3 md:py-2 md:first:ps-5 md:last:pe-5",
                    "max-md:flex max-md:items-center max-md:justify-between max-md:gap-4 max-md:py-1",
                    "max-md:data-label:before:shrink-0 max-md:data-label:before:font-sans max-md:data-label:before:text-xs max-md:data-label:before:font-normal max-md:data-label:before:text-muted max-md:data-label:before:content-[attr(data-label)]",
                    column.numeric && "font-display text-base font-bold tabular-nums md:text-end",
                    column.className,
                  )}
                >
                  {column.cell(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
