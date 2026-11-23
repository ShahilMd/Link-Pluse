"use client";

import { useState } from "react";

import { authClient } from "@/lib/auth-client";

export default function ResetPasswordPage() {
  const [password, setPassword] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();

    const token = new URLSearchParams(window.location.search).get("token");

    if (!token) {
      setError("This reset link is missing its token.");
      return;
    }

    setPending(true);
    setError(null);

    const { error } = await authClient.resetPassword({ newPassword: password, token });

    setPending(false);

    if (error) {
      setError(error.message ?? "The password could not be changed.");
      return;
    }

    setDone(true);
  }

  return (
    <main
      style={{
        minHeight: "100vh",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 24,
      }}
    >
      <div
        style={{
          width: "100%",
          maxWidth: 400,
          background: "var(--surface)",
          border: "1px solid var(--border)",
          borderRadius: 20,
          padding: 28,
        }}
      >
        <h1 className="display" style={{ fontSize: 24, margin: "0 0 6px" }}>
          Choose a new password
        </h1>

        {done ? (
          <p style={{ color: "var(--success)" }}>
            Your password is changed. You can sign in now.
          </p>
        ) : (
          <form onSubmit={submit} style={{ display: "grid", gap: 14 }}>
            <input
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="At least 8 characters"
              style={{
                background: "var(--bg)",
                border: "1px solid var(--border)",
                borderRadius: 10,
                padding: "11px 13px",
                color: "var(--text)",
                fontSize: 15,
              }}
            />

            {error ? (
              <p role="alert" style={{ color: "var(--danger)", margin: 0, fontSize: 14 }}>
                {error}
              </p>
            ) : null}

            <button
              type="submit"
              disabled={pending}
              style={{
                background: "var(--primary)",
                color: "var(--primary-text)",
                border: 0,
                borderRadius: 999,
                padding: "13px 20px",
                fontWeight: 600,
                cursor: pending ? "wait" : "pointer",
              }}
            >
              {pending ? "Saving…" : "Change my password"}
            </button>
          </form>
        )}
      </div>
    </main>
  );
}
