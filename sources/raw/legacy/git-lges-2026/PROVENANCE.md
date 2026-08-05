# Legacy Lab0 Source Provenance

- **Imported:** 2026-08-05
- **Source repository:** `git-lges-2026`
- **Source branch:** `exp/cluster-v0_1`
- **Source commit:** `1a024fbe4a8b60b40dc8ba0ed6430323feddcfd6`
- **Source manifest:** `experiment/snapshot/manifest.json`
- **Manifest SHA-256:** `561aeca265139e3bc4c8518cada496d45d200d64bfb366c065c9194b29cf26fc`
- **Classification:** synthetic Lab0 scenario; not live enterprise data

## Imported scope

The import preserves, byte for byte, the 31 source files declared by the legacy
manifest:

- 26 CSV files from HSM, PRS, MDS, C-DN, ELISA, and the measurement warehouse;
- 5 ELISA Markdown evidence documents;
- the original manifest containing logical time, row counts, and per-file SHA-256
  digests.

The manifest paths are resolved relative to this directory. These files are immutable
received fixtures under the GROOT contributor rules. Corrections require a new,
versioned snapshot; existing bytes and expected answers must not be edited to make a
test pass.

## Deliberately excluded

- `experiment/snapshot/snapshot.duckdb`: a derived projection that can be rebuilt;
- `experiment/v0_2/snapshot/snapshot.duckdb`: an untracked 128 MB benchmark artifact;
- generated output, indexes, reports, and caches;
- legacy golden answers and ontology code, which require separate mapping and review.

High-volume measurements remain warehouse-owned. Their presence in this snapshot is
as an immutable source fixture for loaders and regression tests, not an authorization
to load measurement rows into TypeDB.
