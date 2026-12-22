# RatShade Language (`.rsl`) Specification — v0.2

`.rsl` is a small, pure, statically typed, **provably terminating** fragment shader DSL designed for engineering mesh diagnostics and studio previews in `ratshade`.

Because `.rsl` omits arbitrary loops, recursion, mutable state, and pointers, every type-checked shader terminates in at most `program.len()` bytecode steps, never indexes out of bounds, and produces a finite RGB color clamped to `[0.0, 1.0]`.

v0.2 adds typed top-level `param` uniform declarations with default expressions and compile-time override specialization while remaining 100% backwards-compatible with v0.1 shaders.

---

## 1. Lexical Tokens

- **Whitespace**: spaces, tabs, `\r`, `\n` (ignored).
- **Comments**: `//` to end of line.
- **Keywords**: `param`, `let`, `if`, `else`, `true`, `false`.
- **Identifiers**: `[A-Za-z_][A-Za-z0-9_]*` (type names `f32`, `vec2`, `vec3`, `vec4`, `bool` are recognized in `param` type annotations).
- **Float literals**: `[0-9]+(\.[0-9]+)?` (parsed as IEEE-754 `f32`).
- **Operators & delimiters**:
  - Unary: `-`, `!`
  - Multiplicative: `*`, `/`
  - Additive: `+`, `-`
  - Comparison: `<`, `<=`, `>`, `>=`, `==`, `!=`
  - Logical: `&&`, `||`
  - Assignment / binding: `=`
  - Punctuation: `(`, `)`, `{`, `}`, `,`, `:`, `;`, `.`
- **Swizzles / field access**: `.x`, `.y`, `.z`, `.w` (component access on vectors).

---

## 2. Grammar (EBNF)

```ebnf
shader      = { param_decl } program ;

param_decl  = "param" ident ":" type_name "=" expr ";" ;
type_name   = "f32" | "vec2" | "vec3" | "vec4" | "bool" ;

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

`param_decl` is permitted only at the top level before any `let_stmt` or root expression. No `while`, `for`, `loop`, mutation, user-defined recursion, or pointer operations exist in v0.2.

---

## 3. Static Type System & `param` Uniforms

Value types:

| Type | Representation | Notes |
|---|---|---|
| `f32` | 32-bit IEEE-754 float | Scalar |
| `vec2` | `(f32, f32)` | 2D vector (e.g. UVs) |
| `vec3` | `(f32, f32, f32)` | 3D vector / RGB color / barycentric |
| `vec4` | `(f32, f32, f32, f32)` | 4D vector |
| `bool` | boolean | Branch condition / facing flag |

### 3.1 `param` Uniform Declarations & Specialization

```rsl
param key_dir: vec3 = vec3(0.55, 0.78, 0.45);
param ambient: f32 = 0.18;
param exposure: f32 = 1.0;
```

Rules:

- **Unique names**: duplicate `param` names are rejected with `CompileError::TypeError`.
- **Always-checked defaults**: every `default_expr` is type-checked in declaration order and must match the declared type `T` (rejected with `CompileError::TypeError` even if an override is provided for that parameter).
- **Ordered chaining**: a `param` default expression may reference any previously declared `param` (which evaluates to its overridden value if overridden, or its default otherwise).
- **Override validation**: every supplied `ParamBinding` must name a declared `param` and carry a `Value` matching its declared `Ty`; unknown names or type mismatches are rejected with `CompileError::ParamError`. If the same parameter is overridden multiple times, the last binding wins.
- **Specialization lowering**: during `typecheck_with_params`, each `param` is lowered into a leading `TypedKind::Let { slot, init, body }` binding whose `init` is `TypedKind::LitConst(override_value)` when overridden or the checked `default_expr` otherwise. The resulting `TypedAst` remains a strict DAG (`valid_typed_ast`), so the compiler, bytecode VM, and AST≡VM equivalence proof apply unchanged.

### 3.2 CLI `--param` & Lighting Shortcut Mapping

- Inspect declared parameters of any preset or custom `.rsl` file:
  `ratshade --list-params -s wireframe` (prints `name<TAB>type`, one per line).
- Pass overrides with repeatable `--param <key=val>` flags:
  - `f32`: finite decimal float (e.g. `--param exposure=1.25`)
  - `vec2`: `x,y` (e.g. `--param uv_scale=2.0,2.0`)
  - `vec3`: `x,y,z` or `#RRGGBB` / `#RGB` hex color scaled `0..=255 -> 0.0..=1.0` (e.g. `--param wire_color=#c82828`)
  - `vec4`: `x,y,z,w`
  - `bool`: `true`, `false`, `1`, or `0` (e.g. `--param view_space=true`)
- Convenience lighting flags map directly onto matching shader `param` uniforms (explicit `--param` takes precedence if both are specified):
  - `--light-dir <x,y,z>` -> `key_dir`
  - `--ambient <f32>` -> `ambient`
  - `--exposure <f32>` -> `exposure`

### 3.3 Built-In Preset Parameters (v0.2 — 11 Presets)

| Preset | Parameters (with defaults) |
|---|---|
| `clay` | `key_dir: vec3 = (0.55, 0.78, 0.45)`, `fill_dir: vec3 = (-0.70, 0.25, 0.55)`, `rim_dir: vec3 = (-0.20, 0.45, -0.85)`, `base_color: vec3 = (0.76, 0.77, 0.79)`, `ambient: f32 = 0.18`, `exposure: f32 = 1.0` |
| `pbr` | `key_dir: vec3 = (0.55, 0.72, 0.58)`, `fill_dir: vec3 = (-0.72, 0.25, 0.52)`, `rim_dir: vec3 = (-0.22, 0.55, -0.80)`, `ambient: f32 = 1.0`, `exposure: f32 = 1.0` |
| `wireframe` | `key_dir: vec3 = (0.55, 0.78, 0.45)`, `wire_width: f32 = 1.25`, `wire_color: vec3 = (0.08, 0.11, 0.16)`, `wire_opacity: f32 = 0.78`, `exposure: f32 = 1.0` |
| `backface` | `key_dir: vec3 = (0.50, 0.75, 0.60)`, `wire_width: f32 = 0.9`, `front_color: vec3 = (0.24, 0.56, 0.86)`, `back_color: vec3 = (0.92, 0.18, 0.16)` |
| `normal` | `view_space: bool = false` |
| `uv_checker` | `tiles: f32 = 16.0`, `key_dir: vec3 = (0.45, 0.70, 0.55)`, `highlight_oob: bool = true` |
| `depth` | `wire_width: f32 = 0.75`, `wire_opacity: f32 = 0.20`, `invert: bool = false` |
| `albedo` | `exposure: f32 = 1.0`, `gamma: f32 = 0.454545` |
| `material_id` | `light_dir: vec3 = (0.45, 0.72, 0.53)`, `ambient: f32 = 0.25`, `exposure: f32 = 1.0`, `shading: f32 = 0.7` |
| `island_id` | `light_dir: vec3 = (0.45, 0.72, 0.53)`, `ambient: f32 = 0.25`, `exposure: f32 = 1.0`, `shading: f32 = 0.7` |
| `uv_layout` | `wire_color: vec3 = (0.15, 0.85, 0.95)`, `wire_width: f32 = 1.2`, `fill_color: vec3 = (0.16, 0.22, 0.30)`, `oob_color: vec3 = (0.95, 0.22, 0.18)` |

### 3.4 Expression Typing Rules

- `let x = e1; body`: `e1` must be well-typed with type `T`; `body` is checked with `x : T` in scope (shadowing allowed).
- `if c { t } else { e }`: `c : bool`, and `t` and `e` must have the same type `T`; result has type `T`.
- Arithmetic `+`, `-`, `*`, `/`:
  - `(f32, f32) -> f32`
  - `(vecN, vecN) -> vecN` (component-wise)
  - `(vecN, f32) -> vecN` and `(f32, vecN) -> vecN` (scalar broadcast)
- Division by zero is safe by definition: `safe_div(a, b)` yields `0.0` when `b == 0.0` or `!is_finite(b)`.
- Comparisons `<`, `<=`, `>`, `>=`: `(f32, f32) -> bool`.
- Equality `==`, `!=`: `(T, T) -> bool` for matching `T`.
- Logical `&&`, `||`, `!`: on `bool` only (`&&` and `||` short-circuit).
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
| `material_id` | `f32` | Material index (converted to `f32`) |
| `island_id` | `f32` | Connected-component mesh island index (converted to `f32`) |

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
  | ToBool(dst, src)
  | UnOp(dst, UnaryOp, src)
  | BinOp(dst, BinaryOp, lhs, rhs)
  | Call1(dst, Fn1, a)
  | Call2(dst, Fn2, a, b)
  | Call3(dst, Fn3, a, b, c)
  | Call4(dst, Fn4, a, b, c, d)
  | Swizzle(dst, src, Comp)
  | JumpIfFalse(cond, target_pc)   // strictly forward: target_pc > pc
  | Jump(target_pc)                // strictly forward: target_pc > pc
  | Return(src)
```

Key invariant: every jump target is **strictly forward** (`target_pc > pc`), and every register index satisfies `r < max_regs`.

- Step bound: execution terminates in at most `code.len()` steps.
- Memory safety: register reads and writes are guaranteed in-bounds.

---

## 7. Formal Verification Status (Machine-Checked in AnTT)

All core proof obligations are machine-checked in AnTT with **zero custom axioms**, **zero `unproved`**, and `proved = True`:

1. **`mesh_io` safety & index invariant (proved)**:
   - Parsers (`OBJ`, `PLY`, `STL`, `glTF`/`GLB`, `.blend`) run safely on arbitrary byte slices with no UB, no out-of-bounds access, and no panics.
   - Every emitted triangle index satisfies `i0 < vertices.len() ∧ i1 < vertices.len() ∧ i2 < vertices.len()`.
2. **`shader_dsl` totality, bounds safety & output clamping (proved)**:
   - Every well-typed `Program` terminates within `code.len()` steps (`eval_vm` is `#[total]`).
   - Every register read/write satisfies `reg < max_regs` and every branch jumps strictly forward (`pc < target ≤ code.len()`).
   - Returned `Rgb` channels are finite (`is_finite_rgb`) and clamped to `[0.0, 1.0]`.
3. **`shader_dsl` compiler equivalence for v0.1 & v0.2 `param` shaders (proved)**:
   - `eval_vm(compile(typed), ctx) ≡ eval_ast(typed, ctx)` — the flat bytecode VM produces bit-identical results to the reference AST interpreter for every fragment context `ctx` and every valid `TypedAst`.
   - Because `typecheck_with_params` lowers v0.2 `param` uniforms and overrides into standard DAG `TypedKind::Let` bindings and proves `specs.valid_typed_ast`, the full AST≡VM equivalence theorem holds automatically for all v0.2 shaders and override combinations without modifying the VM, compiler, or `Equiv.antt`.
4. **`rasterizer` bounds-free framebuffer writes (proved)**:
   - Every pixel coordinate `(x, y)` written during rasterization satisfies `x < fb.width ∧ y < fb.height`, eliminating inner-loop bounds checks while guaranteeing memory safety.
