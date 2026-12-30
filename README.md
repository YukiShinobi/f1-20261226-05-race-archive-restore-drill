# Race archive restore drill

This offline Python tool verifies that a permitted race archive was restored exactly. It never uploads, deletes or repairs files. Fixtures and examples are synthetic.

## Reproduce

Python 3.10+ and the standard library are enough.

    python -m unittest -v
    python archive_restore.py create ./archive ./archive-manifest.json
    python archive_restore.py verify ./restored ./archive-manifest.json

The manifest stores only POSIX-relative paths, byte counts and SHA-256 digests. Absolute paths, '..' traversal and symlinks are rejected. Verification distinguishes missing, changed and unexpected files. Manifest creation uses a temporary sibling file and atomic replace, so an interrupted write does not leave a partial manifest.

The synthetic F1 IT workflow is to compare restored timing and debrief files with the pre-archive manifest before reopening a race archive. A valid result means the observed files match the recorded bytes; it does not prove semantic correctness, recoverability or official provenance. Keep real team material private and use only permitted data.
