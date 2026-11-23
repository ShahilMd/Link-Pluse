"use client";

import { useEffect, useState } from "react";

import { authClient } from "@/lib/auth-client";

export default function VerifyEmailPage() {
  const [state, setState] = useState<"working" | "done" | "failed">("working");

  useEffect(() => {
    const token = new URLSearchParams(window.location.search).get("token");

    if (!token) {
      setState("failed");
      return;
    }

    void authClient.verifyEmail(
      { query: { token } },
      {
        onSuccess: () => {
          setState("done");
          window.setTimeout(() => {
            window.location.href = "/dashboard";
          }, 1500);
        },
        onError: () => setState("failed"),
      },
    );
  }, []);

  return (
    <main
      style={{
        minHeight: "100vh",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 24,
        textAlign: "center",
      }}
    >
      <div>
        <h1 className="display" style={{ fontSize: 24, marginBottom: 8 }}>
          {state === "working"
            ? "Confirming your email address…"
            : state === "done"
              ? "Your email address is confirmed"
              : "That link did not work"}
        </h1>
        <p style={{ color: "var(--text-muted)" }}>
          {state === "failed"
            ? "Request a new verification email from the sign in page."
            : "Taking you to your dashboard."}
        </p>
      </div>
    </main>
  );
}
