# Histeclipse Universe

A small, independent scientific catalogue for [Histeclipse](https://histeclipse.limits.world/). The shared frontend lives in [serroba/histeclipse](https://github.com/serroba/histeclipse). This repository owns the observations, calculations, references and release checks. See [the provider epic](https://github.com/serroba/histeclipse/issues/1895).

The current release is [1.5.0](docs/releases/1.5.0/manifest.json). It holds:
- 112,565 southern galaxies from the 6dF Galaxy Survey DR3, in sky tiles of their own (1.5.0);
- sixteen distant landmarks: the five galaxies and quasars of [1.0.1](https://serroba.github.io/histeclipse-universe/), plus eleven galaxies whose redshifts above 11 were confirmed by spectrum, from MoM-z14 at 14.44;
- every target in four DESI DR1 catalogues (1.3.0);
- 4,096 nearby HECATEv2 galaxies (1.2.0);
- the detailed DESI strip of 1.1.0, with its original TARGETIDs.

Each release carries the one before it byte for byte, except that from 1.5.0 the DESI sky tiles stay in 1.3.0 and later indexes point there. The [data page](https://serroba.github.io/histeclipse-universe/desi.html) lists model assumptions and limits, and the sections below describe each release.

## Bandwidth monitoring

Open the viewer’s [daily Bandwidth run](https://github.com/serroba/histeclipse/actions/workflows/bandwidth.yml) and check the **universe** rows. Ordinary startup should make zero requests here. The Explore → Cosmic web is a repeatable sample. Estimate other sky positions, zooms and catalogue views separately. Run the check again after the viewer adopts a new pin.

Follow the [bandwidth guide](https://github.com/serroba/histeclipse/blob/main/docs/scientific-providers.md#bandwidth-monitoring) for the rolling 30-day Honeycomb query. Filter `bandwidth.site = universe` and report body bytes, measured responses and total observed fetches. Missing sizes are unknown. Browser cache hits can repeat and direct downloads outside the viewer are invisible. Cloudflare only sees the viewer. Keep the provider static and avoid adding analytics scripts, keys or duplicate jobs here.

## PR storage report

Every pull request gets a **Pages storage** summary in **Checks → Verify and publish**. See the **Report Pages storage and growth** step for the same figures. The job compares every file under `docs/` in the proposed merge with the exact base commit, including retained releases. It lists file counts, signed changes in uncompressed bytes, remaining space, the five largest groups and the five biggest changes including deletions. Git history and monthly bandwidth are separate.

Universe enforces the existing `du -sb docs` check on Linux, strictly below 250,000,000 bytes. File totals and growth exclude directory metadata. Free space also reserves the directory bytes and one byte for that strict limit. Reuse earlier immutable tiles by reference when possible. Use [the viewer's placement guide](https://github.com/serroba/histeclipse/blob/main/docs/scientific-providers.md#choosing-where-data-lives) before adding data. Explain significant growth and the remaining budget in the PR.

To compare your working tree with a current local `origin/main` on Linux with Python 3.10+ and GNU du, run

```sh
python3 -B -m scripts.site_size --base "$(git rev-parse origin/main)" --disk-bytes "$(du -sb docs | cut -f1)"
```

## Verify locally

Only Python 3.10+ and the standard library are needed. Both commands run offline.

```sh
python3 scripts/build_release.py --check
python3 -B -m unittest discover -s tests -v
```

## Release policy

Create a new versioned directory for every correction. Keep existing files byte-for-byte unchanged. Use the build command for the relevant dataset below. Check the generated files and update the index. Review science, references, permissions and size in the pull request.

The public repository uses standard Linux runners and free GitHub Pages. Only the contents of docs are published after checks pass on main, within a 250 MB budget that CI checks (Pages allows 1 GB; releases are never removed, so leave room for corrections). Large raw catalogues stay outside the repository, in Histeclipse's archive: only filtered products are published. No API keys, runtime service or paid compute are needed.

Verify the public manifest and files over HTTPS with the Histeclipse origin. Pin the SHA-256 of the exact manifest bytes and the release version in the frontend. To roll back, restore the previous frontend pin. The website never follows a moving latest release.

No blanket licence is asserted over the source material. Consult the cited publications for their terms.

## Close-ups

Pictures separated into layers, for bodies the viewer builds in 3D. They have releases of their own, `closeup-<version>`, because the viewer pins and fetches them apart from the catalogue, only when someone opens the object. Images are named by their SHA-256 under `docs/releases/objects/`, so a later release can point to them again.

[closeup-1.0.0](docs/releases/closeup-1.0.0/manifest.json) holds Stephan’s Quintet: Webb’s picture [weic2208a](https://esawebb.org/images/weic2208a/) (NASA, ESA, CSA, and STScI, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)) with the stars and distant galaxies taken out and a layer for each of the five galaxies and the tail. Which galaxy overlapping light belongs to, and what lies behind another, are estimates. It adds 96,393 bytes, and a visit to the object fetches them in three requests. If they cannot be fetched, the viewer shows its own flat picture.

The viewer’s [`scripts/stephans_quintet.py`](https://github.com/serroba/histeclipse/blob/main/scripts/stephans_quintet.py) makes the release from the picture the viewer already holds, the same bytes each time.

[closeup-1.1.0](docs/releases/closeup-1.1.0/manifest.json) adds Andromeda, and carries Stephan’s Quintet unchanged. Three maps lie side by side in one image: old stars (WISE, 3.4 µm), young stars (GALEX, far ultraviolet) and dust (WISE, 12 µm), each turned face on. The surveys' maps are public domain, by way of NASA's [SkyView](https://skyview.gsfc.nasa.gov/). The colours come from [heic1112f](https://esahubble.org/images/heic1112f/) (ESA/Hubble & Digitized Sky Survey 2, acknowledgment: Davide De Martin, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). The Digitized Sky Survey behind it is free for scientific, educational and other non-profit use, so keep to that. It adds 70,410 bytes. A visit to Andromeda fetches 69,230 of them in three requests. If they cannot be fetched, the viewer shows its own flat picture.

The viewer’s `scripts/andromeda.py` makes the release from the survey maps and the picture, the same bytes each time. This publication makes use of data products from the Wide-field Infrared Survey Explorer, which is a joint project of the University of California, Los Angeles, and the Jet Propulsion Laboratory/California Institute of Technology, funded by the National Aeronautics and Space Administration.

## The Milky Way's bright stars

[milkyway-1.0.0](docs/releases/milkyway-1.0.0/manifest.json) holds 249,775 stars measured by ESA's Gaia (DR4), out to 10,000 light-years from the Sun. Like the close-ups it is a release of its own, because the viewer fetches it apart from the catalogue, only on the way out to the Galaxy. It adds about 2 MB. A visit to the Galaxy fetches it once, in six requests. If it cannot be fetched, the viewer still has its own nearer stars from Hipparcos.

- **Which stars.** The parallax is at least ten times its stated error, the distance is under 10,000 light-years, and the absolute G magnitude is under 3, with dust not allowed for: five times the Sun's light or more. Of the stars that bright, 97 to 99% of those Gaia places at each distance pass, out to the edge (counted among 4 million sources taken at random). A cut on the parallax alone would pile faint stars up round the Sun.
- **How they are picked.** About 8.5 million stars qualify. Gaia's `random_index` below 58,500,000 keeps about 1 in 34. Each of the four parts holds a quarter of that range, so any part is a fair sample by itself.
- **Distances.** One over the parallax, with ESA's [`tentative_parallax_bias`](https://www.cosmos.esa.int/web/gaia/dr4-parallax-bias-correction) taken off it.
- **Limits.** Stars like the Sun and fainter are left out. Dust hides stars, dims them below the cut and reddens them, so some directions look emptier than they are. Gaia's stated errors are generally 1.05 to 1.3 times too small, so a distance near the edge can be off by a little more than 10%.
- **Layout.** `stars.json` pins each part in `stars/` by SHA-256 and gives the encoding. A star is eight little-endian bytes: x, y and z (signed 16-bit steps of 10,000 / 32,767 light-years from the Sun, ICRS axes), then absolute magnitude and BP-RP colour (unsigned bytes). `hipparcos` lists the places, counted through the parts in order, of the stars the viewer already draws from Hipparcos, so none is drawn twice.

Gaia data are distributed under [CC BY-NC 3.0 IGO](https://www.cosmos.esa.int/web/gaia-users/license): non-commercial use only. Credit: ESA/Gaia/DPAC. This work has made use of data from the European Space Agency (ESA) mission [Gaia](https://www.cosmos.esa.int/gaia), processed by the Gaia Data Processing and Analysis Consortium ([DPAC](https://www.cosmos.esa.int/web/gaia/dpac/consortium)). Funding for the DPAC has been provided by national institutions, in particular the institutions participating in the Gaia Multilateral Agreement. See [The Gaia mission](https://doi.org/10.1051/0004-6361/201629272) and [Gaia Data Release 4: Content and properties](https://arxiv.org/abs/2612.06191).

The raw rows and their checksums are in Histeclipse's archive. The query is in [`scripts/gaia.py`](scripts/gaia.py). ESA's archive cuts each result at 50,000 rows without saying so and stops a query after a minute, so it was asked in sixteen parts.

```sh
python3 -B -m scripts.gaia RAW_FOLDER heasarc_hipparcos.tdat.gz
```

Without `--build` it compares every byte with the saved release.

## The stars of Omega Centauri

[clusters-1.0.0](docs/releases/clusters-1.0.0/manifest.json) holds 54,951 stars of the globular cluster Omega Centauri, each measured by Hubble. It is a release of its own, because the viewer fetches it apart from the catalogue, only when someone goes to the cluster. It adds 551,207 bytes, fetched in three requests. If it cannot be fetched, the viewer still shows the cluster's seven fast stars and its story.

- **Which stars.** From [oMEGACat II](https://doi.org/10.3847/1538-4357/ad47f5) (Häberle et al. 2024, 1.4 million stars): those brighter than magnitude 18.5 in Hubble's F625W filter within 265 arcseconds of the centre, as far as the catalogue covers all the way round, and the fainter ones too within 20 arcseconds. Only stars whose motion was measured and is the cluster's own: under 3 thousandths of an arcsecond a year against it.
- **Measured.** Each star's place on the sky, its motion across it, its light and its colour. 760 motions, mainly of the brightest, are Gaia's, with the cluster's own taken off.
- **Modelled: how deep each lies.** How far a star is in front of the centre or behind it was not measured. The cluster is taken as round, its stars thinning out with distance as their counts on the sky do, and each star is put in front or behind at random as often as that model has stars there.
- **Left out.** The seven fast stars of [Häberle et al. (2024, Nature)](https://doi.org/10.1038/s41586-024-07511-z), which the viewer draws from that paper's table, and the cluster past 265 arcseconds.
- **The centre** is where that paper finds that a black hole of 8,200 Suns would do to hold the fast stars, about 0.4 arcseconds from the cluster's own centre.
- **Layout.** `omega-centauri.json` pins `omega-centauri/stars.bin` by SHA-256 and gives the encoding. A star is ten little-endian bytes: east, north and away (signed 16-bit steps of 265 / 32,767 arcseconds), motion east and north (signed bytes of 0.03 thousandths of an arcsecond a year), then F625W magnitude and F435W−F625W colour (unsigned bytes). The stars are in a random order, so the first few are a fair sample.

The catalogue is [CC BY 4.0](https://doi.org/10.5281/zenodo.11104046). Gaia's motions are ESA's, [CC BY-NC 3.0 IGO](https://www.cosmos.esa.int/web/gaia-users/license): non-commercial use only. Credit: ESA/Gaia/DPAC. Based on observations made with the NASA/ESA Hubble Space Telescope.

The three raw tables and their checksums are for Histeclipse's archive, not this repository.

```sh
python3 -B scripts/omega_centauri.py RAW_FOLDER
```

Without `--build` it works the files out again and prints the manifest's SHA-256, to compare with the saved release.

## The southern sky in 1.5.0

[Release 1.5.0](docs/releases/1.5.0/manifest.json) adds the 6dF Galaxy Survey's final redshift catalogue, DR3 (Jones et al. 2009), where DESI DR1 hardly looks: 112,565 galaxies in tiles of their own (`south-0.json` to `south-4.json`). The 8,196 galaxies DESI also measured are left out, matched within 5 arcseconds and 0.002 in redshift. The raw catalogue is kept in Histeclipse's archive. See the [data page](https://serroba.github.io/histeclipse-universe/desi.html#south).

1.5.0 carries 1.4.0's datasets byte for byte except the DESI tile indexes, which gain one field, `release: "1.3.0"`, naming the release that holds their files. Each index still pins every file's SHA-256, so nothing is copied again: 1.5.0 adds about 5.8 MB of files. The published files total about 141 MB of the 250 MB budget before directory overhead.

```sh
python3 -B -m scripts.sixdf --sixdf 6dFGSzDR3.txt.gz --bgs BGS_BRIGHT_NGC_clustering.dat.fits BGS_BRIGHT_SGC_clustering.dat.fits
```

Without `--build` it compares every byte with the saved release.

## The earliest galaxies in 1.4.0

[Release 1.4.0](docs/releases/1.4.0/manifest.json) carries 1.3.0 byte for byte and replaces only `landmarks.json`: the five landmarks of 1.0.1, unchanged, and eleven galaxies whose redshifts above 11 were confirmed by spectrum, from MoM-z14 at 14.44. Each redshift is read from its paper, cited in the credit; the ages and distances are calculated as in 1.0.1. UNCOVER-z13, called tentative by its own paper, is left out. A 2026 preprint (Heintz et al., arXiv:2606.30787, Table 1 column 4) reads redshifts from emission lines, mostly C III], in several of these spectra; most read lower than the published values, which came from the Lyman break or Lyman-α. The release keeps each original paper's value, and the frontend shows both.

```sh
python3 -B -m scripts.landmarks
```

Without `--build` it compares every byte with the saved release. The copy adds about 65 MB, so the site is now about 139 MB of its 250 MB budget.

## Nearby galaxies

We sample 4,096 nearby galaxies using HECATEv2 catalogue distances. See [hecate.md](hecate.md) for the VizieR download, selection rules, sources, licence and limits. The `local.rows` field of `context.json` holds right ascension and declination in degrees and catalogue distance in megaparsecs. The top-level `rows` field holds DESI right ascension and declination in degrees and redshift. The two totals count eligible targets before sampling.

## Every DESI target in 1.3.0

[Release 1.3.0](docs/releases/1.3.0/manifest.json) carries 1.2.0 byte for byte and adds every distinct target of four DESI DR1 clustering catalogues, about 9.7 million, in five evenly thinned levels of sky tiles (58 MB in 2,266 files). See [the data page](docs/desi.html#tiles) for the ranking, the binary layout and the limits. Each level's index lists its tiles with their SHA-256; the manifest pins the indexes.

The build reads the eight files whole, so they can be streamed from an archive instead of copied. With the files in `$DIR`:

```sh
f() { echo "$DIR/$1_$2_clustering.dat.fits"; }
python3 -B -m scripts.tiles \
  --bgs "$(f BGS_BRIGHT NGC)" "$(f BGS_BRIGHT SGC)" --lrg "$(f LRG NGC)" "$(f LRG SGC)" \
  --elg "$(f ELG_LOPnotqso NGC)" "$(f ELG_LOPnotqso SGC)" --qso "$(f QSO NGC)" "$(f QSO SGC)"
```

Without `--build` it compares every byte with the saved release. It takes under two minutes.

## DESI DR1

Read the [data credits, cuts and limitations](docs/desi.html) and the [format benchmark](benchmarks/README.md). Source data from the DESI Collaboration, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

### Wider context in 1.2.0

We sample 12,288 positions from 3,303,659 distinct targets in DESI’s BGS_BRIGHT clustering files across the North and South Galactic Caps. The [six redshift bands](docs/desi.html#context) cover 0.01 ≤ z < 0.4 and leave the detailed strip to its own dataset at z ≥ 0.1. The high sampling fraction in nearby bands helps when zooming in. These samples have different selection functions and cannot measure density from point counts alone.

We also sample [4,096 luminous red galaxies and 8,192 quasars](docs/desi.html#deep) from both Galactic Caps for `deep.json`. These two populations cover 0.4 ≤ z < 0.8 and 0.8 ≤ z < 3.5, respectively. Their `rows` and `quasars.rows` hold the same three quantities as the DESI sample in `context.json`. We use a single hash ranking per population to avoid emphasizing the high-redshift tail.

To reproduce the release, download all six DESI files outside the repository and follow [hecate.md](hecate.md) to save the HECATEv2 TSV as `/tmp/hx-hecate-v2.tsv`. Run these commands from the repository root. The script verifies the [published checksums](https://data.desi.lbl.gov/public/dr1/survey/catalogs/dr1/LSS/iron/LSScats/v1.5/dr1_survey_catalogs_dr1_LSS_iron_LSScats_v1.5.sha256sum) before interpreting the fixed FITS format. It compares every byte by default. Use `--build` only for a new version in an absent directory.

```sh
base=https://data.desi.lbl.gov/public/dr1/survey/catalogs/dr1/LSS/iron/LSScats/v1.5
curl -fLSs "$base/BGS_BRIGHT_NGC_clustering.dat.fits" -o /tmp/desi-north.fits
curl -fLSs "$base/BGS_BRIGHT_SGC_clustering.dat.fits" -o /tmp/desi-south.fits
for tracer in LRG QSO; do
  curl -fLSs "$base/${tracer}_NGC_clustering.dat.fits" -o "/tmp/${tracer}_NGC.fits"
  curl -fLSs "$base/${tracer}_SGC_clustering.dat.fits" -o "/tmp/${tracer}_SGC.fits"
done
python3 -B -m scripts.context /tmp/desi-north.fits /tmp/desi-south.fits /tmp/hx-hecate-v2.tsv \
  --lrg /tmp/LRG_NGC.fits /tmp/LRG_SGC.fits --qso /tmp/QSO_NGC.fits /tmp/QSO_SGC.fits
```

The frontend can fetch the two files separately. The nearby and wider sample uses 442,886 uncompressed bytes, the deeper sample 321,750 bytes. The [1.2.0 manifest](docs/releases/1.2.0/manifest.json) also lists the original datasets unchanged.

### Detailed strip in 1.1.0

The published subset selects the North Galactic Cap strip, removes unused columns and orders rows by SHA-256 of the decimal TARGETID. The first 4,096 rows form the overview. The 15 detail tiles contain all 46,207 selected galaxies exactly once. The overview and tiles are alternatives, never additive.

To compare the committed files with the source, download the single 25,470,720 byte FITS file outside the repository. The extractor checks the exact upstream bytes before interpreting the fixed binary layout. Run it without options to compare every release byte. Use `--build` only for a new version in an absent directory.

```sh
curl -fLSs 'https://data.desi.lbl.gov/public/dr1/survey/catalogs/dr1/LSS/iron/LSScats/v1.5/BGS_BRIGHT-21.5_NGC_clustering.dat.fits' -o /tmp/desi.fits
python3 scripts/desi.py /tmp/desi.fits
python3 scripts/desi.py /tmp/desi.fits --benchmark /tmp/desi-sample.csv
```

With DuckDB installed, add `--parquet /tmp/desi.parquet` to stage the full selected strip locally. This release was built through that path. The table is read back, sorted and checked for exact equality before tiling. The optional cache was 1,255,445 bytes with DuckDB 2.0.1 and Zstandard level 9. The public release uses 3,994,660 uncompressed bytes. No Parquet reader is shipped. Each JSON file has a decoded byte count and SHA-256 in the [manifest](docs/releases/1.1.0/manifest.json). Only the selected tile is needed after the overview.

## Release history

- [clusters-1.0.0](docs/releases/clusters-1.0.0/manifest.json) adds the stars of Omega Centauri measured by Hubble, apart from the catalogue’s releases.
- [milkyway-1.0.0](docs/releases/milkyway-1.0.0/manifest.json) adds bright stars measured by Gaia, apart from the catalogue’s releases.
- [closeup-1.0.0](docs/releases/closeup-1.0.0/manifest.json) adds Stephan’s Quintet in layers, apart from the catalogue’s releases.
- [1.3.0](docs/releases/1.3.0/manifest.json) adds every DESI DR1 clustering target in evenly thinned sky tiles.
- [1.2.0](docs/releases/1.2.0/manifest.json) adds nearby HECATEv2 galaxies and DESI galaxies and quasars across both Galactic Caps.
- [1.1.0](docs/releases/1.1.0/manifest.json) adds the DESI overview and sky and redshift tiles, preserving the landmark bytes.
- 1.0.1 links all seven credits using the Histeclipse source registry. The bracketed names in the credit field refer to the source IDs in parentheses.
- [1.0.0](docs/releases/1.0.0/manifest.json) is the original release with the same measurements and plain text credits. Rebuild it at commit a130b42.

## Apollo landing sites

[apollo-1.0.0](docs/releases/apollo-1.0.0/manifest.json) carries the six crewed landing sites and Alan Bean’s photograph of Conrad at Surveyor 3. The viewer requests a photograph only when chosen. The hardware labels and available walking routes are separate images registered to the 500 m wide orbital views. The date on a view is the UTC observation date. Routes interpret the image. A single bootprint is too small to resolve.

Credit the [LROC Featured Sites](https://lroc.im-ldi.com/featured_sites) images and overlays to **NASA/GSFC/Intuitive Machines**. [Educational use with credit](https://lroc.im-ldi.com/about/terms) is permitted. Commercial reuse requires permission. [NASA / Alan Bean](https://www.nasa.gov/image-article/astronauts-pay-visit-surveyor-3/) supplied AS12-48-7134 under [NASA’s media guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/).

The [source list](scripts/apollo.json) records the URL, archive filename, checksum, frame and date. Retrieve those inputs outside the repository. Run `python3 -B -m scripts.apollo /path/to/archive` with cwebp 1.6.0 to verify the losslessly encoded WebP files. For a new release update the version, source list and access date, then use `--build`. Keep old releases and shared objects.
