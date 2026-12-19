# Histeclipse Universe

A small, independent scientific catalogue for [Histeclipse](https://histeclipse.limits.world/). The shared frontend lives in [serroba/histeclipse](https://github.com/serroba/histeclipse). This repository owns the observations, calculations, references and release checks. See [the provider epic](https://github.com/serroba/histeclipse/issues/1895).

[Release 1.1.0](https://serroba.github.io/histeclipse-universe/desi.html) includes a slice of the DESI Bright Galaxy Survey alongside the five distant galaxies and quasars from [1.0.1](https://serroba.github.io/histeclipse-universe/). The DESI selection preserves the original TARGETIDs. The data page lists model assumptions and limits.

## Verify locally

Only Python 3.10+ and the standard library are needed. Both commands run offline.

```sh
python3 scripts/build_release.py --check
python3 -B -m unittest discover -s tests -v
```

## Release policy

Create a new versioned directory for every correction. Keep existing files byte-for-byte unchanged. The script writes the current version with `python3 scripts/build_release.py`. Check the generated files and update the index. Review science, references, permissions and size in the pull request.

The public repository uses standard Linux runners and free GitHub Pages. Only the contents of docs are published after checks pass on main. Use a small representative selection of data. No bulk downloads, API keys, runtime service or paid compute are needed.

Verify the public manifest and files over HTTPS with the Histeclipse origin. Pin the SHA-256 of the exact manifest bytes and the release version in the frontend. To roll back, restore the previous frontend pin. The website never follows a moving latest release.

No blanket licence is asserted over the source material. Consult the cited publications for their terms.

## DESI DR1

Read the [data credits, cuts and limitations](docs/desi.html) and the [format benchmark](benchmarks/README.md). Source data from the DESI Collaboration, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The published subset selects the North Galactic Cap strip, removes unused columns and orders rows by SHA-256 of the decimal TARGETID. The first 4,096 rows form the overview. The 15 detail tiles contain all 46,207 selected galaxies exactly once. The overview and tiles are alternatives, never additive.

To compare the committed files with the source, download the single 25,470,720 byte FITS file outside the repository. The extractor checks the exact upstream bytes before interpreting the fixed binary layout. Run it without options to compare every release byte. Use `--build` only for a new version in an absent directory.

```sh
curl -fLSs 'https://data.desi.lbl.gov/public/dr1/survey/catalogs/dr1/LSS/iron/LSScats/v1.5/BGS_BRIGHT-21.5_NGC_clustering.dat.fits' -o /tmp/desi.fits
python3 scripts/desi.py /tmp/desi.fits
python3 scripts/desi.py /tmp/desi.fits --benchmark /tmp/desi-sample.csv
```

With DuckDB installed, add `--parquet /tmp/desi.parquet` to stage the full selected strip locally. This release was built through that path. The table is read back, sorted and checked for exact equality before tiling. The optional cache was 1,255,445 bytes with DuckDB 2.0.1 and Zstandard level 9. The public release uses 3,994,660 uncompressed bytes. No Parquet reader is shipped. Each JSON file has a decoded byte count and SHA-256 in the [manifest](docs/releases/1.1.0/manifest.json). Only the selected tile is needed after the overview.

## Release history

- [1.1.0](docs/releases/1.1.0/manifest.json) adds the DESI overview and sky and redshift tiles, preserving the landmark bytes.

- 1.0.1 links all seven credits using the Histeclipse source registry. The bracketed names in the credit field refer to the source IDs in parentheses.
- [1.0.0](docs/releases/1.0.0/manifest.json) is the original release with the same measurements and plain text credits. Rebuild it at commit a130b42.
