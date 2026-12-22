# `shader_dsl`

Pure-Rattle, zero-dependency, provably terminating diagnostic fragment shader DSL (`.rsl` v0.2) with typed `param` uniforms, reference AST evaluator, flat register bytecode VM, and a **zero-axiom AnTT proof of `AST≡VM` equivalence**.

Part of [`ratshade`](../../README.md), usable standalone as a Bazel library target targeting `x86_64-linux` with [Rattle](https://github.com/anthropics/rattle). See [`docs/SHADER_DSL.md`](../../docs/SHADER_DSL.md) for the full language specification.

## Language & Runtime Features

- **Pure, loop-free fragment DSL (`.rsl` v0.2)**: Static types (`f32`, `vec2`, `vec3`, `vec4`, `bool`), `let` bindings, `if`/`else` expressions, short-circuit `&&`/`||`, scalar/vector broadcast arithmetic, `.x`/`.y`/`.z`/`.w` swizzles, safe division/sqrt/floor/pow/normalize/smoothstep, and barycentric `wireframe`.
- **Typed `param` uniforms**: Top-level `param <name>: <type> = <default_expr>;` declarations with ordered default chaining, always-checked defaults, override validation (`CompileError::ParamError`), and metadata introspection (`list_params`, `inspect_params`).
- **Dual execution engines**: Reference AST interpreter (`eval_ast`) and flat register bytecode VM (`compile` + `eval_vm`) operating with strictly-forward jumps (`target_pc > pc`) and bounded registers (`reg < max_regs`), plus `Instr::ToBool` for exact `&&`/`||` normalization.
- **Built-in presets**: Presets in [`shaders/`](../../shaders/) compile directly through `shader_dsl` with no FFI, no runtime `mmap`, and no dynamic allocation inside fragment evaluation loops.

## Explicit Limits

- **No control-flow loops or recursion**: No `while`, `for`, `loop`, mutation, pointers, or user-defined functions.
- **No trig or modulo operators**: Use `floor`/fractional arithmetic and the built-in intrinsics documented in [`docs/SHADER_DSL.md`](../../docs/SHADER_DSL.md).
- **Resource bounds**: `MAX_DEPTH = 128`, `MAX_NODES = 16384`, and `max_locals <= 16384`.
- **Output contract**: Root expression must type-check as `vec3`; returned `Rgb` channels are sanitized and clamped to finite `[0.0, 1.0]`.
- **Target**: `#![targets("x86_64-linux")]`.

## Bazel Usage

Zero external dependencies beyond `@rattle//library/std`. `//crates/shader_dsl:shader_dsl` is exported with `visibility = ["//visibility:public"]` (`module(name = "ratshade", version = "1.1.0")`).

In-repo usage:

```starlark
rattle_binary(
    name = "my_tool",
    o3 = True,
    deps = [
        "//crates/shader_dsl",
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

Then depend on `@ratshade//crates/shader_dsl` in your `BUILD.bazel`:

```starlark
rattle_binary(
    name = "my_tool",
    o3 = True,
    deps = [
        "@ratshade//crates/shader_dsl",
        "@rattle//library/std",
    ],
)
```

## Public API

Re-exported from `crates/shader_dsl/src/lib.rt`:

```rust
pub fn inspect_params(source: &[u8]) -> Result<Vec<ParamSpec>, CompileError>;

pub fn parse_and_typecheck_with_params(
    source: &[u8],
    overrides: &[ParamBinding],
) -> Result<TypedAst, CompileError>
    ensures valid { (t : _) → result ≡ Ok t → specs.valid_typed_ast t };

pub fn parse_and_typecheck(source: &[u8]) -> Result<TypedAst, CompileError>
    ensures valid { (t : _) → result ≡ Ok t → specs.valid_typed_ast t };

pub fn parse_and_compile_with_params(
    source: &[u8],
    overrides: &[ParamBinding],
) -> Result<Program, CompileError>
    ensures valid { (p : _) → result ≡ Ok p → specs.valid_program p };

pub fn parse_and_compile(source: &[u8]) -> Result<Program, CompileError>
    ensures valid { (p : _) → result ≡ Ok p → specs.valid_program p };

#[total]
pub fn eval_ast_vm_equiv(ast: &TypedAst, ctx: &FragCtx) -> (Rgb, Rgb)
    requires ast_ok { specs.valid_typed_ast ast.now }
    ensures equiv { result.0 ≡ result.1 };
```

Also re-exported from submodules: `parse`, `typecheck`, `typecheck_with_params`, `list_params`, `compile`, `eval_ast`, `eval_vm`, `Ast`, `ExprNode`, `ParamDecl`, `TypedAst`, `TypedKind`, `TypedNode`, `Instr`, `Program`, `FragCtx`, `InputKind`, `ParamSpec`, `ParamBinding`, `Rgb`, `Ty`, `Value`, `UnaryOp`, `BinaryOp`, `Comp`, `Builtin1..4`, `CompileError`, `MAX_DEPTH`, and `MAX_NODES`.

## Machine-Checked AnTT Guarantees

`//crates/shader_dsl` and `//crates/shader_dsl:shader_dsl_test` build and verify with default `proved = True` (zero `proved = False`, zero `unproved`, zero custom axioms):

- **Zero-axiom `AST≡VM` equivalence (`proofs/Equiv.antt`)**: `compile` and `eval_ast_vm_equiv` prove `denote_vm (compile ast) ctx ≡ denote_ast ast ctx` (`result.0 ≡ result.1`) for every `valid_typed_ast` and `FragCtx`, backed by deterministic IEEE-754 specification twins (`specs/Primitives.antt`) and compositional `ExecSegment` proofs (`specs/Semantics.antt`).
- **`param` uniforms keep the proof unchanged**: `typecheck_with_params` lowers every declared `param` (using either its override literal or type-checked default expression) into leading `TypedKind::Let` DAG bindings preserving `valid_typed_ast`, so all v0.2 parameterized shaders inherit the exact zero-axiom equivalence proof without weakening `Equiv.antt`.
- **Termination & bounds safety**: `#[total]` on `eval_ast`, `eval_vm`, `compile`, and `eval_ast_vm_equiv`; `valid_typed_ast` enforces `max_locals ≤ 16384` and strict DAG ordering (`child < idx`); `valid_program` enforces `reg < max_regs` and strictly-forward jumps (`pc < target ≤ code.len()`), guaranteeing termination in at most `code.len()` steps.
- **Output sanitization**: Returned `Rgb` channels satisfy `is_finite_rgb` and lie in `[0.0, 1.0]`.

## Tests

Unit tests in `src/tests.rt` cover lexing, parsing, static type-checking, v0.2 `param` declaration/override specialization, bytecode compilation invariants, `AST≡VM` equivalence, and built-in presets in `shaders/`.

```sh
bazel test //crates/shader_dsl:shader_dsl_test
```
