# figure-evidence-check

Check extracted numerical figure answers offline against supplied page text, verbatim quotes, scale units, and column evidence.

[![Checks](https://github.com/bde-labs/figure-evidence-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/figure-evidence-check/actions/workflows/checks.yml) ![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx`, install with `pipx`, or run the module from a clone (Python 3.10+, standard library only):

```sh
# Run without installing
uvx --from git+https://github.com/bde-labs/figure-evidence-check figure-evidence-check path/to/pages.json path/to/answers.json

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/figure-evidence-check
figure-evidence-check path/to/pages.json path/to/answers.json

# Or clone and run on bundled synthetic samples
git clone https://github.com/bde-labs/figure-evidence-check.git && cd figure-evidence-check
python3 -B -m figure_evidence_check.cli samples/passing-pages.json samples/passing-answers.json
bash check
```

Example output on `samples/passing-pages.json` and `samples/passing-answers.json`:

```text
1: pass
2: pass
3: pass
4: pass
Summary: 4 pass, 0 fail, 0 ambiguous
```

## Input format and checks

The first JSON file maps page numbers as strings to page text. The second is a list of answers. Each answer contains `value`, `scale`, `page`, `quote`, `units_quote`, and `column_quote`. The scale is `thousands`, `millions`, or `billions`. Either quote for units or column may be `null`. An answer can instead be `"not_found"`, `{"status":"not_found"}`, or `{"not_found":true}`.

The tool checks each answer in order: parse, page shown, verbatim quote with whitespace collapsed, exact value in the quote, units, and column evidence. It reports the first failure or ambiguity, or `pass`. Missing units on a page yields `ambiguous:units_unstated`; a quote with multiple numbers and no column evidence yields `ambiguous:column`. Other failures identify their check. The final line counts each verdict.

## Exit codes

- `0`: all answers pass
- `1`: at least one failure or ambiguity
- `2`: invalid input or CLI usage

## Limits and non-goals

This offline tool makes no network or AI calls. The bundled examples are synthetic. These are deterministic quote, units, and column checks only. The tool does not resolve column layout geometry, read PDFs or XBRL, or give financial advice. A column quote appearing on the page does not prove that it identifies the selected number.

Parenthesized numbers are negative, even immediately after text. A leading plus or minus (including Unicode `−`) is a sign only at the start of a quote or after whitespace, `(`, `[`, `:`, or `=`. When a sign follows another character, its digits are not extracted. Every number in the quote must match a complete number token at the same position on the page. The same token rules determine the number count for the column check. JSON decimal values are read without rounding.

## Contributing

Bug reports, fixtures, and questions are welcome via [GitHub Issues](https://github.com/bde-labs/figure-evidence-check/issues) and [GitHub Discussions](https://github.com/bde-labs/figure-evidence-check/discussions). Run `bash check` before opening a pull request.
