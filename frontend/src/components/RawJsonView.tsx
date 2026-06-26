// Pretty-printed, read-only JSON panel.
export function RawJsonView({ data }: { data: unknown }) {
  return (
    <pre className="max-h-[60vh] overflow-auto rounded-lg bg-slate-950 p-4 text-xs leading-relaxed text-slate-300">
      {JSON.stringify(data, null, 2)}
    </pre>
  );
}
