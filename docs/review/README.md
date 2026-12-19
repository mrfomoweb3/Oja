# Native-speaker review

One workbook per language: `oja-review-yo.xlsx` (Yorùbá), `oja-review-ha.xlsx` (Hausa), `oja-review-ig.xlsx` (Igbo), `oja-review-pcm.xlsx` (Nigerian Pidgin).

Each workbook has three sheets:
- **How to review:** instructions for the reviewer.
- **Messages:** every message Ọjà sends, with the English meaning.
- **Words:** the produce and unit names Ọjà understands.

Reviewers mark each message Y or N and write a correction where needed. Anything in `{curly brackets}` must stay exactly as it is.

Apply corrections (from `apps/api`):

```bash
uv run --with openpyxl python scripts/review_sheets.py import ../../docs/review/oja-review-yo.xlsx
uv run pytest -q
```

The import changes only the rows with a correction. It refuses any row whose `{slots}` differ from the original. Fixes on the Words sheet go by hand into `apps/api/oja/language/lexicon/commodities.yaml` / `units.yaml`.

Regenerate the sheets after changing messages: `uv run --with openpyxl python scripts/review_sheets.py export`.
