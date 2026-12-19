# Histeclipse Universe

A small, independent scientific catalogue for [Histeclipse](https://histeclipse.limits.world/). The shared frontend lives in [serroba/histeclipse](https://github.com/serroba/histeclipse). This repository owns the observations, calculations, references and release checks. See [the provider epic](https://github.com/serroba/histeclipse/issues/1895).

[Release 1.0.1](https://serroba.github.io/histeclipse-universe/) covers five galaxies and quasars. Each record links to its original measurement. The data page lists model assumptions and limits.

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

## Release history

- 1.0.1 links all seven credits using the Histeclipse source registry. The bracketed names in the credit field refer to the source IDs in parentheses.
- [1.0.0](docs/releases/1.0.0/manifest.json) is the original release with the same measurements and plain text credits. Rebuild it at commit a130b42.
