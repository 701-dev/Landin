# Site fonts

The checkout contains both families. Run `python3 assets/fonts.py` from
the repository root to list the faces, sizes and fallback stacks.
`python3 assets/fonts.py --require` checks that the stylesheets and files
are present. The site build and `check.py` need only the standard library.

| Family | Source | Licence |
|---|---|---|
| Nunito Sans for prose | Google Fonts CSS2 API, ten variable WOFF2 subsets covering upright and italic | [SIL OFL 1.1](nunito-sans/OFL.txt) |
| Maple Mono for code | [v8.1 standard WOFF2 release](https://github.com/subframe7536/maple-font/releases/download/v8.1/MapleMono-Woff2.zip) | [SIL OFL 1.1](maple-mono/OFL.txt) |

[`fonts.py`](../fonts.py) reads each family's stylesheet. It rebuilds
the inline rules from allowed descriptors, checks file names and copies
only the names into relative URLs under `fonts/`. The renderer copies
the files there once for the whole site. With `font-display:swap` a page
opened on its own remains readable in the fallback stack.

## Updating Maple Mono

The release archive has SHA-256
`11f46ffcd0e0bd3136edb428589e66693491b3f923f701224085afc19809fe7a`.
Copy its `LICENSE.txt` to `maple-mono/OFL.txt` and the unmodified Regular,
Medium, SemiBold and Bold faces and their italics to `maple-mono/woff2/`.
The [local stylesheet](maple-mono/maple-mono.css) maps those files to
weights 400, 500, 600 and 700. The browser selects Bold for 650.
The standard build uses `calt` for programming ligatures and supports
`zero`. Keep the site's `liga` setting for fonts that implement it.

After replacing files, regenerate the shared Unicode character map with
FontTools and Brotli in a temporary environment, then check the documents.

```sh
uv run --no-project --with fonttools --with brotli python3 assets/fonts/maple-mono/coverage.py
python3 check.py
```

The generator compares every face's `cmap`. To verify an existing map,
rerun the generator and check that `git diff -- assets/fonts/maple-mono/coverage.json`
is empty. The standard-library checker verifies the face and range digests
to catch file replacements and accidental edits between regenerations.
Nunito Sans coverage uses the Google Fonts stylesheet's declared ranges.

Among the checked document sources, Maple Mono lacks the case-mapping
examples' ǅ and ǆ and the matrix
transpose ᵀ. Generated library listings also contain multilingual data
and emoji. The browser uses system fallback for missing glyphs.
`UNCARRIED` in `fonts.py` records the three source exceptions. The check rejects new gaps
and exceptions that a font update or document edit makes obsolete.
