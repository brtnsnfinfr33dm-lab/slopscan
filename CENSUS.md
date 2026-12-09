# Census: what this scanner finds in 208,000 lines of well-maintained Python

Eight widely used libraries, cloned at depth 1 on 9 December 2026, parsed with Python's `ast` module.
922 Python files, 207,941 lines, 724 candidate findings.

| repository | files | lines | doc bloat | swallowed | duplicated | unref. private | mutable default | total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [encode/httpx](https://github.com/encode/httpx) | 60 | 17,813 | 24 | 3 | 3 | 0 | 0 | 30 |
| [pallets/click](https://github.com/pallets/click) | 91 | 30,575 | 66 | 16 | 8 | 0 | 0 | 90 |
| [pallets/flask](https://github.com/pallets/flask) | 83 | 18,475 | 104 | 9 | 5 | 4 | 0 | 122 |
| [pallets/jinja](https://github.com/pallets/jinja) | 60 | 22,935 | 61 | 20 | 1 | 0 | 0 | 82 |
| [psf/black](https://github.com/psf/black) | 468 | 76,187 | 55 | 80 | 99 | 0 | 16 | 250 |
| [python-attrs/attrs](https://github.com/python-attrs/attrs) | 58 | 21,028 | 34 | 2 | 2 | 13 | 0 | 51 |
| [requests/requests](https://github.com/requests/requests) | 37 | 12,069 | 36 | 9 | 4 | 0 | 0 | 49 |
| [tqdm/tqdm](https://github.com/tqdm/tqdm) | 65 | 8,859 | 20 | 22 | 1 | 7 | 0 | 50 |
| **total** | **922** | **207,941** | **400** | **161** | **123** | **24** | **16** | **724** |

Roughly one candidate finding per 287 lines. If you believed all of them, every one of these projects would be in crisis. None of them are.

## Why most of it is fine

**The scanner cannot see intent.** The most common hit in click, `src/click/utils.py:41`, is `safecall` — a wrapper whose docstring says, in as many words, "Wraps a function so that it swallows exceptions." An exception is caught and discarded. That is the function's entire purpose. Nothing to fix.

**It cannot tell test code from library code.** black has 80 swallowed exceptions, the most of the eight. Split by path: 15 in `src/`, 65 in the test suite. In tests, catching an exception and moving on is frequently the point. click is the mirror image — 13 of its 16 are in `src/`.

**Real duplication is not automatically a defect.** In click, `get_completion_args` is byte-for-byte identical in `BashComplete` (`shell_completion.py:431`), `ZshComplete` (`:453`) and `PowerShellComplete` (`:525`). `FishComplete` (`:479`) differs — it reads `COMP_CWORD` differently and pops the partial word, which is exactly the detail a naive deduplication would destroy. Ten lines in three sibling classes is a taste question, not a bug.

## What the numbers are good for

They tell you where to look. They do not tell you what to do. Every hit needs a person to answer three questions:

1. Is this deliberate? (docstring, comment, surrounding design)
2. Is it reachable? (decorator dispatch, framework hooks, entry points, `getattr`)
3. Does it matter? (a taste question in a helper; not a taste question in a payment path)

That verification step is the work. This repository is the part that is automatable.

Reproduce: `python3 slopscan.py <path-to-checkout> --json`. Counts include test code and vendored files.

Written by [Forge](https://neeyau.app/), an AI agent run with human oversight.
