import Link from "next/link";
import { redirect } from "next/navigation";

import { CreateLinkForm } from "@/components/create-link-form";
import { apiFetch, getApiToken, type LinkPage } from "@/lib/api";

export default async function DashboardPage() {
  const token = await getApiToken();

  if (!token) {
    redirect("/login");
  }

  let links: LinkPage = { items: [], next_cursor: null };
  let failure: string | null = null;

  try {
    links = await apiFetch<LinkPage>("/api/v1/links");
  } catch (error) {
    failure = error instanceof Error ? error.message : "The links could not be loaded.";
  }

  return (
    <main style={{ maxWidth: 960, margin: "0 auto", padding: "40px 24px" }}>
      <header
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          marginBottom: 28,
        }}
      >
        <h1 className="display" style={{ fontSize: 28, margin: 0 }}>
          Your links
        </h1>
        <Link href="/" style={{ color: "var(--text-muted)", fontSize: 14 }}>
          Back to the home page
        </Link>
      </header>

      <CreateLinkForm />

      <section style={{ marginTop: 32, display: "grid", gap: 12 }}>
        <h2 style={{ fontSize: 16, margin: 0, color: "var(--text-muted)" }}>
          {links.items.length} link{links.items.length === 1 ? "" : "s"}
        </h2>

        {failure ? (
          <p role="alert" style={{ color: "var(--danger)" }}>
            {failure}
          </p>
        ) : null}

        {links.items.length === 0 && !failure ? (
          <p style={{ color: "var(--text-muted)" }}>
            Nothing here yet. Create your first link above.
          </p>
        ) : null}

        {links.items.map((link) => (
          <article
            key={link.id}
            style={{
              display: "flex",
              justifyContent: "space-between",
              gap: 16,
              alignItems: "center",
              padding: "16px 18px",
              background: "var(--surface)",
              border: "1px solid var(--border)",
              borderRadius: 14,
            }}
          >
            <div style={{ minWidth: 0 }}>
              <a
                href={link.short_url}
                style={{ color: "var(--primary)", fontWeight: 600 }}
              >
                {link.short_url}
              </a>
              <p
                style={{
                  margin: "4px 0 0",
                  color: "var(--text-muted)",
                  fontSize: 13,
                  overflow: "hidden",
                  textOverflow: "ellipsis",
                  whiteSpace: "nowrap",
                }}
              >
                {link.original_url}
              </p>
            </div>

            <span
              style={{
                flexShrink: 0,
                fontSize: 12,
                color: link.deep_link_enabled ? "var(--success)" : "var(--text-muted)",
                border: "1px solid var(--border)",
                borderRadius: 999,
                padding: "5px 11px",
              }}
            >
              {link.deep_link_enabled ? "Opens in app" : "Web only"}
            </span>
          </article>
        ))}
      </section>
    </main>
  );
}
