# DESI DR1 format benchmark

For [#1898](https://github.com/serroba/histeclipse/issues/1898), compare the same 4,096 galaxies in both formats before building the sky and depth tiles. The input is a deterministic subset of the [DESI DR1](https://data.desi.lbl.gov/doc/releases/dr1/) v1.5 North Galactic Cap BGS_BRIGHT-21.5 clustering catalogue ([licence and acknowledgments](https://data.desi.lbl.gov/doc/acknowledgments/)). [The sampler](../scripts/desi.py) ranks the 46,207 rows in 130° ≤ RA < 230°, −5° ≤ Dec < 5°, 0.1 ≤ z < 0.4 by the SHA-256 of the decimal target ID. Take the first 4,096 in that order. This test describes that subset only.

| Representation | Stored bytes | Decoder transfer | Cold payload | First points, median | Peak JS memory increase |
| --- | ---: | ---: | ---: | ---: | ---: |
| Compact JSON arrays | 324,745 | 0 B | 142,974 B | 889 ms | 1,176 KiB |
| Parquet with Zstandard | 113,368 | 22,422 B | 135,790 B | 871 ms | 1,556 KiB |

**Pipeline.** Use Parquet with Zstandard for larger offline intermediate tables when repeated column scans justify caching them. DuckDB reads only the requested fields. The pinned FITS input and standard-library extractor suffice to reproduce this small release. Keep the cache out of the repository and the published site.

**Browser.** Use small indexed JSON files with native browser decoding. The Parquet file alone saved 29,606 B over gzipped JSON. That fell to 7,184 B with the decoder, alongside a 380 KiB larger observed peak. The timing ranges overlap. Smaller tiles have less opportunity to recover the decoder cost. JSON works with the existing per-file checksum checks, decoded size limit and free static hosting. Revisit the choice if users routinely load many tiles per session and amortize the decoder.

## What was measured

- Each row holds TARGETID, RA, Dec and z. IDs use decimal strings in JSON and signed 64-bit integers in Parquet. The browser converts Parquet IDs directly to strings. Python compares every ID and every binary64 measurement bit for bit after reading back both files. Each browser trial also checks all four fields after timing.
- Stored JSON is plain UTF-8. HTTP serves it with gzip level 9. Parquet uses Zstandard level 9 internally and no further transport compression. Load the Parquet file and the 69,012 B minified reader bundle (hyparquet + fzstd) in parallel. Cold payload sums encoded response bodies, excluding HTTP headers and common page code. This measures format costs, excluding the shared manifest, credits and viewer.
- Five fresh Chromium 159.0.8154.6 contexts per format, alternating order, Apple M5 on macOS 27.2.1. Mobile emulation uses a 360 × 740 viewport, 4× CPU slowdown, 150 ms network latency and 1.6 Mbit/s down. This is a constrained desktop simulation. Validate on physical low-end phones before extrapolating.
- Time starts at fetch and includes decode, drawing the same 4,096 points to canvas and waiting through the next two animation frames for a paint opportunity. JSON took 886–902 ms and Parquet 868–887 ms. The peak is the largest sampled increase over a post-GC baseline across trials. Sample Chromium's Runtime.getHeapUsage usedSize plus backingStorageSize about every 10 ms and at the end. Short-lived allocations may be missed. This excludes GPU and other process memory.

## Reproduce outside the published directory

Run from the repository root with Python 3.14.9 and Node 22.23.5. Only this optional experiment installs packages. No benchmark outputs go in the release. The input CSV SHA-256 was `24bf67b390388941001c752c3e942d0a937264d8dca8504a2f54a429afb90979`.

```sh
work=$(mktemp -d)
curl -fL https://data.desi.lbl.gov/public/dr1/survey/catalogs/dr1/LSS/iron/LSScats/v1.5/BGS_BRIGHT-21.5_NGC_clustering.dat.fits -o "$work/targets.fits"
python3 -B scripts/desi.py "$work/targets.fits" --benchmark "$work/sample.csv"
python3 -m venv "$work/env"
"$work/env/bin/python" -m pip install duckdb==2.0.1
"$work/env/bin/python" benchmarks/make_inputs.py "$work/sample.csv" "$work/input"
cp benchmarks/browser.mjs "$work/"
cd "$work"
npm install --save-exact playwright@1.65.1 esbuild@0.28.2 hyparquet@1.35.2 fzstd@0.1.1
npx playwright install chromium
node browser.mjs input 5
```
