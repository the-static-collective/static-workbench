# Python translation route pass

Five shared Python programs are the proposed finite comparison set. They cover integer arithmetic, a branch, a bounded loop, string concatenation, and truthiness with a negative index. Each route should run the original Python source, emit its target, compile or interpret the target using the donor's required runtime, then compare exit status and stdout. A missing tool, unsupported construct, compile error, runtime error, mismatch, or pass gets its own receipt disposition; upstream skipped cases count as not passed.

## Pinned candidates

| Route | Source pin | Target/runtime |
|---|---|---|
| py2many → Rust | `py2many/py2many@937d999ad29161b4e0a0f6d88ace16cfd42b05e2` | Rust; compiler/runtime prerequisites |
| py2many → C++ | `py2many/py2many@937d999ad29161b4e0a0f6d88ace16cfd42b05e2` | C++17 |
| Pytra → Rust | `yaneurao/Pytra@9f341e04fefd8eacac1081c59e80f4042ee80a6f` | Rust plus Pytra runtime |
| Pytra → C++ | `yaneurao/Pytra@9f341e04fefd8eacac1081c59e80f4042ee80a6f` | C++ plus Pytra runtime |
| Transcrypt → JavaScript | `TranscryptOrg/Transcrypt@32b216bcd3cb08c81645528c1a108a78be0b2325` | JavaScript plus Transcrypt runtime |

Pins are source snapshots, not endorsements of every advertised backend. In particular, tests that skip targets after compiler failure do not count as differential passes. The truth/index case checks semantics that simple integer demos miss.

The Python route catalog is in `fixtures/python-routes.json`. These remain candidate Human Terminal capabilities until each real translation and comparison emits a passing receipt. Compilation-to-native projects such as Cython, mypyc, or Codon form a separate task family from source-to-source translation.

## Broader language network

Treat each supported conversion as an independently tested directed edge. Haxe and Fable are source-language hubs with multiple output targets; C2Rust is a specialized C-to-Rust migration tool. A path composed from multiple translators is a new route and needs end-to-end behavior evidence; edge availability does not establish arbitrary-language transitivity.

