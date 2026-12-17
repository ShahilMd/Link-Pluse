# LinkPulse frontend acceptance test plan for TestSprite

**Target** [Deployed LinkPulse](https://linkpulse.workxshahil.in)

**Scope** Browser-facing features currently implemented across public pages, identity, Smart Links, Campaigns, Bio Pages, and Analytics.

**Run order** Smoke cases first, then feature cases, then lifecycle cleanup and manual device checks.

## Instructions for the test runner

- Run each case ID as a separate scenario. Use desktop Chromium first. Repeat the smoke and public Bio cases in a mobile viewport and on Safari or WebKit when available.
- Use two dedicated test creators, A and B, in separate browser contexts and a third signed-out visitor context. Supply test inboxes or authenticated sessions through the runner's secure setup. Use a unique lowercase run ID such as `qa7k3m`. Use `qa_<run>` for the Bio handle and unique aliases of 3–12 lowercase letters, digits, or hyphens.
- Use benign destinations such as `https://example.com/`, `https://example.org/`, and a public YouTube video supplied for manual device testing. Keep mutations limited to resources created for this run. Record resource names for cleanup.
- When email inbox access, Google sign-in, real devices, a paid test fixture, or fault simulation is unavailable, mark the specific case **Blocked** or **Manual** with the reason. A successful sign-in with a pre-authenticated session does not verify email delivery.
- Judge the visible UI and persisted state after refresh. Optional network evidence may include the request path, status, redirect target, and sanitized response fields. Redact tokens, cookies, sign-in URLs, email addresses, and other creators' data.
- Report each case as **Pass / Fail / Blocked / Manual / Not run**, with steps, expected versus actual, browser/viewport, and a screenshot or recording for failures. Capture timings for idle-start problems. Treat private data across accounts, silent loss of saved changes, localhost share URLs, and broken public redirects as release-blocking failures.

## Smoke suite

| ID | Steps | Expected |
| --- | --- | --- |
| S01 | Open the landing page signed out. Follow sign-in and signup links. Use keyboard navigation and open the FAQ where available. Reload a direct login or signup URL. | Pages load with usable controls and visible focus. Direct routes survive refresh and navigate to the intended screens. |
| S02 | Sign in as A using a configured method. Open the dashboard and visit Overview, Smart Links, Campaigns, Bio, Analytics, and Settings. Reload a dashboard route. | A's dashboard loads, active navigation matches the page, and refresh restores the route and session. |
| S03 | Create a Smart Link to `https://example.com/`. Copy its URL, refresh the list, and open the copied URL in the visitor context. | The same link persists and shares as `https://linkpulse.workxshahil.in/<code>`. The visitor reaches the destination. The URL contains neither localhost nor a development port. Repeat the origin check on a pre-existing A test link if available. |
| S04 | As A, claim a unique Bio handle, add one link block, save as draft, then publish. Open `/@<handle>` signed out. | Draft stays private. Publish makes the correct page publicly reachable over HTTPS and the block opens the expected destination. |
| S05 | As A, make controlled visitor activity on S03/S04 and refresh Overview and Analytics. Sign out and reload the dashboard. | Live reports show recorded activity in the selected date range. Private content clears after sign-out. |

## Identity and private boundaries

| ID | Steps | Expected |
| --- | --- | --- |
| A01 | Request a magic link for a dedicated test inbox if enabled. Complete it, then try reusing the same link in a signed-out context. | The first valid link signs in to the intended account. The consumed link cannot establish a new session. Verify delivery separately from the browser flow. |
| A02 | Use an invalid email. If an expired test link is available, open it and request a replacement. | Invalid input gives a clear error. An expired link cannot sign in. The creator has a way to request a new link. |
| A03 | Complete Google sign-in with a dedicated account if offered. Cancel a separate attempt. | Success returns to LinkPulse under the intended account. Cancellation leaves a usable sign-in page without a looping redirect. |
| A04 | Sign in as A and B in isolated contexts. Give A a uniquely named link, campaign, and Bio draft. Search for them from B. Sign out A, sign in as B in the same window, and use Back/refresh. | B never sees A's private resources, cached totals, or draft. Publicly published visitor pages remain available in guest mode. |
| A05 | Open Settings. Verify the displayed account/plan, try the settings controls exposed by the build, and sign out. | Account data matches the current session. Tab-local preferences are exercised within that tab. Sign-out prevents private reads after refresh. |

## Smart Links

| ID | Steps | Expected |
| --- | --- | --- |
| L01 | Create one link with a generated code and one with a valid custom alias. Try an invalid URL, invalid alias, and a duplicate of your test alias. | Valid links persist with unique codes. Invalid inputs and duplicates show actionable errors, preserve editable input, and create no duplicate row. |
| L02 | Edit destination, title, routing toggle, and any displayed social-preview fields. Refresh and reopen the edit form. | Edits persist, original code remains stable, and the same copied link uses the updated destination. Existing campaign membership stays intact. |
| L03 | Search by title, URL, and code. Switch available status, routing, and sort controls. Exercise continuation using pre-seeded test inventory if needed. | Results match the selected controls. Loading more adds unique rows, with no stale rows from the previous search. Canceling an edit leaves stored values intact. |
| L04 | On a disposable link, deactivate, try the old URL as a visitor, reactivate, and try again. Cancel deletion once, then confirm it during cleanup. | Disabled/deleted URLs show unavailable behavior. Reactivation restores the same URL. Confirmed deletion removes the test link from the active inventory. |
| L05 | Create a link from Quick Create wherever exposed. Try clipboard copy and direct opening. | Quick Create returns the public URL, refreshes relevant views, and creates one row. For clipboard permission failure, record browser permission state separately. |

## Campaigns

| ID | Steps | Expected |
| --- | --- | --- |
| C01 | Create a campaign with two test links selected. Refresh, then rename it and add/remove test links in one save. | The name and membership persist together. Search and pagination within the link selector retain selections. |
| C02 | Move an A test link from one campaign to another. Cancel one campaign deletion, then delete a disposable campaign with assigned links. | The link belongs to one campaign. Deleting the campaign ungroups the links and they still redirect. |
| C03 | Attempt a duplicate campaign name while selecting a different set of test links. Refresh both the campaign and link views. | A conflict is visible, and neither the name nor any proposed membership change is committed. |

## Bio editor and public page

| ID | Steps | Expected |
| --- | --- | --- |
| B01 | Try invalid and taken handles using test fixtures. Claim a unique handle and edit display name, Bio, avatar URL, socials, and SEO fields where exposed. Save and refresh. | Availability feedback is clear. Only a valid claim persists. Profile fields survive refresh and display in the intended surface. |
| B02 | Add each supported block: link, Smart Link reference, header, text, image, video embed, social icons, and divider. Edit, hide, reorder, and remove selected blocks. Open the Smart Link picker, search, select, and page when data is available. | All supported types persist with correct content and order. Invalid or incomplete blocks cannot publish. The public page shows visible blocks only, and selected Smart Link references retain their target. |
| B03 | Switch between desktop and phone previews. Change an available theme and publish. Compare preview with the guest page. If using a free account, try a plan-gated preset only where the UI exposes it. | The saved preset, ordering, visible content, and link targets agree. Restricted actions are clearly labeled. Preview activity does not increment visitor counts. |
| B04 | Open the same editor in two authenticated tabs. Save a change in tab one. Make a conflicting save from tab two without refreshing. | Tab two reports a conflict, keeps its local edits, and offers a reload. The server keeps tab one's committed document. |
| B05 | Trigger a form validation error while changing multiple parts of a previously saved draft. Refresh from another tab after the failed save. | The previous profile, blocks, order and publication state remain intact. No partially published changes appear. |
| B06 | Visit `/@<handle>` and `/u/<handle>` signed out. Check a nonexistent handle, metadata if tooling supports it, and mobile layout. Unpublish the test Bio and revisit. | Both supported public routes reach the published Bio. Unknown and unpublished handles are unavailable. Page title/description match saved SEO where set. Video uses its public interaction, and no editor controls appear. |
| B07 | On a published test Bio with a Smart Link reference, deactivate the referenced link and reload after any public cache expires. Reactivate and check again. | The unavailable target disappears from the public Bio and returns after reactivation. |

## Analytics and user experience

| ID | Steps | Expected |
| --- | --- | --- |
| R01 | With example mode off, test Overview, All Smart Links, one Smart Link, All Campaigns, one campaign, and Bio. Switch 7/30/90-day ranges and any displayed bot toggle. | Labels and charts/tables match the selected scope. Filter changes never display a previous entity under the new selection. Dates follow Asia/Kolkata and empty series do not look like load failures. |
| R02 | On fresh test resources, record the baseline. As a visitor, open one test link and open a test Bio then click one block. Refresh the matching live reports. | Confirm recorded activity in the appropriate report. Bio views, Bio block clicks, and Smart Link clicks stay distinct. Automated previews, crawler classification, caching, or additional visitor requests can affect totals. Log observed requests before asserting exact deltas. |
| R03 | Inspect chart and daily table totals, traffic categories, Bio per-block counts, and campaign member pagination where fixtures exist. Move a test link between campaigns and reopen the reports. | The daily table agrees with the report total. Member pagination leaves the report total unchanged. Campaign history follows current membership and is labeled. Routing attempts or estimates are not presented as verified opens. |
| R04 | Switch example data on and off where available, and confirm any example-only CSV is labeled. Rapidly switch report filters or navigate away and back. | Example data is clearly identified and never appears as a live account result. Live filters settle on the final selection. |
| U01 | Repeat core flows using keyboard only and at a narrow mobile width. Open and close dialogs and dropdowns, check focus return, read errors, and inspect the analytics table without using the chart. | No blocked controls or page-wide horizontal scrolling. Dialogs are dismissible, focus remains visible, and errors and key values are available as text. |
| U02 | If supported by the runner, simulate offline or failed requests on a test workflow and restore connectivity. On the idle deployment, measure the first public tap and subsequent warm tap separately. | Loading, empty, and error states are distinguishable. Retry recovers where offered. Failed writes give clear feedback without duplicate resources. Record cold and warm timings separately. |

## Manual device checks and cleanup

- **D01** On real Android and iPhone, tap a test Smart Link to an enabled YouTube destination from the target in-app browser. Record app, OS and browser versions, whether the native app opens, any prompt or interstitial, and whether the browser fallback reaches the intended content. Try app installed and unavailable when feasible. Browser emulation alone cannot pass this case.
- **D02** Share a disposable link in a private test conversation and check the preview where supported. Verify title and description with the preview cache in mind.
- **Cleanup** After evidence capture, remove or deactivate only this run's links, remove only its campaigns, and unpublish only its Bio. Leave test accounts available for repeat runs unless the owner has provided a separate cleanup process.
- **Outside this frontend acceptance suite** Live CSV export, billing, persisted account preferences, account deletion/export, QR codes, custom domains, and paid override editing are excluded unless the target build visibly ships them. Server retention, load limits, and backup restore require separate backend or operational verification.

Repository references: [Implementation plan](IMPLEMENTATION_PLAN_V2.md), [PRD launch checklist](PRD.md#14-public-launch-checklist), and [Testing strategy](TESTING.md).
