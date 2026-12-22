from __future__ import annotations

import hashlib
import json
import secrets
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path

from typing import Literal

from pydantic import BaseModel, Field, ConfigDict
from .maddloop import MaddloopStore, LoopConflict, LoopMissing
from .machine_book import MachineBook, BookMissing, BookConflict
from .first_door import FirstDoor, ArgConflict, ArgMissing
from .world_entry import WorldEntry
from .webz_native import WebzRegistryError, load_registry, resolve_webz_address, world_by_slug
from .webz_parcel import WebzParcelError, WebzParcelGate
from .webz_custody import WebzCustodyError, WebzCustodyGate
from .doorhouse import DoorHouse, DoorHouseConflict, DoorHouseMissing
from .doorhouse_relatte import RelatteApertureError, run_relatte_aperture
from .doorhouse_ghot import GHotApertureError, discover_ghot_bodies, assign_ghot_body
from .doorhouse_autodisco import (
    AutodiscoApertureError,
    assemble_broadcast_episode,
    build_audio_window,
    prepare_audio_look_twice,
    prepare_look_twice,
    run_audio_look_twice_dialogue,
    run_audio_look_twice_encounters,
    run_first_encounter,
    run_look_twice_dialogue,
    run_look_twice_encounters,
)

from .doorhouse_phonograph import (
    PhonographApertureError,
    admit_phonograph_answer_as_audio_window,
    phonograph_field_answer_available,
    run_phonograph_field_answer,
)
from .doorhouse_dogram import (
    DogramGenerationError,
    DogramListenerError,
    dogram_generation_delta_available,
    dogram_listener_delta_available,
    run_dogram_generation_delta,
    run_dogram_listener_delta,
)
import uvicorn
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from asyncio import Semaphore

from . import __version__
from .aperture import analyze_aperture
from .config import RootConfig, WorkbenchConfig, load_config
from .dogram_impact import ImpactDeskError, preview_impact, run_impact, read_report
from .graft_witness import GraftWitnessError, preview as preview_graft, measure as measure_graft
from .graft_round import preview_round, save_round
from .graft_draft import candidate_context, open_draft, save_draft
from .creator import creator_desk_status, search_sources
from .creator_shelf import CreatorShelf, CreatorConflict, preview_pack
from .maxhinal_dock import parse_ride
from .native_maxhinal import preview_fuels, spin, FuelConflict
from .broadcast import broadcast_door
from .banana_fork import BananaForkStore
from .field_station import compose_nearby_station_doors
from .field_return import FieldReturnStore, compose_field_return
from .field_reseed_crossing import (
    FieldReseedCrossingError,
    admit_field_reseed,
    assign_field_reseed_intent,
    cross_field_reseed,
    dispatch_field_reseed_intent,
    offer_field_reseed_assignment,
    read_field_reseed_dispatch_status,
)
from .lifestream_inbox import MomentInbox
from .journal import Journal, SenseFieldRecord
from .book_intake import MAX_BOOK, BookError, BookReaderUnavailable, read_book
from .source_study import MAX_SOURCE_UPLOAD
from .book_cartridge import StudyHold, StudyUnavailable, compare_local, compile_reviewed
from .house import build_house_status
from .groundkeeper import make_receipt as groundkeeper_first_ignition
from .machine import sample_machine
from .paths import PathOutsideRoot, resolve_under_root
from .repos import discover_repositories
from .schemas import (
    ApertureAnalyzeRequest,
    CreatorPackRequest,
    CreatorPackSaveRequest,
    CreatorDraftRequest,
    MaxhinalRideRequest,
    MaxhinalRideSaveRequest,
    NativeFuelRequest,
    NativeSpinRequest,
    DogramImpactRequest,
    DogramImpactRunRequest,
    GraftWitnessPreviewRequest,
    GraftWitnessRunRequest,
    GraftRoundPreviewRequest,
    GraftRoundSaveRequest,
    GraftDraftSaveRequest,
    ApertureHistoryResponse,
    ApertureRecordResponse,
    BootstrapResponse,
    ObjectResponse,
    RootInfo,
    LivingMomentImportRequest,
    LivingMomentDraftRequest,
)


class WebzMaterialDeliveryInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_sha256: str = Field(min_length=64, max_length=64)
    expected_crossing_id: str = Field(min_length=84, max_length=84)
    confirmation: Literal["DELIVER_VERIFIED_BYTES"]


class WebzParcelSendInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_sha256: str = Field(min_length=64, max_length=64)
    confirmation: Literal["SEND_TO_ORCHARD"]


class ArgSeedInput(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    text: str = Field(min_length=1, max_length=1200)


class ArgMachineInput(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    first_id: str = Field(min_length=32, max_length=32)
    second_id: str = Field(min_length=32, max_length=32)


class ArgWorldInput(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    machine_id: str = Field(min_length=32, max_length=32)
    seed_id: str = Field(min_length=32, max_length=32)
    rule: str = Field(min_length=1, max_length=1200)


class ArgDoorInput(BaseModel):
    world_id: str = Field(min_length=32, max_length=32)
    door: Literal["house", "maddloop", "machines"]


class WorldPlayInput(BaseModel):
    action: Literal["travel", "examine"]
    expected_room: Literal["threshold", "workshop", "garden", "archive"]
    target: Literal["threshold", "workshop", "garden", "archive",
                    "rule", "machine", "seed", "chronicle"]


class DoorHouseVersionInput(BaseModel):
    expected_world_version: int = Field(ge=0)


class FieldReturnInput(BaseModel):
    expected_field_state_id: str = Field(min_length=1, max_length=200)
    door_id: str = Field(min_length=1, max_length=200)
    disposition: Literal["take", "hold", "pass"]
    note: str = Field(default="", max_length=1200)


class GHotAssignmentInput(BaseModel):
    expected_offer_id: str = Field(min_length=1, max_length=200)
    selected_node_id: str = Field(min_length=1, max_length=200)


class GHotCarriedIntentAssignmentInput(BaseModel):
    expected_offer_id: str = Field(min_length=1, max_length=200)
    selected_node_id: str = Field(min_length=1, max_length=200)
    capability: str = Field(min_length=1, max_length=200)


class BananaForkCreateInput(BaseModel):
    expected_field_state_id: str = Field(min_length=1, max_length=200)
    participants: list[str] = Field(min_length=2, max_length=6)


class BananaForkReturnInput(BaseModel):
    booth_id: str = Field(min_length=1, max_length=200)
    booth_token: str = Field(min_length=1, max_length=200)
    door_id: str = Field(min_length=1, max_length=200)
    disposition: Literal["take", "hold", "pass"]
    note: str = Field(default="", max_length=1200)


class BananaRelationReturnInput(BaseModel):
    expected_field_state_id: str = Field(min_length=1, max_length=200)
    door_id: str = Field(min_length=1, max_length=200)
    disposition: Literal["take", "hold", "pass"]
    note: str = Field(default="", max_length=1200)


class AudioWindowInput(BaseModel):
    root_id: str = Field(min_length=1, max_length=64)
    relative_path: str = Field(min_length=1, max_length=512)
    start_ms: int = Field(ge=0, le=86_400_000)
    end_ms: int = Field(gt=0, le=86_400_000)
    window_label: str = Field(min_length=1, max_length=120)


class FolioCreateInput(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    purpose: str = Field(min_length=1, max_length=1200)
    loop_id: str = Field(min_length=32, max_length=32)
    expected_revision_id: str = Field(min_length=32, max_length=32)


class DominoBoardInput(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    folio_ids: list[str] = Field(min_length=2, max_length=8)


class GapPlanInput(BaseModel):
    gap_index: int = Field(ge=0, le=64)
    strategy: Literal[
        "invent_adapter", "find_existing", "replace_domino",
        "branch_route", "leave_open",
    ]
    title: str = Field(min_length=1, max_length=100)
    notes: str = Field(min_length=1, max_length=1200)


class MaddLayerInput(BaseModel):
    kind: Literal["text", "action_sketch", "historical_message", "media_reference"] = "text"
    label: str = Field(min_length=1, max_length=100)
    body: str = Field(min_length=1, max_length=2000)
    input_class: str = Field(default="note", min_length=1, max_length=80)
    input_port: str = Field(default="note", min_length=1, max_length=80)
    output_class: str = Field(default="note", min_length=1, max_length=80)
    output_port: str = Field(default="note", min_length=1, max_length=80)


class MaddCreateInput(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    layer: MaddLayerInput


class MaddOverdubInput(BaseModel):
    expected_revision_id: str = Field(min_length=32, max_length=32)
    layer: MaddLayerInput


class MaddBranchInput(BaseModel):
    expected_revision_id: str = Field(min_length=32, max_length=32)
    title: str = Field(min_length=1, max_length=100)


class MaddEncounterInput(BaseModel):
    expected_revision_id: str = Field(min_length=32, max_length=32)


def _host_name(value: str) -> str:
    value = value.strip().lower()
    if value.startswith("["):
        end = value.find("]")
        return value[1:end] if end != -1 else value
    if value.count(":") == 1:
        return value.rsplit(":", 1)[0]
    return value


def _find_root(config: WorkbenchConfig, root_id: str) -> RootConfig:
    for root in config.roots:
        if root.id == root_id:
            return root
    raise HTTPException(status_code=404, detail=f"unknown root: {root_id}")


def _inspect_object(config: WorkbenchConfig, root_id: str, relative_path: str) -> ObjectResponse:
    root = _find_root(config, root_id)
    try:
        resolved = resolve_under_root(root.path, relative_path)
    except (PathOutsideRoot, FileNotFoundError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not resolved.exists():
        raise HTTPException(status_code=404, detail="object does not exist")

    stat = resolved.stat()
    relative = resolved.relative_to(root.path.resolve(strict=True)).as_posix()
    if resolved.is_dir():
        entries = sorted(item.name for item in resolved.iterdir())[:200]
        return ObjectResponse(
            root_id=root_id,
            path=relative,
            kind="directory",
            size=None,
            mtime_ns=stat.st_mtime_ns,
            entries=entries,
        )

    preview: str | None = None
    truncated = False
    if resolved.is_file():
        with resolved.open("rb") as handle:
            data = handle.read(config.preview_bytes + 1)
        truncated = len(data) > config.preview_bytes
        data = data[: config.preview_bytes]
        if b"\x00" not in data:
            try:
                preview = data.decode("utf-8")
            except UnicodeDecodeError:
                preview = None

    return ObjectResponse(
        root_id=root_id,
        path=relative,
        kind="file" if resolved.is_file() else "other",
        size=stat.st_size,
        mtime_ns=stat.st_mtime_ns,
        preview=preview,
        preview_truncated=truncated,
    )



def _sense_field_response(record: SenseFieldRecord) -> ApertureRecordResponse:
    return ApertureRecordResponse(
        id=record.id,
        created_at=record.created_at,
        raw_text=record.raw_text,
        parent_id=record.parent_id,
        analysis=record.payload,
    )

def create_app(config: WorkbenchConfig | None = None) -> FastAPI:
    config = config or load_config()
    journal = Journal(config.state_dir / "workbench.sqlite3")
    creator_shelf = CreatorShelf(config.state_dir / "creator.sqlite3")
    moment_inbox = MomentInbox(config.state_dir / "lifestream.sqlite3", config)
    maddloop = MaddloopStore(config.state_dir / "maddloop.sqlite3")
    machine_book = MachineBook(config.state_dir / "machine_book.sqlite3", config.state_dir / "maddloop.sqlite3")
    first_door = FirstDoor(config.state_dir / "static_arg.sqlite3")
    world_entry = WorldEntry(config.state_dir / "static_arg.sqlite3")
    doorhouse = DoorHouse(config.state_dir / "doorhouse.sqlite3")
    field_returns = FieldReturnStore(config.state_dir / "field_returns.sqlite3")
    banana_forks = BananaForkStore(config.state_dir / "banana_forks.sqlite3")
    session_token = secrets.token_urlsafe(32)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        journal.append("workbench.started", {"version": __version__})
        yield

    app = FastAPI(title="Static Workbench", version=__version__, lifespan=lifespan)
    app.state.config = config
    app.state.journal = journal
    app.state.creator_shelf = creator_shelf
    app.state.moment_inbox = moment_inbox
    app.state.field_returns = field_returns
    app.state.banana_forks = banana_forks
    app.state.session_token = session_token

    web_dir = Path(__file__).resolve().parent / "web"
    webz_parcels = WebzParcelGate(config.state_dir, web_dir)
    webz_custody = WebzCustodyGate(webz_parcels)
    app.mount("/assets", StaticFiles(directory=web_dir), name="assets")

    allowed_hosts = {"127.0.0.1", "localhost", "::1", config.bind_host.lower()}

    @app.middleware("http")
    async def loopback_host_guard(request: Request, call_next):
        host = _host_name(request.headers.get("host", ""))
        if host not in allowed_hosts:
            return JSONResponse(status_code=400, content={"detail": "unapproved Host header"})
        return await call_next(request)

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(web_dir / "index.html")

    book_slots = Semaphore(2)

    def require_book_loopback(request: Request, content_type: str) -> None:
        host = request.headers.get("host", "")
        loopback = {"127.0.0.1", "localhost", "::1"}
        if (config.bind_host.lower() not in loopback or _host_name(host) not in loopback
                or request.client is None or request.client.host not in loopback):
            raise HTTPException(status_code=403, detail="Book study is available only on the local Workbench.")
        if (request.headers.get("origin") != f"http://{host}"
                or request.headers.get("x-workbench-study") != "book/v1"
                or request.headers.get("content-type") != content_type):
            raise HTTPException(status_code=403, detail="Open Book Study in your local Workbench.")
    @app.post("/api/human-terminal/learn-book")
    async def learn_book(request: Request, kind: str):
        require_book_loopback(request, "application/octet-stream")
        if kind not in ("epub", "pdf", "py", "zip"):
            raise HTTPException(status_code=400, detail="Choose an EPUB, PDF, Python file or source ZIP.")
        limit = MAX_SOURCE_UPLOAD if kind in ("py", "zip") else MAX_BOOK
        length = request.headers.get("content-length", "")
        if length and (not length.isascii() or not length.isdecimal() or len(length) > 10 or int(length) > limit):
            raise HTTPException(status_code=413, detail="Choose smaller study material (1 MiB for source, 20 MiB for books).")
        if book_slots.locked():
            raise HTTPException(status_code=429, detail="Another book is being read. Try again shortly.")
        async with book_slots:
            data = bytearray()
            async for chunk in request.stream():
                if len(data) + len(chunk) > limit:
                    raise HTTPException(status_code=413, detail="Choose smaller study material (1 MiB for source, 20 MiB for books).")
                data.extend(chunk)
            try:
                result = await run_in_threadpool(read_book, bytes(data), kind)
            except BookReaderUnavailable as exc:
                raise HTTPException(status_code=503, detail=str(exc)) from None
            except BookError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from None
        return JSONResponse(result, headers={"Cache-Control": "no-store"})

    comparison_slots = Semaphore(1)

    @app.post("/api/human-terminal/book-study/{operation}")
    async def book_study(request: Request, operation: str):
        require_book_loopback(request, "application/json")
        handlers = {"compare": compare_local, "compile": compile_reviewed}
        if operation not in handlers:
            raise HTTPException(status_code=404, detail="Unknown book study operation.")
        if comparison_slots.locked():
            raise HTTPException(status_code=429, detail="Another book study request is running.")
        async with comparison_slots:
            data = bytearray()
            async for chunk in request.stream():
                if len(data) + len(chunk) > 128_000:
                    raise HTTPException(status_code=413, detail="Book study request is too large.")
                data.extend(chunk)
            try:
                body = json.loads(data)
            except (ValueError, RecursionError):
                raise HTTPException(status_code=400, detail="Malformed book study request.") from None
            try:
                result = await run_in_threadpool(handlers[operation], body)
            except StudyUnavailable as exc:
                raise HTTPException(status_code=503, detail=str(exc)) from None
            except StudyHold as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from None
        return JSONResponse(result, headers={"Cache-Control": "no-store"})

    def _webz_registry():
        try:
            return load_registry(web_dir)
        except WebzRegistryError as exc:
            raise HTTPException(status_code=503, detail="webZ registry unavailable") from exc

    @app.get("/webz", include_in_schema=False)
    def webz_index():
        return FileResponse(web_dir / "webz.html")

    @app.get("/webz/world/{slug}", include_in_schema=False)
    def webz_world_page(slug: str):
        world = world_by_slug(slug, _webz_registry())
        if world is None:
            raise HTTPException(status_code=404, detail="webZ world not installed")
        # Slug is a closed allowlist, never an arbitrary filename.
        return FileResponse(web_dir / ("webz-" + slug + ".html"))

    @app.get("/api/webz/resolve")
    def webz_resolve(address: str = ""):
        return resolve_webz_address(address, _webz_registry())

    @app.get("/api/webz/worlds/{slug}")
    def webz_declaration(slug: str):
        world = world_by_slug(slug, _webz_registry())
        if world is None:
            raise HTTPException(status_code=404, detail="webZ world not installed")
        return world

    @app.get("/api/webz/custody/inbox")
    def webz_byte_custody_inbox():
        try:
            return {"parcels": webz_custody.inbox()}
        except (WebzCustodyError, WebzParcelError) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get("/api/webz/custody/{kind}/preview")
    def webz_byte_custody_preview(kind: str):
        try:
            return webz_custody.preview(kind)
        except (WebzCustodyError, WebzParcelError) as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/webz/custody/{kind}/proof")
    def webz_byte_custody_proof(kind: str):
        try:
            return webz_custody.proof(kind)
        except (WebzCustodyError, WebzParcelError) as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/webz/custody/{kind}/deliver")
    def webz_byte_custody_deliver(
        kind: str, payload: WebzMaterialDeliveryInput, request: Request,
    ):
        _creator_write_guard(request)
        try:
            repos = discover_repositories(config.roots, config.max_repo_depth)
            return webz_custody.deliver(
                kind, payload.expected_sha256, payload.expected_crossing_id,
                payload.confirmation, repos,
            )
        except (WebzCustodyError, WebzParcelError) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get("/api/webz/parcels/inbox")
    def webz_parcel_inbox():
        try:
            return {"parcels": webz_parcels.inbox()}
        except WebzParcelError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get("/api/webz/parcels/{kind}/preview")
    def webz_parcel_preview(kind: str):
        try:
            return webz_parcels.preview(kind)
        except WebzParcelError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/webz/parcels/{kind}/send")
    def webz_parcel_send(kind: str, payload: WebzParcelSendInput, request: Request):
        _creator_write_guard(request)
        try:
            repos = discover_repositories(config.roots, config.max_repo_depth)
            return webz_parcels.send(
                kind,
                payload.expected_sha256,
                payload.confirmation,
                repos,
            )
        except WebzParcelError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get("/api/webz/parcels/{kind}/proof")
    def webz_parcel_proof(kind: str):
        try:
            return webz_parcels.proof(kind)
        except WebzParcelError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/arg", include_in_schema=False)
    def static_arg_page():
        return FileResponse(web_dir / "arg.html")

    @app.get("/arg/world", include_in_schema=False)
    def static_arg_world_page():
        return FileResponse(web_dir / "arg-world.html")

    @app.get("/doorhouse", include_in_schema=False)
    def doorhouse_page():
        return FileResponse(web_dir / "doorhouse.html")

    @app.get("/lifestream", include_in_schema=False)
    def lifestream_page():
        return FileResponse(web_dir / "lifestream.html")

    @app.get("/machines", include_in_schema=False)
    def machine_book_page():
        return FileResponse(web_dir / "machines.html")

    def _book_call(action):
        try:
            return action()
        except (BookMissing, LoopMissing) as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (BookConflict, LoopConflict) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/machines/folios")
    def machine_folios():
        return {"folios": machine_book.folios()}

    @app.get("/api/machines/folios/{folio_id}")
    def machine_folio(folio_id: str):
        return _book_call(lambda: machine_book.folio(folio_id))

    @app.post("/api/machines/folios")
    def machine_folio_record(payload: FolioCreateInput, request: Request):
        _creator_write_guard(request)
        result = _book_call(lambda: machine_book.record_folio(
            payload.title, payload.purpose, payload.loop_id, payload.expected_revision_id
        ))
        journal.append("machines.folio_recorded", {
            "folio_id": result["id"], "source_loop_id": result["loop_id"],
            "revision_id": result["revision_id"],
        })
        return result

    @app.get("/api/machines/boards")
    def machine_boards():
        return {"boards": machine_book.boards()}

    @app.get("/api/machines/boards/{board_id}")
    def machine_board(board_id: str):
        return _book_call(lambda: machine_book.board(board_id))

    @app.post("/api/machines/boards")
    def machine_board_record(payload: DominoBoardInput, request: Request):
        _creator_write_guard(request)
        result = _book_call(lambda: machine_book.compose(payload.title, payload.folio_ids))
        journal.append("machines.board_recorded", {
            "board_id": result["id"], "status": result["result"]["status"],
        })
        return result

    @app.get("/api/machines/boards/{board_id}/gap-plans")
    def machine_gap_plans(board_id: str):
        return {"plans": _book_call(lambda: machine_book.gap_plans(board_id))}

    @app.post("/api/machines/boards/{board_id}/gap-plans")
    def machine_gap_plan_record(board_id: str, payload: GapPlanInput, request: Request):
        _creator_write_guard(request)
        result = _book_call(lambda: machine_book.plan_gap(
            board_id, payload.gap_index, payload.strategy, payload.title, payload.notes
        ))
        journal.append("machines.gap_plan_recorded", {
            "board_id": board_id, "gap_plan_id": result["id"],
            "strategy": result["strategy"],
        })
        return result

    @app.get("/maddloop", include_in_schema=False)
    def maddloop_page():
        return FileResponse(web_dir / "maddloop.html")

    def _madd_call(action):
        try:
            return action()
        except LoopMissing as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except LoopConflict as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/maddloop/loops")
    def maddloop_list():
        return {"loops": maddloop.list()}

    @app.get("/api/maddloop/loops/{loop_id}")
    def maddloop_get(loop_id: str):
        return _madd_call(lambda: maddloop.get(loop_id))

    @app.post("/api/maddloop/loops")
    def maddloop_create(payload: MaddCreateInput, request: Request):
        _creator_write_guard(request)
        result = _madd_call(lambda: maddloop.create(payload.title, payload.layer.model_dump()))
        journal.append("maddloop.recorded", {"loop_id": result["id"], "revision_id": result["head_revision_id"]})
        return result

    @app.post("/api/maddloop/loops/{loop_id}/overdub")
    def maddloop_overdub(loop_id: str, payload: MaddOverdubInput, request: Request):
        _creator_write_guard(request)
        result = _madd_call(lambda: maddloop.overdub(loop_id, payload.expected_revision_id, payload.layer.model_dump()))
        journal.append("maddloop.overdubbed", {"loop_id": loop_id, "revision_id": result["head_revision_id"]})
        return result

    @app.post("/api/maddloop/loops/{loop_id}/branch")
    def maddloop_branch(loop_id: str, payload: MaddBranchInput, request: Request):
        _creator_write_guard(request)
        result = _madd_call(lambda: maddloop.branch(loop_id, payload.expected_revision_id, payload.title))
        journal.append("maddloop.branched", {"parent_loop_id": loop_id, "loop_id": result["id"]})
        return result

    @app.post("/api/maddloop/loops/{loop_id}/encounters")
    def maddloop_encounter(loop_id: str, payload: MaddEncounterInput, request: Request):
        _creator_write_guard(request)
        result = _madd_call(lambda: maddloop.encounter(loop_id, payload.expected_revision_id))
        journal.append("maddloop.preview_encounter", {"loop_id": loop_id, "encounter_id": result["id"], "status": result["status"]})
        return result

    # STATIC-ARG-001: opt-in Workbench-local fiction; no external project effects.
    def _arg_call(action):
        try:
            return action()
        except ArgMissing as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ArgConflict as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get("/api/arg/state")
    def arg_state():
        return first_door.state()

    @app.post("/api/arg/enter")
    def arg_enter(request: Request):
        _creator_write_guard(request)
        return first_door.enter()

    @app.post("/api/arg/seeds")
    def arg_seed(payload: ArgSeedInput, request: Request):
        _creator_write_guard(request)
        result = _arg_call(lambda: first_door.seed(payload.title, payload.text))
        journal.append("arg.seed.created", {"artifact_id": result["id"]})
        return result

    @app.post("/api/arg/machines")
    def arg_machine(payload: ArgMachineInput, request: Request):
        _creator_write_guard(request)
        result = _arg_call(lambda: first_door.machine(
            payload.title, payload.first_id, payload.second_id
        ))
        journal.append("arg.machine.composed", {"artifact_id": result["id"]})
        return result

    @app.post("/api/arg/worlds")
    def arg_world(payload: ArgWorldInput, request: Request):
        _creator_write_guard(request)
        result = _arg_call(lambda: first_door.world(
            payload.title, payload.machine_id, payload.seed_id, payload.rule
        ))
        journal.append("arg.world.composed", {"artifact_id": result["id"]})
        return result

    @app.post("/api/arg/cross")
    def arg_cross(payload: ArgDoorInput, request: Request):
        _creator_write_guard(request)
        result = _arg_call(lambda: first_door.cross(payload.world_id, payload.door))
        journal.append("arg.door.visited", {
            "encounter_id": result["id"], "source_id": result["source_id"],
            "door": result["door"],
        })
        return result

    @app.get("/api/arg/worlds/{world_id}/play")
    def arg_world_play(world_id: str):
        return _arg_call(lambda: world_entry.play(world_id))

    @app.post("/api/arg/worlds/{world_id}/play")
    def arg_world_act(world_id: str, payload: WorldPlayInput, request: Request):
        _creator_write_guard(request)
        state = _arg_call(lambda: world_entry.act(
            world_id, payload.action, payload.expected_room, payload.target
        ))
        journal.append("arg.world.explored", {
            "world_id": world_id, "action": payload.action,
            "room_id": state["room_id"],
        })
        return state

    # HOUSE-REMEMBERS-DOORS-001: local playable crossing loop.
    def _doorhouse_call(action):
        try:
            return action()
        except DoorHouseMissing as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except DoorHouseConflict as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get("/api/doorhouse/state")
    def doorhouse_state():
        return doorhouse.state()

    def _current_field_state():
        house_state = doorhouse.state()
        repos = discover_repositories(config.roots, config.max_repo_depth)
        broadcast = broadcast_door(config, repos)
        phonograph = phonograph_field_answer_available(repos)
        dogram = dogram_generation_delta_available(repos)
        listener_dogram = dogram_listener_delta_available(repos)
        try:
            moments = moment_inbox.list_moments()
        except (ValueError, OSError, TypeError, UnicodeError):
            moments = []
        return compose_nearby_station_doors(
            house_state,
            broadcast,
            moments,
            repos,
            phonograph=phonograph,
            dogram=dogram,
            listener_dogram=listener_dogram,
            field_receivers=field_returns.receiver_field_state(),
        )

    @app.get("/api/doorhouse/field-station")
    def doorhouse_field_station():
        return _current_field_state()

    @app.get("/api/doorhouse/field-station/returns")
    def doorhouse_field_returns():
        return {"returns": field_returns.latest()}

    @app.post("/api/doorhouse/field-station/returns")
    def doorhouse_field_return(payload: FieldReturnInput, request: Request):
        _creator_write_guard(request)
        current = _current_field_state()
        if payload.expected_field_state_id != current.get("field_state_id"):
            raise HTTPException(
                status_code=409,
                detail="field changed since this door was shown; refresh before choosing",
            )
        try:
            receipt = compose_field_return(
                current,
                payload.door_id,
                payload.disposition,
                payload.note,
            )
            stored = field_returns.save(receipt)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        journal.append("field.return.recorded", {
            "receipt_id": stored["receipt_id"],
            "field_state_id": stored["field_state_id"],
            "door_id": stored["door_id"],
            "disposition": stored["disposition"],
            "reseed_id": (
                stored.get("reseed", {}).get("reseed_id")
                if isinstance(stored.get("reseed"), dict)
                else None
            ),
        })
        return stored

    @app.get("/api/doorhouse/banana-forks")
    def doorhouse_banana_forks():
        return {"forks": banana_forks.list(include_tokens=True)}

    @app.post("/api/doorhouse/banana-forks")
    def doorhouse_banana_fork_create(
        payload: BananaForkCreateInput,
        request: Request,
    ):
        _creator_write_guard(request)
        current = _current_field_state()
        if payload.expected_field_state_id != current.get("field_state_id"):
            raise HTTPException(
                status_code=409,
                detail="field changed before the Banana-Elf fork was opened",
            )
        try:
            fork = banana_forks.create(current, payload.participants)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        journal.append("banana_elf.fork.opened", {
            "fork_id": fork["fork_id"],
            "source_field_state_id": fork["source_field_state_id"],
            "signed_receipt_id": fork["source_consequence"].get(
                "signed_receipt_id"
            ),
            "booth_count": fork["booth_count"],
        })
        return fork

    @app.post("/api/doorhouse/banana-forks/{fork_id}/returns")
    def doorhouse_banana_fork_return(
        fork_id: str,
        payload: BananaForkReturnInput,
        request: Request,
    ):
        _creator_write_guard(request)
        try:
            ack = banana_forks.submit(
                fork_id,
                payload.booth_id,
                payload.booth_token,
                payload.door_id,
                payload.disposition,
                payload.note,
            )
            state = banana_forks.get(fork_id, include_tokens=True)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        journal.append("banana_elf.fork.returned", {
            "fork_id": fork_id,
            "booth_id": payload.booth_id,
            "submission_id": ack["submission_id"],
            "sealed": ack["sealed"],
            "status": ack["status"],
        })
        if state["status"] == "revealed":
            journal.append("banana_elf.fork.revealed", {
                "fork_id": fork_id,
                "return_count": len(state["returns"]),
                "take_descendant_count": len(state["take_descendants"]),
                "relation_field_state_id": state["relation_field"][
                    "field_state_id"
                ],
            })
        return {"ack": ack, "fork": state}

    @app.post("/api/doorhouse/banana-forks/{fork_id}/relation-returns")
    def doorhouse_banana_relation_return(
        fork_id: str,
        payload: BananaRelationReturnInput,
        request: Request,
    ):
        _creator_write_guard(request)
        try:
            receipt = banana_forks.compose_relation_return(
                fork_id,
                payload.expected_field_state_id,
                payload.door_id,
                payload.disposition,
                payload.note,
            )
            stored = field_returns.save(receipt)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        journal.append("banana_elf.relation.returned", {
            "fork_id": fork_id,
            "receipt_id": stored["receipt_id"],
            "door_id": stored["door_id"],
            "disposition": stored["disposition"],
            "reseed_id": (
                stored.get("reseed", {}).get("reseed_id")
                if isinstance(stored.get("reseed"), dict)
                else None
            ),
        })
        return stored

    @app.post("/api/doorhouse/field-station/returns/{receipt_id}/ghot/receive")
    def doorhouse_field_reseed_receive(receipt_id: str, request: Request):
        _creator_write_guard(request)
        try:
            stored = field_returns.get(receipt_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        try:
            repos = discover_repositories(config.roots, config.max_repo_depth)
            crossing = cross_field_reseed(
                stored,
                config.state_dir,
                repos,
            )
            receiver = field_returns.save_crossing(receipt_id, crossing)
        except FieldReseedCrossingError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        relatte = crossing["relatte"]
        hold = crossing["ghot_hold"]
        journal.append("field.reseed.received_held", {
            "field_return_id": receipt_id,
            "reseed_id": crossing["reseed_id"],
            "crossing_id": relatte["crossing"]["crossing_id"],
            "receive_receipt_id": relatte["receive_receipt"]["receipt_id"],
            "hold_receipt_id": relatte["disposition_receipt"]["receipt_id"],
            "ghot_hold_id": hold["hold_id"],
            "relatte_revision": crossing["pins"]["relatte"],
            "ghot_revision": crossing["pins"]["ghot"],
        })
        return receiver

    @app.post("/api/doorhouse/field-station/returns/{receipt_id}/ghot/admit")
    def doorhouse_field_reseed_admit(receipt_id: str, request: Request):
        _creator_write_guard(request)
        try:
            receiver = field_returns.receiver(receipt_id)
            if receiver is None or not isinstance(receiver.get("crossing"), dict):
                raise ValueError("field reseed HOLD is required before admission")
            repos = discover_repositories(config.roots, config.max_repo_depth)
            admission = admit_field_reseed(
                receiver["crossing"],
                config.state_dir,
                repos,
            )
            receiver = field_returns.save_admission(receipt_id, admission)
        except FieldReseedCrossingError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        ghot = admission["ghot_admission"]
        journal.append("field.reseed.ghot_admitted", {
            "field_return_id": receipt_id,
            "reseed_id": admission["reseed_id"],
            "admission_id": ghot["admission_id"],
            "intent_id": ghot["intent"]["intent_id"],
            "status": admission["status"],
            "semantic_effect": admission["semantic_effect"],
            "ghot_revision": admission["pins"]["ghot"],
        })
        return receiver

    @app.post(
        "/api/doorhouse/field-station/returns/{receipt_id}/ghot/assignment-offer"
    )
    def doorhouse_field_reseed_assignment_offer(
        receipt_id: str,
        request: Request,
    ):
        _creator_write_guard(request)
        try:
            receiver = field_returns.receiver(receipt_id)
            if receiver is None or not isinstance(receiver.get("admission"), dict):
                raise ValueError(
                    "field reseed admission is required before assignment offer"
                )
            repos = discover_repositories(config.roots, config.max_repo_depth)
            offered = offer_field_reseed_assignment(
                receiver["admission"],
                config.state_dir,
                repos,
            )
            receiver = field_returns.save_assignment_offer(
                receipt_id,
                offered,
            )
        except FieldReseedCrossingError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        ghot_offer = offered["ghot_offer"]
        eligible = sum(
            1
            for body in ghot_offer.get("bodies", [])
            for item in body.get("offers", [])
            if item.get("eligible") is True
        )
        journal.append("field.reseed.ghot_assignment_offered", {
            "field_return_id": receipt_id,
            "intent_id": offered["intent_id"],
            "offer_id": ghot_offer["offer_id"],
            "body_count": len(ghot_offer.get("bodies", [])),
            "eligible_pair_count": eligible,
            "ghot_revision": offered["pins"]["ghot"],
        })
        return receiver

    @app.post(
        "/api/doorhouse/field-station/returns/{receipt_id}/ghot/assign"
    )
    def doorhouse_field_reseed_assign(
        receipt_id: str,
        payload: GHotCarriedIntentAssignmentInput,
        request: Request,
    ):
        _creator_write_guard(request)
        try:
            receiver = field_returns.receiver(receipt_id)
            if (
                receiver is None
                or not isinstance(receiver.get("admission"), dict)
                or not isinstance(receiver.get("assignment_offer"), dict)
            ):
                raise ValueError(
                    "current GHoT assignment offer is required before assignment"
                )
            offered = receiver["assignment_offer"]
            offer_id = offered.get("ghot_offer", {}).get("offer_id")
            if offer_id != payload.expected_offer_id:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "GHoT assignment offer changed; review current "
                        "body/capability pairs before assigning"
                    ),
                )
            repos = discover_repositories(config.roots, config.max_repo_depth)
            assignment = assign_field_reseed_intent(
                receiver["admission"],
                offered,
                payload.selected_node_id,
                payload.capability,
                config.state_dir,
                repos,
            )
            receiver = field_returns.save_assignment(
                receipt_id,
                assignment,
            )
        except HTTPException:
            raise
        except FieldReseedCrossingError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        ghot_assignment = assignment["ghot_assignment"]
        journal.append("field.reseed.ghot_assigned", {
            "field_return_id": receipt_id,
            "intent_id": assignment["intent_id"],
            "assignment_id": ghot_assignment["assignment_id"],
            "selected_node_id": ghot_assignment["selected_node_id"],
            "capability": ghot_assignment["capability"],
            "status": assignment["status"],
            "semantic_effect": assignment["semantic_effect"],
            "ghot_revision": assignment["pins"]["ghot"],
        })
        return receiver

    @app.post(
        "/api/doorhouse/field-station/returns/{receipt_id}/ghot/dispatch"
    )
    def doorhouse_field_reseed_dispatch(
        receipt_id: str,
        request: Request,
    ):
        _creator_write_guard(request)
        receiver = field_returns.receiver(receipt_id)
        if receiver is None or not isinstance(receiver.get("assignment"), dict):
            raise HTTPException(
                status_code=400,
                detail="assignment-only receipt is required before dispatch",
            )
        if receiver.get("dispatch") is not None:
            return receiver

        repos = discover_repositories(config.roots, config.max_repo_depth)
        assignment = receiver["assignment"]
        try:
            dispatch = dispatch_field_reseed_intent(
                assignment,
                config.state_dir,
                repos,
            )
            receiver = field_returns.save_dispatch(
                receipt_id,
                dispatch,
            )
        except FieldReseedCrossingError as exc:
            # A failed invocation may still have crossed into PREPARED state.
            # Read receiver truth before surfacing the error so ambiguity is
            # durable and cannot become a hidden retry button.
            try:
                observed = read_field_reseed_dispatch_status(
                    assignment,
                    config.state_dir,
                    repos,
                )
                if observed.get("status") in {
                    "EXECUTED",
                    "EXECUTION_ERROR",
                    "DISPATCH_OUTCOME_UNKNOWN",
                }:
                    receiver = field_returns.save_dispatch(
                        receipt_id,
                        observed,
                    )
                    if observed.get("status") == "DISPATCH_OUTCOME_UNKNOWN":
                        journal.append("field.reseed.ghot_dispatch_unknown", {
                            "field_return_id": receipt_id,
                            "intent_id": observed["intent_id"],
                            "assignment_id": observed["assignment_id"],
                            "ghot_revision": observed["pins"]["ghot"],
                        })
                        raise HTTPException(
                            status_code=409,
                            detail=(
                                "GHoT dispatch outcome is unknown; automatic "
                                "retry is disabled. Inspect the receiver state."
                            ),
                        ) from exc
                    return receiver
            except HTTPException:
                raise
            except Exception:
                pass
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        ghot_dispatch = dispatch["ghot_dispatch"]
        execution = ghot_dispatch["execution"]
        task = execution["task"]
        execution_receipt = execution["receipt"]
        signed_receipt = ghot_dispatch["signed_receipt"]
        journal.append("field.reseed.ghot_dispatched", {
            "field_return_id": receipt_id,
            "intent_id": dispatch["intent_id"],
            "assignment_id": dispatch["assignment_id"],
            "dispatch_crossing_id": ghot_dispatch["dispatch_crossing_id"],
            "selected_node_id": ghot_dispatch["selected_node_id"],
            "capability": ghot_dispatch["capability"],
            "task_id": task["task_id"],
            "ghot_receipt_id": execution_receipt["receipt_id"],
            "signed_receipt_id": signed_receipt["receipt_id"],
            "status": dispatch["status"],
            "semantic_effect": dispatch["semantic_effect"],
            "ghot_revision": dispatch["pins"]["ghot"],
        })
        return receiver

    @app.post("/api/doorhouse/enter")
    def doorhouse_enter(request: Request):
        _creator_write_guard(request)
        result = _doorhouse_call(doorhouse.enter)
        journal.append("doorhouse.entered", {"world_version": result["world_version"]})
        return result

    @app.post("/api/doorhouse/letters/{letter_id}/open")
    def doorhouse_open(letter_id: str, request: Request):
        _creator_write_guard(request)
        result = _doorhouse_call(lambda: doorhouse.open_letter(letter_id))
        journal.append("doorhouse.letter.opened", {"letter_id": letter_id})
        return result

    @app.post("/api/doorhouse/doors/{door_id}/select")
    def doorhouse_select(door_id: str, payload: DoorHouseVersionInput, request: Request):
        _creator_write_guard(request)
        result = _doorhouse_call(
            lambda: doorhouse.select(door_id, payload.expected_world_version)
        )
        journal.append("doorhouse.door.selected", {
            "door_id": door_id, "world_version": result["world_version"],
        })
        return result

    @app.post("/api/doorhouse/doors/{door_id}/cross")
    def doorhouse_cross(door_id: str, payload: DoorHouseVersionInput, request: Request):
        _creator_write_guard(request)
        result = _doorhouse_call(
            lambda: doorhouse.cross(door_id, payload.expected_world_version)
        )
        receipt = result["receipts"][0]
        journal.append("doorhouse.crossing.completed", {
            "door_id": door_id,
            "receipt_id": receipt["id"],
            "world_before": receipt["world_before"],
            "world_after": receipt["world_after"],
        })
        return result

    @app.post("/api/doorhouse/receipts/{receipt_id}/relatte")
    def doorhouse_relatte(receipt_id: str, request: Request):
        _creator_write_guard(request)
        receipt = _doorhouse_call(lambda: doorhouse.receipt(receipt_id))
        try:
            repos = discover_repositories(config.roots, config.max_repo_depth)
            result = run_relatte_aperture(receipt, config.state_dir, repos)
        except RelatteApertureError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        state = _doorhouse_call(
            lambda: doorhouse.record_relatte_witness(receipt_id, result)
        )
        journal.append("doorhouse.relatte.held", {
            "local_receipt_id": receipt_id,
            "crossing_id": result["crossing"]["crossing_id"],
            "receive_receipt_id": result["receive_receipt"]["receipt_id"],
            "hold_receipt_id": result["disposition_receipt"]["receipt_id"],
        })
        return state

    @app.post("/api/doorhouse/receipts/{receipt_id}/ghot/offers")
    def doorhouse_ghot_offers(receipt_id: str, request: Request):
        _creator_write_guard(request)
        receipt = _doorhouse_call(lambda: doorhouse.receipt(receipt_id))
        relatte = _doorhouse_call(lambda: doorhouse.require_relatte_hold(receipt_id))
        try:
            repos = discover_repositories(config.roots, config.max_repo_depth)
            offer = discover_ghot_bodies(receipt, relatte, repos, config.state_dir)
        except GHotApertureError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        state = _doorhouse_call(
            lambda: doorhouse.record_ghot_offer(receipt_id, offer)
        )
        eligible = sum(
            1 for candidate in offer.get("candidates", [])
            if candidate.get("eligible") is True
        )
        journal.append("doorhouse.ghot.offer_recorded", {
            "local_receipt_id": receipt_id,
            "offer_id": offer["offer_id"],
            "candidate_count": len(offer.get("candidates", [])),
            "eligible_count": eligible,
        })
        return state

    @app.post("/api/doorhouse/receipts/{receipt_id}/ghot/assign")
    def doorhouse_ghot_assign(
        receipt_id: str,
        payload: GHotAssignmentInput,
        request: Request,
    ):
        _creator_write_guard(request)
        receipt = _doorhouse_call(lambda: doorhouse.receipt(receipt_id))
        relatte = _doorhouse_call(lambda: doorhouse.require_relatte_hold(receipt_id))
        stored_offer = _doorhouse_call(lambda: doorhouse.latest_ghot_offer(receipt_id))
        offer = stored_offer["snapshot"]
        if offer.get("offer_id") != payload.expected_offer_id:
            raise HTTPException(
                status_code=409,
                detail="GHoT body offer changed; review current bodies before assigning",
            )
        try:
            repos = discover_repositories(config.roots, config.max_repo_depth)
            result = assign_ghot_body(
                receipt,
                relatte,
                offer,
                payload.selected_node_id,
                repos,
                config.state_dir,
            )
        except GHotApertureError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        state = _doorhouse_call(
            lambda: doorhouse.record_ghot_execution(
                receipt_id,
                payload.expected_offer_id,
                payload.selected_node_id,
                result,
            )
        )
        ghot_receipt = result["execution"]["receipt"]
        journal.append("doorhouse.ghot.executed", {
            "local_receipt_id": receipt_id,
            "offer_id": payload.expected_offer_id,
            "selected_node_id": payload.selected_node_id,
            "assignment_id": result["assignment"]["assignment_id"],
            "ghot_receipt_id": ghot_receipt["receipt_id"],
            "capability": ghot_receipt["capability"],
            "status": ghot_receipt["status"],
        })
        return state

    @app.post("/api/doorhouse/receipts/{receipt_id}/autodisco/first-encounter")
    def doorhouse_autodisco_first_encounter(receipt_id: str, request: Request):
        _creator_write_guard(request)
        _doorhouse_call(lambda: doorhouse.receipt(receipt_id))
        ghot = _doorhouse_call(
            lambda: doorhouse.external_witness(receipt_id, "ghot_execution")
        )
        if ghot is None:
            raise HTTPException(
                status_code=409,
                detail="GHoT creative execution is required before first encounter",
            )
        try:
            repos = discover_repositories(config.roots, config.max_repo_depth)
            result = run_first_encounter(ghot["snapshot"], repos)
        except AutodiscoApertureError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

        state = _doorhouse_call(
            lambda: doorhouse.record_autodisco_first_encounter(receipt_id, result)
        )
        journal.append("doorhouse.autodisco.first_encounter", {
            "local_receipt_id": receipt_id,
            "packet_id": result["packet"]["packet_id"],
            "status": result["status"],
            "model_used": result.get("model_used"),
            "response_sha256": result.get("response_sha256"),
        })
        return state

    @app.post("/api/doorhouse/receipts/{receipt_id}/autodisco/look-twice/prepare")
    def doorhouse_look_twice_prepare(receipt_id: str, request: Request):
        _creator_write_guard(request)
        _doorhouse_call(lambda: doorhouse.receipt(receipt_id))
        ghot = _doorhouse_call(
            lambda: doorhouse.external_witness(receipt_id, "ghot_execution")
        )
        if ghot is None:
            raise HTTPException(
                status_code=409,
                detail="GHoT creative execution is required before LOOK TWICE",
            )
        try:
            repos = discover_repositories(config.roots, config.max_repo_depth)
            pair = prepare_look_twice(ghot["snapshot"], repos)
        except AutodiscoApertureError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        state = _doorhouse_call(
            lambda: doorhouse.record_look_twice_pair(receipt_id, pair)
        )
        journal.append("doorhouse.autodisco.look_twice.prepared", {
            "local_receipt_id": receipt_id,
            "pair_id": pair["pair_id"],
            "listener_ids": [
                packet["listener"]["id"] for packet in pair["packets"]
            ],
        })
        return state

    @app.post("/api/doorhouse/receipts/{receipt_id}/autodisco/look-twice/encounters")
    def doorhouse_look_twice_encounters(receipt_id: str, request: Request):
        _creator_write_guard(request)
        pair = _doorhouse_call(lambda: doorhouse.look_twice_pair(receipt_id))
        try:
            repos = discover_repositories(config.roots, config.max_repo_depth)
            result = run_look_twice_encounters(pair, repos)
        except AutodiscoApertureError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        state = _doorhouse_call(
            lambda: doorhouse.record_look_twice_encounters(receipt_id, result)
        )
        journal.append("doorhouse.autodisco.look_twice.encounters", {
            "local_receipt_id": receipt_id,
            "pair_id": pair["pair_id"],
            "status": result["status"],
            "first_response_ids": [
                item["first_response_id"]
                for item in result.get("first_responses", [])
            ],
            "model_used": result.get("model_used"),
        })
        return state

    @app.post("/api/doorhouse/receipts/{receipt_id}/autodisco/look-twice/dialogue")
    def doorhouse_look_twice_dialogue(receipt_id: str, request: Request):
        _creator_write_guard(request)
        pair = _doorhouse_call(lambda: doorhouse.look_twice_pair(receipt_id))
        first_responses = _doorhouse_call(
            lambda: doorhouse.look_twice_first_responses(receipt_id)
        )
        if len(first_responses) != 2:
            raise HTTPException(
                status_code=409,
                detail="Two sealed first responses are required before LOOK TWICE dialogue",
            )
        try:
            repos = discover_repositories(config.roots, config.max_repo_depth)
            result = run_look_twice_dialogue(pair, first_responses, repos)
        except AutodiscoApertureError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        state = _doorhouse_call(
            lambda: doorhouse.record_look_twice_dialogue(receipt_id, result)
        )
        journal.append("doorhouse.autodisco.look_twice.dialogue", {
            "local_receipt_id": receipt_id,
            "pair_id": pair["pair_id"],
            "status": result["status"],
            "dialogue_id": result.get("dialogue_id"),
            "lingering_intrigue": (
                result.get("dialogue", {}).get("lingering_intrigue")
                if isinstance(result.get("dialogue"), dict) else None
            ),
            "door_seed": (
                result.get("dialogue", {}).get("door_seed")
                if isinstance(result.get("dialogue"), dict) else None
            ),
        })
        return state

    @app.post("/api/doorhouse/receipts/{receipt_id}/autodisco/audio-window")
    def doorhouse_audio_window(
        receipt_id: str,
        payload: AudioWindowInput,
        request: Request,
    ):
        _creator_write_guard(request)
        _doorhouse_call(lambda: doorhouse.receipt(receipt_id))
        if payload.end_ms <= payload.start_ms:
            raise HTTPException(status_code=400, detail="end_ms must be greater than start_ms")
        root = _find_root(config, payload.root_id)
        try:
            source = resolve_under_root(root.path, payload.relative_path)
        except (PathOutsideRoot, FileNotFoundError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if not source.is_file():
            raise HTTPException(status_code=400, detail="selected audio source is not a file")
        try:
            repos = discover_repositories(config.roots, config.max_repo_depth)
            materialized = build_audio_window(
                source,
                receipt_id,
                config.state_dir,
                repos,
                start_ms=payload.start_ms,
                end_ms=payload.end_ms,
                window_label=payload.window_label,
            )
        except AutodiscoApertureError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        state = _doorhouse_call(
            lambda: doorhouse.record_audio_window(receipt_id, materialized)
        )
        journal.append("doorhouse.autodisco.audio_window", {
            "local_receipt_id": receipt_id,
            "window_id": materialized["window_id"],
            "audio_sha256": materialized["audio_sha256"],
            "source_root": payload.root_id,
            "source_relative_path": payload.relative_path,
            "start_ms": payload.start_ms,
            "end_ms": payload.end_ms,
        })
        return state

    @app.post("/api/doorhouse/receipts/{receipt_id}/autodisco/audio-look-twice/prepare")
    def doorhouse_audio_look_twice_prepare(receipt_id: str, request: Request):
        _creator_write_guard(request)
        window = _doorhouse_call(lambda: doorhouse.latest_audio_window(receipt_id))
        try:
            repos = discover_repositories(config.roots, config.max_repo_depth)
            pair = prepare_audio_look_twice(window["snapshot"], repos)
        except AutodiscoApertureError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        state = _doorhouse_call(
            lambda: doorhouse.record_audio_look_twice_pair(receipt_id, pair)
        )
        journal.append("doorhouse.autodisco.audio_look_twice.prepared", {
            "local_receipt_id": receipt_id,
            "window_id": pair["window_ref"]["window_id"],
            "pair_id": pair["pair_id"],
            "listener_ids": [
                packet["listener"]["id"] for packet in pair["packets"]
            ],
        })
        return state

    @app.post("/api/doorhouse/receipts/{receipt_id}/autodisco/audio-look-twice/encounters")
    def doorhouse_audio_look_twice_encounters(receipt_id: str, request: Request):
        _creator_write_guard(request)
        pair_witness = _doorhouse_call(
            lambda: doorhouse.latest_audio_look_twice_pair(receipt_id)
        )
        pair = pair_witness["snapshot"]["pair"]
        window_id = pair["window_ref"]["window_id"]
        window = _doorhouse_call(
            lambda: doorhouse.audio_window_for_id(receipt_id, window_id)
        )
        try:
            repos = discover_repositories(config.roots, config.max_repo_depth)
            result = run_audio_look_twice_encounters(
                window["snapshot"],
                pair,
                repos,
            )
        except AutodiscoApertureError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        state = _doorhouse_call(
            lambda: doorhouse.record_audio_look_twice_encounters(
                receipt_id, result
            )
        )
        journal.append("doorhouse.autodisco.audio_look_twice.encounters", {
            "local_receipt_id": receipt_id,
            "window_id": window_id,
            "pair_id": pair["pair_id"],
            "status": result["status"],
            "first_response_ids": [
                item["first_response_id"]
                for item in result.get("first_responses", [])
            ],
            "model_used": result.get("model_used"),
        })
        return state

    @app.post("/api/doorhouse/receipts/{receipt_id}/autodisco/audio-look-twice/dialogue")
    def doorhouse_audio_look_twice_dialogue(receipt_id: str, request: Request):
        _creator_write_guard(request)
        pair_witness = _doorhouse_call(
            lambda: doorhouse.latest_audio_look_twice_pair(receipt_id)
        )
        pair = pair_witness["snapshot"]["pair"]
        firsts = _doorhouse_call(
            lambda: doorhouse.audio_look_twice_first_responses(
                receipt_id, pair["pair_id"]
            )
        )
        if len(firsts) != 2:
            raise HTTPException(
                status_code=409,
                detail="Two sealed audio first listens are required before cross-read",
            )
        try:
            repos = discover_repositories(config.roots, config.max_repo_depth)
            result = run_audio_look_twice_dialogue(pair, firsts, repos)
        except AutodiscoApertureError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        state = _doorhouse_call(
            lambda: doorhouse.record_audio_look_twice_dialogue(
                receipt_id, result
            )
        )
        journal.append("doorhouse.autodisco.audio_look_twice.dialogue", {
            "local_receipt_id": receipt_id,
            "window_id": pair["window_ref"]["window_id"],
            "pair_id": pair["pair_id"],
            "status": result["status"],
            "dialogue_id": result.get("dialogue_id"),
            "lingering_intrigue": (
                result.get("dialogue", {}).get("lingering_intrigue")
                if isinstance(result.get("dialogue"), dict) else None
            ),
            "door_seed": (
                result.get("dialogue", {}).get("door_seed")
                if isinstance(result.get("dialogue"), dict) else None
            ),
        })
        return state

    @app.post("/api/doorhouse/receipts/{receipt_id}/phonograph/field-answer")
    def doorhouse_phonograph_field_answer(receipt_id: str, request: Request):
        _creator_write_guard(request)
        window = _doorhouse_call(lambda: doorhouse.latest_audio_window(receipt_id))
        materialized = window["snapshot"]
        lineage = materialized.get("source_lineage")
        if (
            isinstance(lineage, dict)
            and lineage.get("schema")
                == "workbench.phonograph-reentry-lineage/v0"
        ):
            current_window_id = materialized.get("window_id")
            house_state = doorhouse.state()
            fresh_cross_read = any(
                str(item.get("kind", "")).startswith(
                    "audio_look_twice_dialogue:"
                )
                and item.get("snapshot", {}).get("window_id")
                    == current_window_id
                for item in house_state.get("external_witnesses", [])
            )
            if not fresh_cross_read:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Phonograph descendant requires a fresh sealed radio "
                        "cross-read before another musical answer"
                    ),
                )
        try:
            repos = discover_repositories(config.roots, config.max_repo_depth)
            result = run_phonograph_field_answer(
                materialized,
                repos,
                config.state_dir,
                receipt_id,
            )
        except PhonographApertureError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        state = _doorhouse_call(
            lambda: doorhouse.record_phonograph_field_answer(
                receipt_id, result
            )
        )
        journal.append("doorhouse.phonograph.field_answer", {
            "local_receipt_id": receipt_id,
            "window_id": result["window_id"],
            "proposal_receipt_hash": result["proposal_receipt_hash"],
            "proposal_hash": result["proposal_hash"],
            "resolved_performance_hash": result["resolved_performance_hash"],
            "audition_sha256": result["audition"]["sha256"],
        })
        return state

    @app.post(
        "/api/doorhouse/receipts/{receipt_id}/dogram/{child_window_id}/generation-delta"
    )
    def doorhouse_dogram_generation_delta(
        receipt_id: str,
        child_window_id: str,
        request: Request,
    ):
        _creator_write_guard(request)
        latest = _doorhouse_call(
            lambda: doorhouse.latest_audio_window(receipt_id)
        )
        if latest["snapshot"].get("window_id") != child_window_id:
            raise HTTPException(
                status_code=409,
                detail="Only the current descendant audio window may be measured",
            )
        reentry = _doorhouse_call(
            lambda: doorhouse.phonograph_reentry(
                receipt_id, child_window_id
            )
        )
        parent_window_id = reentry.get("parent_window_id")
        parent = _doorhouse_call(
            lambda: doorhouse.audio_window_for_id(
                receipt_id, parent_window_id
            )
        )
        house_state = doorhouse.state()
        witnessed = {
            item.get("snapshot", {}).get("window_id")
            for item in house_state.get("external_witnesses", [])
            if str(item.get("kind", "")).startswith(
                "audio_look_twice_dialogue:"
            )
        }
        if (
            parent_window_id not in witnessed
            or child_window_id not in witnessed
        ):
            raise HTTPException(
                status_code=409,
                detail=(
                    "Dogram generation delta requires sealed radio "
                    "cross-reads for both parent and descendant"
                ),
            )

        try:
            repos = discover_repositories(config.roots, config.max_repo_depth)
            result = run_dogram_generation_delta(
                parent["snapshot"],
                latest["snapshot"],
                reentry,
                repos,
                config.state_dir,
                receipt_id,
            )
        except DogramGenerationError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        state = _doorhouse_call(
            lambda: doorhouse.record_dogram_generation_delta(
                receipt_id, result
            )
        )
        journal.append("doorhouse.dogram.generation_delta", {
            "local_receipt_id": receipt_id,
            "parent_window_id": result["parent_window_id"],
            "child_window_id": result["child_window_id"],
            "dogram_receipt_hash": result["dogram_receipt_hash"],
            "classification": result["classification"],
            "changed_axes": result["changed_axes"],
        })
        return state

    @app.get(
        "/api/doorhouse/receipts/{receipt_id}/dogram/{child_window_id}/generation-delta.json",
        include_in_schema=False,
    )
    def doorhouse_dogram_generation_delta_receipt(
        receipt_id: str,
        child_window_id: str,
    ):
        result = _doorhouse_call(
            lambda: doorhouse.dogram_generation_delta(
                receipt_id, child_window_id
            )
        )
        raw = result.get("receipt_path")
        if not isinstance(raw, str):
            raise HTTPException(
                status_code=404,
                detail="Dogram generation receipt is unavailable",
            )
        candidate = Path(raw).resolve()
        slug = hashlib.sha256(
            child_window_id.encode("utf-8")
        ).hexdigest()[:24]
        expected_root = (
            config.state_dir
            / "doorhouse-dogram"
            / receipt_id
            / slug
        ).resolve()
        if (
            candidate.parent != expected_root
            or candidate.name != "generation-delta.json"
        ):
            raise HTTPException(
                status_code=409,
                detail="Dogram generation receipt escaped its bundle",
            )
        if not candidate.is_file():
            raise HTTPException(
                status_code=404,
                detail="Dogram generation receipt is missing",
            )
        return FileResponse(candidate, media_type="application/json")

    @app.post(
        "/api/doorhouse/receipts/{receipt_id}/dogram/{child_window_id}/listener-delta"
    )
    def doorhouse_dogram_listener_delta(
        receipt_id: str,
        child_window_id: str,
        request: Request,
    ):
        _creator_write_guard(request)
        latest = _doorhouse_call(
            lambda: doorhouse.latest_audio_window(receipt_id)
        )
        if latest["snapshot"].get("window_id") != child_window_id:
            raise HTTPException(
                status_code=409,
                detail="Only the current descendant audio window may be measured",
            )

        reentry = _doorhouse_call(
            lambda: doorhouse.phonograph_reentry(
                receipt_id, child_window_id
            )
        )
        generation = _doorhouse_call(
            lambda: doorhouse.dogram_generation_delta(
                receipt_id, child_window_id
            )
        )
        parent_window_id = reentry.get("parent_window_id")
        parent_pair = _doorhouse_call(
            lambda: doorhouse.audio_look_twice_pair_for_window(
                receipt_id, parent_window_id
            )
        )["snapshot"]
        child_pair = _doorhouse_call(
            lambda: doorhouse.audio_look_twice_pair_for_window(
                receipt_id, child_window_id
            )
        )["snapshot"]
        parent_firsts = _doorhouse_call(
            lambda: doorhouse.audio_look_twice_first_responses(
                receipt_id, parent_pair["pair_id"]
            )
        )
        child_firsts = _doorhouse_call(
            lambda: doorhouse.audio_look_twice_first_responses(
                receipt_id, child_pair["pair_id"]
            )
        )
        if len(parent_firsts) != 2 or len(child_firsts) != 2:
            raise HTTPException(
                status_code=409,
                detail=(
                    "LISTENER-DELTA-001 requires exactly two sealed first "
                    "listens for both parent and descendant"
                ),
            )

        try:
            repos = discover_repositories(
                config.roots, config.max_repo_depth
            )
            result = run_dogram_listener_delta(
                parent_firsts,
                child_firsts,
                reentry,
                generation,
                repos,
                config.state_dir,
                receipt_id,
            )
        except DogramListenerError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

        state = _doorhouse_call(
            lambda: doorhouse.record_dogram_listener_delta(
                receipt_id, result
            )
        )
        journal.append("doorhouse.dogram.listener_delta", {
            "local_receipt_id": receipt_id,
            "parent_window_id": result["parent_window_id"],
            "child_window_id": result["child_window_id"],
            "generation_delta_receipt_hash": result[
                "generation_delta_receipt_hash"
            ],
            "dogram_receipt_hash": result["dogram_receipt_hash"],
            "classification": result["classification"],
            "listener_count": result["listener_count"],
            "changed_listener_count": result[
                "changed_listener_count"
            ],
            "shared_changed_axes": result["shared_changed_axes"],
        })
        return state

    @app.get(
        "/api/doorhouse/receipts/{receipt_id}/dogram/{child_window_id}/listener-delta.json",
        include_in_schema=False,
    )
    def doorhouse_dogram_listener_delta_receipt(
        receipt_id: str,
        child_window_id: str,
    ):
        result = _doorhouse_call(
            lambda: doorhouse.dogram_listener_delta(
                receipt_id, child_window_id
            )
        )
        raw = result.get("receipt_path")
        if not isinstance(raw, str):
            raise HTTPException(
                status_code=404,
                detail="Dogram listener receipt is unavailable",
            )
        candidate = Path(raw).resolve()
        slug = hashlib.sha256(
            child_window_id.encode("utf-8")
        ).hexdigest()[:24]
        expected_root = (
            config.state_dir
            / "doorhouse-dogram"
            / receipt_id
            / slug
        ).resolve()
        if (
            candidate.parent != expected_root
            or candidate.name != "listener-delta.json"
        ):
            raise HTTPException(
                status_code=409,
                detail="Dogram listener receipt escaped its bundle",
            )
        if not candidate.is_file():
            raise HTTPException(
                status_code=404,
                detail="Dogram listener receipt is missing",
            )
        return FileResponse(candidate, media_type="application/json")

    @app.post(
        "/api/doorhouse/receipts/{receipt_id}/phonograph/{window_id}/admit-radio"
    )
    def doorhouse_phonograph_admit_radio(
        receipt_id: str,
        window_id: str,
        request: Request,
    ):
        _creator_write_guard(request)
        latest = _doorhouse_call(
            lambda: doorhouse.latest_audio_window(receipt_id)
        )
        if latest["snapshot"].get("window_id") != window_id:
            raise HTTPException(
                status_code=409,
                detail="Only the current audio window's Phonograph proposal may re-enter radio",
            )
        answer = _doorhouse_call(
            lambda: doorhouse.phonograph_field_answer(receipt_id, window_id)
        )
        try:
            repos = discover_repositories(config.roots, config.max_repo_depth)
            child = admit_phonograph_answer_as_audio_window(
                answer,
                repos,
                config.state_dir,
                receipt_id,
            )
        except PhonographApertureError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

        _doorhouse_call(
            lambda: doorhouse.record_audio_window(receipt_id, child)
        )
        state = _doorhouse_call(
            lambda: doorhouse.record_phonograph_reentry(
                receipt_id,
                window_id,
                answer,
                child,
            )
        )
        journal.append("doorhouse.phonograph.reentry", {
            "local_receipt_id": receipt_id,
            "parent_window_id": window_id,
            "proposal_receipt_hash": answer.get("proposal_receipt_hash"),
            "child_window_id": child.get("window_id"),
            "child_audio_sha256": child.get("audio_sha256"),
            "relation": "ADMITTED_PROPOSAL_AS_NEW_AUDIO_SPECIMEN",
        })
        return state

    def _phonograph_answer_file(
        receipt_id: str,
        window_id: str,
        field: str,
        filename: str,
    ) -> Path:
        answer = _doorhouse_call(
            lambda: doorhouse.phonograph_field_answer(receipt_id, window_id)
        )
        artifact = answer.get(field)
        if not isinstance(artifact, dict) or not isinstance(artifact.get("path"), str):
            raise HTTPException(status_code=404, detail="Phonograph artifact is unavailable")
        candidate = Path(artifact["path"]).resolve()
        receipt_hash = answer.get("proposal_receipt_hash")
        if not isinstance(receipt_hash, str) or not receipt_hash.startswith("sha256:"):
            raise HTTPException(status_code=409, detail="Phonograph receipt identity is invalid")
        proposal_slug = receipt_hash.split(":", 1)[1][:24]
        expected_root = (
            config.state_dir
            / "doorhouse-phonograph"
            / receipt_id
            / proposal_slug
        ).resolve()
        if candidate.parent != expected_root or candidate.name != filename:
            raise HTTPException(status_code=409, detail="Phonograph artifact escaped its bundle")
        if not candidate.is_file():
            raise HTTPException(status_code=404, detail="Phonograph artifact is missing")
        return candidate

    @app.get(
        "/api/doorhouse/receipts/{receipt_id}/phonograph/{window_id}/audition.wav",
        include_in_schema=False,
    )
    def doorhouse_phonograph_audition(receipt_id: str, window_id: str):
        return FileResponse(
            _phonograph_answer_file(
                receipt_id, window_id, "audition", "audition.wav"
            ),
            media_type="audio/wav",
        )

    @app.get(
        "/api/doorhouse/receipts/{receipt_id}/phonograph/{window_id}/answer.mid",
        include_in_schema=False,
    )
    def doorhouse_phonograph_midi(receipt_id: str, window_id: str):
        return FileResponse(
            _phonograph_answer_file(
                receipt_id, window_id, "midi", "answer.mid"
            ),
            media_type="audio/midi",
        )

    @app.get(
        "/api/doorhouse/receipts/{receipt_id}/phonograph/{window_id}/receipt.json",
        include_in_schema=False,
    )
    def doorhouse_phonograph_receipt(receipt_id: str, window_id: str):
        answer = _doorhouse_call(
            lambda: doorhouse.phonograph_field_answer(receipt_id, window_id)
        )
        raw = answer.get("receipt_path")
        if not isinstance(raw, str):
            raise HTTPException(status_code=404, detail="Phonograph receipt is unavailable")
        candidate = Path(raw).resolve()
        receipt_hash = answer.get("proposal_receipt_hash")
        if not isinstance(receipt_hash, str) or not receipt_hash.startswith("sha256:"):
            raise HTTPException(status_code=409, detail="Phonograph receipt identity is invalid")
        proposal_slug = receipt_hash.split(":", 1)[1][:24]
        expected_root = (
            config.state_dir
            / "doorhouse-phonograph"
            / receipt_id
            / proposal_slug
        ).resolve()
        if candidate.parent != expected_root or candidate.name != "receipt.json":
            raise HTTPException(status_code=409, detail="Phonograph receipt escaped its bundle")
        if not candidate.is_file():
            raise HTTPException(status_code=404, detail="Phonograph receipt is missing")
        return FileResponse(candidate, media_type="application/json")

    @app.post("/api/doorhouse/receipts/{receipt_id}/radio/assemble")
    def doorhouse_radio_assemble(receipt_id: str, request: Request):
        _creator_write_guard(request)
        pair_witness = _doorhouse_call(
            lambda: doorhouse.latest_audio_look_twice_pair(receipt_id)
        )
        pair = pair_witness["snapshot"]["pair"]
        pair_id = pair["pair_id"]
        window_id = pair["window_ref"]["window_id"]
        window = _doorhouse_call(
            lambda: doorhouse.audio_window_for_id(receipt_id, window_id)
        )
        firsts = _doorhouse_call(
            lambda: doorhouse.audio_look_twice_first_responses(
                receipt_id, pair_id
            )
        )
        if len(firsts) != 2:
            raise HTTPException(
                status_code=409,
                detail="Two sealed audio first listens are required before assembly",
            )
        packet = _doorhouse_call(
            lambda: doorhouse.audio_look_twice_dialogue_packet(
                receipt_id, pair_id
            )
        )
        dialogue = _doorhouse_call(
            lambda: doorhouse.audio_look_twice_dialogue(
                receipt_id, pair_id
            )
        )
        try:
            repos = discover_repositories(config.roots, config.max_repo_depth)
            episode = assemble_broadcast_episode(
                window["snapshot"],
                pair,
                firsts,
                packet,
                dialogue,
                repos,
                config.state_dir,
                receipt_id,
            )
        except AutodiscoApertureError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        state = _doorhouse_call(
            lambda: doorhouse.record_broadcast_episode(
                receipt_id, episode
            )
        )
        journal.append("doorhouse.radio.episode_assembled", {
            "local_receipt_id": receipt_id,
            "episode_id": episode["episode_id"],
            "episode_digest": episode["episode_digest"],
            "window_id": episode["window_id"],
            "pair_id": episode["pair_id"],
            "dialogue_id": episode["dialogue_id"],
        })
        return state

    def _radio_episode_file(
        receipt_id: str,
        episode_id: str,
        field: str,
        filename: str,
    ) -> Path:
        episode = _doorhouse_call(
            lambda: doorhouse.broadcast_episode(receipt_id, episode_id)
        )
        raw = episode.get(field)
        if not isinstance(raw, str):
            raise HTTPException(status_code=404, detail="episode file is unavailable")
        candidate = Path(raw).resolve()
        expected_root = (
            config.state_dir
            / "doorhouse-radio"
            / receipt_id
            / episode_id
        ).resolve()
        if candidate.parent != expected_root or candidate.name != filename:
            raise HTTPException(status_code=409, detail="episode file escaped its bundle")
        if not candidate.is_file():
            raise HTTPException(status_code=404, detail="episode file is missing")
        return candidate

    @app.get(
        "/api/doorhouse/receipts/{receipt_id}/radio/{episode_id}/",
        include_in_schema=False,
    )
    def doorhouse_radio_player(receipt_id: str, episode_id: str):
        return FileResponse(
            _radio_episode_file(
                receipt_id, episode_id, "html_path", "index.html"
            ),
            media_type="text/html",
        )

    @app.get(
        "/api/doorhouse/receipts/{receipt_id}/radio/{episode_id}/window.wav",
        include_in_schema=False,
    )
    def doorhouse_radio_audio(receipt_id: str, episode_id: str):
        return FileResponse(
            _radio_episode_file(
                receipt_id, episode_id, "audio_path", "window.wav"
            ),
            media_type="audio/wav",
        )

    @app.get(
        "/api/doorhouse/receipts/{receipt_id}/radio/{episode_id}/episode.json",
        include_in_schema=False,
    )
    def doorhouse_radio_manifest(receipt_id: str, episode_id: str):
        return FileResponse(
            _radio_episode_file(
                receipt_id, episode_id, "manifest_path", "episode.json"
            ),
            media_type="application/json",
            filename="episode.json",
        )

    @app.get("/api/bootstrap", response_model=BootstrapResponse)
    def bootstrap() -> BootstrapResponse:
        return BootstrapResponse(
            version=__version__,
            roots=[RootInfo(id=root.id, path=str(root.path)) for root in config.roots],
            session_token=session_token,
        )

    @app.get("/api/events")
    def events(limit: int = Query(default=100, ge=1, le=1000)):
        return {"events": [asdict(event) for event in journal.latest(limit)]}

    @app.get("/api/repos")
    def repos():
        result = discover_repositories(config.roots, config.max_repo_depth)
        journal.append("repos.scanned", {"count": len(result)})
        return {"repos": [asdict(item) for item in result]}

    @app.get("/api/house")
    def house():
        result = discover_repositories(config.roots, config.max_repo_depth)
        status = build_house_status(result)
        journal.append("house.scanned", status["summary"])
        return status

    @app.get("/api/creator/desk")
    def creator_desk():
        repos = discover_repositories(config.roots, config.max_repo_depth)
        return creator_desk_status(repos)

    @app.get("/api/creator/sources")
    def creator_sources(
        root_id: str,
        repo_path: str,
        query: str = Query(min_length=2, max_length=100),
    ):
        repos = discover_repositories(config.roots, config.max_repo_depth)
        try:
            return search_sources(config.roots, repos, root_id, repo_path, query)
        except (ValueError, OSError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    def _creator_write_guard(request: Request) -> None:
        origin = request.headers.get("origin")
        host = request.headers.get("host", "")
        if origin is not None and origin != f"http://{host}":
            raise HTTPException(status_code=403, detail="cross-origin creator writes are refused")
        token = request.headers.get("x-workbench-session", "")
        if not secrets.compare_digest(token, session_token):
            raise HTTPException(status_code=403, detail="creator write requires a local session token")

    @app.post("/api/dogram/impact/preview")
    def dogram_impact_preview(payload: DogramImpactRequest, request: Request):
        _creator_write_guard(request)
        try:
            return preview_impact(config, payload.root_id, payload.repo_path)
        except ImpactDeskError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/api/dogram/impact/run")
    def dogram_impact_run(payload: DogramImpactRunRequest, request: Request):
        _creator_write_guard(request)
        try:
            result = run_impact(
                config, payload.root_id, payload.repo_path,
                payload.expected_input_sha256, payload.expected_candidate_commit,
                payload.expected_dogram_commit,
            )
        except ImpactDeskError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        journal.append(
            "dogram.impact.saved",
            {"report_id": result["report_id"],
             "input_sha256": result["report"]["source"]["input_sha256"]},
        )
        return result

    @app.get("/api/dogram/impact/reports/{report_id}")
    def dogram_impact_report(report_id: str):
        try:
            return {"report_id": report_id, "report": read_report(config, report_id)}
        except ImpactDeskError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    def _pack_for_request(payload: CreatorPackRequest):
        try:
            repos = discover_repositories(config.roots, config.max_repo_depth)
            return preview_pack(config.roots, repos, [item.model_dump() for item in payload.selections])
        except (CreatorConflict, ValueError, OSError) as exc:
            raise HTTPException(status_code=409 if isinstance(exc, CreatorConflict) else 400, detail=str(exc)) from exc

    @app.post("/api/creator/packs/preview")
    def creator_pack_preview(payload: CreatorPackRequest, request: Request):
        _creator_write_guard(request)
        return _pack_for_request(payload)

    @app.post("/api/creator/packs")
    def creator_pack_save(payload: CreatorPackSaveRequest, request: Request):
        _creator_write_guard(request)
        pack = _pack_for_request(payload)
        if pack["pack_sha256"] != payload.expected_pack_sha256:
            raise HTTPException(status_code=409, detail="source pack differs from preview; review again")
        saved = creator_shelf.save_pack(pack)
        journal.append("creator.pack.saved", {"pack_id": saved["id"], "source_count": saved["source_count"]})
        return saved

    @app.get("/api/creator/packs")
    def creator_packs():
        return {"packs": creator_shelf.list_packs()}

    @app.get("/api/creator/packs/{pack_id}")
    def creator_pack(pack_id: int):
        result = creator_shelf.get_pack(pack_id)
        if result is None:
            raise HTTPException(status_code=404, detail="source pack not found")
        return result

    def _save_draft(payload: CreatorDraftRequest, draft_id: int | None = None):
        try:
            saved = creator_shelf.save_revision(
                draft_id,
                payload.expected_revision,
                payload.model_dump(exclude={"expected_revision"}),
            )
        except CreatorConflict as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        journal.append("creator.draft.saved", {"draft_id": saved["id"], "revision": saved["revision"]})
        return saved

    @app.post("/api/creator/drafts")
    def creator_draft_create(payload: CreatorDraftRequest, request: Request):
        _creator_write_guard(request)
        return _save_draft(payload)

    @app.post("/api/creator/drafts/{draft_id}/revisions")
    def creator_draft_rev(draft_id: int, payload: CreatorDraftRequest, request: Request):
        _creator_write_guard(request)
        if draft_id < 1:
            raise HTTPException(status_code=404, detail="draft not found")
        return _save_draft(payload, draft_id)

    @app.get("/api/creator/drafts")
    def creator_drafts():
        return {"drafts": creator_shelf.list_drafts()}

    @app.get("/api/creator/drafts/{draft_id}")
    def creator_draft(draft_id: int):
        draft = creator_shelf.get_draft(draft_id)
        if draft is None:
            raise HTTPException(status_code=404, detail="draft not found")
        return draft

    @app.get("/api/creator/drafts/{draft_id}/revisions")
    def creator_draft_revisions(draft_id: int):
        if creator_shelf.get_draft(draft_id) is None:
            raise HTTPException(status_code=404, detail="draft not found")
        return {"revisions": creator_shelf.revisions(draft_id)}

    @app.post("/api/creator/maxhinal/preview")
    def maxhinal_ride_preview(payload: MaxhinalRideRequest, request: Request):
        _creator_write_guard(request)
        if creator_shelf.get_pack(payload.pack_id) is None:
            raise HTTPException(status_code=404, detail="selected source pack not found")
        try:
            _ride, summary = parse_ride(payload.raw_json)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"pack_id": payload.pack_id, **summary}

    @app.post("/api/creator/maxhinal/rides")
    def maxhinal_ride_import(payload: MaxhinalRideSaveRequest, request: Request):
        _creator_write_guard(request)
        try:
            _ride, summary = parse_ride(payload.raw_json)
            if summary["ride_sha256"] != payload.expected_ride_sha256:
                raise HTTPException(status_code=409, detail="ride differs from preview; review again")
            saved = creator_shelf.save_maxhinal_ride(payload.pack_id, payload.raw_json, summary)
        except CreatorConflict as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        journal.append("creator.maxhinal.ride_docked", {
            "ride_id": saved["id"], "pack_id": payload.pack_id,
            "ride_sha256": saved["ride_sha256"],
        })
        return saved

    @app.get("/api/creator/maxhinal/rides")
    def maxhinal_rides():
        return {"rides": creator_shelf.list_maxhinal_rides()}

    @app.get("/api/creator/maxhinal/rides/{ride_id}")
    def maxhinal_ride(ride_id: int):
        saved = creator_shelf.get_maxhinal_ride(ride_id)
        if saved is None:
            raise HTTPException(status_code=404, detail="docked ride not found")
        return saved

    def _house_fuel(payload: NativeFuelRequest):
        try:
            return preview_fuels(
                config.roots, creator_shelf,
                [item.model_dump() for item in payload.fuels],
            )
        except (FuelConflict, ValueError, OSError) as exc:
            raise HTTPException(
                status_code=409 if isinstance(exc, FuelConflict) else 400,
                detail=str(exc),
            ) from exc

    @app.get("/api/house-maxhinal")
    def house_maxhinal_info():
        return {
            "format": "house.native-maxhinal/v0.1",
            "modes": ["discontinuity", "braid", "compose", "pressure", "shuffle"],
            "max_fuels": 4, "max_file_bytes": 16777216,
            "authority": "none", "promotion": "NONE",
            "notice": "Local user-selected fuel only; not the Daily Slice Maxhinal runtime.",
        }

    @app.post("/api/house-maxhinal/fuel/preview")
    def house_maxhinal_preview(payload: NativeFuelRequest, request: Request):
        _creator_write_guard(request)
        return _house_fuel(payload)

    @app.post("/api/house-maxhinal/spin")
    def house_maxhinal_spin(payload: NativeSpinRequest, request: Request):
        _creator_write_guard(request)
        preview = _house_fuel(payload)
        if preview["fuel_sha256"] != payload.expected_fuel_sha256:
            raise HTTPException(status_code=409, detail="fuel changed since preview; review again")
        try:
            ride = spin(preview, payload.mode, payload.seed, payload.question)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        saved = creator_shelf.save_native_ride(ride)
        journal.append("house.maxhinal.spin_saved", {
            "ride_id": saved["id"], "mode": saved["mode"],
            "fuel_sha256": saved["fuel_sha256"],
        })
        return {"receipt": saved, "ride": ride}

    @app.get("/api/house-maxhinal/rides")
    def house_maxhinal_rides():
        return {"rides": creator_shelf.list_native_rides()}

    @app.get("/api/house-maxhinal/rides/{ride_id}")
    def house_maxhinal_ride(ride_id: int):
        saved = creator_shelf.get_native_ride(ride_id)
        if saved is None:
            raise HTTPException(status_code=404, detail="native Maxhinal ride not found")
        return saved

    @app.post("/api/house-maxhinal/graft/rounds/preview")
    def graft_round_preview(payload: GraftRoundPreviewRequest, request: Request):
        _creator_write_guard(request)
        try:
            return preview_round(creator_shelf, **payload.model_dump())
        except (GraftWitnessError, CreatorConflict) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/api/house-maxhinal/graft/rounds")
    def graft_round_save(payload: GraftRoundSaveRequest, request: Request):
        _creator_write_guard(request)
        try:
            result = save_round(creator_shelf, **payload.model_dump())
        except (GraftWitnessError, CreatorConflict) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        journal.append("house.graft.round_saved", {
            "ride_id": payload.ride_id, "round_sha256": result["round_sha256"],
        })
        return result

    @app.get("/api/house-maxhinal/graft/rides/{ride_id}/rounds")
    def graft_rounds(ride_id: int):
        if creator_shelf.get_native_ride(ride_id) is None:
            raise HTTPException(status_code=404, detail="Maxhinal ride not found")
        return {"rounds": creator_shelf.list_graft_rounds(ride_id)}

    @app.get("/api/house-maxhinal/graft/rounds/{round_sha256}")
    def graft_round_read(round_sha256: str):
        try:
            result = creator_shelf.get_graft_round(round_sha256)
        except CreatorConflict as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        if result is None:
            raise HTTPException(status_code=404, detail="GRAFT round not found")
        return result

    @app.get("/api/house-maxhinal/graft/candidates/{candidate_sha256}/draft")
    def graft_draft_open(candidate_sha256: str):
        try:
            return open_draft(creator_shelf, candidate_sha256)
        except (GraftWitnessError, CreatorConflict) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/api/house-maxhinal/graft/drafts")
    def graft_draft_save(payload: GraftDraftSaveRequest, request: Request):
        _creator_write_guard(request)
        try:
            result = save_draft(creator_shelf, **payload.model_dump())
        except (GraftWitnessError, CreatorConflict) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        journal.append("house.graft.draft_revision_saved", {
            "candidate_sha256": payload.candidate_sha256, "revision": result["revision"],
            "draft_sha256": result["draft_sha256"],
        })
        return result

    @app.get("/api/house-maxhinal/graft/candidates/{candidate_sha256}/draft/revisions")
    def graft_draft_revisions(candidate_sha256: str):
        try:
            candidate_context(creator_shelf, candidate_sha256)
            return {"revisions": creator_shelf.list_graft_draft_revisions(candidate_sha256)}
        except (GraftWitnessError, CreatorConflict) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get("/api/house-maxhinal/graft/candidates/{candidate_sha256}/draft/revisions/{revision}")
    def graft_draft_revision(candidate_sha256: str, revision: int):
        try:
            candidate_context(creator_shelf, candidate_sha256)
            result = creator_shelf.get_graft_draft_revision(candidate_sha256, revision)
        except (GraftWitnessError, CreatorConflict) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        if result is None:
            raise HTTPException(status_code=404, detail="GRAFT draft revision not found")
        return result

    @app.post("/api/house-maxhinal/graft/preview")
    def graft_structural_preview(payload: GraftWitnessPreviewRequest, request: Request):
        _creator_write_guard(request)
        try:
            return preview_graft(config, creator_shelf, **payload.model_dump())
        except (GraftWitnessError, CreatorConflict) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/api/house-maxhinal/graft/measure")
    def graft_structural_measure(payload: GraftWitnessRunRequest, request: Request):
        _creator_write_guard(request)
        try:
            result = measure_graft(config, creator_shelf, **payload.model_dump())
        except (GraftWitnessError, CreatorConflict) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        journal.append("house.graft.dogram_witness_saved", {
            "ride_id": payload.ride_id, "witness_sha256": result["witness_sha256"],
            "specimen_sha256": payload.expected_specimen_sha256,
        })
        return result

    @app.get("/api/house-maxhinal/graft/rides/{ride_id}/witnesses")
    def graft_structural_witnesses(ride_id: int):
        if creator_shelf.get_native_ride(ride_id) is None:
            raise HTTPException(status_code=404, detail="Maxhinal ride not found")
        return {"witnesses": creator_shelf.list_graft_witnesses(ride_id)}

    @app.get("/api/house-maxhinal/graft/witnesses/{witness_sha256}")
    def graft_structural_witness(witness_sha256: str):
        try:
            result = creator_shelf.get_graft_witness(witness_sha256)
        except CreatorConflict as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        if result is None:
            raise HTTPException(status_code=404, detail="GRAFT witness not found")
        return result


    # LIFESTREAM-002: explicit root-scoped inbox. No request supplies a host, OBS
    # command, arbitrary shell action, absolute source path, or publish capability.
    @app.get("/api/lifestream/moments")
    def lifestream_list():
        return {"moments": moment_inbox.list_moments()}

    @app.post("/api/lifestream/moments/import")
    def lifestream_import(payload: LivingMomentImportRequest, request: Request):
        _creator_write_guard(request)
        try:
            result = moment_inbox.import_moment(
                payload.root_id, payload.manifest_path, payload.source_path)
        except (ValueError, OSError, UnicodeError, TypeError) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        journal.append("lifestream.moment.imported", {"moment_id": result["momentId"]})
        return result

    @app.get("/api/lifestream/moments/{moment_id}")
    def lifestream_inspect(moment_id: str):
        try:
            return moment_inbox.inspect(moment_id)
        except (ValueError, OSError, TypeError) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get("/api/lifestream/moments/{moment_id}/returns")
    def lifestream_returns(moment_id: str):
        try:
            return {"returns": moment_inbox.list_returns(moment_id)}
        except (ValueError, OSError, TypeError) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/api/lifestream/moments/{moment_id}/returns")
    def lifestream_draft(moment_id: str, payload: LivingMomentDraftRequest, request: Request):
        _creator_write_guard(request)
        try:
            result = moment_inbox.save_return(
                moment_id, kind=payload.kind, text=payload.text,
                admitted_by=payload.admitted_by, reviewed=payload.reviewed)
        except (ValueError, OSError, UnicodeError, TypeError) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        journal.append("lifestream.return.reviewed", {
            "moment_id": result["momentId"], "return_id": result["returnId"]})
        return result

    @app.get("/api/lifestream/moments/{moment_id}/returns/{return_id}")
    def lifestream_export(moment_id: str, return_id: str):
        try:
            return moment_inbox.export_return(moment_id, return_id)
        except (ValueError, OSError, TypeError, KeyError) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get("/api/broadcast/door")
    def local_broadcast_door():
        repos = discover_repositories(config.roots, config.max_repo_depth)
        return broadcast_door(config, repos)

    @app.get("/api/groundkeeper/first-ignition")
    def groundkeeper_ignition(seed: str = Query(
        default="static-first-ignition", min_length=1, max_length=128
    )):
        """Synthetic-only, deterministic, non-persistent HOUSE experimental view."""
        try:
            return groundkeeper_first_ignition(seed=seed)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/machine")
    def machine():
        snapshot = sample_machine(config.roots)
        journal.append(
            "machine.sampled",
            {"cpu_percent": snapshot.cpu_percent, "memory_percent": snapshot.memory.percent},
        )
        return asdict(snapshot)


    @app.post("/api/aperture/analyze", response_model=ApertureRecordResponse)
    def aperture_analyze(request: ApertureAnalyzeRequest) -> ApertureRecordResponse:
        if request.parent_id is not None:
            parent = journal.get_sense_field(request.parent_id)
            if parent is None:
                raise HTTPException(status_code=400, detail=f"unknown parent sense field: {request.parent_id}")
            if parent.raw_text != request.raw_text:
                raise HTTPException(
                    status_code=400,
                    detail="child sense field must preserve the same raw carrier as its parent",
                )

        result = analyze_aperture(request.raw_text, request.context_text)
        payload = asdict(result)
        record = journal.append_sense_field(
            raw_text=request.raw_text,
            parent_id=request.parent_id,
            payload=payload,
        )
        journal.append(
            "aperture.analyzed",
            {
                "sense_field_id": record.id,
                "parent_id": record.parent_id,
                "status": result.status,
                "reading_count": len(result.readings),
            },
        )
        return _sense_field_response(record)

    @app.get("/api/aperture/history", response_model=ApertureHistoryResponse)
    def aperture_history(limit: int = Query(default=50, ge=1, le=200)) -> ApertureHistoryResponse:
        return ApertureHistoryResponse(
            sense_fields=[_sense_field_response(record) for record in journal.latest_sense_fields(limit)]
        )

    @app.get("/api/objects/inspect", response_model=ObjectResponse)
    def inspect_object(root_id: str, path: str = "") -> ObjectResponse:
        obj = _inspect_object(config, root_id, path)
        journal.append(
            "object.inspected",
            {"root_id": obj.root_id, "path": obj.path, "kind": obj.kind},
        )
        return obj

    return app


def main() -> None:
    config = load_config()
    uvicorn.run(
        create_app(config),
        host=config.bind_host,
        port=config.port,
        access_log=False,
    )


if __name__ == "__main__":
    main()
