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
  /** A row that must stand out (a proposal…). */
  rowProps?: (row: Row) => { className?: string; "data-proposal"?: boolean; "data-testid"?: string };
  className?: string;
};

/**
 * A list with columns. In a narrow place (a phone, a small window beside the menu), each row becomes a small card:
 * its first column on top, then "name: value" lines, so that nothing scrolls sideways. The roles are written out:
 * a browser forgets that a table is one when its display changes.
 */
export function DataTable<Row>({ label, columns, rows, rowKey, rowProps, className }: DataTableProps<Row>) {
  return (
    <div className={cn("@container overflow-x-auto rounded-lg border border-line bg-surface shadow-card", className)}>
      <table role="table" aria-label={label} className="w-full border-collapse text-sm @max-3xl:block">
        <thead role="rowgroup" className="@max-3xl:sr-only">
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
        <tbody role="rowgroup" className="divide-y divide-line @max-3xl:block">
          {rows.map((row) => (
            <tr
              key={rowKey(row)}
              role="row"
              {...rowProps?.(row)}
              className={cn(
                "relative transition-colors hover:bg-canvas",
                "@max-3xl:grid @max-3xl:gap-x-10 @max-3xl:px-4 @max-3xl:py-3 @max-3xl:@xl:grid-cols-2",
                rowProps?.(row).className,
              )}
            >
              {columns.map((column, index) => (
                <td
                  key={column.key}
                  role="cell"
                  data-label={index === 0 || column.hiddenHeader ? undefined : column.header}
                  className={cn(
                    "@3xl:h-14 @3xl:px-3 @3xl:py-2 @3xl:first:ps-5 @3xl:last:pe-5",
                    "@max-3xl:flex @max-3xl:items-center @max-3xl:justify-between @max-3xl:gap-4 @max-3xl:py-1",
                    "@max-3xl:data-label:before:shrink-0 @max-3xl:data-label:before:font-sans @max-3xl:data-label:before:text-xs @max-3xl:data-label:before:font-normal @max-3xl:data-label:before:text-muted @max-3xl:data-label:before:content-[attr(data-label)]",
                    index === 0 && "@max-3xl:col-span-full",
                    column.numeric && "font-display text-base font-bold tabular-nums @3xl:text-end",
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
