# Website

The project website is a static site served from `docs/`. Its styles and scripts are embedded in `index.html` so the first render does not wait for separate CSS and JavaScript downloads. The committed page is ready to serve; GitHub Pages needs no build service or package installation.

## Editing styles and scripts

Edit `docs/styles.css` and `docs/app.js`, then synchronise their embedded copies using Python 3.10 or later:

```sh
python docs/build.py
python docs/build.py --check
```

The second command checks for stale embedded assets without changing any files. Edit page content directly in `docs/index.html`; the synchronisation command only replaces the `page-styles` and `page-script` blocks. Include the updated `index.html` when publishing changes to either source file.

## Local preview

From the repository root, run:

```sh
python -m http.server 8000 --bind 127.0.0.1 --directory docs
```

Visit <http://127.0.0.1:8000/>, or open `docs/index.html` directly in a browser.

## GitHub Pages

In the repository's **Settings → Pages**, select **Deploy from a branch**, branch **master**, folder **/docs**, then save.

GitHub Pages address:

<https://scholarhaozheng.github.io/Decision_Making_for_Pavement_Maintenance_Strategies_and_a_VRP_Model_for_Execution/>

The `.nojekyll` file disables Jekyll processing. Asset paths are relative to the page, so the site can be hosted under the repository's URL path.

## Content sources

- `README.md`, `docs/MODULES.md` and `docs/INPUTS.md`: module descriptions, configuration and running instructions.
- `examples/recommend_maintenance.py`: treatment-selection example. The page displays precomputed output for its three synthetic cases.
- `docs/assets/README.md`: figure descriptions and attribution.
- `CITATION.bib`: publication metadata and BibTeX citation.

Update the example panels when the Python example changes. Keep the module instructions and citation aligned with their source files, and distinguish the public preparation modules from the scheduling method described in the paper.
