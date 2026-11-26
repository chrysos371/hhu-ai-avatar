import json
import threading
import urllib.error
import urllib.request
from urllib.parse import quote
import pytest
from avatar.web import create_server


@pytest.fixture
def api_v1(tmp_path, monkeypatch):
    from avatar.config import config

    monkeypatch.setattr(config.llm, "api_key", "")
    monkeypatch.setattr(config.embedding, "model", "")
    server = create_server(str(tmp_path / "v1.db"), port=0)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()

    def request(path, data=None, token=True):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["X-Avatar-Token"] = server.token
        req = urllib.request.Request(
            f"http://127.0.0.1:{server.server_port}" + path,
            data=None if data is None else json.dumps(data).encode(),
            headers=headers,
        )
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as r:
            return r.code, json.loads(r.read())

    yield request, server
    server.shutdown()
    t.join()
    server.server_close()


def test_system_audit_envelope_and_legacy_compat(api_v1):
    r, _ = api_v1
    code, body = r("/api/v1/system")
    assert code == 200 and set(body) == {"data", "error", "request_id"}
    assert body["data"]["mode"] == "single-user-local" and body["request_id"]
    assert "api_key" not in json.dumps(body)
    assert r("/api/v1/audit?limit=0")[0] == 422
    assert r("/api/v1/system", token=False)[0] == 403
    assert r("/api/state")[0] == 200


def test_persona_draft_confirm_and_reverse_api(api_v1):
    r, _ = api_v1
    old = r("/api/v1/persona")[1]["data"]
    code, body = r("/api/v1/persona/draft", {"changes": {"name": "星澜"}})
    assert code == 201
    d = body["data"]
    assert r("/api/v1/persona")[1]["data"] == old
    assert (
        r(f"/api/v1/operations/{d['draft_id']}/confirm", {"confirmation_token": "bad"})[
            0
        ]
        == 403
    )
    code, applied = r(
        f"/api/v1/operations/{d['draft_id']}/confirm",
        {"confirmation_token": d["confirmation_token"]},
    )
    assert code == 200
    assert r("/api/v1/persona")[1]["data"]["data"]["name"] == "星澜"
    assert (
        r(
            f"/api/v1/operations/{d['draft_id']}/confirm",
            {"confirmation_token": d["confirmation_token"]},
        )[0]
        == 409
    )
    aid = applied["data"]["audit_id"]
    assert r(f"/api/v1/audit/{aid}/reverse-draft", {})[0] == 201


def test_chat_trace_does_not_expose_prompts(api_v1):
    r, _ = api_v1
    code, body = r("/api/v1/chat", {"text": "我喜欢游泳"})
    assert code == 200
    result = body["data"]
    assert result["reply"] and result["trace"]["recalled_memories"]
    assert "system_prompt" not in json.dumps(result)
    assert result["trace"]["verifier"]["available"] is False


def test_conversation_snapshot_is_authenticated_and_rejects_invalid_cursors(api_v1):
    request, server = api_v1
    assert request('/api/v1/conversation', token=False)[0] == 403
    code, body = request('/api/v1/conversation')
    assert code == 200
    assert body['data'] == {'instance_id': server.session_id, 'revision': 0, 'items': [],
                            'has_more': False, 'next_before_id': None}
    for query in ['limit=0', 'limit=201', 'before_id=0', 'before_id=x', 'revision=-1', 'unknown=1', 'limit=2&limit=3']:
        assert request('/api/v1/conversation?' + query)[0] == 422


def test_conversation_restores_original_completed_result_without_chat_replay(api_v1):
    request, server = api_v1
    result = request('/api/v1/chat', {'text': '你好，记录这个测试回合'})[1]['data']
    before = list(server.short_term)
    page = request('/api/v1/conversation')[1]['data']
    assert len(page['items']) == 2
    assert page['items'][-1]['result'] == result
    assert page['items'][-1]['id'] == result['conversation']['assistant_message_id']
    assert page['items'][0]['id'] == result['conversation']['user_message_id']
    assert server.short_term == before


def test_conversation_changes_auth_metadata_and_invalid_parameters(api_v1):
    request, server = api_v1
    path = '/api/v1/conversation/changes?instance_id=unknown&revision=0'
    assert request(path, token=False)[0] == 403
    code, body = request(path)
    assert code == 200
    assert body['data'] == {'instance_id': server.session_id, 'revision': 0}
    for query in ['', 'instance_id=a', 'revision=0', 'instance_id=a&revision=-1',
                  'instance_id=a&revision=0&revision=1', 'instance_id=a&revision=0&extra=1',
                  'instance_id=&revision=0', 'instance_id=a&revision=1.1']:
        assert request('/api/v1/conversation/changes?' + query)[0] == 422


def test_knowledge_import_requires_confirmation(api_v1):
    r, _ = api_v1
    code, body = r(
        "/api/v1/knowledge/preview-text",
        {"title": "手册", "text": "实验室开门时间为上午九点。"},
    )
    assert code == 201
    assert r("/api/v1/knowledge/sources")[1]["data"] == []
    d = body["data"]["draft"]
    assert (
        r(
            f"/api/v1/operations/{d['draft_id']}/confirm",
            {"confirmation_token": d["confirmation_token"]},
        )[0]
        == 200
    )
    assert r("/api/v1/knowledge/search?q=" + quote("实验室"))[1]["data"]


def test_persona_preview_never_activates_or_writes_history(api_v1, monkeypatch):
    from avatar.brain.admin_agent import ManagementTransport

    r, _ = api_v1
    before = r("/api/v1/persona")[1]["data"]
    monkeypatch.setattr(
        ManagementTransport, "chat", lambda self, messages: '{"reply":"我会仔细听。"}'
    )
    code, body = r(
        "/api/v1/persona/preview-chat",
        {"changes": {"name": "仅预览"}, "text": "今天好累"},
    )
    assert code == 200 and body["data"]["reply"] == "我会仔细听。"
    assert r("/api/v1/persona")[1]["data"] == before
    assert len(r("/api/v1/persona/history")[1]["data"]) == 1
    assert r("/api/v1/audit")[1]["data"] == []


def test_production_legacy_writes_disabled_but_reads_preserved(api_v1):
    r, server = api_v1
    server.legacy_writes = False
    assert r("/api/state")[0] == 200
    assert r("/api/reminders", {"text": "提醒我明天下午3点答辩"})[0] == 410
    assert r("/api/v1/reminders")[1]["data"] == []
    code, body = r("/api/v1/reminders", {"text": "提醒我明天下午3点答辩"})
    assert code == 201
    assert r("/api/v1/reminders")[1]["data"] == []
    draft = body["data"]
    assert (
        r(
            f"/api/v1/operations/{draft['draft_id']}/confirm",
            {"confirmation_token": draft["confirmation_token"]},
        )[0]
        == 200
    )
    rows = r("/api/v1/reminders")[1]["data"]
    assert len(rows) == 1
    d = r(f"/api/v1/reminders/{rows[0]['id']}/status-draft", {"status": "completed"})[
        1
    ]["data"]
    assert r("/api/v1/reminders")[1]["data"][0]["status"] == "active"
    assert (
        r(
            f"/api/v1/operations/{d['draft_id']}/confirm",
            {"confirmation_token": d["confirmation_token"]},
        )[0]
        == 200
    )
    assert r("/api/v1/reminders")[1]["data"][0]["status"] == "completed"


def test_memory_correction_and_filter_api(api_v1):
    from avatar.brain.memory import MemoryStore

    r, server = api_v1
    memory = MemoryStore(server.db_path)
    try:
        fid = memory.remember_user("名字", "小林")
    finally:
        memory.close()
    d = r(
        "/api/v1/memory/batch-draft",
        {"actions": [{"id": fid, "action": "correct", "content": "小张"}]},
    )[1]["data"]
    assert r(f"/api/v1/memory/{fid}")[1]["data"]["status"] == "active"
    assert (
        r(
            f"/api/v1/operations/{d['draft_id']}/confirm",
            {"confirmation_token": d["confirmation_token"]},
        )[0]
        == 200
    )
    rows = r("/api/v1/memory?confirmation=manual_correction")[1]["data"]
    assert len(rows) == 1 and "小张" in rows[0]["content"]
    assert len(r("/api/v1/memory?history=1")[1]["data"]) == 2
    assert r("/api/v1/memory?since=NaN")[0] == 422


def test_memory_graph_metadata_retains_tags_shared_source_without_writing(api_v1):
    from avatar.brain.memory import MemoryStore
    r, server = api_v1
    memory = MemoryStore(server.db_path)
    try:
        source = memory.add_message('user', '喜欢阅读，周末去图书馆。', 'graph-test')
        first = memory.remember('喜欢阅读', memory_type='preference', tags=['阅读', '休闲'], source_message_id=source)
        second = memory.remember('周末去图书馆', memory_type='goal', tags=['阅读'], source_message_id=source)
        revision = memory.context_revision
    finally:
        memory.close()
    rows = r('/api/v1/memory')[1]['data']
    by_id = {row['id']: row for row in rows}
    assert by_id[first]['tags'] == ['休闲', '阅读']
    assert by_id[second]['tags'] == ['阅读']
    assert by_id[first]['source_message_ids'] == [source]
    assert by_id[second]['source_message_ids'] == [source]
    assert 'content_vector' not in by_id[first]
    memory = MemoryStore(server.db_path)
    try:
        assert memory.context_revision == revision
    finally:
        memory.close()
