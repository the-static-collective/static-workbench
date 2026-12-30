"""Optional archive-backed restoration controls; never fetches inputs."""
import argparse
import tempfile
from pathlib import Path
import hydrate

def run(first,second):
    with tempfile.TemporaryDirectory() as td:
        td=Path(td)
        target=td/"restore"
        r=hydrate.hydrate(first,second,target)
        assert r["status"]=="STAGED_ONLY" and r["authority"]=="none" and r["donor_objects"]==110
        # Existing destinations and changed archives must fail without modifying restored state.
        before=(target/"001/MANIFEST.json").read_bytes()
        try:
            hydrate.hydrate(first,second,target)
        except ValueError:
            pass
        else:
            raise AssertionError("overwrite accepted")
        assert (target/"001/MANIFEST.json").read_bytes()==before
        tamper=td/"changed.zip"
        tamper.write_bytes(Path(first).read_bytes()+b"altered")
        for a,b,name in [(tamper,second,"bad-first"),(first,tamper,"bad-second"),(td/"missing",second,"missing-first")]:
            try:
                hydrate.hydrate(a,b,td/name)
            except ValueError:
                pass
            else:
                raise AssertionError("invalid source admitted")
            assert not (td/name).exists()
        print("5 restoration checks passed")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("first");p.add_argument("second")
    a=p.parse_args()
    run(a.first,a.second)
