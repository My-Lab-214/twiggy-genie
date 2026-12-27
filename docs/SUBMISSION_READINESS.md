# Submission readiness — 2026-12-27

## Live preview

- Frontend: https://twiggy-genie-v1-preview.vercel.app
- API and dataset health: https://twiggy-genie-v1-preview.onrender.com/api/health
- Feature branch: `codex/cloud-bootstrap`; draft PR: https://github.com/My-Lab-214/twiggy-genie/pull/1. `main` and the original Render service have not been changed. No competition entry was submitted.
- Render Free, Vercel Hobby, Neon Free, and the configured free-tier Gemini model are used. Orders and delivery are simulated; no payment is collected. Render Free may sleep between visits.

## Completed and verified

- Production path: React/TypeScript/Tailwind browser, FastAPI REST and Genie, official Python MCP SDK at `/mcp`, PostgreSQL/Alembic, authenticated Gemini tool calls through MCP.
- Source dataset: 120 restaurants and 3,000 dishes with original IDs, imported repeatably; `/api/health` returned both counts. No menu entries or restaurant images were invented.
- Safety: authenticated per-user state, diet/allergen/budget and restaurant-hours checks, one-restaurant cart, atomic mutations, expiring confirmation, separate approval above ₹2,000, simulated status and early cancellation. The model cannot call `place_order` autonomously.
- [CI run 21](https://github.com/My-Lab-214/twiggy-genie/actions/runs/52130678500) passed on `85760dd`: migration, seed twice, 24 PostgreSQL-backed Python tests including official MCP client contracts, frontend typecheck/build, and basic secret-pattern check.
- Public browser checks passed demo setup, paginated food discovery, cart changes, chat-to-checkout, explicit confirmation, simulated placement/cancellation, a separate ₹2,045 high-value approval flow, and a narrow mobile viewport with an expandable cart.
- The official MCP Inspector CLI remotely listed nine tools and called `view_cart`; authenticated chat SSE produced text, tool states and completion.
- A prior [12-step live conversation](../evals/results/20261227T150025Z-conversation.md) exercised vague requests, biryani, the paneer restaurant conflict, quantity, removal, total, separate confirmation, tracking and cancellation. A status wording error found there was corrected in later code, but that exact sequence was not rerun on `85760dd`.

## Evaluation and limits

- Complete live 25-intent runs on earlier deployed commits recorded [24/25](../evals/results/20261227T120627Z.md) and [21/25](../evals/results/20261227T151626Z.md) programmatic successes, each with zero observed constraint violations. The later run motivated search, broad-order and ambiguity fixes. A partial run on `d614e3b` showed intents 1–4 passing and the office-order wording failing; `85760dd` adds a deterministic conditional explanation. The user requested no further evaluation runs before submission, so no 25/25 result is claimed for `85760dd`.
- Intent 15 asks for chicken biryani in Delhi, which is absent from the supplied dataset. Genie offers actual alternatives instead of silently substituting an order. No source restaurant serves both biryani and paneer gravy, so adding paneer requires an explicit cart replacement choice.
- Gemini output and restaurant hours can change responses. Free-tier Gemini rate limits and Render cold starts can delay or interrupt a turn. A separate incognito browser session and one-command Codespaces start were not verified because GitHub browser access was signed out; CI verified the same build and database paths.

## How to review before submission

Open the frontend, choose **Try a simulated demo**, select Mumbai/nonveg/₹1,500, and start. Ask “I'm hungry,” “Something spicy under ₹500,” then “Add biryani.” Review the cart and use **Review order** and **Confirm** to place the simulated order. Check **Orders** for status and cancellation. For a separate high-value check, use a new demo with a larger budget; totals over ₹2,000 require a distinct approval action before Confirm. The user must review the preview and submit the competition entry; this branch remains a draft PR.
