# RatShade Language (`.rsl`) Specification — v0.1

`.rsl` is a small, pure, statically typed, **provably terminating** fragment shader DSL designed for engineering mesh diagnostics in `ratshade`.

Because `.rsl` omits arbitrary loops, recursion, mutable state, and pointers, every type-checked shader terminates in at most `program.len()` bytecode steps, never indexes out of bounds, and produces a finite RGB color clamped to `[0.0, 1.0]`.

---

## 1. Lexical Tokens

- **Whitespace**: spaces, tabs, `\r`, `\n` (ignored).
- **Comments**: `//` to end of line.
- **Keywords**: `let`, `if`, `else`, `true`, `false`.
- **Identifiers**: `[A-Za-z_][A-Za-z0-9_]*`.
- **Float literals**: `[0-9]+(\.[0-9]+)?` (parsed as IEEE-754 `f32`).
- **Operators & delimiters**:
  - Unary: `-`, `!`
  - Multiplicative: `*`, `/`
  - Additive: `+`, `-`
  - Comparison: `<`, `<=`, `>`, `>=`, `==`, `!=`
  - Logical: `&&`, `||`
  - Assignment / binding: `=`
  - Punctuation: `(`, `)`, `{`, `}`, `,`, `;`, `.`
- **Swizzles / field access**: `.x`, `.y`, `.z`, `.w` (component access on vectors).

---

## 2. Grammar (EBNF)

```ebnf
program     = { let_stmt } expr ;

let_stmt    = "let" ident "=" expr ";" ;

expr        = if_expr
            | logic_or ;

if_expr     = "if" expr "{" program "}" "else" "{" program "}" ;

logic_or    = logic_and { "||" logic_and } ;
logic_and   = equality  { "&&" equality } ;
equality    = cmp       { ( "==" | "!=" ) cmp } ;
cmp         = additive  { ( "<" | "<=" | ">" | ">=" ) additive } ;
additive    = mult      { ( "+" | "-" ) mult } ;
mult        = unary     { ( "*" | "/" ) unary } ;
unary       = ( "-" | "!" ) unary
            | postfix ;
postfix     = primary { "." ( "x" | "y" | "z" | "w" ) } ;

primary     = float_lit
            | "true" | "false"
            | ident [ "(" [ expr { "," expr } ] ")" ]
            | "(" expr ")" ;
```

No `while`, `for`, `loop`, mutation, user-defined recursion, or pointer operations exist in v0.1.

---

## 3. Static Type System

Value types:

| Type | Representation | Notes |
|---|---|---|
| `f32` | 32-bit IEEE-754 float | Scalar |
| `vec2` | `(f32, f32)` | 2D vector (e.g. UVs) |
| `vec3` | `(f32, f32, f32)` | 3D vector / RGB color / barycentric |
| `vec4` | `(f32, f32, f32, f32)` | 4D vector |
| `bool` | boolean | Branch condition / facing flag |

Typing rules (summary):

- `let x = e1; body`: `e1` must be well-typed with type `T`; `body` is checked with `x : T` in scope (shadowing allowed).
- `if c { t } else { e }`: `c : bool`, and `t` and `e` must have the same type `T`; result has type `T`.
- Arithmetic `+`, `-`, `*`, `/`:
  - `(f32, f32) -> f32`
  - `(vecN, vecN) -> vecN` (component-wise)
  - `(vecN, f32) -> vecN` and `(f32, vecN) -> vecN` (scalar broadcast)
- Division by zero is safe by definition: `safe_div(a, b)` yields `0.0` when `b == 0.0` or `!is_finite(b)`.
- Comparisons `<`, `<=`, `>`, `>=`: `(f32, f32) -> bool`.
- Equality `==`, `!=`: `(T, T) -> bool` for matching `T`.
- Logical `&&`, `||`, `!`: on `bool` only.
- Field access `.x`, `.y` on `vec2`/`vec3`/`vec4`; `.z` on `vec3`/`vec4`; `.w` on `vec4`.
- Program output: root expression must have type `vec3` (interpreted as linear RGB; sanitized and clamped to `[0.0, 1.0]` on return).

---

## 4. Read-Only Fragment Diagnostic Inputs (`FragCtx`)

| Name | Type | Description |
|---|---|---|
| `pos` | `vec3` | Interpolated world-space shading position |
| `normal` | `vec3` | Interpolated smooth/shading unit normal |
| `face_normal` | `vec3` | Geometric flat triangle unit normal |
| `view_normal` | `vec3` | Camera/view-space shading unit normal (`+X` right, `+Y` up, `+Z` toward viewer) |
| `view_face_normal` | `vec3` | Camera/view-space flat triangle unit normal |
| `view_dir` | `vec3` | Normalized direction from fragment to camera |
| `uv` | `vec2` | Interpolated texture coordinates |
| `bary` | `vec3` | Triangle barycentric coordinates `(u, v, w)` |
| `depth` | `f32` | Normalized linear depth in `[0.0, 1.0]` |
| `front_facing` | `bool` | `true` if triangle winding faces camera |
| `face_id` | `f32` | Triangle index (converted to `f32`) |
| `tri_quality` | `f32` | Triangle aspect/equilateral quality metric in `[0.0, 1.0]` |
| `albedo` | `vec3` | Pre-sampled linear base color (`baseColorTexture * baseColorFactor`) |
| `alpha` | `f32` | Pre-sampled base color alpha in `[0.0, 1.0]` |
| `metallic` | `f32` | Pre-sampled metallic factor in `[0.0, 1.0]` |
| `roughness` | `f32` | Pre-sampled roughness factor in `[0.0, 1.0]` |
| `ao` | `f32` | Pre-sampled ambient occlusion factor in `[0.0, 1.0]` |
| `emissive` | `vec3` | Pre-sampled linear emissive radiance |
| `has_texture` | `bool` | `true` when the fragment belongs to a material with bound base color texture |

---

## 5. Built-In Pure Intrinsics

| Function | Signature | Semantics |
|---|---|---|
| `vec2` | `(f32, f32) -> vec2` | Construct `vec2` |
| `vec3` | `(f32) -> vec3` or `(f32, f32, f32) -> vec3` | Splat or construct `vec3` |
| `vec4` | `(f32) -> vec4` or `(f32, f32, f32, f32) -> vec4` | Splat or construct `vec4` |
| `dot` | `(vec3, vec3) -> f32` | Dot product |
| `cross` | `(vec3, vec3) -> vec3` | Cross product |
| `length` | `(vec3) -> f32` | Euclidean norm |
| `normalize` | `(vec3) -> vec3` | Unit vector (returns `vec3(0.0)` for zero/non-finite input) |
| `clamp` | `(f32, f32, f32) -> f32` or `(vec3, f32, f32) -> vec3` | Clamp to `[lo, hi]` |
| `mix` | `(f32, f32, f32) -> f32` or `(vec3, vec3, f32) -> vec3` | Linear interpolation `a * (1 - t) + b * t` |
| `smoothstep` | `(f32, f32, f32) -> f32` | Hermite interpolation on `[e0, e1]` (safe if `e0 == e1`) |
| `abs` | `(f32) -> f32` or `(vec3) -> vec3` | Component-wise absolute value |
| `min` | `(f32, f32) -> f32` or `(vec3, vec3) -> vec3` | Component-wise minimum |
| `max` | `(f32, f32) -> f32` or `(vec3, vec3) -> vec3` | Component-wise maximum |
| `pow` | `(f32, f32) -> f32` | Safe power (`0.0` if base <= 0 and non-integer/invalid) |
| `floor` | `(f32) -> f32` | Floor (used for procedural patterns such as UV checkerboards) |
| `wireframe` | `(vec3, f32) -> f32` | Anti-aliased edge mask in `[0.0, 1.0]` from `bary` and pixel width |

---

## 6. Flat Register Bytecode ISA

To avoid AST pointer chasing while remaining 100% pure Rattle (no runtime `mmap`/FFI JIT required), shaders compile to a linear sequence of `Instr` operating over a fixed-size register file bounded by `program.max_regs`.

```text
Instr :=
  | LoadConst(dst, Value)
  | LoadInput(dst, InputKind)
  | Copy(dst, src)
  | UnOp(dst, UnaryOp, src)
  | BinOp(dst, BinaryOp, lhs, rhs)
  | Call1(dst, Fn1, a)
  | Call2(dst, Fn2, a, b)
  | Call3(dst, Fn3, a, b, c)
  | Swizzle(dst, src, Comp)
  | JumpIfFalse(cond, target_pc)   // strictly forward: target_pc > pc
  | Jump(target_pc)                // strictly forward: target_pc > pc
  | Return(src)
```

Key invariant: every jump target is **strictly forward** (`target_pc > pc`), and every register index satisfies `r < max_regs`.

- Step bound: execution terminates in at most `code.len()` steps.
- Memory safety: register reads and writes are guaranteed in-bounds.

---

## 7. Formal Verification Obligations (v0.1 Targets)

The 4 core proof obligations proved in AnTT once crates transition from `--unproved` to `proved` + `o3 = True`:

1. **`mesh_io` safety & index invariant**:
   - `parse_obj` and `parse_ply` are `#[total]` on arbitrary byte slices (no UB, no OOB, no panic, guaranteed termination).
   - Every emitted triangle index satisfies `i0 < vertices.len() ∧ i1 < vertices.len() ∧ i2 < vertices.len()`.
2. **`shader_dsl` totality & output clamping**:
   - Every well-typed `Program` terminates within `code.len()` steps.
   - All register accesses satisfy `reg < max_regs`.
   - Returned `Rgb` channels are finite and satisfy `0.0 <= c && c <= 1.0`.
3. **`shader_dsl` compiler equivalence**:
   - `eval_vm(compile(ast), ctx) ≡ eval_ast(ast, ctx)` — the flat bytecode VM produces bit-identical results to the minimal reference AST interpreter for every fragment context `ctx` (same IEEE-754 primitives).
4. **`rasterizer` bounds-free framebuffer writes**:
   - Every pixel coordinate `(x, y)` written inside `render_tile` satisfies `x < fb.width ∧ y < fb.height`, eliminating inner-loop bounds checks while guaranteeing memory safety.
