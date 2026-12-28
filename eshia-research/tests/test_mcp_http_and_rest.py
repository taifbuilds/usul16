"""The public tools: the three newer queries, and all three ways of reaching them."""

from __future__ import annotations

import asyncio
import json
import re
import socket
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
import uvicorn
from fastapi.testclient import TestClient
from mcp import Client
from mcp.client.sse import sse_client
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from eshia_research.api.main import app
from eshia_research.db import Base
from eshia_research.fts import rebuild_fts_indexes, rebuild_staged_reports_fts, search_pages_fts, search_pages_fts_by_book
from eshia_research.mcp import server, tools
from eshia_research.models import (
    Book,
    Chain,
    ChainName,
    Hadith,
    Page,
    Person,
    StagedChain,
    StagedChainNode,
    StagedReport,
    Volume,
)
from eshia_research.normalise import normalise_arabic_persian as norm

TOOL_NAMES = {
    "query_topic_hadiths",
    "list_corpus_books",
    "get_report_detail",
    "get_hadith_dossier",
    "compute_witness_ledger",
    "run_forensic_sweep",
    "audit_claim_cluster",
    "reconstruct_isnad_variants",
    "test_rijal_principle",
    "lookup_chain_name",
    "get_narrator_dossier",
    "search_reference_texts",
    "search_library",
    "get_page",
    "get_book_metadata",
    "measure_topic_recall",
}
PUBLIC_HEADERS = {
    "Host": "usul16.com",
    "Origin": "https://claude.ai",
    "Accept": "application/json, text/event-stream",
}
MATN = "إن الله عز وجل لم يبعث نبيا قط حتى يأخذ عليه ثلاث خصال الإقرار بالعبودية وخلع الأنداد وأن الله يقدم ما يشاء ويؤخر ما يشاء"
OTHER_MATN = "من صام يوما تطوعا أدخله الله الجنة وكتب له بكل ساعة صيام شهر كامل وغفر له ذنوبه كلها"


@pytest.fixture(scope="module", autouse=True)
def corpus(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    """Al-Kafi, Kamal al-Din and al-Wasa'il hold one report between them; al-Najashi is a page."""
    path = tmp_path_factory.mktemp("corpus") / "corpus.db"
    engine = create_engine(f"sqlite:///{path}")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        books = {
            sbid: Book(
                source_book_id=sbid,
                title_original=title,
                title_normalised=norm(title),
                source_url=f"https://lib.eshia.ir/{sbid}",
                volume_count=1,
            )
            for sbid, title in {
                "11005": "الكافي",
                "71860": "بحار الأنوار",
                "27045": "كمال الدين وتمام النعمة",
                "11025": "وسائل الشيعة",
                "14028": "رجال النجاشي",
                "10241": "اختيار معرفة الرجال",
            }.items()
        }
        zurara = Person(canonical_name_ar="زرارة بن أعين", canonical_name_norm=norm("زرارة بن أعين"), kind="individual")
        layth = Person(canonical_name_ar="ليث بن البختري", canonical_name_norm=norm("ليث بن البختري"), kind="individual")
        yahya = Person(canonical_name_ar="يحيى بن القاسم", canonical_name_norm=norm("يحيى بن القاسم"), kind="individual")
        db.add_all([*books.values(), zurara, layth, yahya])
        db.flush()

        def page(sbid: str, number: int, text: str) -> Page:
            volume = Volume(book_id=books[sbid].id, volume_number=number, source_url=f"https://lib.eshia.ir/{sbid}/{number}/1")
            db.add(volume)
            db.flush()
            row = Page(
                book_id=books[sbid].id,
                volume_id=volume.id,
                volume_number=number,
                page_number=number,
                text_raw=text,
                text_normalised=norm(text),
                source_url=f"https://lib.eshia.ir/{sbid}/{number}/{number}",
                checksum=f"{sbid}-{number}",
            )
            db.add(row)
            db.flush()
            return row

        page("11005", 1, MATN)
        for number in (1, 2, 3):
            page("14028", number, f"زرارة بن أعين {'شيخ أصحابنا ' * number}")
        page("10241", 1, "زرارة بن أعين")

        def hadith(sbid: str, public_id: str, number: str, isnad: str, matn: str, status: str = "pending") -> Hadith:
            row = Hadith(
                public_id=public_id,
                book_id=books[sbid].id,
                volume_start=1,
                page_start=1,
                volume_end=1,
                page_end=1,
                sequence_in_book=int(public_id.rpartition("-")[2]),
                sequence_in_page=1,
                printed_number=number,
                section_title="باب البداء",
                isnad_raw=isnad,
                isnad_normalised=norm(isnad),
                matn_raw=matn,
                matn_normalised=norm(matn),
                full_text_raw=f"{isnad} {matn}",
                full_text_normalised=norm(f"{isnad} {matn}"),
                source_url=f"https://lib.eshia.ir/{sbid}/1/1",
                review_status=status,
            )
            db.add(row)
            db.flush()
            return row

        first = hadith("11005", "alkafi-858", "3", "علي بن إبراهيم عن أبيه عن زرارة بن أعين عن أبي عبد الله ع قال", MATN)
        db.add(Chain(hadith_id=first.id, chain_number=1, raw_isnad="علي بن إبراهيم عن أبيه"))
        hadith("11005", "alkafi-859", "4", "عن أبي جعفر ع قال", OTHER_MATN)
        hadith("11005", "alkafi-860", "5", "", "باب", status="rejected_non_hadith_fragment")
        hadith("71860", "bihar-123", "1", "كا: عن زرارة عن أبي عبد الله ع قال", MATN)

        def staged(row_id: int, sbid: str, tier: str, isnad: str, chapter: str) -> StagedReport:
            row = StagedReport(
                id=row_id,
                source_book_id=sbid,
                tier=tier,
                volume=2,
                start_page=516,
                end_page=517,
                report_number="44",
                layer="primary_text",
                isnad_raw=isnad,
                matn_raw=MATN,
                matn_norm=norm(MATN),
                source_url=f"https://lib.eshia.ir/{sbid}/2/516",
                metadata_json={"chapter": chapter},
            )
            db.add(row)
            db.flush()
            return row

        early = staged(106253, "27045", "1B", "حدثنا أبي عن أبي بصير عن زرارة بن أعين عن أبي عبد الله ع قال", "باب التوقيعات")
        staged(159204, "11025", "collection", "محمد بن يعقوب عن علي بن إبراهيم عن أبي عبد الله ع قال", "أبواب البداء")
        chain = StagedChain(staged_report_id=early.id, chain_index=0, isnad_raw=early.isnad_raw or "", opening_type="full")
        db.add(chain)
        db.flush()
        for position, (form, person, status) in enumerate(
            [("أبي بصير", None, "ambiguous"), ("زرارة بن أعين", zurara, "resolved")]
        ):
            db.add(
                StagedChainNode(
                    staged_chain_id=chain.id,
                    position=position,
                    surface_form=form,
                    surface_norm=norm(form),
                    resolved_person_id=person.id if person else None,
                    resolution_status=status,
                )
            )

        def name(text: str, status: str, *, person: Person | None = None, candidates=None, mentions: int = 1) -> ChainName:
            return ChainName(
                name_norm=norm(text),
                status=status,
                person_id=person.id if person else None,
                candidate_person_ids_json=candidates,
                mentions_four_books=mentions,
                mentions_bihar=2,
                mentions_other_books=3,
                profile_json={"narrates_from": [["ابو عبد الله", 9]], "narrated_by": [], "examples": ["alkafi-858"]},
            )

        db.add_all(
            [
                name("زرارة بن أعين", "identified", person=zurara, mentions=5),
                name("حمزة بن حمران ابن أخي زرارة بن أعين", "identified", person=layth, mentions=900),
                name("رواية زرارة بن أعين", "not_a_name", mentions=2000),
                name("أبو بصير", "shared", candidates=[layth.id, yahya.id], mentions=50),
            ]
        )
        rebuild_fts_indexes(db)
        rebuild_staged_reports_fts(db)
    engine.dispose()

    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("ESHIA_RESEARCH_DB_PATH", str(path))
        yield path
        if server._RO_ENGINE is not None:
            server._RO_ENGINE.dispose()


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    with TestClient(app) as running:
        yield running


@pytest.fixture(scope="module")
def live_url() -> Iterator[str]:
    """A real server: an SSE stream never ends, so the in-process client cannot read one."""
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    running = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=running.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 20
    while not running.started and time.monotonic() < deadline:
        time.sleep(0.02)
    assert running.started
    yield f"http://127.0.0.1:{port}"
    running.should_exit = True
    thread.join(timeout=20)
    assert not thread.is_alive()


def rpc(client: TestClient, method: str, params: dict | None = None, *, path: str = "/mcp") -> dict:
    response = client.post(
        path,
        json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
        headers=PUBLIC_HEADERS,
        follow_redirects=False,
    )
    assert response.status_code == 200, response.text
    assert response.headers["access-control-allow-origin"] == "*"
    data = next(line for line in response.text.splitlines() if line.startswith("data:"))
    return json.loads(data.removeprefix("data:"))["result"]


def call(client: TestClient, name: str, arguments: dict, *, path: str = "/mcp") -> dict:
    result = rpc(client, "tools/call", {"name": name, "arguments": arguments}, path=path)
    assert not result.get("isError"), result
    return json.loads(result["content"][0]["text"])


# --- The three newer tools ------------------------------------------------------------


def test_list_corpus_books_totals_and_filters() -> None:
    full = server.list_corpus_books()
    summary = full["corpus_summary"]
    assert (summary["split_hadith_books"], summary["registered_chain_names"], summary["persons"]) == (4, 4, 3)
    # The rejected fragment is a split row but not a report anyone can find.
    assert (summary["split_reports"], summary["searchable_reports"], summary["rejected_fragments"]) == (6, 5, 1)

    books = {book["source_book_id"]: book for book in full["books"]}
    assert (books["11005"]["report_count"], books["11005"]["chain_count"], books["11005"]["page_count"]) == (2, 1, 1)
    assert (books["27045"]["tier"], books["27045"]["stratum"], books["27045"]["chain_count"]) == ("1B", "stage2_primary", 1)
    assert (books["11025"]["tier"], books["11025"]["stratum"]) == ("collection", "secondary_collection")
    assert (books["14028"]["stratum"], books["14028"]["page_count"]) == ("reference", 3)
    assert books["71860"]["action"] == "QUARANTINE"
    assert {"digital_warning", "attribution_status", "trap", "compiler_death_ah", "author_ar"} <= books["14028"].keys()

    def ids(**filters) -> set[str]:
        return {book["source_book_id"] for book in server.list_corpus_books(**filters)["books"]}

    assert ids(split_only=True) == {"11005", "71860", "27045", "11025"}
    assert ids(split_only=True, include_quarantined=False) == {"11005", "27045", "11025"}
    assert ids(tier="Tier 1A") == {"14028", "10241"}
    assert ids(query="Kamāl al-Dīn") == ids(query="كمال الدين") == ids(query="27045") == {"27045"}
    assert server.list_corpus_books(tier="nonsense")["status"] == "error"


@pytest.mark.parametrize("uid", ["alkafi-858", "K858", "k858", " alkafi-858 "])
def test_get_report_detail_canonical(uid: str) -> None:
    detail = server.get_report_detail(uid)
    assert (detail["status"], detail["uid"]) == ("ok", "alkafi-858")
    assert detail["dossier"]["text"]
    parallels = detail["parallels"]
    assert parallels["origin_class"] == "early_primary"
    # The early book is a witness; al-Wasa'il and Bihar only quote.
    assert [w["uid"] for w in parallels["other_primary_witnesses"]] == ["staged:27045:2:516:106253"]
    assert {w["uid"] for w in parallels["secondary_requotes"]} == {"collection:11025:2:516:159204", "bihar-123"}


@pytest.mark.parametrize("uid", ["staged:27045:2:516:106253", "staged:106253", "S106253", "106253"])
def test_get_report_detail_staged(uid: str) -> None:
    detail = server.get_report_detail(uid)
    assert (detail["status"], detail["uid"]) == ("ok", "staged:27045:2:516:106253")
    report = detail["report"]
    assert (report["matn_raw"], report["chapter"], report["end_page"]) == (MATN, "باب التوقيعات", 517)
    assert detail["attributed_speaker"].startswith("Imam Jaʿfar")
    assert detail["book"]["trap"]
    abu_basir, zurara = detail["chains"][0]["nodes"]
    # «أبي بصير» in the chain is registered as «ابو بصیر».
    assert abu_basir["name_register"]["status"] == "shared"
    assert len(abu_basir["name_register"]["candidate_person_ids"]) == 2
    assert zurara["resolved_person"]["canonical_name_ar"] == "زرارة بن أعين"


def test_get_report_detail_collection_unrelated_and_unknown() -> None:
    quoted = server.get_report_detail("collection:11025:2:516:159204")
    assert quoted["stratum"] == "secondary_collection"
    assert quoted["parallels"]["earliest_witness_uid"] == "alkafi-858"

    alone = server.get_report_detail("alkafi-859")["parallels"]
    assert (alone["other_primary_witness_count"], alone["secondary_requote_count"]) == (0, 0)
    assert "parallels" not in server.get_report_detail("alkafi-859", find_parallels=False)

    # The row exists, but not in the book this id names.
    for wrong in ("staged:15084:2:516:106253", "alkafi-999999", "S999999", "nonsense"):
        assert server.get_report_detail(wrong)["status"] == "not_found"


def test_lookup_chain_name_ranks_exact_first_and_names_candidates() -> None:
    found = server.lookup_chain_name("زرارة بن أعين")
    assert [(n["match"], n["status"]) for n in found["names"]] == [
        ("exact", "identified"),
        ("contains", "identified"),
        ("contains", "not_a_name"),
    ]
    assert found["names"][0]["person"]["canonical_name_ar"] == "زرارة بن أعين"
    assert found["names"][0]["profile"]["narrates_from"] == [["ابو عبد الله", 9]]
    # The other printed spelling of the final letter finds the same man.
    assert server.lookup_chain_name("زراره بن اعين")["names"][0]["match"] == "exact"

    shared = server.lookup_chain_name("أبي بصير")["names"][0]
    assert (shared["status"], shared["person"]) == ("shared", None)
    assert {p["canonical_name_ar"] for p in shared["candidate_persons"]} == {"ليث بن البختري", "يحيى بن القاسم"}

    assert server.lookup_chain_name("%")["status"] == "not_found"


def test_page_search_by_book_agrees_with_one_search_per_book() -> None:
    with server.readonly_session() as db:
        together = search_pages_fts_by_book(db, "زرارة بن أعين", source_book_ids=["14028", "10241"], per_book_limit=2, phrase=True)
        for sbid, pages in together.items():
            assert pages == search_pages_fts(db, "زرارة بن أعين", source_book_ids=[sbid], limit=2, phrase=True)
    assert (len(together["14028"]), len(together["10241"])) == (2, 1)


# --- Limits for remote clients --------------------------------------------------------


def test_fit_cuts_lists_never_text() -> None:
    long_text = "ن" * 3000
    result = {"status": "ok", "total": 40, "groups": [{"matn": long_text, "rank": n} for n in range(40)]}
    fitted = tools.fit(result, 30_000)
    assert len(tools._dump(fitted)) <= 30_000
    assert fitted["shortened"]["lists"]["groups"] == {"kept": len(fitted["groups"]), "of": 40}
    assert [g["rank"] for g in fitted["groups"]] == list(range(len(fitted["groups"])))
    assert all(g["matn"] == long_text for g in fitted["groups"])

    small = {"status": "ok", "groups": [1, 2]}
    assert tools.fit(small, 30_000) is small


def test_slow_call_answers_running_and_is_computed_once(monkeypatch: pytest.MonkeyPatch) -> None:
    release, runs = threading.Event(), []

    def slow(query: str) -> dict:
        runs.append(query)
        release.wait(10)
        return {"status": "ok", "query": query}

    tool = tools.Tool(slow, "Slow", "GET", "")

    async def scenario() -> None:
        first = json.loads(await tools.call_tool(tool, {"query": "a"}, wait_seconds=0.05))
        assert first["status"] == "running"
        release.set()
        assert json.loads(await tools.call_tool(tool, {"query": "a"}, wait_seconds=5)) == {"status": "ok", "query": "a"}
        assert runs == ["a"]
        await tools.call_tool(tool, {"query": "b"}, wait_seconds=5)
        assert runs == ["a", "b"]

        monkeypatch.setitem(tools._MAX_UNFINISHED, False, 0)
        assert json.loads(await tools.call_tool(tool, {"query": "c"}))["status"] == "busy"

    asyncio.run(scenario())


def test_failed_call_is_reported_and_not_remembered() -> None:
    outcomes = iter([ValueError("page must be positive"), FileNotFoundError("/home/app/corpus.db")])

    def flaky() -> dict:
        for error in outcomes:
            raise error
        return {"status": "ok"}

    tool = tools.Tool(flaky, "Flaky", "GET", "")
    bad_input, fault, answer = (json.loads(asyncio.run(tools.call_tool(tool, {}))) for _ in range(3))
    assert bad_input == {"status": "error", "error": "page must be positive"}
    # A fault inside the server must not tell strangers where its files are.
    assert fault == {"status": "error", "error": "`flaky` failed on the server."}
    assert answer == {"status": "ok"}


# --- Streamable HTTP ------------------------------------------------------------------


@pytest.mark.parametrize("path", ["/mcp", "/mcp/"])
def test_streamable_http_behind_the_public_host(client: TestClient, path: str) -> None:
    info = rpc(
        client,
        "initialize",
        {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}},
        path=path,
    )
    assert info["serverInfo"]["name"] == "usul16-audit-engine"
    assert "query_topic_hadiths" in info["instructions"]

    listed = rpc(client, "tools/list", path=path)["tools"]
    assert {tool["name"] for tool in listed} == TOOL_NAMES
    for tool in listed:
        assert len(tool["description"]) > 100
        assert tool["annotations"]["readOnlyHint"] is True
        for name, schema in tool["inputSchema"].get("properties", {}).items():
            assert schema.get("description"), f"{tool['name']}.{name}"

    assert call(client, "get_report_detail", {"uid": "S106253"}, path=path)["uid"] == "staged:27045:2:516:106253"
    # Models often send an all-digit id as a number.
    assert call(client, "get_report_detail", {"uid": 106253}, path=path)["uid"] == "staged:27045:2:516:106253"


def test_mcp_topic_search_pages_through_one_result(client: TestClient) -> None:
    arguments = {"queries": ["يقدم ما يشاء", "صام"], "evaluate_primary_chains": False, "max_groups_returned": 1}
    first = call(client, "query_topic_hadiths", arguments)
    second = call(client, "query_topic_hadiths", {**arguments, "group_offset": first["hadith_groups"][-1]["rank"]})
    totals = [page["coverage_ledger"]["deduplication"] for page in (first, second)]
    assert [t["unique_hadith_groups"] for t in totals] == [2, 2]
    assert [t["group_offset"] for t in totals] == [0, 1]
    heads = [page["hadith_groups"][0] for page in (first, second)]
    assert [g["rank"] for g in heads] == [1, 2]
    assert {g["canonical_head"]["uid"] for g in heads} == {"alkafi-858", "alkafi-859"}


def test_mcp_resources_and_prompts(client: TestClient) -> None:
    uris = {resource["uri"] for resource in rpc(client, "resources/list")["resources"]}
    assert uris == {"usul16://guide/quickstart", "usul16://protocol/judge-mode", "usul16://corpus/architecture"}
    for uri in uris:
        assert len(rpc(client, "resources/read", {"uri": uri})["contents"][0]["text"]) > 1000
    protocol = rpc(client, "resources/read", {"uri": "usul16://protocol/judge-mode"})["contents"][0]["text"]
    assert "Logical Reduction" in protocol

    prompts = {p["name"]: p["arguments"][0]["name"] for p in rpc(client, "prompts/list")["prompts"]}
    assert prompts == {
        "audit_belief_or_ruling": "topic",
        "trace_hadith_and_chains": "text_or_uid",
        "investigate_narrator": "narrator_name",
    }
    for name, argument in prompts.items():
        got = rpc(client, "prompts/get", {"name": name, "arguments": {argument: "«موضوع»"}})
        assert "«موضوع»" in got["messages"][0]["content"]["text"]


@pytest.mark.parametrize("path", ["/mcp", "/mcp/", "/mcp-sse/sse", "/mcp-sse/messages", "/tools/query_topic_hadiths"])
def test_preflight_is_open_on_tool_routes(client: TestClient, path: str) -> None:
    response = client.options(
        path,
        headers={
            "Origin": "https://chatgpt.com",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type, mcp-protocol-version",
        },
        follow_redirects=False,
    )
    assert response.status_code == 204
    assert response.headers["access-control-allow-origin"] == "*"
    assert response.headers["access-control-allow-methods"] == "GET, POST, DELETE, OPTIONS"
    assert response.headers["access-control-allow-headers"] == "content-type, mcp-protocol-version"
    assert response.headers["access-control-expose-headers"] == "Mcp-Session-Id"


def test_reader_routes_keep_their_own_cors_policy(client: TestClient) -> None:
    stranger = client.get("/health", headers={"Origin": "https://chatgpt.com"})
    assert "access-control-allow-origin" not in stranger.headers
    reader = client.get("/health", headers={"Origin": "http://localhost:3000"})
    assert reader.headers["access-control-allow-origin"] == "http://localhost:3000"
    refused = client.options("/books", headers={"Origin": "https://chatgpt.com", "Access-Control-Request-Method": "POST"})
    assert refused.status_code == 400


def test_browser_is_sent_to_the_setup_page(client: TestClient) -> None:
    page = client.get("/mcp", headers={"Accept": "text/html,*/*"}, follow_redirects=False)
    assert (page.status_code, page.headers["location"]) == (302, "https://usul16.com/mcp")
    assert client.get("/mcp", headers={"Accept": "text/event-stream"}, follow_redirects=False).status_code == 405


# --- Real clients over real sockets ---------------------------------------------------


def test_real_mcp_clients_over_both_transports(live_url: str) -> None:
    async def use(target) -> dict:
        async with Client(target) as mcp:
            listed = await mcp.list_tools()
            assert {tool.name for tool in listed.tools} == TOOL_NAMES
            result = await mcp.call_tool("lookup_chain_name", {"name": "زرارة بن أعين"})
            return json.loads(result.content[0].text)

    for target in (f"{live_url}/mcp", sse_client(f"{live_url}/mcp-sse/sse", headers={"Host": "usul16.com"})):
        assert asyncio.run(use(target))["names"][0]["status"] == "identified"


def test_legacy_sse_advertises_a_path_the_site_can_proxy(live_url: str) -> None:
    host, port = live_url.removeprefix("http://").split(":")
    with socket.create_connection((host, int(port)), timeout=10) as raw:
        raw.sendall(b"GET /mcp-sse/sse HTTP/1.1\r\nHost: usul16.com\r\nOrigin: https://claude.ai\r\nAccept: text/event-stream\r\n\r\n")
        seen = b""
        while b"session_id=" not in seen:
            chunk = raw.recv(4096)
            assert chunk, seen
            seen += chunk
    text = seen.decode().lower()
    assert text.startswith("http/1.1 200")
    assert "content-type: text/event-stream" in text
    assert "access-control-allow-origin: *" in text
    # Next.js compresses, and so holds back, a stream that does not forbid it.
    assert "no-transform" in text
    # No slash before the query: Next.js would answer one with a redirect.
    assert "data: /mcp-sse/messages?session_id=" in text


# --- REST -----------------------------------------------------------------------------


def test_openapi_describes_only_the_tools(client: TestClient) -> None:
    response = client.get("/tools/openapi.json", headers={"Origin": "https://chatgpt.com"})
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "*"
    schema = response.json()
    assert schema["openapi"] == "3.1.0"
    assert schema["servers"] == [{"url": "https://usul16.com/api", "description": "Usul16 Production API"}]
    assert "security" not in schema
    assert set(schema["paths"]) == {f"/tools/{name}" for name in TOOL_NAMES}

    operations = {path: op for path, methods in schema["paths"].items() for op in methods.values()}
    for path, operation in operations.items():
        assert operation["operationId"] == path.removeprefix("/tools/")
        # Limits ChatGPT sets on an imported action.
        assert 0 < len(operation["description"]) <= 300
        for parameter in operation.get("parameters", []):
            assert 0 < len(parameter["description"]) <= 700

    for name, model in schema["components"]["schemas"].items():
        assert model.get("properties"), name
        for field in model["properties"].values():
            assert field.get("description") and len(field["description"]) <= 700
    text = response.text
    assert '"null"' not in text
    for reference in set(part.split('"')[0] for part in text.split("#/components/schemas/")[1:]):
        assert reference in schema["components"]["schemas"]


def test_rest_calls(client: TestClient) -> None:
    headers = {"Host": "usul16.com", "Origin": "https://chatgpt.com"}

    def ok(response) -> dict:
        assert response.status_code == 200, response.text
        assert response.headers["access-control-allow-origin"] == "*"
        return response.json()

    topic = ok(client.post("/tools/query_topic_hadiths", json={"queries": ["يقدم ما يشاء"]}, headers=headers))
    (group,) = topic["hadith_groups"]
    assert group["canonical_head"]["uid"] == "alkafi-858"
    assert (group["primary_witness_count"], group["secondary_citation_count"]) == (2, 2)

    books = ok(client.get("/tools/list_corpus_books", params={"split_only": True}, headers=headers))
    assert books["count"] == 4
    assert ok(client.get("/tools/get_report_detail", params={"uid": "K858"}, headers=headers))["uid"] == "alkafi-858"
    assert ok(client.get("/tools/lookup_chain_name", params={"name": "أبي بصير"}, headers=headers))["count"] == 1
    page = ok(client.get("/tools/get_page", params={"source_book_id": "14028", "volume": 2, "page": 2}, headers=headers))
    assert page["text"].startswith("زرارة")
    hits = ok(
        client.get("/tools/search_reference_texts", params={"query": "زرارة", "source_book_ids": ["10241"]}, headers=headers)
    )
    assert {hit["eshia_id"] for hit in hits["results"]} == {"10241"}
    assert ok(client.get("/tools/search_library", params={"query": "الأنداد"}, headers=headers))["results"]
    ledger = ok(client.post("/tools/compute_witness_ledger", json={"witness_ids": ["alkafi-858"]}, headers=headers))
    assert ledger["total_witnesses"] == 1

    # A mistyped argument is refused, not silently ignored.
    assert client.post("/tools/query_topic_hadiths", json={"query": "البداء"}).status_code == 422
    assert client.get("/tools/lookup_chain_name", params={"name": "علي", "limit": 5000}).status_code == 422


def test_stdio_stays_the_default_transport(monkeypatch: pytest.MonkeyPatch) -> None:
    started = []

    class FakeServer:
        def run(self, **options) -> None:
            started.append(options)

    limits = []
    monkeypatch.setattr(server, "build_mcp_server", lambda **given: limits.append(given) or FakeServer())
    for arguments in ([], ["--transport", "streamable-http", "--port", "9000"]):
        monkeypatch.setattr("sys.argv", ["server", *arguments])
        server.main()
    assert started == [
        {"transport": "stdio"},
        {"transport": "streamable-http", "host": "127.0.0.1", "port": 9000, "stateless_http": True},
    ]
    assert limits == [{}, tools.REMOTE_LIMITS]


def test_public_page_lists_every_tool_and_parameter() -> None:
    page = Path(__file__).resolve().parents[2] / "web" / "src" / "app" / "mcp" / "reference.ts"
    listed = page.read_text(encoding="utf-8").split("export const TOOLS = {")[1].split("}")[0]
    shown = {name: re.findall(r'"(\w+)"', names) for name, names in re.findall(r"^  (\w+): \[(.*)\],$", listed, re.M)}
    assert shown == {tool.name: list(tool.signature.parameters) for tool in tools.TOOLS}
