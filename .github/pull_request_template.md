## What and why

<!-- One task per pull request. Describe the change and the reason. -->

## Requirements

<!-- e.g. SEC-03: login attempt limit -->

## How to verify

- [ ] `ruff check api`
- [ ] `cd web && npm run lint && npm run build`
- [ ] `python check_all.py` → `N of N as expected`
- [ ] Manual steps:

## Checklist

- [ ] No secrets, `.env` files or videos in the diff
- [ ] New routes added to the permissions table in `docs/ARCHITECTURE.md` and to `PUBLIC` in `check_all.py` if public
- [ ] Schema changes come with an Alembic migration (`alembic check` is clean)
