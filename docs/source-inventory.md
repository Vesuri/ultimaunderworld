# Source inventory

What the owner supplied, as received. Git ignores every file named here; `manifest/` pins
their SHA-256 and `make verify-input` / `make dos-disks` check them before use.

## The installation source

| Path | Bytes | SHA-256 | What |
|---|---:|---|---|
| `tmp/originals/000409_ultima_underworld.7z` | 5,385,682 | `e503f59f7c07732a4ef847ec099356f5fdf40ee76cb1dc50e0794e0dacfafa85` | 7-Zip (LZMA, solid) holding one folder `000409_ultima_underworld/` with four floppy images, dated 1996-12-24 23:32 inside the archive |

`make dos-disks` extracts the images, read-only, into `tmp/dos/disks/`:

| Image | Bytes | SHA-256 |
|---|---:|---|
| `disk1.img` | 1,474,560 | `673ac05c3cb570edb758d6667de64c4acd8b7544f07dad2abaed8be8e7b6660d` |
| `disk2.img` | 1,474,560 | `d74ca21ec4e12ff85fbdd671cca8e4ccf44827d75f237309bcee2e3809630ae6` |
| `disk3.img` | 1,474,560 | `6d0faae3d06892a476b6ed92d2ad4261d285e3fcf73e03109ffcbf8529444530` |
| `disk4.img` | 1,474,560 | `eae87371f58a17272edc0aad26e3a4d98bb0ce91a30c8ad36169e0dc22bce6dd` |

Each image is 1,474,560 bytes, the size of a raw 1.44 MB (80 × 2 × 18 × 512) floppy
(MEASURED by size only).

## Not yet known

Nothing past the sizes and hashes has been examined. Open work item 1 records, with
evidence classes: the volume labels and file systems, the file list of each disk, the
installer and its archive format, the release (language, version, date, publisher strings),
the executables and their packers, the drivers, and what the installer writes.
