# LinkPulse Mermaid diagrams

Start with [APPLICATION_FLOWS.md](../APPLICATION_FLOWS.md) or open [index.html](index.html) in a browser. Follow [BACKEND_DEVELOPMENT_ORDER.md](../BACKEND_DEVELOPMENT_ORDER.md) while implementing.

## Files and status

| Source | Purpose |
| --- | --- |
| `00-current-code-flow.mmd` | Inspected backend baseline, not runtime verification |
| `01-application-flow.mmd` | Planned complete creator/visitor journey |
| `02-feature-map.mmd` | All FR-01–17 plus deferred features |
| `03-backend-runtime.mmd` | Proposed components, shared state and operations |
| `04-redirect-sequence.mmd` | Planned success, lookup failure and event-write failure behavior |
| `05-account-and-ownership.mmd` | Planned public signup, session and ownership checks |
| `06-data-model.mmd` | Existing and planned data concepts; not a migration specification |
| `07-backend-development-order.mmd` | B01–B24 with gates G1–G6 |

Each source has an SVG preview. `live-editor-links.json` stores Mermaid Live editor URLs containing encoded copies of each source. `index.html` is a local gallery with diagram selection, zoom and editor links; it makes no network requests until an external editor link is opened. Fonts may depend on browser rendering; no customer data or credentials belong in these files.

## Editing and verification

1. Edit the `.mmd` source locally, or use its Mermaid Live link and copy the edited source back into the matching `.mmd` file.
2. Check the meaning against the PRD and actual code; parser success proves syntax, not implementation correctness.
3. Regenerate its SVG using a Mermaid-compatible renderer. This set was rendered successfully with `@mermaid-js/mermaid-cli` 12.0.0. Example after installing a compatible CLI and its browser runtime:

   ```bash
   mmdc -i docs/diagrams/01-application-flow.mmd -o docs/diagrams/01-application-flow.svg -b white --size 1800
   ```

4. Regenerate editor links and the gallery from revised source, or create a fresh share/edit URL in Mermaid Live and update the matching links. Encoded links are snapshots, not live synchronization with Git.
5. Review the diagram and related roadmap/architecture/development guide together. Preserve current-versus-planned labels and update the baseline date when code is reviewed again.

## Integration

Codex server name: `mermaid`. Official endpoint: `https://mcp.mermaid.ai/mcp`. Registration and OAuth login completed during this task. Newly configured MCP tools may need a new Codex turn/session to appear; these previews were rendered locally, not through an MCP tool invocation.

References: [Mermaid MCP setup](https://mermaid.ai/docs/ai/mcp-server), [Mermaid Live](https://mermaid.live/), [Mermaid CLI](https://github.com/mermaid-js/mermaid-cli).
