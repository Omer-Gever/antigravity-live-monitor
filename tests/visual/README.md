# Token Monitor visual QA

Run from the repository root with Node 24, Playwright Core (local or global), Chrome or Edge, and Python 3. Pillow is needed only for the contact sheets.

```powershell
node tests/visual/run_audit.mjs --tag smoke --themes 01,02 --viewports 1440x900
node tests/visual/run_audit.mjs --tag before --out tests/visual/output-before --capture-ref
python tests/visual/make_contact_sheet.py tests/visual/output-before/screens --tab codex
python tests/visual/make_contact_sheet.py tests/visual/output-before/screens --tab overview
```

The defaults cover every numbered theme, `--tabs codex,overview`, `--viewports 1440x900,1280x800,900x700` and `--concurrency 4`. Use `--tabs antigravity` to audit the shared bar on the native view and `--tabs switchfix` for the account switch correction dialog, which shows fixed synthetic answers. `--capture-ref` adds one native 1440×900 view per theme. Structural comparisons require 1440×900.

The default directory is `tests/visual/output`. `--tag` labels the report. Use a separate `--out` under `tests/visual/` for each run you want to keep. Reusing a directory replaces matching files and can leave older screenshots for other themes. The sheet helper accepts `--viewport` and `--out` for a custom PNG path.

The runner starts an isolated local server on a free high port, or the available port given by `--port`. Port 8765 is reserved. It copies account settings and turn history into a temporary directory and reads live provider data. Missing tabs are enabled only in the temporary configuration. **Screenshots and report text may include private session or account information.** Keep generated files local.

Read `report.md` for the review and `report.json` for all metrics, events, per-view signatures, permitted ellipses and pair scores. A complete audit exits 0 even if checks fail. For a quality gate, inspect `summary.overall.status`. Incomplete capture or runner errors exit nonzero.

Geometry checks cover laid-out content including scrollable rows. Overlap and contrast use visible fragments clipped to the viewport and ancestor scroll areas. Contrast uses three background samples per visible text fragment from a separate paint with transparent glyphs, then composites the computed ink and ancestor opacity. Complex images, overlapping layers, unusual blend modes and changing live content can require manual review. Structural scores compare geometry, layout rules, typography and surface styling. A flagged pair is a prompt for visual inspection.
