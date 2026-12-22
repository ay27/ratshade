# `img_dec`

Pure-Rattle, zero-dependency image decoder for PNG, JPEG (Baseline `SOF0` + Progressive `SOF2`), BMP, and TGA, plus an RFC 1952 single-member Gzip decompressor. All image decoders output tightly packed RGBA8 pixels (`row 0 = top`).

Part of [`ratshade`](../../README.md), usable standalone as a Bazel library target targeting `x86_64-linux` with [Rattle](https://github.com/anthropics/rattle).

## Supported Formats & Scope

- **Automatic dispatch (`decode_image`)**:
  - PNG signature (`89 50 4E 47 0D 0A 1A 0A`) → `decode_png`
  - JPEG SOI marker (`FF D8`) → `decode_jpeg`
  - BMP signature (`BM`) → `decode_bmp`
  - Strict TGA header plausibility check → `decode_tga`
  - Anything else → `Err(DecodeError::InvalidFormat)`
- **PNG (`decode_png`)**:
  - Non-interlaced PNG with color types `0` (Grayscale), `2` (RGB), `3` (Indexed `PLTE`), `4` (Grayscale + Alpha), and `6` (RGBA).
  - Bit depths: `1/2/4/8/16` (color type `0`), `1/2/4/8` (color type `3`), `8/16` (color types `2`, `4`, `6`).
  - `PLTE` palette (up to 256 RGB entries) and `tRNS` transparency (per-entry alpha for type `3`; color-key transparency for types `0` and `2`).
  - All 5 RFC 2083 scanline filters (`None`, `Sub`, `Up`, `Average`, `Paeth`) and RFC 1950 zlib / RFC 1951 DEFLATE inflation with Adler-32 verification.
- **JPEG (`decode_jpeg`)**:
  - Baseline (`SOF0`) and Progressive (`SOF2`), 8-bit sample precision.
  - 1-component grayscale and 3-component YCbCr (`4:4:4`, `4:2:2`, `4:2:0`, and general sampling factors `1..=4`).
  - Restart intervals (`DRI`), fixed-point 8x8 IDCT (`IDCT_W` basis).
- **BMP (`decode_bmp`)**:
  - `BITMAPINFOHEADER` / V4 / V5 (`dib_size >= 40`), single plane (`planes == 1`).
  - `BI_RGB`: 8-bit paletted, 24-bit, and 32-bit.
  - `BI_BITFIELDS`: 16-bit and 32-bit (trailing 3-mask header for `dib_size < 52`, 3-mask for `dib_size >= 52`, and 4-mask with alpha for `dib_size >= 56`).
  - Bottom-up and top-down orientations; legacy all-zero 32-bit `BI_RGB` alpha promoted to opaque `255`.
- **TGA (`decode_tga`)**:
  - Uncompressed types `1` (color-mapped), `2` (true-color), `3` (grayscale) and RLE types `9`, `10`, `11`.
  - Depths: `8`/`16` (color-mapped and grayscale), `15`/`16`/`24`/`32` (true-color, including RGB555/5551).
  - Top-down/bottom-up and left-to-right/right-to-left descriptor bits; legacy all-zero 32-bit alpha promoted to opaque `255` when `alpha_bits == 0`.
- **Gzip (`decompress_gzip`)**:
  - Single-member RFC 1952 Gzip (`1F 8B`, deflate method `8`), handling `FEXTRA`, `FNAME`, `FCOMMENT`, and `FHCRC` (skipped) flags with IEEE CRC-32 and `ISIZE` verification and caller-supplied `max_out`.

## Explicit Limits

- **Dimension cap**: `MAX_IMAGE_DIM = 16384` (`width` and `height` must be in `1..=16384`; otherwise `Err(DecodeError::ImageTooLarge)` or `Err(DecodeError::CorruptData)` for 0x0 TGA).
- **PNG**: No Adam7 interlacing (`interlace != 0` returns `UnsupportedFormat`), no preset zlib dictionary (`FDICT`), no APNG animation chunks, and 16-bit samples are truncated to their high 8 bits after exact 16-bit `tRNS` key matching.
- **JPEG**: No arithmetic coding, lossless/12-bit SOF modes (`SOF1`, `SOF3..=SOF15` except `DHT`/`JPG`/`DAC`), 4-component CMYK/YCCK, or progressive interleaved AC scans (`ss != 0 || se != 0`). Total DCT coefficient buffer is capped at `MAX_TOTAL_COEFFS = 512_000_000`.
- **BMP**: No OS/2 `BITMAPCOREHEADER` (`dib_size < 40`), no RLE4/RLE8/JPEG/PNG compression, no 1-bit/4-bit/16-bit `BI_RGB`.
- **TGA**: Rejects nonzero descriptor bits `0xc0` (interleaving flags) and unsupported depths/image types.
- **Gzip**: Single member only; `FHCRC` header CRC bytes are skipped rather than verified; output capped by `max_out` (`Err(DecodeError::ImageTooLarge)`).
- **Decoding only**: Pair with [`//crates/png_out`](../png_out/README.md) for RGB8 PNG encoding.
- **Target**: `#![targets("x86_64-linux")]`.

## Bazel Usage

Zero external dependencies beyond `@rattle//library/std`. `//crates/img_dec:img_dec` is exported with `visibility = ["//visibility:public"]` (`module(name = "ratshade", version = "1.1.0")`).

In-repo usage:

```starlark
rattle_binary(
    name = "my_tool",
    o3 = True,
    deps = [
        "//crates/img_dec",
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

Then depend on `@ratshade//crates/img_dec` in your `BUILD.bazel`:

```starlark
rattle_binary(
    name = "my_tool",
    o3 = True,
    deps = [
        "@ratshade//crates/img_dec",
        "@rattle//library/std",
    ],
)
```

## Public API

Re-exported from `crates/img_dec/src/lib.rt`:

```rust
pub const MAX_IMAGE_DIM: usize = 16384;

#[derive(Drop)]
pub struct Image {
    pub width: usize,
    pub height: usize,
    /// Tightly packed RGBA8 pixel data (`width * height * 4` bytes, row 0 = top).
    pub pixels: Vec<u8>,
}

#[derive(Clone, Copy, PartialEq, Eq, Drop)]
pub enum DecodeError {
    InvalidFormat,
    UnsupportedFormat,
    CorruptData,
    ImageTooLarge,
}

pub fn decode_image(bytes: &[u8]) -> Result<Image, DecodeError>
    ensures valid { (img : _) → result ≡ Ok img → specs.valid_image img };

pub fn decode_png(bytes: &[u8]) -> Result<Image, DecodeError>
    ensures valid { (img : _) → result ≡ Ok img → specs.valid_image img };

pub fn decode_jpeg(bytes: &[u8]) -> Result<Image, DecodeError>
    ensures valid { (img : _) → result ≡ Ok img → specs.valid_image img };

pub fn decode_bmp(bytes: &[u8]) -> Result<Image, DecodeError>
    ensures valid { (img : _) → result ≡ Ok img → specs.valid_image img };

pub fn decode_tga(bytes: &[u8]) -> Result<Image, DecodeError>
    ensures valid { (img : _) → result ≡ Ok img → specs.valid_image img };

/// Decompresses an RFC 1952 Gzip stream (single member), rejecting outputs exceeding `max_out`.
pub fn decompress_gzip(input: &[u8], max_out: usize) -> Result<Vec<u8>, DecodeError>;
```

## Machine-Checked AnTT Guarantees

`//crates/img_dec` and `//crates/img_dec:img_dec_test` build and verify with default `proved = True` (zero `proved = False`, zero `unproved`, zero custom axioms):

- **`valid_image` (`specs/Lib.antt`)**: On `Ok(img)`, all five image entry points (`decode_image`, `decode_png`, `decode_jpeg`, `decode_bmp`, `decode_tga`) prove:
  - `length img.pixels ≡ img.width * img.height * 4`
  - `img.width ≤ 16384`
  - `img.height ≤ 16384`
- `#![total(derives)]` proves termination of derived `Clone`, `Copy`, `PartialEq`, and `Eq` implementations.
- Machine-checked absence of out-of-bounds indexing and unchecked integer overflow across PNG/zlib/DEFLATE/Adler-32, JPEG bitstream/Huffman/IDCT, BMP masks/strides, TGA RLE/palette/orientation, and Gzip/CRC-32 decoding (with loop invariants in `proofs/Invariants.antt`).
- **Scope note**: Decoder functions are not annotated `#[total]`, and AnTT proves `valid_image` plus memory/arithmetic safety rather than full codec specification equivalence.

## Tests

6 unit tests in `src/tests.rt` cover PNG (RGB, RGBA, grayscale, indexed `PLTE`+`tRNS`), JPEG (`SOF0` 4:2:0, `SOF2` progressive 4:4:4, grayscale), invalid/truncated rejection, Gzip round-trip, BMP variants + oversized/invalid rejection, and TGA uncompressed/RLE variants + invalid rejection.

```sh
bazel test //crates/img_dec:img_dec_test
```

## Benchmarks

Measured in-process with `//bench:crate_bench` (`426,048` bytes / `416.1 KiB`, O3, static `x86_64-linux` ELF) on `AMD EPYC 7K62 48-Core Processor`, `1 warmup + 5 timed runs (median)`:

| Input | Dims | Input Size | Output RGBA8 | Median | Mpx/s | MiB/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `DamagedHelmet:img0.jpg (SOF0)` | 2048x2048 | 913.70 KiB | 16.00 MiB | **288.36 ms** | 14.6 Mpx/s | 55.5 MiB/s |
| `DamagedHelmet:img1.jpg (SOF2)` | 2048x2048 | 1.24 MiB | 16.00 MiB | **544.30 ms** | 7.7 Mpx/s | 29.4 MiB/s |
| `BoomBox:img0.png (PNG)` | 2048x2048 | 3.13 MiB | 16.00 MiB | **162.09 ms** | 25.9 Mpx/s | 98.7 MiB/s |
| `stanford-bunny_ratshade_clay.png (real PNG)` | 800x600 | 1.37 MiB | 1.83 MiB | **6.93 ms** | 69.2 Mpx/s | 264.1 MiB/s |
| `synth_1024x1024.png (ct=2)` | 1024x1024 | 1.99 MiB | 4.00 MiB | **52.58 ms** | 19.9 Mpx/s | 76.1 MiB/s |
| `synth_1024x1024.bmp (24b BI_RGB)` | 1024x1024 | 3.00 MiB | 4.00 MiB | **4.19 ms** | 250.3 Mpx/s | 954.8 MiB/s |
| `synth_1024x1024_raw.tga (24b type 2)` | 1024x1024 | 3.00 MiB | 4.00 MiB | **10.05 ms** | 104.3 Mpx/s | 398.0 MiB/s |
| `synth_1024x1024_rle.tga (24b type 10)` | 1024x1024 | 2.90 MiB | 4.00 MiB | **11.18 ms** | 93.8 Mpx/s | 357.7 MiB/s |

Reproduce:

```sh
bazel build //bench:crate_bench
python3 bench/bench_crates.py \
  --bin bazel-bin/bench/crate_bench \
  --fixtures-dir <fixtures-dir> \
  --warmup 1 --iters 5
```
