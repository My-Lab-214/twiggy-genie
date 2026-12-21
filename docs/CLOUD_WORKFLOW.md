# Browser-first cloud workflow

This repository is the source of truth. A Codespace supplies Python, Node, and the terminal in the browser. Nothing needs to be installed on the personal laptop. The current baseline is the tested Node prototype. Python/FastAPI, official MCP SDK, PostgreSQL, React and live AI evaluation are still migration work; the cloud bootstrap does not mark them complete.

## 1. Connect Codex to GitHub

In Codex, connect the GitHub integration and authorize the `My-Lab-214` account and this repository. Open [twiggy-genie](https://github.com/My-Lab-214/twiggy-genie) in GitHub to inspect source, commits, issues and pull requests. For code changes, ask Codex to work on a feature branch and draft pull request. Keep `main` for reviewed changes.

## 2. Open Codespaces

On the repository page, select **Code → Codespaces → Create codespace** on the branch you want to work on. Codespaces reads `.devcontainer/devcontainer.json`, installs Python 3.13 and Node 24 inside the cloud container, and runs `.devcontainer/setup.sh`. In the browser editor, use **Terminal → New Terminal**. If you change `devcontainer.json`, select **Codespaces: Rebuild Container** from the command palette.

## 3. Configure development secrets

Open [Codespaces secrets settings](https://github.com/settings/codespaces). Add `JWT_SECRET` with a random value of at least 32 characters; select the `twiggy-genie` repository. Add `GEMINI_API_KEY` only if you have a free-tier Gemini API key. Add `DATABASE_URL` after creating Neon. Restart the Codespace after changing secrets. Keep production values separate in Render. Never put secrets in `.env.example`, commits, issue comments, or chat.

`VITE_API_BASE_URL` is a public frontend build value, not a secret. In a Codespace, leave it unset so Vite proxies to the local API. In Vercel, set it to the deployed Render HTTPS origin. If frontend and backend are on different origins, set `FRONTEND_ORIGIN` in Render to the exact Vercel production URL.

## 4. Connect Neon

Create a **Free** project in the [Neon console](https://console.neon.tech/). In the project dashboard, use **Connect** to copy its Postgres connection string. Store it as `DATABASE_URL` in Codespaces and Render secrets. The planned SQLAlchemy backend uses the `postgresql+psycopg://` URL form. Run migrations and the idempotent seed command from the Codespace after the Python backend is implemented. Do not expose the database URL in Vercel or any `VITE_` variable.

## 5. Start a development preview

In the Codespaces terminal, run:

```bash
./scripts/dev.sh
```

Open the **Ports** tab and select the forwarded port **5173 → Open in Browser**. Port 3000 is the current Node API and MCP backend. Port 8000 is reserved for the FastAPI replacement. The launcher switches to FastAPI when `backend/app/main.py` is present. Codespaces preview URLs are temporary and stop when the Codespace stops. Use the Render and Vercel deployments for the stable public application.

## 6. Deploy backend to Render

This is a later phase after the Python backend, migrations, MCP client tests, and CI are passing. In [Render](https://dashboard.render.com/), select **New → Web Service → Connect GitHub → twiggy-genie**. Use the Free plan and the Python runtime. Use a build command that installs `backend/requirements.txt`, and a start command running the FastAPI ASGI app on `$PORT`. Set `DATABASE_URL`, `JWT_SECRET`, `GEMINI_API_KEY`, and `FRONTEND_ORIGIN` as Render environment variables. Verify `/api/health`, `/api/eval/token`, and `/mcp` at the Render URL before enabling automatic production deploys. Configure Render auto-deploy to wait for CI checks, where available. Do not point Render at the current SQLite baseline: its local data would be lost on idle spin-down or redeploy.

## 7. Deploy frontend to Vercel

After a successful frontend build and live backend check, in [Vercel](https://vercel.com/new) import the GitHub repository. Set **Root Directory** to `frontend`, framework to Vite, build command `npm run build`, output directory `dist`. Set `VITE_API_BASE_URL` to the Render HTTPS origin for Production and to a suitable preview backend for Preview. Vercel's Git integration creates preview deployments for branches and a stable production URL for `main`. Test the deployment in a private browser window. Only reviewed, CI-passing changes should reach `main`.

## 8. Test remote MCP

Create a fresh evaluation token with `POST https://<render-host>/api/eval/token`, using the documented JSON body. In MCP Inspector, select Streamable HTTP, URL `https://<render-host>/mcp`, and header `Authorization: Bearer <token>`. Check initialization, the eight mandatory tool names, authenticated `search_restaurants`, and the preview/confirmation flow. Do not call `place_order` without a separate human approval. Repeat with an invalid token and another user to verify isolation.

## 9. Review and merge

Create a feature branch for each significant change. Open a draft pull request, inspect its diff, run the Codespaces preview, and wait for GitHub Actions backend tests and frontend build. Review any secret scanning alerts. Enable GitHub branch protection for `main` with required CI checks and no direct pushes. Merge only after the preview and tests pass. Vercel can then deploy the merged `main` commit; Render should be configured to deploy after checks pass.

## 10. Roll back

Find the previous successful commit in the repository's **History**. Use GitHub's **Revert** action or a revert pull request, wait for CI, then merge. In Render, select the previous successful deploy from **Events** and use its rollback control if needed. In Vercel, select a previous deployment from **Deployments** and promote it to Production. Database migrations need a separate rollback plan; do not assume reverting code reverses schema changes or orders.

## Free-tier constraints checked on 2026-12-21

- [GitHub Codespaces included usage](https://docs.github.com/en/billing/reference/product-usage-included) for a personal GitHub Free account is 120 core-hours and 15 GB storage per month. A stopped Codespace does not provide the public application.
- [Render Free web services](https://render.com/docs/free) spin down after 15 idle minutes, can take about a minute to wake, and lose local file changes on restart or redeploy. This is why Neon holds persistent data.
- [Neon Free](https://neon.com/docs/introduction/plans) lists 100 CU-hours and 1 GB Postgres storage per project per month, with compute scaling to zero after inactivity.
- [Vercel Hobby](https://vercel.com/docs/plans/hobby) is free within its included usage. Verify that the selected GitHub account and project satisfy its deployment rules.

The free plans do not guarantee instant, uninterrupted backend response. The stable public URLs remain independent of a laptop or Codespace, but Render may have a cold start. No paid resource or public deployment has been created yet.
