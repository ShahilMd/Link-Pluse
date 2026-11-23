export default function LandingPage() {
  return (
    <main
      style={{
        minHeight: "100vh",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        gap: 24,
        padding: 24,
        textAlign: "center",
      }}
    >
      <p
        style={{
          color: "var(--primary)",
          fontWeight: 600,
          letterSpacing: "0.08em",
          textTransform: "uppercase",
          fontSize: 13,
        }}
      >
        LinkPulse
      </p>

      <h1
        className="display"
        style={{ fontSize: 42, lineHeight: 1.1, margin: 0, maxWidth: 720 }}
      >
        Links that open the app. One page for everything.
      </h1>

      <p
        style={{
          color: "var(--text-muted)",
          fontSize: 18,
          maxWidth: 560,
          margin: 0,
          lineHeight: 1.6,
        }}
      >
        A shared link should open the app, not a logged-out browser window.
        LinkPulse routes every tap into the right app, gives you one themed
        page for all your links, and shows you where the traffic came from.
      </p>

      <div style={{ display: "flex", gap: 12, flexWrap: "wrap", justifyContent: "center" }}>
        <a
          href="/signup"
          style={{
            background: "var(--primary)",
            color: "var(--primary-text)",
            padding: "12px 24px",
            borderRadius: 999,
            fontWeight: 600,
            textDecoration: "none",
          }}
        >
          Create your page
        </a>
        <a
          href="/login"
          style={{
            border: "1px solid var(--border)",
            color: "var(--text)",
            padding: "12px 24px",
            borderRadius: 999,
            fontWeight: 600,
            textDecoration: "none",
          }}
        >
          Sign in
        </a>
      </div>
    </main>
  );
}
