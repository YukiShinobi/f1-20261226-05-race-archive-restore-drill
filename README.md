# Race archive restore drill

A race engineer needs complete data for the debrief. In the bundled synthetic restore, the files arrive five seconds before the deadline. Only **one of three expected car/lap pairs** is complete. One file contains a same-size substitution and a second file is missing altogether.

```sh
python3 drill.py fixture/manifest.json fixture/restored --elapsed-ms 25000 --deadline-ms 30000
python3 -m unittest -v
```

The first command returns exit 1. Each lap lists the status of every expected artifact. Exit 0 requires verified content for every expected lap and a restore time within budget. Exit 2 indicates invalid input.

## Run a local rehearsal

Supply a trusted JSON manifest from the original backup and an already-restored, stable directory. Version 1 lists each required file with a portable relative `path`, `car`, positive `lap`, byte count and lowercase SHA-256 digest. Include every artifact needed to use a lap. A lap can require multiple files. Keep the manifest outside the restored bundle and derive its checksums from the original files. Pass elapsed restore time from the drill stopwatch in milliseconds. The deadline uses the same starting point.

The tool reads expected files in 64 KiB chunks and reports missing, unreadable, wrong-size and same-size digest failures. It rejects symlinked entries and ignores extra files. Match the digest against a separately trusted manifest. The tool assumes the restored directory is stationary while checked and that the manifest lists the full expected session. It does not perform the restore, infer missing manifest entries or check the content schema. If the debrief deadline includes verification time, include that time in the supplied elapsed value.

This AI-assisted student exercise uses synthetic data. In an interview, show why a size-only check would let the altered timing file through, then explain why file verification and meeting the deadline are separate acceptance criteria.
