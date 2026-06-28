import { useState } from "react";
import { useAuth } from "./hooks/useAuth";
import { useSchema } from "./hooks/useSchema";
import { useJobs } from "./hooks/useJobs";
import { useUrlState } from "./hooks/useUrlState";
import { LoginPage } from "./components/LoginPage";
import { SearchBar } from "./components/SearchBar";
import { JobTable } from "./components/JobTable";
import { JobDetailDrawer } from "./components/JobDetailDrawer";
import type { Job } from "./lib/types";

function FullScreenSpinner() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-app">
      <span
        className="h-6 w-6 animate-spin rounded-full border-2 border-slate-300 border-t-blue-500"
        aria-label="Loading"
      />
    </div>
  );
}

function DbStatusDot({ status }: { status: "loading" | "ok" | "error" }) {
  if (status === "loading") {
    return <span className="inline-block h-2 w-2 rounded-full bg-blue-400 animate-pulse" aria-label="Connecting" />;
  }
  if (status === "error") {
    return <span className="inline-block h-2 w-2 rounded-full bg-red-500" aria-label="Connection error" />;
  }
  return <span className="inline-block h-2 w-2 rounded-full bg-emerald-500" aria-label="Connected" />;
}

export default function App() {
  const { isAuthenticated, isLoading } = useAuth();

  // Resolve the session before mounting the board so its data hooks
  // (useSchema/useJobs) never fire while unauthenticated.
  if (isLoading) return <FullScreenSpinner />;
  if (!isAuthenticated) return <LoginPage />;
  return <Board />;
}

function Board() {
  const { state, update } = useUrlState();
  const schemaQuery = useSchema();
  const jobsQuery = useJobs(state);
  const [selected, setSelected] = useState<Job | null>(null);

  const schema = schemaQuery.data?.keys ?? [];
  const data = jobsQuery.data;

  const dbStatus = schemaQuery.isError ? "error" : schemaQuery.isSuccess ? "ok" : "loading";

  return (
    <div className="min-h-screen bg-app">
      <header className="sticky top-0 z-10 border-b border-slate-200 bg-white/90 backdrop-blur-sm">
        <div className="h-[3px] bg-gradient-to-r from-blue-500 to-blue-400" />
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4 gap-6">
          <div className="flex shrink-0 items-center gap-2">
            <h1 className="text-base font-semibold tracking-tight font-mono text-slate-900">
              Job Operation Board
            </h1>
            <DbStatusDot status={dbStatus} />
          </div>
          <div className="w-full max-w-md">
            <SearchBar
              q={state.q}
              field={state.field}
              fields={schema}
              mode={state.mode}
              jsonFilter={state.jsonFilter}
              onChange={(patch) => update(patch)}
            />
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-6 py-5">
        {schemaQuery.isError ? (
          <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
            Could not load the schema. Is the backend reachable?
          </div>
        ) : (
          <JobTable
            columns={schema.length ? schema : ["job_id"]}
            jobs={data?.items ?? []}
            total={data?.total ?? 0}
            estimated={data?.estimated ?? false}
            page={state.page}
            pageSize={state.pageSize}
            isLoading={jobsQuery.isLoading || schemaQuery.isLoading}
            isError={jobsQuery.isError}
            error={jobsQuery.error instanceof Error ? jobsQuery.error.message : undefined}
            onRetry={() => jobsQuery.refetch()}
            onSelect={setSelected}
            onPageChange={(page) => update({ page })}
            onPageSizeChange={(pageSize) => update({ pageSize })}
          />
        )}
      </main>

      {selected && (
        <JobDetailDrawer
          job={selected}
          schema={schema}
          readOnly={false}
          onClose={() => setSelected(null)}
          onUpdated={(updated) => setSelected(updated)}
        />
      )}
    </div>
  );
}
