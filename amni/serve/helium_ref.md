HELIUM REFERENCE (real compiler hc 0.7; source files end in .amni; it is NOT Rust)
- Run: `hc file.amni` (compiles and runs). Check only: `hc check file.amni`. Executable: `hc build file.amni -o out`. WebAssembly: `hc build --web file.amni -o out.wasm` writes `out.wasm` and `helium.js`. Program arguments go after `--`: `hc file.amni -- 10`. `hc run file.amni` is the same as `hc file.amni`. `-DNAME=V` is a real runtime-define option, but pass inputs as program arguments after `--` and read them with args().
- Statements end in `;`, blocks use braces, `//` comments. `import std;` is implicit; add `import os;` (args() arg_count() read_file) or `import math;` (sqrt sin cos pow floor PI).
- Types are written WITHOUT a colon and results WITHOUT an arrow: `fn f(a int, b real) int`, `struct P { x real, y real }`, `var n int = 0;`. Types: int=i64 uint=u64 byte=u8 real=f64 bool i32 u32 f32.
- `let x = 1;` is immutable, `var x = 1;` is mutable. The last expression of a block is its value, so `fn sq(x int) int { x * x }` needs no return. `return v;` also works.
- `print(a, b, c)` joins its arguments with no separator and ends the line with a newline. There is no println!, no printf, no format placeholders, no std::io. `str(x)` converts to text.
- Loops: `for i in 0..n { }` (half open), `for x in xs { }`, `while c { }`, `loop { break; }`. Conditions need no parentheses: `if a > b { } else { }`; `if` can be a value when it has `else`.
- Arrays: `var xs int[>..] = [];` (growable) `xs.push(3);` `xs.len`. Fixed `int[7]`. Slice param `xs int[:]`. Strings are `byte[:]`.
- Text is a byte array: a literal is `const byte[:]`, `'a'` is an integer byte (no char type, no String, no .chars()). Build text with `var s byte[>..] = []; s.push(c); s.append("more");`, read `t[i]` and `t.len`, loop `for c in t { }`, and return it as `byte[>..]`. Byte math works: `if c >= 'a' && c <= 'z' { s.push(table[c - 'a']); }` where `table` is a string literal. Join arguments: `for i in 1..arg_count() { s.append(args()[i]); }`.
- Struct literal `P { x: 1.0, y: 2.0 }`; enums and `match` exist. Several results: `fn d(a int, b int) int, bool`; call `let v, ok = d(1, 2);`.
- Parse a text argument: `let v, ok = parse_int(args()[1]);` (args()[0] is the program path, user arguments start at index 1).
- main takes no parameters: `fn main() { }`. Real working example:
```amni
import os;
fn fib(n int) int {
	var a = 0;
	var b = 1;
	for i in 0..n { let c = a + b; a = b; b = c; }
	a
}
fn main() {
	var n = 10;
	if arg_count() > 1 { let v, ok = parse_int(args()[1]); if ok { n = v; } }
	for i in 0..n { print("F(", i, ") = ", fib(i)); }
}
```
- Real working text example (there is no ord(), chr(), char, String or .chars(); bytes are ints, and every empty array literal needs its type written, as in `var out byte[>..] = [];`):
```amni
import os;
fn shout(t const byte[:]) byte[>..] {
	var out byte[>..] = [];
	for c in t {
		if c >= 'a' && c <= 'z' { out.push(c - 32); } else { out.push(c); }
	}
	out
}
fn main() {
	var text byte[>..] = [];
	for i in 1..arg_count() { if i > 1 { text.push(' '); } text.append(args()[i]); }
	if text.len == 0 { text.append("hello there"); }
	print(shout(text));
}
```
- Graphics and UI live in modules `gfx` and `ui` (import gfx; import ui;), for example `ui::Context`, `gfx::Texture`, `gfx::mouse_pos()`. Never invent their functions; call helium_docs first. Amni-Gen is an image generator, not a Helium or WebAssembly toolchain.
GOOSE (github.com/aardappel/goose, compiler `goose file.goose`): same as Helium except types use a colon and results an arrow, and ints are i64: `fn fib(n: int) -> int { var a = 0; var b = 1; for i in 0..n { let c = a + b; a = b; b = c; } a }`, `fn main() { for i in 0..10 { print(fib(i), " "); } }`. In Goose use a fixed n instead of command-line arguments; do not copy Helium's args() code into Goose.
GOLD is plain English that compiles to Helium: header `use <pack>`, `into <file>`, then one dense English paragraph per function, built with `gold build f.gold`; it writes Helium, not wasm, and there is no `gold build f.gold -o out.wasm`. It is not a programming syntax.
