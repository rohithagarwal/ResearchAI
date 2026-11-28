# ResearchAI frontend

A responsive, dark-first React demonstration for an AI research workspace. All content and behavior are frontend-only mocks; there are no backend calls or assumed API routes.

## Run locally

```bash
npm install
npm run dev
```

Vite prints the local URL after startup. To create and preview a production build:

```bash
npm run build
npm run preview
```

## Design system

- **Canvas:** near-black `#0c0e11`; charcoal surfaces `#111418` and `#161a1f`.
- **Borders:** quiet graphite `#262b32` with softer dividers for nested content.
- **Accent:** restrained electric blue `#74a7ff`; green, amber, violet, and rose communicate evidence states.
- **Typography:** DM Sans for the application, Newsreader for editorial report headings, and DM Mono for labels and metadata.
- **Components:** shared shell, sidebar, research tabs, status badges, metric cards, stage timeline, source cards, verdict cards, report navigation, and state panels.
- **Motion:** short hover transitions and subtle progress shimmer/spinner states; no continuous decorative motion.

## Screens and routes

- `/` — New research composer and example prompts.
- `/research/:id` — Active or completed research workspace, stages, iteration, plan, tools, and evidence summary.
- `/research/:id/findings` — Searchable and filterable source findings with evidence snippets and CSV export.
- `/research/:id/fact-check` — Claim verdicts, confidence, explanations, and linked sources.
- `/research/:id/report` — Structured report preview, citation links, Markdown export, and print/PDF controls.
- `/saved`, `/memory`, `/settings` — Saved reports, research memory, and preference screens.

The global **Demo state** menu switches the workspace among active, completed, loading, empty, and error presentations.

## Project structure

```text
src/
  components/   Shared application, research, evidence, and state UI
  data/         Realistic mock research, findings, claims, and report content
  hooks/        Small UI context hooks
  pages/        Home, workspace, findings, fact-check, report, and library screens
  services/     Mock-only functions isolated from presentation code
  App.jsx
  main.jsx
  styles.css
```

`src/services/mockResearchService.js` is the replacement seam for future frontend API calls. The current functions only delay or package local mock data; they do not call FastAPI or implement research logic.
