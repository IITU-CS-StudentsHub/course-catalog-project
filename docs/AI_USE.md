# Use of AI assistants

The team records where AI assistants were used (DOC-05). Every member must be able to explain any code they submit, including code an assistant suggested (spec §7.2).

| Date | Tool | Where | What it did | How we checked it |
|---|---|---|---|---|
| 2026-12-13 | Claude (Anthropic) | `docs/IMPLEMENTATION_PLAN.md` | Drafted the stage plan, permissions matrix and resolved ambiguities from the specification | Reviewed against the specification by the team |
| 2026-12-13 | Claude (Anthropic) | Stage 1: `api/`, `web/`, `check_all.py` | Drafted the hardened API (registration, rate limit, permissions, Problem Details), the frontend auth flow and CSP, and the first version of `check_all.py` | `ruff`, `npm run lint`, `npm run build`, `check_all.py` (2 runs in a row), manual walkthrough in a browser; code review in pull requests |

Rules we follow:
- No secrets, personal data or real user data are pasted into assistants.
- Generated code goes through the same pull request review as hand-written code.
- AI features inside the product (Stage 4–5) are documented separately in `docs/ARCHITECTURE.md`.
