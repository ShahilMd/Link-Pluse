"use client";

import { useState } from "react";

import { authClient } from "@/lib/auth-client";

type Mode = "sign-in" | "sign-up" | "forgot";

const COPY = {
  "sign-in": {
    title: "Welcome back",
    subtitle: "Sign in to manage your links and your page.",
    submit: "Sign in",
    switchTo: "sign-up" as const,
    switchLabel: "Need an account? Create one",
  },
  "sign-up": {
    title: "Create your LinkPulse account",
    subtitle: "One account for your short links and your page.",
    submit: "Create account",
    switchTo: "sign-in" as const,
    switchLabel: "Already have an account? Sign in",
  },
  forgot: {
    title: "Reset your password",
    subtitle: "We will email you a link to choose a new password.",
    submit: "Send the link",
    switchTo: "sign-in" as const,
    switchLabel: "Back to sign in",
  },
};

export function AuthForm({ mode }: { mode: Mode }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const copy = COPY[mode];

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setPending(true);
    setError(null);
    setNotice(null);

    try {
      if (mode === "sign-in") {
        const { error } = await authClient.signIn.email({ email, password });

        if (error) {
          setError(error.message ?? "Sign in failed.");
          return;
        }

        window.location.href = "/dashboard";
        return;
      }

      if (mode === "sign-up") {
        const { error } = await authClient.signUp.email({
          email,
          password,
          name: name || email.split("@")[0],
        });

        if (error) {
          setError(error.message ?? "Sign up failed.");
          return;
        }

        setNotice("Check your inbox to confirm your email address.");
        return;
      }

      const { error } = await authClient.requestPasswordReset({
        email,
        redirectTo: `${window.location.origin}/reset-password`,
      });

      if (error) {
        setError(error.message ?? "The reset request failed.");
        return;
      }

      setNotice("If that address has an account, a reset link is on its way.");
    } finally {
      setPending(false);
    }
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
        <h1 className="display" style={{ fontSize: 26, margin: "0 0 6px" }}>
          {copy.title}
        </h1>
        <p style={{ color: "var(--text-muted)", margin: "0 0 20px", fontSize: 14 }}>
          {copy.subtitle}
        </p>

        <form onSubmit={submit} style={{ display: "grid", gap: 14 }}>
          {mode === "sign-up" ? (
            <label style={{ display: "grid", gap: 6, fontSize: 14 }}>
              <span style={{ color: "var(--text-muted)" }}>Name</span>
              <input
                value={name}
                onChange={(event) => setName(event.target.value)}
                autoComplete="name"
                placeholder="Your name"
                style={inputStyle}
              />
            </label>
          ) : null}

          <label style={{ display: "grid", gap: 6, fontSize: 14 }}>
            <span style={{ color: "var(--text-muted)" }}>Email</span>
            <input
              type="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              autoComplete="email"
              placeholder="you@example.com"
              style={inputStyle}
            />
          </label>

          {mode !== "forgot" ? (
            <label style={{ display: "grid", gap: 6, fontSize: 14 }}>
              <span style={{ color: "var(--text-muted)" }}>Password</span>
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                autoComplete={
                  mode === "sign-up" ? "new-password" : "current-password"
                }
                placeholder="At least 8 characters"
                style={inputStyle}
              />
            </label>
          ) : null}

          {error ? (
            <p role="alert" style={{ color: "var(--danger)", margin: 0, fontSize: 14 }}>
              {error}
            </p>
          ) : null}

          {notice ? (
            <p role="status" style={{ color: "var(--success)", margin: 0, fontSize: 14 }}>
              {notice}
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
              fontSize: 15,
              cursor: pending ? "wait" : "pointer",
              opacity: pending ? 0.7 : 1,
            }}
          >
            {pending ? "Working…" : copy.submit}
          </button>
        </form>

        <a
          href={`/${copy.switchTo}`}
          style={{
            display: "inline-block",
            marginTop: 18,
            color: "var(--text-muted)",
            fontSize: 14,
          }}
        >
          {copy.switchLabel}
        </a>
      </div>
    </main>
  );
}

const inputStyle: React.CSSProperties = {
  background: "var(--bg)",
  border: "1px solid var(--border)",
  borderRadius: 10,
  padding: "11px 13px",
  color: "var(--text)",
  fontSize: 15,
  outline: "none",
};
