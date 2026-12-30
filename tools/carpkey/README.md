# CARPKEY 001–002 — Keyring and Locksmith Loop
Recovered local integration source, synthetic specimens and replay harnesses. CARPKEY gathers source-pinned instruments, carries typed requests, verifies a bounded result and uses explicit local evidence to prefer a next route. A received packet or learned route never grants execution or installation authority.

This is an additive source landing. It deliberately does **not** redistribute the private portable archives, audio, opaque content-addressed objects, historical world data, receipt databases, or vendored cross-project source. Source ownership and individual donor license status were not independently resolved for bulk redistribution. The donor manifests preserve exact source coordinates and local object hashes. The original archive bytes remain in separately held recovery copies.

## Recover and run
Python 3.12+, Node 24+ for native TypeScript execution, a C compiler and Linux/WSL for the complete tests. No model, network, account, or npm install is needed for the local replay after the two original archives are obtained through authorized channels. The example destinations are fresh directories. Never execute untrusted code.

```sh
python hydrate.py /path/to/CARPKEY-001-KEYRING.zip /path/to/CARPKEY-002-LOCKSMITH.zip ../carpkey-local
cd ../carpkey-local/001
python keyring.py verify
python keyring.py list
python offline-linux.py python rehearse.py proof-001.json
cd ../002
python locksmith.py verify
python offline-linux.py python rehearse.py proof-002.json
python desk.py
```

The local desk listens on loopback (127.0.0.1:8095). All example data are fictional. Memory is opt-in and local; a returned Guild quest can reach REVIEW, not automatic independent acceptance. Use only explicitly authorized local ledgers, and never share private receipts or stores. The Linux syscall fence denies new socket/connect calls; it is **not a full sandbox**.

001 exposes fixed capability lookup, source-addressed recovery, typed transfer and independent compilation/verification. 002 adds bounded route preferences driven by attributable successful and failed local receipts. Neither performs arbitrary synthesis, proves organizational identity, operates a live settlement, or establishes generalized advantage.

`SOURCE-ANCESTRY.json` distinguishes exact recovered integration bytes from the fictional label adaptation. `001/MANIFEST.json` and `002/DONORS.json` are exact original manifests. `hydrate.py` verifies both entire archive hashes as well as each extracted donor and released source file, stages only the required material and never overwrites an existing destination. It does not fetch or execute anything. A Git checkout is not a replacement for the original donor archives; missing or altered inputs HOLD. 
