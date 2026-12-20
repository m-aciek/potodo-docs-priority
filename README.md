# potodo-docs-priority

Prioritize translation resources for CPython, Sphinx, and the Python Packaging
User Guide using Potodo's source-word-weighted completion metric.

```sh
pip install potodo-docs-priority
```

The command has a preset for each supported project's source, translation,
gettext, URL, and analytics conventions:

```sh
# CPython: pass the repository root and the PO repository.
potodo-docs-priority ../python-docs-pl \
  --project cpython \
  --source ../cpython \
  --language pl \
  --plausible-stats ../plausible-stats

# Sphinx: pass doc/ and the locales root. No analytics are required.
potodo-docs-priority ../sphinx-doc-translations/locales \
  --project sphinx \
  --source ../sphinx/doc \
  --language pl

# Packaging: run from a checkout containing translation/source's locales/.
potodo-docs-priority ../packaging.python.org/locales \
  --project packaging \
  --source ../packaging.python.org/source \
  --language ja \
  --plausible-stats ../plausible-stats
```

For locale repositories, the command automatically selects
`<language>/LC_MESSAGES`. Packaging's `gettext_compact = "messages"` layout is
represented by its single `messages.po`; traffic from all source documents is
summed for that catalog. Locale names are normalized for public URLs, so for
example `pt_BR` uses the `/pt-br/latest/` analytics prefix.

## Priority model

Every available metric receives equal weight after percentile ranking:

- visitors to the original article;
- visitors to the translated article;
- navigation distance from the documentation index;
- source-word-weighted completion, with resources nearer 100% ranked higher.

The metric scales match their meanings: completion uses its linear 0–100%
scale, navigation distance uses percentile ranking with shorter distances better,
and visitor counts use `log1p` scaling followed by linear min–max normalization.
The displayed raw values remain unchanged; only the score and background bar use
these normalized values.

CPython's core resources (`bugs`, `tutorial/*`, and `builtins/functions`)
receive an additional 25 priority points after the weighted average. The
result can exceed 100; priority is a score, not a percentage.

CPython and Packaging popularity is summed over the latest 30 Plausible
snapshots by default. Sphinx has no popularity dataset, so its priority uses
navigation distance and completion, weighted 100:1 to keep its documentation
homepage and other primary navigation resources ahead of more complete but
less central pages. If a Packaging translation has no localized Plausible
prefix, translated popularity is omitted while original popularity remains in
use.

The navigation scorer is internal. CPython follows the order in
`Doc/contents.rst`; other projects start with `index.rst`. All projects follow
`toctree` and `include` directives. CPython's shared `sphinx.po` template
catalog is scored at the landing-page root and receives the main-page traffic. Use
`--stats-snapshots N`, `--docs-version VERSION` (CPython), or `--json` to adjust
the report. Compatible precomputed navigation JSON can be supplied with
`--document-scores` instead of `--source`.

Pass a current gettext catalog directory with `--pot` to calculate completion
after merging translations with source templates. For example, Sphinx's
translation repository uses `--pot ../sphinx-doc-translations/locales/pot`.

## Linked HTML report

Build pages containing all unfinished resources for each project in priority
order:

```sh
pip install potodo-docs-priority

potodo-docs-priority-html \
  --language pl \
  --output priorities
```

The default paths match sibling checkouts under `~/projects`; every source,
translation, and stats path also has a corresponding command-line option.
The page initially shows the top 15 resources. **Show all** reveals the rest;
**Show first 15** collapses the list again. Weight changes rank all included
resources, so hidden resources can move into the visible top 15.
Use `--limit N` to restrict each project to its N highest-priority resources.
Packaging requires `../packaging.python.org/locales` from its
`translation/source` branch.

For CPython languages using Transifex, resource links use exact names from
`.tx/config`; Sphinx derives its Transifex names from catalog paths.
Other CPython translations and Packaging display resource names as plain text.
Packaging's compact catalog is split by source-document occurrences.
Document headings are translated when the PO contains a translation.
Links to rendered documentation remain available for all projects.

CPython HTML reports run sphinx-lint's enabled checks on every local PO catalog.
Source words belonging to translated entries with warnings are excluded from
completed words. Multiple warnings in one entry count only once; fuzzy,
untranslated, and obsolete entries do not contribute completed words.
Resources with local warnings link to the published **sphinx-lint** report at
`translations.python.org/warnings-lint-<language>.txt` next to **docs**.
Completion is calculated locally without downloading that report; its published
diagnostics can differ from the local catalogs.

CPython reports also download Sphinx build diagnostics from
`translations.python.org/warnings-<language>.txt`. Their RST source locations
are matched to PO occurrences or, for catalogs without occurrences, to the
message text in the local source files and included fragments of any filename,
including heading overlines and underlines. Locations whose line numbers could
belong to an included fragment rather than the reported parent document are
skipped because the report does not distinguish their provenance. Because
published reports also lack source revision metadata, location matches must be
verified against the local catalog before reducing completion: reference
diagnostics must uniquely match the source and translated references, while docutils findings
must reproduce in the translation and be absent from the source message.
Unverified, unmatched, or location-free diagnostics do not invalidate unrelated
entries. Entries reported by both checks count once. A **sphinx-build** link
appears next to the other resource links.
A missing report (HTTP 404) contributes no build diagnostics; other download
failures stop the build.

Polish CPython reports can also consume the public JSON report published by
[the translation dashboard](https://translations.python.org/spellcheck-pl.json).
The checker runs in `python/python-docs-pl`; the dashboard downloads its Actions
artifact and publishes the report unchanged. This project needs no GitHub token:

```sh
python -m potodo_docs_priority.fetch_spellcheck \
  --output spellcheck/pl.json
potodo-docs-priority-html --language pl --output priorities/pl \
  --spellcheck-report spellcheck/pl.json
```

A complete report is used regardless of its repository, language, version, or
revision metadata. Those fields do not decide whether individual findings match.
A missing report (HTTP 404 or JSON `null`) leaves spelling readiness unknown;
other download failures stop the build.

Schema-v1 findings identify a PO path, `msgctxt`, `msgid`, `msgid_plural`, and a
SHA-256 fingerprint of the checked translation. Each finding is matched to the
current PO path, entry identity, and translation fingerprint independently. Only
matches to current active translated entries reduce completion; unrelated or
fixed entries are ignored without discarding the rest of the report. Findings
from spelling, sphinx-lint, and Sphinx are combined before counting affected source
words, so an entry is counted once. The Polish workflow prepares temporary PO files from POTs without literal
blocks before running pospell. `source_sha256` identifies the checked temporary
file, so its checksum can differ from the repository PO even when findings match.
Earlier reports with a separate `checkout_sha256` are also supported. Changed catalogs are marked stale even if
some findings still match; file freshness never prevents matching findings from
reducing completion. Missing or unscanned catalogs have unknown spelling
readiness. Reports show the check date, per-resource freshness, and a link to the
[dashboard spelling log](https://translations.python.org/warnings-pospell-pl.txt).

`potodo-docs-priority-pages --spellcheck-reports DIR` reads `DIR/pl.json` for the
Polish CPython report. The Pages workflow downloads the public JSON during its
normal build. The JSON format is documented in the
[pospell documentation](https://git.afpy.org/maciek/pospell/src/branch/feat/json-reports/README.md).

The output directory uses the CPython report as `index.html` and creates
`packaging.html` and `sphinx.html` for the other selected projects. If CPython
is excluded with `--projects`, `index.html` instead links the selected project
pages.

Resources appear in a table with separate columns for priority, completion,
navigation distance, and available original/translated traffic. Completion is
shown as a percentage alongside the other metrics. On narrow screens, the table
can be scrolled horizontally.

The HTML weight controls recalculate scores and reorder resources immediately.
Each available metric has a non-negative weight; zero disables that metric.
CPython also has an adjustable core-resource boost. With every metric disabled,
only the boost contributes, and ties are ordered by resource name. Reset restores
the project's defaults. Tuning applies to all included resources; with `--limit`,
their percentile ranks still come from the full set of unfinished resources.
Weights and the core-resource boost are saved in the browser's local storage,
separately for each project, and restored on reload. Reset also saves the defaults.

The included GitHub Pages workflow rebuilds reports for every language in the
devguide's translation table every day at 03:17 UTC, on pushes to `main`, and
on manual runs. Like `dashboard`, it reads each language's
CPython repository from the devguide and selects the newest available supported
release branch, falling back to `master` and `main`. CPython's source documentation
also comes from the newest supported release branch, using the same release-cycle
data as the dashboard. It adds Sphinx and Packaging
reports wherever those projects have catalogs for the language, accounting for
gettext locale names such as `pt_BR` and `zh_Hans`.

The site root lists languages; each language has its own directory, for example
`pl/index.html`, `pl/sphinx.html`, and `pl/packaging.html`. Languages without
available catalogs remain listed. Invalid upstream PO syntax marks the affected
project report as unavailable while the other reports continue to build.
Resource links are enabled only for Transifex
projects, using the dashboard's CPython language list plus languages explicitly
marked as using Transifex in the devguide.

To run the same builder locally with the workflow's `sources/` layout:

```sh
pip install 'potodo-docs-priority[pages]'
potodo-docs-priority-pages --devguide ../devguide --sources sources --output _site
# Optionally build only selected languages:
potodo-docs-priority-pages --devguide ../devguide --sources sources \\
  --languages pl fr pt-br --output _site
```

After pushing the project to GitHub, select **GitHub Actions** as the Pages
build and deployment source in the repository settings.

## Development

```sh
python -m pytest
```

The optional browser regression test also needs `playwright` and its Chromium
browser (`playwright install chromium`).
