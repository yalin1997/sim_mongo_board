import { useRef } from "react";
import { useVirtualizer } from "@tanstack/react-virtual";
import type { Job } from "../lib/types";
import { formatCell, getByPath } from "../lib/format";
import { Button } from "./ui/primitives";

interface Props {
  columns: string[];
  jobs: Job[];
  total: number;
  estimated: boolean;
  page: number;
  pageSize: number;
  isLoading: boolean;
  isError: boolean;
  error?: string;
  onRetry: () => void;
  onSelect: (job: Job) => void;
  onPageChange: (page: number) => void;
  onPageSizeChange: (size: number) => void;
}

const ROW_HEIGHT = 44;

export function JobTable(props: Props) {
  const {
    columns,
    jobs,
    total,
    estimated,
    page,
    pageSize,
    isLoading,
    isError,
    error,
    onRetry,
    onSelect,
    onPageChange,
    onPageSizeChange,
  } = props;

  const scrollRef = useRef<HTMLDivElement>(null);
  const rowVirtualizer = useVirtualizer({
    count: jobs.length,
    getScrollElement: () => scrollRef.current,
    estimateSize: () => ROW_HEIGHT,
    overscan: 12,
  });

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  if (isError) {
    return (
      <div className="flex flex-col items-center gap-3 py-20 text-center">
        <p className="text-sm text-slate-600">
          Failed to load jobs{error ? `: ${error}` : ""}.
        </p>
        <Button variant="primary" onClick={onRetry}>
          Retry
        </Button>
      </div>
    );
  }

  if (isLoading) {
    return (
      <div
        className="overflow-hidden rounded-lg border border-slate-200 bg-white"
        aria-busy="true"
        aria-label="Loading jobs"
      >
        <div className="space-y-0 divide-y divide-slate-100">
          {Array.from({ length: 8 }).map((_, i) => (
            <div key={i} className="flex items-center gap-4 px-4 py-3">
              <div className="h-3.5 w-24 animate-pulse rounded bg-blue-100/60" />
              <div className="h-3.5 w-32 animate-pulse rounded bg-blue-100/60" />
              <div className="h-3.5 w-20 animate-pulse rounded bg-blue-100/60" />
              <div className="h-3.5 flex-1 animate-pulse rounded bg-blue-100/60" />
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (jobs.length === 0) {
    return (
      <div
        role="status"
        className="flex flex-col items-center gap-2 rounded-lg border border-slate-200 bg-white py-20 text-center"
      >
        <svg
          className="h-8 w-8 text-blue-200"
          xmlns="http://www.w3.org/2000/svg"
          fill="none"
          viewBox="0 0 24 24"
          strokeWidth={1.5}
          stroke="currentColor"
          aria-hidden="true"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M19.5 14.25v-2.625a3.375 3.375 0 00-3.375-3.375h-1.5A1.125 1.125 0 0113.5 7.125v-1.5a3.375 3.375 0 00-3.375-3.375H8.25m0 12.75h7.5m-7.5 3H12M10.5 2.25H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 00-9-9z"
          />
        </svg>
        <p className="text-sm font-medium text-slate-500">No jobs found</p>
        <p className="text-xs text-slate-400">Try adjusting your search filters</p>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="overflow-hidden rounded-lg border border-slate-200 bg-white shadow-sm">
        {/* Single scroll container — header + rows scroll together */}
        <div ref={scrollRef} className="max-h-[calc(100vh-12rem)] overflow-auto">
          {/* Header */}
          <div
            className="sticky top-0 z-10 grid text-left"
            style={{ gridTemplateColumns: `repeat(${columns.length}, minmax(140px, 1fr))` }}
          >
            {columns.map((col) => (
              <div
                key={col}
                className="truncate border-b border-slate-200 bg-blue-50 px-4 py-2.5 text-xs font-medium text-blue-900"
              >
                {col}
              </div>
            ))}
          </div>

          {/* Virtualized rows */}
          <div style={{ height: rowVirtualizer.getTotalSize(), position: "relative", minWidth: `${columns.length * 140}px` }}>
            {rowVirtualizer.getVirtualItems().map((virtualRow) => {
              const job = jobs[virtualRow.index];
              return (
                <div
                  key={job.job_id ?? virtualRow.index}
                  role="button"
                  tabIndex={0}
                  onClick={() => onSelect(job)}
                  onKeyDown={(e) => e.key === "Enter" && onSelect(job)}
                  className="grid cursor-pointer items-center border-b border-slate-100 text-sm text-slate-700 transition-colors hover:bg-blue-50 focus-visible:outline-none focus-visible:bg-blue-50"
                  style={{
                    gridTemplateColumns: `repeat(${columns.length}, minmax(140px, 1fr))`,
                    position: "absolute",
                    top: 0,
                    left: 0,
                    width: "100%",
                    height: ROW_HEIGHT,
                    transform: `translateY(${virtualRow.start}px)`,
                  }}
                >
                  {columns.map((col) => (
                    <div
                      key={col}
                      className={
                        "truncate px-4 py-2 " +
                        (col === "job_id"
                          ? "font-mono font-medium text-blue-700"
                          : "")
                      }
                      title={formatCell(getByPath(job, col))}
                    >
                      {formatCell(getByPath(job, col))}
                    </div>
                  ))}
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Pagination */}
      <div className="flex items-center justify-between text-xs text-slate-500">
        <span>
          {estimated ? "~" : ""}
          {total.toLocaleString()} jobs &middot; page {page} of {totalPages}
        </span>
        <div className="flex items-center gap-2">
          <label className="flex items-center gap-1.5">
            <span className="text-slate-400">Rows</span>
            <select
              className="h-7 rounded-md border border-slate-200 bg-white px-1.5 text-xs text-slate-700 outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-300/40"
              value={pageSize}
              onChange={(e) => onPageSizeChange(Number(e.target.value))}
            >
              {[20, 50, 100].map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </label>
          <div className="flex items-center gap-1">
            <Button
              className="h-7 px-2.5 text-xs"
              disabled={page <= 1}
              onClick={() => onPageChange(page - 1)}
            >
              ←
            </Button>
            <Button
              className="h-7 px-2.5 text-xs"
              disabled={page >= totalPages}
              onClick={() => onPageChange(page + 1)}
            >
              →
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
