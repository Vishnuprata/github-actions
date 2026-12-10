# github-actions
Personalised GitHub Actions playground.

## 📡 Deploy Radar

`tools/radar` scans `commit/<env>/<team>/<api>/`, diffs **qa vs prod** per API, and
generates a single self-contained HTML dashboard: a live radar sweep where every API
is a blip (green = synced, amber = drifted, blue = qa-only, red = prod-only), a
health score, per-file hash diffs and a 26-week change heatmap from git history.

```bash
python3 tools/radar/radar.py --out dist/index.html && open dist/index.html
python3 -m unittest discover -s tools/radar
```

The `Deploy Radar` workflow runs the tests and rebuilds the dashboard on every change under
`commit/`. On `main` it publishes it to GitHub Pages: https://vishnuprata.github.io/github-actions/ (needs Settings → Pages → Source: GitHub Actions). Standard library only.
