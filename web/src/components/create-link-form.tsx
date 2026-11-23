"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

export function CreateLinkForm() {
  const [url, setUrl] = useState("");
  const [alias, setAlias] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<string | null>(null);

  const router = useRouter();

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setPending(true);
    setError(null);
    setCreated(null);

    const body: Record<string, string> = { original_url: url };

    if (alias.trim()) {
      body.alias = alias.trim();
    }

    const response = await fetch("/api/links", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });

    const payload = await response.json().catch(() => null);

    setPending(false);

    if (!response.ok) {
      const detail = payload?.detail;

      setError(
        Array.isArray(detail)
          ? (detail[0]?.msg ?? "That link could not be created.")
          : (detail ?? payload?.error?.message ?? "That link could not be created."),
      );
      return;
    }

    setCreated(payload.short_url);
    setUrl("");
    setAlias("");
    router.refresh();
  }

  return (
    <form
      onSubmit={submit}
      style={{
        display: "grid",
        gap: 12,
        padding: 20,
        background: "var(--surface)",
        border: "1px solid var(--border)",
        borderRadius: 16,
      }}
    >
      <label style={{ display: "grid", gap: 6, fontSize: 14 }}>
        <span style={{ color: "var(--text-muted)" }}>Destination</span>
        <input
          type="url"
          required
          value={url}
          onChange={(event) => setUrl(event.target.value)}
          placeholder="https://youtube.com/watch?v=…"
          style={inputStyle}
        />
      </label>

      <label style={{ display: "grid", gap: 6, fontSize: 14 }}>
        <span style={{ color: "var(--text-muted)" }}>
          Custom alias (optional)
        </span>
        <input
          value={alias}
          onChange={(event) => setAlias(event.target.value)}
          placeholder="my-reel"
          style={inputStyle}
        />
      </label>

      {error ? (
        <p role="alert" style={{ color: "var(--danger)", margin: 0, fontSize: 14 }}>
          {error}
        </p>
      ) : null}

      {created ? (
        <p role="status" style={{ color: "var(--success)", margin: 0, fontSize: 14 }}>
          Created: <code>{created}</code>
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
          padding: "12px 20px",
          fontWeight: 600,
          cursor: pending ? "wait" : "pointer",
          opacity: pending ? 0.7 : 1,
        }}
      >
        {pending ? "Creating…" : "Create the link"}
      </button>
    </form>
  );
}

const inputStyle: React.CSSProperties = {
  background: "var(--bg)",
  border: "1px solid var(--border)",
  borderRadius: 10,
  padding: "11px 13px",
  color: "var(--text)",
  fontSize: 15,
};
