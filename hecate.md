# Local galaxies from HECATEv2

The nearby points in the [1.2.0 context](docs/releases/1.2.0/context.json) use
[HECATEv2, CDS VizieR J/MNRAS/548/G522](https://doi.org/10.26093/cds/vizier/bg-h4/rfcc)
by E. Kyritsis, A. Zezas, K. Kovlakas, C. Daoutis, K. Kouroumpatzakis, A. Hornschemeier
and A. Basu-Zych (2026). Their [paper](https://doi.org/10.1093/mnras/stag522)
describes the catalogue selection and distance estimates.
The [VizieR catalogue metadata](https://vizier.idia.ac.za/viz-bin/cat2?q=_id:J_MNRAS_548_G522&size=1)
specifies [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Histeclipse selected, sampled and rounded these measurements for the map.

## Reading the sample

Each `local.rows` entry gives J2000 right ascension and declination in degrees followed
by the catalogue distance **in megaparsecs**. The DESI entries elsewhere in the file
use redshift in their third column. HECATEv2 combines several distance methods.
Galaxy motions can strongly affect distances estimated from recession speeds, especially
near us. The four decimal places preserve the display coordinates and convey no claim
about measurement precision.

Of 204,733 records, 14,899 remain after cutting to 1 ≤ Dist < 44 Mpc and
excluding the map's named galaxies by Principal Galaxies Catalogue (PGC) number.
This cut also removes the repeated 0.91626811 Mpc fallback distance.
Of the eligible galaxies, we keep all 1,712 below 10 Mpc. We choose the other
2,384 by the lowest SHA-256 hashes of the decimal PGC identifiers. Sorting on a
second hash of the first digest mixes the distance ranges for progressive rendering.
This selection favours nearby galaxies. The sky coverage and depth vary, so point
density alone cannot establish a physical void.

## Rebuild the local sample

Use Python 3 and curl from the repository root. The Harvard VizieR mirror serves
about 8.8 MB for the four necessary columns. The original TSV stays outside the site.

```sh
curl -fLSs 'https://vizier.cfa.harvard.edu/viz-bin/asu-tsv?-source=J/MNRAS/548/G522/hecatev2&-out=PGC,RAJ2000,DEJ2000,Dist&-out.max=unlimited&-sort=PGC' -o /tmp/hx-hecate-v2.tsv
python3 -B scripts/hecate.py /tmp/hx-hecate-v2.tsv > /tmp/hecate-local.json
python3 -B -m unittest discover -s tests -p test_hecate.py -v
```

The script checks the requested columns and the SHA-256 of the sorted, trimmed
TSV data lines, each followed by a newline. This excludes the changing query time
and server headers. The local JSON, including its final newline, must have SHA-256
`c02b2d8952709718d6ab4e137628590153b704b7f838e4b8059a0189d09b814d`.
The [release script](scripts/context.py) takes the same TSV as its third input.
