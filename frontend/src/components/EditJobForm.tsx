import { useMemo, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, ApiError } from "../lib/api";
import type { Job } from "../lib/types";
import { formatCell } from "../lib/format";
import { Button, Input } from "./ui/primitives";

interface Props {
  job: Job;
  // Only top-level scalar schema keys are editable through the dynamic form.
  editableKeys: string[];
  onCancel: () => void;
  onSaved: (updated: Job) => void;
  onConflict: () => void;
}

export function EditJobForm({ job, editableKeys, onCancel, onSaved, onConflict }: Props) {
  const queryClient = useQueryClient();
  const initial = useMemo(() => {
    const out: Record<string, string> = {};
    for (const key of editableKeys) out[key] = formatCell(job[key]);
    return out;
  }, [job, editableKeys]);

  const [values, setValues] = useState<Record<string, string>>(initial);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: () => {
      // Only send fields that actually changed (string-compared).
      const patch: Record<string, unknown> = {};
      for (const key of editableKeys) {
        if (values[key] !== initial[key]) patch[key] = values[key];
      }
      return api.updateJob(job.job_id, patch, job._version);
    },
    onSuccess: (updated) => {
      queryClient.invalidateQueries({ queryKey: ["jobs"] });
      queryClient.invalidateQueries({ queryKey: ["audit", job.job_id] });
      onSaved(updated);
    },
    onError: (err) => {
      if (err instanceof ApiError && err.status === 409) {
        onConflict();
        return;
      }
      setError(err instanceof Error ? err.message : "Update failed");
    },
  });

  const dirty = editableKeys.some((k) => values[k] !== initial[k]);

  return (
    <form
      className="space-y-3"
      onSubmit={(e) => {
        e.preventDefault();
        setError(null);
        setConfirming(true);
      }}
    >
      {editableKeys.map((key) => (
        <label key={key} className="block space-y-1">
          <span className="text-xs font-medium text-slate-500">{key}</span>
          <Input
            value={values[key] ?? ""}
            readOnly={key === "job_id"}
            disabled={key === "job_id"}
            onChange={(e) => setValues((v) => ({ ...v, [key]: e.target.value }))}
          />
        </label>
      ))}

      {error && <p className="text-sm text-red-600">{error}</p>}

      {!confirming ? (
        <div className="flex gap-2">
          <Button type="submit" variant="primary" disabled={!dirty}>
            Save changes
          </Button>
          <Button type="button" variant="ghost" onClick={onCancel}>
            Cancel
          </Button>
        </div>
      ) : (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-3">
          <p className="mb-2 text-sm text-amber-800">
            Write these changes to the live <code>jobs</code> collection?
          </p>
          <div className="flex gap-2">
            <Button
              type="button"
              variant="danger"
              disabled={mutation.isPending}
              onClick={() => mutation.mutate()}
            >
              {mutation.isPending ? "Saving…" : "Confirm write"}
            </Button>
            <Button type="button" variant="ghost" onClick={() => setConfirming(false)}>
              Back
            </Button>
          </div>
        </div>
      )}
    </form>
  );
}
