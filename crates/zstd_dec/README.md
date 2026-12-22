# `zstd_dec`

Pure-Rattle, zero-dependency RFC 8878 Zstandard decompressor with multi-frame sequential decoding and seekable multi-frame parallel decoding (`std::thread::join`).

Part of [`ratshade`](../../README.md), usable standalone as a Bazel library target targeting `x86_64-linux` with [Rattle](https://github.com/anthropics/rattle).

## Supported Format & Scope

- **Frame magic & skippable frames**: Standard Zstandard magic (`0xfd2f_b528`) and skippable frames (`0x184d_2a50..=0x184d_2a5f`).
- **Frame header**: Single-segment flag, 0/1/2/4/8-byte Frame Content Size (checked against actual decompressed byte count at frame end), reserved-bit rejection, and content-checksum flag parsing.
- **Block types**: Raw (`0`), RLE (`1`), and Compressed (`2`) blocks.
- **Literals**: Raw (`0`), RLE (`1`), Huffman-compressed (`2`, direct 4-bit weights or FSE-compressed weights), and treeless repeat-Huffman (`3`), supporting both 1-stream and 4-stream decoding.
- **Sequences**: Predefined RFC 8878 default tables (`LL_DEFAULT`, `OF_DEFAULT`, `ML_DEFAULT`), RLE, FSE-compressed, and repeat sequence tables; repeat-offset resolution (RFC 8878 §3.1.1.5); overlapping match copy (`offset < match_len`).
- **Multi-frame & seekable parallel decode**: Sequential multi-frame streams (including Zstd-compressed Blender `.blend` streams starting with `0xfd2f_b528`) and seekable Zstd frames (`0x184d_2a5e` skip table magic + `0x8f92_eab1` footer magic, 8-byte entries or 12-byte entries when checksum flag bit 7 is set) decoded in parallel via `std::thread::join`.

## Explicit Limits

- **No dictionaries**: Frames with `dict_id_flag != 0` return `Err(ZstdError::UnsupportedDictionary)`.
- **Checksums skipped, not verified**: When the frame content-checksum flag is set, the trailing 4-byte checksum is consumed (`pos += 4`) without computing XXH64. Seek-table per-frame checksums (12-byte entries) are likewise skipped.
- **Window descriptor**: The window-descriptor byte is consumed without enforcing a per-frame window cap; `MAX_WINDOW_SIZE` (`256 MiB`) caps individual sequence raw offsets.
- **Protocol caps**:
  - `MAX_BLOCK_SIZE`: `128 KiB` (`128 * 1024` bytes)
  - `MAX_WINDOW_SIZE`: `256 MiB` (`256 * 1024 * 1024` bytes)
  - `MAX_FSE_LOG`: `9` (max 512 FSE table entries)
  - `MAX_HUFF_BITS`: `11` (max 2048 Huffman table entries)
  - Seek table entries: `1..=65536` frames
- **Caller-enforced output cap**: `max_out` bounds total decompressed output across frames, blocks, literals, matches, and parallel seekable chunks (`Err(ZstdError::OutputTooLarge)`).
- **Decompression only**: No Zstandard encoder is provided.
- **Target**: `#![targets("x86_64-linux")]`.

## Bazel Usage

Zero external dependencies beyond `@rattle//library/std`. `//crates/zstd_dec:zstd_dec` is exported with `visibility = ["//visibility:public"]` (`module(name = "ratshade", version = "1.1.0")`).

In-repo usage:

```starlark
rattle_binary(
    name = "my_tool",
    o3 = True,
    deps = [
        "//crates/zstd_dec",
        "@rattle//library/std",
    ],
)
```

Standalone external consumption via Bzlmod (`MODULE.bazel`):

```starlark
bazel_dep(name = "ratshade", version = "1.1.0")
git_override(
    module_name = "ratshade",
    remote = "https://github.com/ay27/ratshade.git",
    commit = "<release-commit-or-tag>",
)

# Ensure @rattle is also provided in your root MODULE.bazel (e.g. local_path_override).
```

Then depend on `@ratshade//crates/zstd_dec` in your `BUILD.bazel`:

```starlark
rattle_binary(
    name = "my_tool",
    o3 = True,
    deps = [
        "@ratshade//crates/zstd_dec",
        "@rattle//library/std",
    ],
)
```

## Public API

Re-exported from `crates/zstd_dec/src/lib.rt`:

```rust
#[derive(Clone, Copy, PartialEq, Eq, Drop)]
pub enum ZstdError {
    InvalidMagic,
    UnsupportedDictionary,
    UnsupportedFeature,
    CorruptData,
    OutputTooLarge,
}

/// Decompresses a single- or multi-frame RFC 8878 Zstandard stream sequentially.
pub fn decompress_zstd(input: &[u8], max_out: usize) -> Result<Vec<u8>, ZstdError>;

/// Decompresses an RFC 8878 Zstandard stream, parallelizing across seekable frames when present.
pub fn decompress_zstd_with_threads(
    input: &[u8],
    max_out: usize,
    threads: usize,
) -> Result<Vec<u8>, ZstdError>;
```

Behavior notes:
- `decompress_zstd_with_threads` parses a trailing seek table only when `threads > 1`; if a valid seek table with more than 1 frame is present, frames are split recursively across up to `min(threads, frames.len())` workers via `std::thread::join`. Otherwise it falls back to `decompress_zstd`.
- Inputs shorter than 4 bytes or with a non-Zstd / non-skippable magic return `ZstdError::InvalidMagic`.
- `ZstdError::UnsupportedFeature` is part of the public enum for error stability; current code paths return `InvalidMagic`, `UnsupportedDictionary`, `CorruptData`, or `OutputTooLarge`.

## Machine-Checked AnTT Guarantees

`//crates/zstd_dec` and `//crates/zstd_dec:zstd_dec_test` build and verify with default `proved = True` (zero `proved = False`, zero `unproved`, zero custom axioms):

- `#![total(derives)]` proves termination of derived `Clone`, `Copy`, `PartialEq`, and `Eq` implementations.
- Machine-checked absence of out-of-bounds indexing and unchecked integer overflow across bitstream readers (`ForwardBits`, `ReverseBits`), FSE/Huffman table construction, sequence decoding, frame parsing, and seek-table parallel slicing (`checked_add`, `checked_sub`, `checked_mul`, explicit slice bounds checks, and loop invariants in `proofs/Invariants.antt` for `ReverseBits::new`, `read_fse_table`, `build_huff_from_weights`, and `decode_compressed_block`).
- **Scope note**: `decompress_zstd` and `decompress_zstd_with_threads` are not annotated `#[total]`, and AnTT proves memory/arithmetic safety rather than full RFC 8878 functional round-trip equivalence.

## Tests

6 unit tests in `src/tests.rt` cover raw blocks, RLE blocks, FSE+Huffman compressed blocks, 4-stream Huffman + custom FSE tables (checked via FNV-1a hash), seekable multi-frame sequential vs. 4-thread parallel parity plus a real Blender 3.6 frame, and invalid/oversized/truncated rejection.

```sh
bazel test //crates/zstd_dec:zstd_dec_test
```

## Benchmarks

Measured in-process with `//bench:crate_bench` (`426,048` bytes / `416.1 KiB`, O3, static `x86_64-linux` ELF) on `AMD EPYC 7K62 48-Core Processor`, `1 warmup + 5 timed runs (median)`:

| Input | Threads | Input Size | Output Size | Median | Throughput |
| --- | ---: | ---: | ---: | ---: | ---: |
| `BoomBox_52_zst.blend` | 1 | 10.18 MiB | 10.99 MiB | **7.77 ms** | 1413.7 MiB/s |
| `BoomBox_52_zst.blend` | 4 | 10.18 MiB | 10.99 MiB | **7.60 ms** | 1446.3 MiB/s |
| `BoomBox_52_zst.blend` | 32 | 10.18 MiB | 10.99 MiB | **8.25 ms** | 1332.7 MiB/s |
| `DamagedHelmet_52_zst.blend` | 1 | 3.52 MiB | 5.07 MiB | **16.17 ms** | 313.2 MiB/s |
| `DamagedHelmet_52_zst.blend` | 4 | 3.52 MiB | 5.07 MiB | **14.77 ms** | 342.9 MiB/s |
| `DamagedHelmet_52_zst.blend` | 32 | 3.52 MiB | 5.07 MiB | **14.87 ms** | 340.6 MiB/s |
| `DamagedHelmet_36_zst.blend` | 1 | 3.56 MiB | 5.50 MiB | **16.62 ms** | 331.0 MiB/s |
| `DamagedHelmet_36_zst.blend` | 4 | 3.56 MiB | 5.50 MiB | **14.75 ms** | 373.1 MiB/s |
| `DamagedHelmet_36_zst.blend` | 32 | 3.56 MiB | 5.50 MiB | **14.74 ms** | 373.4 MiB/s |
| `BoxTextured_52_ext.blend` | 1 | 87.15 KiB | 511.51 KiB | **2.56 ms** | 194.8 MiB/s |
| `BoxTextured_52_ext.blend` | 4 | 87.15 KiB | 511.51 KiB | **1.42 ms** | 352.3 MiB/s |
| `BoxTextured_52_ext.blend` | 32 | 87.15 KiB | 511.51 KiB | **1.43 ms** | 348.2 MiB/s |

Reproduce:

```sh
bazel build //bench:crate_bench
python3 bench/bench_crates.py \
  --bin bazel-bin/bench/crate_bench \
  --fixtures-dir <fixtures-dir> \
  --warmup 1 --iters 5
```
