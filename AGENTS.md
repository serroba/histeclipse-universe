# Publishing Histeclipse Universe

Start with [the storage epic](https://github.com/serroba/histeclipse/issues/1996), [the placement guide](https://github.com/serroba/histeclipse/blob/main/docs/scientific-providers.md#choosing-where-data-lives) and [the release policy](README.md#release-policy).

## Before adding a dataset

Recommend a project for each part. Ask once and wait for confirmation before importing or publishing if the user has not chosen a destination. Include the expected bytes with old versions, requests and monthly traffic, rights, attribution and fallback. Keep raw downloads outside the repositories. Preserve navigation, common numbers and essential maps in the Cloudflare-fronted viewer. Publish optional space data here and Earth detail on [Histeclipse Earth](https://github.com/serroba/histeclipse-earth). Direct Pages traffic bypasses Cloudflare. Never enable paid services or overages without explicit approval and a spending limit.

## Before changing transfer volume

Read [the bandwidth monitor](README.md#bandwidth-monitoring). Check both the daily Explore → Cosmic web sample and observed `bandwidth.site = universe` demand. Include the dates, coverage and estimated 30-day change in the PR. Investigate a failed sample or a forecast of 75 GB per site before expanding. Reduce prefetch or detail and preserve fallback. Never treat absent readings as unused capacity.

## Storage checks for every PR

Read [the PR storage report](README.md#pr-storage-report) in the **Verify and publish** run summary. Universe enforces the existing `du -sb docs` check on Linux, strictly below 250,000,000 bytes. File totals and growth exclude directory metadata. Free space also reserves the directory bytes and one byte for that strict limit. Reuse earlier immutable tiles by reference when possible. Check the change against the base, largest folders and remaining space. Review growth over 10 MB or growing collections with the maintainer. If the base cannot be measured, fix the comparison before merging. Never remove published releases or raise the budget to pass CI. Keep `scripts/pages_report.py` and its tests aligned with Earth, Universe and the viewer's `.github/scripts/`.

## Release order

Run [the offline checks](README.md#verify-locally), open a PR and wait for verification before merging. Use a fresh release version. After Pages publishes it, verify HTTPS, CORS and digests before changing the viewer pin. Keep the old version usable for rollback. Update these guides and the epic when the plan changes.

The [Apollo close-ups](README.md#apollo-landing-sites) serve photographs, hardware labels and route overlays separately. Keep the images aligned at native dimensions. LROC Featured Sites permits credited educational use. Keep NASA/GSFC/Intuitive Machines credit visible and retain NASA / Alan Bean on the ground photograph.
