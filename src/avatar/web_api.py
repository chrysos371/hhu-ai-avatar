"""Versioned management routing. HTTP/token boundaries remain in web.py."""

import json
import math
import os
import re
import time
import urllib.request
from .brain.admin_store import AdminStore, initial_persona
from .brain.operations import OperationService, OperationError
from .brain.persona import PersonaService
from .brain.emotion_overrides import EmotionOverrideService
from .web_state import automatic_emotion_snapshot
from .brain.knowledge import KnowledgeService
from .brain.reminders import ReminderStore
from .brain.summaries import SummaryStore


def public(row):
    return {k: v for k, v in row.items() if k != "content_vector"} if row else None


def enrich_chat_result(server, memory, result):
    recalled = [
        public(memory.inspect(i)) for i in result.get("recalled_ids", [])
    ]
    result["trace"] = {
        "recalled_memories": [
            {"id": r["id"], "content": r["content"], "status": r["status"]}
            for r in recalled
            if r
        ],
        "knowledge_sources": result.get("knowledge_sources", []),
        "knowledge_retrieval_degraded": result.get(
            "knowledge_retrieval_degraded", False
        ),
        "decision": {
            k: result.get(k)
            for k in (
                "strategy",
                "style",
                "user_emotion",
                "emotion",
                "user_valence",
                "user_arousal",
                "valence",
                "arousal",
                "analysis_mode",
                "generation_mode",
                "identity_grounding",
                "profile_grounding",
            )
        },
        "guard": result.get("boundary"),
        "verifier": {
            "available": False,
            "reason": "未配置通用语义验证器",
            "delivery_check": result.get("delivery_check"),
        },
        "tool_calls": [
            {"tool": c.get("tool"), "status": c.get("status")}
            for c in result.get("tool_calls", [])
        ],
    }
    from .brain.conversations import ConversationStore
    ConversationStore(memory).record_result(result)
    with server.state_lock:
        server.chat_events.append(
            {
                "timestamp": time.time(),
                "strategy": result.get("strategy"),
                "route": result.get("boundary", {}).get("route"),
                "valence": result.get("valence"),
                "arousal": result.get("arousal"),
                "context_revision": (result.get("conversation") or {}).get("revision"),
            }
        )
        server.chat_events[:] = server.chat_events[-100:]
    return result


class V1API:
    def __init__(self, server, memory, chat):
        self.server = server
        self.memory = memory
        self.chat = chat
        self.store = AdminStore(memory)
        self.store.migrate(initial_persona())
        self.ops = OperationService(self.store)

    def handle(self, post, path, query, data):
        if path == '/avatars' and not post:
            from .avatar_library import library_for
            return 200, library_for(self.server, self.memory).listing()
        if avatar_match := re.fullmatch(r'/avatars/([a-z0-9-]{1,80})/(select|delete)', path):
            if not post or data:
                raise OperationError(422, 'invalid_avatar_action')
            from .avatar_library import library_for
            library = library_for(self.server, self.memory)
            return 200, getattr(library, avatar_match[2])(avatar_match[1])
        if path == '/qq/status' and not post:
            import asyncio
            from .channels.qq.health import health
            return 200, asyncio.run(health())
        if path == '/qq/contexts' or path.startswith('/qq/contexts/'):
            from .channels.qq.admin_api import handle
            return handle(self.server, post, path, query, data)
        get = lambda key, default=None: query.get(key, [default])[0]

        if not post and path == '/conversation/actions':
            if (set(query) - {'limit', 'after_id', 'revision', 'source_message_id'}
                    or any(len(value) != 1 for value in query.values())):
                raise OperationError(422, 'invalid_action_receipts_query')
            try:
                options = {key: int(value[0]) for key, value in query.items()}
            except (ValueError, TypeError):
                raise OperationError(422, 'invalid_action_receipts_query') from None
            from .brain.action_receipts import ActionReceiptStore
            return 200, ActionReceiptStore(self.memory).read(self.server.session_id, **options)

        if not post and path == '/conversation/speaker':
            if query: raise OperationError(422, 'invalid_context_query')
            from .brain.speaker_context import SpeakerContextStore
            return 200, SpeakerContextStore(self.memory).read(self.server.session_id)

        if not post and path == '/conversation':
            if set(query) - {'limit', 'before_id', 'revision'} or any(len(v) != 1 for v in query.values()):
                raise OperationError(422, 'invalid_pagination')
            try:
                limit = int(get('limit', '100'))
                before_id = int(get('before_id')) if 'before_id' in query else None
                revision = int(get('revision')) if 'revision' in query else None
                if not 1 <= limit <= 200 or (before_id is not None and not 0 < before_id <= 2**63-1) or (revision is not None and revision < 0):
                    raise ValueError()
            except (ValueError, TypeError):
                raise OperationError(422, 'invalid_pagination') from None
            from .brain.conversations import ConversationStore
            return 200, ConversationStore(self.memory).read(self.server.session_id, limit=limit, before_id=before_id, revision=revision)

        if post and path == "/speech":
            return 201, self.server.speech.synthesize(data)
        if post and path == '/speech/cancel' and set(data) == {'request_id'}:
            return 200, self.server.speech.cancel(data['request_id'])
        if not post and path == "/speech/capabilities":
            return 200, self.server.transcription.capabilities()
        if post and path == '/turns':
            return 202, self.server.turns.submit(data).public()
        if (match := re.fullmatch(r'/turns/([A-Za-z0-9_-]{20,100})(/cancel)?', path)):
            if post and match[2] == '/cancel' and data == {}:
                return 200, self.server.turns.cancel(match[1])
            if not post and not match[2]:
                return 200, self.server.turns.get(match[1]).public()
            raise OperationError(422, 'invalid_turn_operation')

        def integer(key, default=None):
            try:
                return int(get(key, default))
            except (ValueError, TypeError):
                raise OperationError(422, "invalid_pagination") from None

        if not post and path == "/system":
            from .config import config

            return 200, {
                "mode": "single-user-local",
                "backend": {"available": True},
                "model": {
                    "configured": bool(config.llm.api_key),
                    "available": None,
                    "reason": "未执行对话探测",
                },
                "counts": self.store.system_counts(),
                "legacy_writes_enabled": self.server.legacy_writes,
            }
        if not post and path == "/audit":
            return 200, self.store.list_audit(
                limit=integer("limit", 100),
                before_id=(
                    integer("before_id") if get("before_id") is not None else None
                ),
                operation_type=get("operation_type"),
                status=get("status"),
            )
        if not post and path == "/dashboard":
            state = automatic_emotion_snapshot(self.server, self.memory)
            return 200, {
                "context": state['context'],
                "counts": self.store.system_counts(),
                "persona_version": self.store.current_persona()["id"],
                "emotion": {
                    **state['automatic'],
                    "label": state['label'],
                },
                "energy": state['energy'],
                "verification_rate": None,
                "verification_reason": "尚无独立语义验收统计",
                "recent_events": list(reversed(state['events'][-20:])),
                "audit": self.store.list_audit(limit=10),
            }
        if post and path == "/chat":
            text = data.get("text")
            use_web = data.get("use_web", False)
            mode = data.get('mode', 'chat')
            if (
                not isinstance(text, str)
                or not 1 <= len(text.strip()) <= 4000
                or type(use_web) is not bool
                or type(mode) is not str or mode not in ('chat', 'reminder_query')
                or mode == 'reminder_query' and (use_web or len(text) > 2000)
            ):
                raise OperationError(422, "invalid_chat")
            result = self.chat(text, use_web, **({'mode': mode} if mode != 'chat' else {}))
            return 200, enrich_chat_result(self.server, self.memory, result)
        if not post and path == "/persona":
            return 200, PersonaService(self.store).current()
        if not post and path == "/persona/history":
            return 200, PersonaService(self.store).history()
        if post and path == "/persona/preview-chat":
            from .brain.admin_agent import ManagementTransport
            from .brain.boundaries import BOUNDARY_PROMPT

            if (
                set(data) != {"changes", "text"}
                or not isinstance(data["text"], str)
                or not 1 <= len(data["text"].strip()) <= 1000
            ):
                raise OperationError(422, "invalid_preview")
            svc = PersonaService(self.store)
            changes = data["changes"]
            if changes:
                svc.prepare({"changes": changes})
            elif not isinstance(changes, dict):
                raise OperationError(422, "invalid_preview")
            persona = svc.current()["data"] | changes
            try:
                raw = ManagementTransport().chat(
                    [
                        {
                            "role": "system",
                            "content": BOUNDARY_PROMPT
                            + '\n仅测试下述人设的表达，不激活、不记忆。输出JSON {"reply":"回复"}。人设数据：'
                            + json.dumps(persona, ensure_ascii=False),
                        },
                        {"role": "user", "content": data["text"]},
                    ]
                )
                reply = json.loads(raw)["reply"]
                if not isinstance(reply, str) or not 1 <= len(reply) <= 4000:
                    raise ValueError("invalid reply")
            except Exception:
                raise OperationError(
                    503,
                    "preview_unavailable",
                    "本地预览模型暂不可用；手动编辑和草案确认仍可使用。",
                ) from None
            return 200, {
                "reply": reply,
                "activated": False,
                "provider": "local",
                "scope": "expression-only",
            }
        if post and path == "/persona/draft":
            return 201, self.ops.create_draft("persona.update", data).data()
        if post and path == "/admin-agent/draft":
            from .brain.admin_agent import AdminAgent

            if not set(data) <= {"text", "allow_cloud"}:
                raise OperationError(422, "invalid_proposal")
            return 201, AdminAgent(self.store).propose(
                data.get("text"), allow_cloud=data.get("allow_cloud", False)
            )
        if not post and path == "/emotion":
            state = automatic_emotion_snapshot(self.server, self.memory)
            active = EmotionOverrideService(self.store).active()
            return 200, {
                "context": state['context'],
                "automatic": state['automatic'],
                "user_observation": state['user_observation'],
                "effective": (
                    {k: active["data"][k] for k in ("valence", "arousal")}
                    if active
                    else dict(state['automatic'])
                ),
                "override": active,
                "recent_observations": state['events'][-30:],
            }
        if post and path == "/emotion/draft":
            return 201, self.ops.create_draft("emotion.override", data).data()
        if not post and path == "/memory":
            history = get("history", "0")
            if history not in ("0", "1"):
                raise OperationError(422, "invalid_filter")
            rows = self.memory.recall(
                query=get("q", ""),
                memory_type=get("type"),
                include_history=history == "1",
                limit=5000,
            )
            if get("status") is not None:
                rows = [r for r in rows if r["status"] == get("status")]
            if get("since") is not None:
                since = float(get("since"))
                if not math.isfinite(since):
                    raise OperationError(422, "invalid_filter")
                rows = [r for r in rows if r["created_at"] >= since]
            result = []
            for r in rows:
                sources = self.store.conn.execute(
                    "SELECT evidence,source_message_id FROM memory_sources WHERE fragment_id=?",
                    (r["id"],),
                ).fetchall()
                confirmation = (
                    "manual_correction"
                    if any(s["evidence"] == "manual correction" for s in sources)
                    else (
                        "source_backed"
                        if any(s["source_message_id"] is not None for s in sources)
                        else "unrecorded"
                    )
                )
                result.append(
                    public(r)
                    | {
                        "strength": self.memory.memory_strength(r),
                        "confirmation_status": confirmation,
                        "tags": [tag[0] for tag in self.store.conn.execute(
                            "SELECT DISTINCT tag FROM memory_tags WHERE fragment_id=? ORDER BY tag", (r["id"],)
                        )],
                        "source_message_ids": sorted({s["source_message_id"] for s in sources
                                                      if s["source_message_id"] is not None}),
                    }
                )
            if get("confirmation") is not None:
                if get("confirmation") not in (
                    "manual_correction",
                    "source_backed",
                    "unrecorded",
                ):
                    raise OperationError(422, "invalid_filter")
                result = [
                    r for r in result if r["confirmation_status"] == get("confirmation")
                ]
            return 200, result
        match = re.fullmatch(r"/memory/(\d+)", path)
        if not post and match:
            row = public(self.memory.inspect(int(match[1])))
            if not row:
                raise OperationError(404, "memory_not_found")
            return 200, row
        if post and path == "/memory/batch-draft":
            return 201, self.ops.create_draft("memory.batch", data).data()
        if not post and path == "/summary":
            return 200, SummaryStore(self.memory).read(self.server.session_id)
        if not post and path == "/reminders":
            return 200, ReminderStore(self.memory).list_with_delivery()
        if post and path == "/reminders":
            return (
                201,
                self.ops.create_draft(
                    "memory.batch",
                    {
                        "actions": [
                            {"action": "reminder.create", "text": data.get("text")}
                        ]
                    },
                ).data(),
            )
        match = re.fullmatch(r"/reminders/(\d+)/(status-draft|delete-draft)", path)
        if post and match:
            a = {
                "id": int(match[1]),
                "action": (
                    "reminder.status"
                    if match[2] == "status-draft"
                    else "reminder.delete"
                ),
            }
            if match[2] == "status-draft":
                a["status"] = data.get("status")
            return 201, self.ops.create_draft("memory.batch", {"actions": [a]}).data()
        match = re.fullmatch(r"/summary/(\d+)/forget-draft", path)
        if post and match:
            return (
                201,
                self.ops.create_draft(
                    "memory.batch",
                    {
                        "actions": [
                            {
                                "action": "summary.forget",
                                "id": int(match[1]),
                                "session_id": self.server.session_id,
                            }
                        ]
                    },
                ).data(),
            )
        if post and path == '/reminders/deliveries/pending':
            if query or data != {}:
                raise OperationError(422, 'invalid_delivery_query')
            store = ReminderStore(self.memory)
            with self.memory.transaction():
                items = store.pending_deliveries()
                return 200, {'instance_id': self.server.session_id,
                             'revision': self.memory.context_revision, 'items': items}
        match = re.fullmatch(r'/reminders/deliveries/([0-9]+)/ack', path)
        if post and match:
            if (query or set(data) != {'instance_id', 'revision'}
                    or type(data['instance_id']) is not str or not 1 <= len(data['instance_id']) <= 100
                    or type(data['revision']) is not int or not 0 <= data['revision'] <= 2**63-1
                    or len(match[1]) > 19 or not 0 < int(match[1]) <= 2**63-1):
                raise OperationError(422, 'invalid_delivery_ack')
            if data['instance_id'] != self.server.session_id:
                raise OperationError(409, 'delivery_instance_changed', '服务已重启，请重新读取提醒。')
            try:
                result = ReminderStore(self.memory).acknowledge_delivery(
                    int(match[1]), expected_revision=data['revision'])
            except ValueError as error:
                if str(error) not in ('delivery_revision_changed', 'delivery_not_pending'):
                    raise
                raise OperationError(409, str(error), '提醒或记忆版本已变化，请重新读取。') from None
            return 200, result
        if post and path == "/reminders/due":
            return 200, ReminderStore(self.memory).claim_due()
        if not post and path == "/knowledge/sources":
            return 200, [
                dict(r)
                for r in self.store.conn.execute(
                    "SELECT id,title,sha256,created_at FROM knowledge_sources ORDER BY id DESC LIMIT 500"
                )
            ]
        if not post and path == "/knowledge/search":
            return 200, KnowledgeService(self.store).search(
                get("q", ""), limit=integer("limit", 8)
            )
        if post and path == "/knowledge/preview-text":
            if set(data) != {"title", "text"}:
                raise OperationError(422, "invalid_knowledge")
            draft = self.ops.create_draft("knowledge.import", data).data()
            preview = json.loads(
                self.store.conn.execute(
                    "SELECT parameters_json FROM operation_drafts WHERE id=?",
                    (draft["draft_id"],),
                ).fetchone()[0]
            )["prepared_preview"]
            return 201, {"preview": preview, "draft": draft}
        if post and path == "/operations/draft":
            if set(data) != {"operation_type", "parameters"}:
                raise OperationError(422, "invalid_operation")
            return (
                201,
                self.ops.create_draft(
                    data["operation_type"], data["parameters"]
                ).data(),
            )
        match = re.fullmatch(r"/operations/(\d+)", path)
        if not post and match:
            return 200, self.ops.preview(int(match[1])).data()
        match = re.fullmatch(r"/operations/(\d+)/confirm", path)
        if post and match:
            if set(data) != {"confirmation_token"}:
                raise OperationError(403, "invalid_confirmation_token")
            return 200, self.ops.confirm(int(match[1]), data["confirmation_token"])
        match = re.fullmatch(r"/audit/(\d+)/reverse-draft", path)
        if post and match:
            return 201, self.ops.create_reverse_draft(int(match[1])).data()
        if not post and path == "/tools/health":
            return 200, self.health()
        raise OperationError(404, "not_found")

    def health(self):
        rows = [
            {"name": n, "configured": True, "available": True, "last_error": None}
            for n in ("SQLite", "提醒", "知识")
        ]
        model = os.getenv("AVATAR_ADMIN_LOCAL_MODEL", "qwen3:4b")
        try:
            with urllib.request.urlopen(
                "http://127.0.0.1:11434/api/tags", timeout=0.7
            ) as response:
                raw = response.read(262145)
                if len(raw) > 262144:
                    raise ValueError("large response")
                tags = json.loads(raw).get("models", [])
            available = any(t.get("name") == model for t in tags)
            rows.append(
                {
                    "name": "本地管理模型",
                    "configured": True,
                    "available": available,
                    "last_error": (
                        None if available else "服务可连接，但指定模型尚未安装"
                    ),
                }
            )
        except Exception:
            rows.append(
                {
                    "name": "本地管理模型",
                    "configured": True,
                    "available": False,
                    "last_error": "本地Ollama服务暂不可用；手动编辑仍可使用",
                }
            )
        rows.append(
            {
                "name": "联网与天气",
                "configured": True,
                "available": None,
                "last_error": "未主动联网探测，调用时记录结果",
            }
        )
        return rows
