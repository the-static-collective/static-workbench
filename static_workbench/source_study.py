"""Read Python as inert evidence and compare a small vocabulary of AST shapes."""
from __future__ import annotations

import ast
from collections import Counter
from hashlib import sha256
from html import escape
from io import BytesIO
from pathlib import PurePosixPath
import re
import stat
import symtable
import zlib
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

MAX_SOURCE_UPLOAD = 1_048_576
MAX_SOURCE_FILE = 96_000
MAX_TOTAL_TEXT = 240_000
MAX_MATCHES = 192
PATH = re.compile(r"[a-zA-Z0-9_.@ /-]{1,200}")


def _sha(data):
    return sha256(data).hexdigest()


def _files(raw, kind):
    from .book_intake import BookError

    if not 0 < len(raw) <= MAX_SOURCE_UPLOAD:
        raise BookError("Choose a source file or archive no larger than 1 MiB.")
    if kind == "py":
        if len(raw) > MAX_SOURCE_FILE:
            raise BookError("One Python file cannot exceed 96 KB.")
        return [("source.py", raw)]
    if kind != "zip":
        raise BookError("Choose a Python file or source ZIP.")
    try:
        with ZipFile(BytesIO(raw)) as archive:
            entries = archive.infolist()
            if len(entries) > 256:
                raise BookError("Source ZIP has too many members.")
            names, sources, total = set(), [], 0
            for entry in entries:
                name = entry.orig_filename
                parts = name.removesuffix("/").split("/")
                mode = stat.S_IFMT(entry.external_attr >> 16) if entry.create_system == 3 else 0
                if (not PATH.fullmatch(name) or any(s in ("", ".", "..") for s in parts)
                        or entry.flag_bits & 1 or mode not in (0, stat.S_IFREG, stat.S_IFDIR)
                        or name.removesuffix("/") in names):
                    raise BookError("Unsafe or duplicate source archive member.")
                names.add(name.removesuffix("/"))
                if entry.is_dir() or PurePosixPath(name).suffix.lower() != ".py":
                    continue
                if (len(sources) == 32 or entry.file_size > MAX_SOURCE_FILE
                        or entry.compress_type not in (ZIP_STORED, ZIP_DEFLATED)):
                    raise BookError("Python source entries exceed supported file limits.")
                with archive.open(entry) as stream:
                    data = stream.read(MAX_SOURCE_FILE + 1)
                total += len(data)
                if len(data) != entry.file_size or total > MAX_TOTAL_TEXT:
                    raise BookError("Source ZIP exceeds the expanded Python text limit.")
                sources.append((name, data))
    except (BadZipFile, NotImplementedError, OSError, RuntimeError, EOFError, zlib.error) as exc:
        raise BookError("Cannot read this source ZIP.") from exc
    if not sources:
        raise BookError("No Python files found in this ZIP.")
    return sorted(sources)


def _attr(node, module_aliases, name):
    return (isinstance(node, ast.Attribute) and node.attr == name
            and isinstance(node.value, ast.Name) and node.value.id in module_aliases)


def _constant(node):
    return node.value if isinstance(node, ast.Constant) else None


def _click_module_sites(source, module, nodes):
    """Return direct module call sites with one earlier, unambiguous import.

    This is a bounded evidence rule, not Python name resolution. Calls in
    nested or conditional sites stay visible as leads, not corroboration.
    """
    try:
        symbols = symtable.symtable(source, "<source study>", "exec")
    except (SyntaxError, ValueError, RecursionError):
        return set()
    imports = Counter(a.asname or a.name.split(".")[0] for n in nodes
                      if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names)
    if "*" in imports:
        return set()
    uncertain = {name for n in nodes if isinstance(n, ast.Global) for name in n.names}
    direct, sites = {}, set()
    for node in module.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for a in node.names:
                shape = ("module" if isinstance(node, ast.Import) and a.name == "click"
                         else "option" if isinstance(node, ast.ImportFrom)
                         and node.level == 0 and node.module == "click" and a.name == "option"
                         else None)
                if shape:
                    name = a.asname or a.name
                    symbol = symbols.lookup(name)
                    if imports[name] == 1 and name not in uncertain and not symbol.is_assigned():
                        direct[name] = shape
        candidates = (node.decorator_list if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                      else [node.value] if isinstance(node, (ast.Expr, ast.Assign, ast.AnnAssign)) else [])
        for call in candidates:
            if not isinstance(call, ast.Call):
                continue
            fn = call.func
            if ((isinstance(fn, ast.Name) and direct.get(fn.id) == "option")
                    or (isinstance(fn, ast.Attribute) and fn.attr == "option"
                        and isinstance(fn.value, ast.Name) and direct.get(fn.value.id) == "module")):
                sites.add(call)
    return sites


def _scan(source):
    try:
        module = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError):
        return "SYNTAX_NOT_PARSED", [], []
    # Intentionally syntactic: direct import names and simple constructor assignments.
    nodes = list(ast.walk(module))
    arg_aliases, click_aliases, arg_constructors, click_options = set(), set(), set(), set()
    for node in nodes:
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "argparse":
                    arg_aliases.add(alias.asname or alias.name)
                if alias.name == "click":
                    click_aliases.add(alias.asname or alias.name)
        if isinstance(node, ast.ImportFrom) and node.level == 0:
            for binding in node.names:
                if node.module == "argparse" and binding.name == "ArgumentParser":
                    arg_constructors.add(binding.asname or binding.name)
                if node.module == "click" and binding.name == "option":
                    click_options.add(binding.asname or binding.name)
    parsers = set()
    for node in nodes:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            fn = node.value.func
            if _attr(fn, arg_aliases, "ArgumentParser") or (isinstance(fn, ast.Name) and fn.id in arg_constructors):
                parsers.update(t.id for t in node.targets if isinstance(t, ast.Name))
    click_sites = _click_module_sites(source, module, nodes)
    result, leads = [], []
    for node in nodes:
        if not isinstance(node, ast.Call) or any(k.arg is None for k in node.keywords):
            continue
        kw, fn = {k.arg: _constant(k.value) for k in node.keywords}, node.func
        # Paired flags, dynamic names and custom Click flag_value are deliberately excluded.
        if not any(isinstance(_constant(a), str) and re.fullmatch(r"--[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", _constant(a))
                   for a in node.args):
            continue
        if (_attr(fn, parsers, "add_argument") and kw.get("action") in ("store_true", "store_false")):
            result.append(("cli.boolean-switch", "argparse.switch", "on" if kw["action"] == "store_true" else "off", node.lineno))
        elif ((_attr(fn, click_aliases, "option") or (isinstance(fn, ast.Name) and fn.id in click_options))
              and kw.get("is_flag") is True and "flag_value" not in kw):
            (result if node in click_sites else leads).append(
                ("cli.boolean-switch", "click.switch", "unspecified", node.lineno))
    for node in module.body:
        if isinstance(node, ast.If) and isinstance(node.test, ast.Compare):
            test = node.test
            if (isinstance(test.left, ast.Name) and test.left.id == "__name__"
                    and len(test.ops) == 1 and isinstance(test.ops[0], ast.Eq)
                    and _constant(test.comparators[0]) == "__main__"):
                result.append(("python.main-guard", "python.module-entry", "not-applicable", node.lineno))
    def ordered(rows):
        return sorted(set(rows), key=lambda r: (r[3], r[0], r[1], r[2]))

    return "STATIC_SYNTAX_ONLY", ordered(result), ordered(leads)


def _epub(files):
    out = BytesIO()
    with ZipFile(out, "w") as archive:
        def put(name, value):
            archive.writestr(ZipInfo(name), value)
        put("mimetype", "application/epub+zip")
        put("META-INF/container.xml", '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="study.opf"/></rootfiles></container>')
        ids = range(len(files))
        manifest = "".join(f'<item id="s{i}" href="s{i}.xhtml" media-type="application/xhtml+xml"/>' for i in ids)
        spine = "".join(f'<itemref idref="s{i}"/>' for i in ids)
        put("study.opf", '<package xmlns="http://www.idpf.org/2007/opf"><manifest>'
            + manifest + "</manifest><spine>" + spine + "</spine></package>")
        for i, (path, text) in enumerate(files):
            lines = text.splitlines()
            # Include original coordinates even when Book Study normalizes whitespace.
            chunks = [f"<p>{escape(path)} · lines {n+1}–{min(n+8,len(lines))} · "
                      + "\n".join(escape(s) for s in lines[n:n+8]) + "</p>"
                      for n in range(0, len(lines), 8)]
            put(f"s{i}.xhtml", "<html><body>" + "".join(chunks) + "</body></html>")
    return out.getvalue()


def read_source(raw, kind):
    from .book_intake import BookError, read_book

    files, meta, hits, leads, seen, truncated = [], [], {}, [], set(), False
    for section, (name, data) in enumerate(_files(raw, kind)):
        try:
            source = data.decode("utf-8-sig")
        except UnicodeError:
            raise BookError("Python study currently supports UTF-8 source only.") from None
        if "\x00" in source or len(source.splitlines()) > 5000:
            raise BookError("Source contains NUL bytes or exceeds the line limit.")
        files.append((name, source))
        status, observations, unresolved = _scan(source)
        key = _sha(data)
        meta.append({"section": section, "file": name, "file_sha256": key, "scan": status})
        for role, rows in (("evidence", observations), ("lead", unresolved)):
            for pattern, variant, direction, line in rows:
                tag = (key, pattern, variant, direction, line, role)
                if tag in seen:
                    continue
                if len(seen) >= MAX_MATCHES:
                    truncated = True
                    break
                seen.add(tag)
                record = {"file": name, "line": line, "file_sha256": key, "variant": variant,
                          "direction": direction}
                if role == "lead":
                    leads.append({**record, "pattern": pattern, "reason": "CLICK_BINDING_NOT_ESTABLISHED"})
                else:
                    hits.setdefault(pattern, []).append(record)
    book = read_book(_epub(files), "epub")
    groups = []
    for pattern, evidence in sorted(hits.items()):
        variants = sorted({hit["variant"] for hit in evidence})
        distinct = len({hit["file_sha256"] for hit in evidence})
        groups.append({"pattern": pattern, "variants": variants, "distinct_file_contents": distinct,
                       "status": "SHARED_SHAPE_NOT_TESTED" if distinct >= 2 and len(variants) >= 2 else "OBSERVED_NOT_TESTED",
                       "evidence": evidence})
    return {**book, "study_kind": "source", "source_files": meta, "pattern_cartridge": {
        "schema": "workbench.source-pattern-cartridge/v0",
        "input_sha256": _sha(raw), "snapshot_id": book["id"], "truncated": truncated,
        "patterns": groups, "syntax_leads": leads,
        "execution_permitted": False, "learner_updated": False,
    }}
