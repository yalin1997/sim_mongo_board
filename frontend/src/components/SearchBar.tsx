import { useEffect, useRef, useState } from "react";
import { Select } from "./ui/primitives";

interface Props {
  q: string;
  field: string;
  fields: string[];
  mode: "text" | "json";
  jsonFilter: string;
  onChange: (patch: { q?: string; field?: string; mode?: "text" | "json"; jsonFilter?: string }) => void;
}

export function SearchBar({ q, field, fields, mode, jsonFilter, onChange }: Props) {
  const [text, setText] = useState(q);
  const [jsonText, setJsonText] = useState(jsonFilter);
  const [jsonError, setJsonError] = useState<string | null>(null);
  const textTimer = useRef<number | null>(null);
  const jsonTimer = useRef<number | null>(null);

  // Keep local text input in sync if URL/state changes externally.
  useEffect(() => { setText(q); }, [q]);
  useEffect(() => { setJsonText(jsonFilter); }, [jsonFilter]);

  // Debounce text search
  useEffect(() => {
    if (textTimer.current) window.clearTimeout(textTimer.current);
    textTimer.current = window.setTimeout(() => {
      if (text !== q) onChange({ q: text });
    }, 300);
    return () => { if (textTimer.current) window.clearTimeout(textTimer.current); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [text]);

  // Debounce JSON filter with inline validation
  useEffect(() => {
    if (jsonTimer.current) window.clearTimeout(jsonTimer.current);
    jsonTimer.current = window.setTimeout(() => {
      if (jsonText.trim() === "") {
        setJsonError(null);
        if (jsonText !== jsonFilter) onChange({ jsonFilter: jsonText });
        return;
      }
      try {
        JSON.parse(jsonText);
        setJsonError(null);
        if (jsonText !== jsonFilter) onChange({ jsonFilter: jsonText });
      } catch (e) {
        setJsonError(e instanceof Error ? e.message : "Invalid JSON");
      }
    }, 300);
    return () => { if (jsonTimer.current) window.clearTimeout(jsonTimer.current); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [jsonText]);

  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex gap-2 items-start">
        {/* Mode tabs */}
        <div className="flex shrink-0 rounded-md border border-slate-200 bg-slate-50 p-0.5 gap-0.5">
          <button
            type="button"
            onClick={() => { if (mode !== "text") onChange({ mode: "text" }); }}
            className={`rounded px-2.5 py-1 text-xs font-medium transition-colors ${
              mode === "text"
                ? "bg-white text-slate-900 shadow-sm"
                : "text-slate-500 hover:text-slate-700"
            }`}
          >
            Text
          </button>
          <button
            type="button"
            onClick={() => { if (mode !== "json") onChange({ mode: "json" }); }}
            className={`rounded px-2.5 py-1 text-xs font-medium transition-colors ${
              mode === "json"
                ? "bg-white text-slate-900 shadow-sm"
                : "text-slate-500 hover:text-slate-700"
            }`}
          >
            Filter
          </button>
        </div>

        {mode === "text" ? (
          <>
            <div className="relative flex-1">
              <svg
                className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400"
                xmlns="http://www.w3.org/2000/svg"
                viewBox="0 0 20 20"
                fill="currentColor"
                aria-hidden="true"
              >
                <path
                  fillRule="evenodd"
                  d="M9 3.5a5.5 5.5 0 100 11 5.5 5.5 0 000-11zM2 9a7 7 0 1112.452 4.391l3.328 3.329a.75.75 0 11-1.06 1.06l-3.329-3.328A7 7 0 012 9z"
                  clipRule="evenodd"
                />
              </svg>
              <input
                className="h-9 w-full rounded-md border border-slate-200 bg-white py-0 pl-8 pr-3 text-sm text-slate-900 placeholder:text-slate-400 outline-none transition-shadow focus:border-blue-400 focus:ring-2 focus:ring-blue-300/40"
                placeholder="Search jobs…"
                value={text}
                onChange={(e) => setText(e.target.value)}
                aria-label="Search jobs"
              />
            </div>
            <Select
              value={field}
              onChange={(e) => onChange({ field: e.target.value })}
              aria-label="Search field"
            >
              <option value="all">All fields</option>
              {fields.map((f) => (
                <option key={f} value={f}>
                  {f}
                </option>
              ))}
            </Select>
          </>
        ) : (
          <div className="flex-1">
            <textarea
              className={`h-9 w-full rounded-md border bg-white px-3 py-2 font-mono text-xs text-slate-900 placeholder:text-slate-400 outline-none transition-shadow focus:ring-2 focus:ring-blue-300/40 resize-none overflow-hidden leading-tight ${
                jsonError
                  ? "border-red-400 focus:border-red-400"
                  : "border-slate-200 focus:border-blue-400"
              }`}
              placeholder='{ "status": "active", "region": "us" }'
              value={jsonText}
              onChange={(e) => setJsonText(e.target.value)}
              aria-label="JSON filter"
              spellCheck={false}
            />
          </div>
        )}
      </div>
      {mode === "json" && jsonError && (
        <p className="text-xs text-red-600 pl-1">{jsonError}</p>
      )}
    </div>
  );
}
