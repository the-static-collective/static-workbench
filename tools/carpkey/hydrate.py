#!/usr/bin/env python3
"""Stage the released integration from clean sources and exact, separately held donor archives. No execution, fetching or installation."""
import argparse, hashlib, json, shutil, tempfile, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ARCHIVES = {
    "001": "2c66b552f38d3888142577918d57de25ff49f430220539e43792dc22edb5c5ee",
    "002": "5d2c7cca1db129ac6c16374c6e42e17b83362b6e262c669c2213522d406d02cd",
}
MAX_ARCHIVE = 10_000_000
def need(test, reason):
    if not test:
        raise ValueError(reason)
def digest(data):
    return hashlib.sha256(data).hexdigest()
def read_archive(path, gen):
    path = Path(path)
    need(path.is_file() and not path.is_symlink() and path.stat().st_size <= MAX_ARCHIVE, "missing/unsafe archive")
    data = path.read_bytes()
    need(digest(data) == ARCHIVES[gen], f"CARPKEY {gen} archive digest mismatch")
    return data
def member(z, name, expected):
    info = z.getinfo(name)
    need(info.file_size <= MAX_ARCHIVE and not info.is_dir(), "invalid archive entry")
    data = z.read(info)
    need(digest(data) == expected, f"member digest mismatch: {name}")
    return data
def hydrate(first, second, dest):
    import io
    raw1, raw2 = read_archive(first,"001"), read_archive(second,"002")
    dest = Path(dest).absolute()
    need(not dest.exists() and not dest.is_symlink() and dest.parent.is_dir(), "fresh destination with existing parent required")
    ancestry = json.loads((ROOT/"SOURCE-ANCESTRY.json").read_text())["files"]
    for name, row in ancestry.items():
        need(digest((ROOT/name).read_bytes()) == row["landed_sha256"], f"released text changed: {name}")
    with tempfile.TemporaryDirectory(dir=dest.parent,prefix="carpkey-stage-") as tmp:
        stage = Path(tmp)/"release"
        stage.mkdir()
        for name in ancestry:
            target = stage/name
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/name,target)
        manifest=json.loads((stage/"001/MANIFEST.json").read_bytes())
        with zipfile.ZipFile(io.BytesIO(raw1)) as z:
            for name in ("atlas","radar"):
                (stage/"001"/(name+".json")).write_bytes(member(z,"CARPKEY-001/"+name+".json",manifest[name+"_sha256"]))
            objects=stage/"001/objects";objects.mkdir()
            for group in manifest["groups"].values():
                for f in group["files"]:
                    name=f["sha256"]
                    need(len(name)==64 and all(c in "0123456789abcdef" for c in name),"invalid object address")
                    if not (objects/name).exists():
                        data=member(z,"CARPKEY-001/objects/"+name,name)
                        need(len(data)==f["bytes"],"object size mismatch")
                        (objects/name).write_bytes(data)
        donors=json.loads((stage/"002/DONORS.json").read_bytes())
        need(donors["ancestor_sha256"]==ARCHIVES["001"],"ancestor mismatch")
        (stage/"002/ANCESTOR-001.zip").write_bytes(raw1)
        with zipfile.ZipFile(io.BytesIO(raw2)) as z:
            for donor in donors["native"]:
                for f in donor["files"]:
                    name=f["local_path"]
                    p=Path(name)
                    need(not p.is_absolute() and ".." not in p.parts and p.parts[0]=="donors","bad donor path")
                    target=stage/"002"/p
                    target.parent.mkdir(parents=True,exist_ok=True)
                    target.write_bytes(member(z,"CARPKEY-002/"+name,f["sha256"]))
        need(not dest.exists(),"destination appeared")
        stage.rename(dest)
    return {"status":"STAGED_ONLY","authority":"none","donor_objects":len(list((dest/"001/objects").iterdir())),"source_files":len(ancestry)}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("first",type=Path)
    p.add_argument("second",type=Path)
    p.add_argument("destination",type=Path)
    args=p.parse_args()
    try:
        print(json.dumps(hydrate(args.first,args.second,args.destination),indent=2))
    except (ValueError,OSError,KeyError,zipfile.BadZipFile) as exc:
        p.exit(2,f"HOLD: {exc}\n")
if __name__=="__main__":
    main()
