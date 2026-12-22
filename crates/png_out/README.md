# `png_out`

Pure-Rattle, zero-dependency, `#[total]` RGB8 PNG encoder with adaptive scanline filtering, LZ77 + Fixed-Huffman DEFLATE compression, stored-block fallback, IEEE 802.3 CRC-32, and Adler-32.

Part of [`ratshade`](../../README.md), usable standalone as a Bazel library target targeting `x86_64-linux` with [Rattle](https://github.com/anthropics/rattle).

## Supported Format & Scope

- **Output format**: 8-bit-per-channel truecolor RGB (`bit_depth = 8`, `color_type = 2`, non-interlaced, zlib/DEFLATE compression method `0`, adaptive filter method `0`).
- **Chunks emitted**: 8-byte PNG signature + `IHDR` (13 bytes) + single `IDAT` (2-byte zlib header `0x78 0x01`, DEFLATE payload, 4-byte big-endian Adler-32) + `IEND`.
- **Adaptive scanline filtering** (`src/filter.rt`): Per-row minimum sum-of-absolute-differences selection across `None` (`0`), `Sub` (`1`), `Up` (`2`), and `Paeth` (`4`, RFC 2083 predictor implemented with offset unsigned arithmetic).
- **DEFLATE compression** (`src/deflate.rt`): LZ77 (`32 KiB` window, `16384`-entry 3-byte hash table, `MAX_CHAIN = 4`, match lengths `3..=258`) with Fixed Huffman codes (RFC 1951). Automatically falls back to uncompressed stored DEFLATE blocks (`<= 65535` bytes each) whenever the compressed payload is not strictly smaller than stored output.
- **Checksums** (`src/checksum.rt`): IEEE 802.3 CRC-32 (16-entry nibble table for reflected polynomial `0xEDB8_8320`) and Adler-32 (`mod 65521`, chunked at `ADLER_NMAX = 5552` bytes).

## Explicit Limits

- **RGB8 input only**: Expects row-major RGB8 (`width * height * 3` bytes). Does not encode RGBA, grayscale, indexed palettes, 16-bit depth, or interlaced PNGs.
- **No dynamic Huffman tables**: Uses Fixed Huffman or stored DEFLATE blocks (no dynamic Huffman block emission or tunable compression level).
- **Dimension and chunk-size caps**:
  - `width == 0`, `height == 0`, `width > 0x7FFF_FFFF`, or `height > 0x7FFF_FFFF` returns `Err(EncodeError::InvalidDimensions)`.
  - `rgb.len() != width * height * 3` (with checked multiplication) returns `Err(EncodeError::BufferSizeMismatch)`.
  - Uncompressed RGB buffer, filtered scanline buffer (`height * (width * 3 + 1)`), and `IDAT` payload must each fit in `0x7FFF_FFFF` bytes (otherwise `Err(EncodeError::InvalidDimensions)`).
- **Encoding only**: Pair with [`//crates/img_dec`](../img_dec/README.md) for decoding.
- **Target**: `#![targets("x86_64-linux")]`.

## Bazel Usage

Zero external dependencies beyond `@rattle//library/std`. `//crates/png_out:png_out` is exported with `visibility = ["//visibility:public"]` (`module(name = "ratshade", version = "1.1.0")`).

In-repo usage:

```starlark
rattle_binary(
    name = "my_tool",
    o3 = True,
    deps = [
        "//crates/png_out",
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

Then depend on `@ratshade//crates/png_out` in your `BUILD.bazel`:

```starlark
rattle_binary(
    name = "my_tool",
    o3 = True,
    deps = [
        "@ratshade//crates/png_out",
        "@rattle//library/std",
    ],
)
```

## Public API

Re-exported from `crates/png_out/src/lib.rt`:

```rust
#[derive(Clone, Copy, PartialEq, Eq, Drop)]
pub enum EncodeError {
    InvalidDimensions,
    BufferSizeMismatch,
}

/// Encodes an RGB8 pixel buffer (row-major, 3 bytes per pixel) into a PNG byte vector.
#[total]
pub fn encode_rgb_png(width: u32, height: u32, rgb: &[u8]) -> Result<Vec<u8>, EncodeError>
    ensures valid_png { (bs : List ℕ) → result ≡ Ok bs → specs.is_png_header bs }
    ensures bad_dims { (width ≡ 0) ⊎ (height ≡ 0) → result ≡ Err types.InvalidDimensions };
```

## Machine-Checked AnTT Guarantees

`//crates/png_out` and `//crates/png_out:png_out_test` build and verify with default `proved = True` (zero `proved = False`, zero `unproved`, zero custom axioms):

- **Provably terminating (`#[total]`)**: `encode_rgb_png` and all internal encoding, filtering, DEFLATE, and checksum helpers carry `#[total]` with explicit loop measures in `proofs/Invariants.antt`.
- **`valid_png` (`specs/Lib.antt`)**: On `Ok(bs)`, `specs.is_png_header bs` guarantees `57 ≤ length bs` (8-byte signature + 25-byte `IHDR` + 12-byte `IDAT` framing + 12-byte `IEND`) and `bs` begins with the exact PNG signature `[137, 80, 78, 71, 13, 10, 26, 10]`.
- **`bad_dims`**: When `width ≡ 0` or `height ≡ 0`, `encode_rgb_png` is guaranteed to return `Err(EncodeError::InvalidDimensions)`.
- **Chunk framing helpers**: `push_with_crc` proves exact byte-slice append (`out.new ≡ out.old ++ bytes.now`), and `write_ihdr`, `write_idat`, and `write_iend` prove prefix extension (`specs.extends out.old out.new`) and minimum chunk sizes (`+25`, `+12`, `+12` bytes).
- **Bounds and overflow safety**: All array/slice accesses and arithmetic checks are verified free of out-of-bounds panics and integer overflow.
- **Scope note**: Full RFC 2083 / RFC 1951 decode-of-encode functional round-trip equivalence is verified by unit tests (including an independent DEFLATE reader inside `src/tests.rt`), not formally proved in AnTT.

## Tests

9 unit tests in `src/tests.rt` cover CRC-32/Adler-32 vectors, filter helper edge cases, exact 1x1 red PNG bytes, 4x3 gradient round-trip, 200x120 pattern round-trip, solid/smooth compression ratio (<25%), multi-block and exact single-block stored-DEFLATE fallback, and invalid dimensions / buffer size mismatch errors.

```sh
bazel test //crates/png_out:png_out_test
```

## Benchmarks

Measured in-process with `//bench:crate_bench` (`426,048` bytes / `416.1 KiB`, O3, static `x86_64-linux` ELF) on `AMD EPYC 7K62 48-Core Processor`, `1 warmup + 5 timed runs (median)`:

| Workload | Dims | Raw RGB8 | PNG Output | Ratio | Median | Throughput |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `synth gradient+grain` | 800x600 | 1.37 MiB | 799.95 KiB | 56.9% | **43.15 ms** | 31.8 MiB/s |
| `synth gradient+grain` | 1600x1200 | 5.49 MiB | 2.87 MiB | 52.3% | **155.54 ms** | 35.3 MiB/s |
| `synth gradient+grain` | 2048x2048 | 12.00 MiB | 6.11 MiB | 50.9% | **324.12 ms** | 37.0 MiB/s |
| `synth noise (stored)` | 800x600 | 1.37 MiB | 1.37 MiB | 100.0% | **61.47 ms** | 22.3 MiB/s |

Reproduce:

```sh
bazel build //bench:crate_bench
python3 bench/bench_crates.py \
  --bin bazel-bin/bench/crate_bench \
  --fixtures-dir <fixtures-dir> \
  --warmup 1 --iters 5
```
