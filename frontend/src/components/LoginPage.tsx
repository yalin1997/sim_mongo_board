import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, ApiError } from "../lib/api";
import { AUTH_QUERY_KEY } from "../hooks/useAuth";
import { Button, Input } from "./ui/primitives";

function errorMessage(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.code === "rate_limited") {
      return "Too many attempts. Wait a minute and try again.";
    }
    if (err.status === 401) {
      return "Invalid username or password.";
    }
    return err.message;
  }
  return "Could not reach the server. Try again.";
}

export function LoginPage() {
  const queryClient = useQueryClient();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");

  const mutation = useMutation({
    mutationFn: () => api.login(username, password),
    onSuccess: () => {
      // Re-run `me` so App re-renders into the authenticated view.
      queryClient.invalidateQueries({ queryKey: AUTH_QUERY_KEY });
    },
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!username || !password || mutation.isPending) return;
    mutation.mutate();
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-app px-4">
      <form
        onSubmit={handleSubmit}
        className="w-full max-w-sm rounded-xl border border-slate-200 bg-white p-8 shadow-sm"
      >
        <div className="mb-6 text-center">
          <h1 className="font-mono text-lg font-semibold tracking-tight text-slate-900">
            Job Operation Board
          </h1>
          <p className="mt-1 text-sm text-slate-500">Sign in to continue</p>
        </div>

        <div className="space-y-3">
          <label className="block">
            <span className="mb-1 block text-xs font-medium text-slate-600">
              Username
            </span>
            <Input
              type="text"
              autoComplete="username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              autoFocus
            />
          </label>

          <label className="block">
            <span className="mb-1 block text-xs font-medium text-slate-600">
              Password
            </span>
            <Input
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>
        </div>

        {mutation.isError && (
          <p
            role="alert"
            className="mt-3 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
          >
            {errorMessage(mutation.error)}
          </p>
        )}

        <Button
          type="submit"
          variant="primary"
          className="mt-6 w-full"
          disabled={!username || !password || mutation.isPending}
        >
          {mutation.isPending ? "Signing in…" : "Sign in"}
        </Button>
      </form>
    </div>
  );
}
