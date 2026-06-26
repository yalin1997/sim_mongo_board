import { useState } from "react";
import type { Job } from "../lib/types";
import { useAudit } from "../hooks/useJobs";
import { formatCell } from "../lib/format";
import { Badge, Button } from "./ui/primitives";
import { RawJsonView } from "./RawJsonView";
import { EditJobForm } from "./EditJobForm";

interface Props {
  job: Job;
  schema: string[];
  readOnly: boolean;
  onClose: () => void;
  onUpdated: (job: Job) => void;
}

type Tab = "formatted" | "raw" | "audit";

export function JobDetailDrawer({ job, schema, readOnly, onClose, onUpdated }: Props) {
  const [tab, setTab] = useState<Tab>("formatted");
  const [editing, setEditing] = useState(false);
  const [conflict, setConflict] = useState(false);
  const audit = useAudit(tab === "audit" ? job.job_id : null);

  // Editable keys: top-level schema keys (no dotted/nested paths) except job_id.
  const editableKeys = schema.filter((k) => !k.includes("."));

  return (
    <div className="fixed inset-0 z-40 flex justify-end">
      <div className="animate-fade-in absolute inset-0 bg-slate-900/45" onClick={onClose} />
      <aside className="animate-slide-in-right relative z-50 flex h-full w-full max-w-xl flex-col bg-white shadow-2xl">
        <header className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div className="min-w-0">
            <h2 className="truncate text-sm font-semibold font-mono text-blue-700">{job.job_id}</h2>
            <span className="text-xs text-slate-400">version {job._version}</span>
          </div>
          <Button
            variant="ghost"
            className="ml-3 shrink-0 h-8 w-8 p-0 text-slate-400 hover:text-slate-700"
            onClick={onClose}
            aria-label="Close"
          >
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="currentColor" className="h-4 w-4" aria-hidden="true">
              <path d="M6.28 5.22a.75.75 0 00-1.06 1.06L8.94 10l-3.72 3.72a.75.75 0 101.06 1.06L10 11.06l3.72 3.72a.75.75 0 101.06-1.06L11.06 10l3.72-3.72a.75.75 0 00-1.06-1.06L10 8.94 6.28 5.22z" />
            </svg>
          </Button>
        </header>

        <nav className="flex border-b border-slate-200 px-4">
          {(["formatted", "raw", "audit"] as Tab[]).map((t) => (
            <button
              key={t}
              onClick={() => setTab(t)}
              className={
                "px-3 py-2.5 text-xs font-medium capitalize transition-colors " +
                (tab === t
                  ? "border-b-2 border-blue-600 text-blue-700"
                  : "text-slate-400 hover:text-blue-600")
              }
            >
              {t}
            </button>
          ))}
        </nav>

        <div className="flex-1 overflow-auto p-5">
          {conflict && (
            <div className="mb-4 flex items-center gap-3 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
              <span className="flex-1">This job was modified since you opened it.</span>
              <Button
                variant="secondary"
                className="shrink-0 text-xs"
                onClick={() => window.location.reload()}
              >
                Reload
              </Button>
            </div>
          )}

          {tab === "formatted" &&
            (editing ? (
              <EditJobForm
                job={job}
                editableKeys={editableKeys}
                onCancel={() => setEditing(false)}
                onConflict={() => {
                  setEditing(false);
                  setConflict(true);
                }}
                onSaved={(updated) => {
                  setEditing(false);
                  onUpdated(updated);
                }}
              />
            ) : (
              <div className="space-y-4">
                {!readOnly && (
                  <Button variant="primary" onClick={() => setEditing(true)}>
                    Edit
                  </Button>
                )}
                <dl className="divide-y divide-slate-100">
                  {schema.map((key) => (
                    <div key={key} className="grid grid-cols-3 gap-3 py-2">
                      <dt className="text-xs font-medium text-slate-500 pt-0.5">{key}</dt>
                      <dd
                        className={
                          "col-span-2 break-words text-sm " +
                          (key === "job_id" || key.endsWith("_id")
                            ? "font-mono text-blue-700"
                            : "text-slate-800")
                        }
                      >
                        {formatCell(job[key])}
                      </dd>
                    </div>
                  ))}
                </dl>
              </div>
            ))}

          {tab === "raw" && <RawJsonView data={job} />}

          {tab === "audit" && (
            <div className="space-y-2">
              {audit.isLoading && (
                <p className="text-sm text-slate-400">Loading history…</p>
              )}
              {audit.isError && (
                <p className="text-sm text-red-500">Failed to load history.</p>
              )}
              {audit.data && audit.data.length === 0 && (
                <p className="text-sm text-slate-400">No changes recorded.</p>
              )}
              {audit.data?.map((entry, i) => (
                <div key={i} className="rounded-lg border border-slate-200 p-3 text-sm">
                  <div className="mb-2 flex items-center justify-between gap-2">
                    <span className="text-xs font-medium text-slate-700">{entry.actor}</span>
                    <span className="shrink-0 text-xs text-slate-400">{entry.ts}</span>
                  </div>
                  <div className="flex flex-wrap gap-1">
                    {entry.changed_keys.map((k) => (
                      <Badge key={k}>{k}</Badge>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </aside>
    </div>
  );
}
