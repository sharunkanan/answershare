# Contributing

Thanks for helping.

## Setup

```bash
pip install -e ".[dev]"
pytest
answershare demo
```

## Pull requests

- Keep each pull request to one change.
- Add or update tests. Tests must not call a real API: use the `mock` provider or a scripted provider like the ones in `tests/`.
- Run `pytest` before you push.
- New providers go in `src/answershare/providers.py` and need an entry in the README table.

## Automatic review

Every pull request from a branch in this repository gets a review comment from Codex (`.github/workflows/codex-review.yml`). The review prompt lives in `.github/codex/prompts/review.md`. Pull requests from forks skip it, since forks can't read repository secrets. A maintainer reviews those by hand.

## Ideas we'd welcome

- More providers with native citations
- Sentiment per mention
- An HTML report
- Prompt sets for common categories
