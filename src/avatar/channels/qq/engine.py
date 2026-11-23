"""Each scope has its own SQLite facts, messages, reminders and runtime state."""

from __future__ import annotations
import json
import logging
from pathlib import Path
import time
from .protocol import bounded_reply
from .policy import EXPRESSION_HINT
from ...brain.context_budget import ContextBudget


class AvatarEngine:
    def __init__(self, *, generate=None, llm_factory=None, management_db=None, web_agent_factory=None, owns_llm=False):
        self.generate = generate
        self.llm_factory = llm_factory
        self.management_db = management_db
        self.web_agent_factory = web_agent_factory
        self.owns_llm = owns_llm

    def respond(self, message, directory):
        from ...brain.memory import MemoryStore

        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        path = directory / "memory.db"
        memory = MemoryStore(str(path), embedder=None)
        try:
            path.chmod(0o600)
            memory._conn.execute(
                "CREATE TABLE IF NOT EXISTS qq_replies (receipt_key TEXT PRIMARY KEY,reply TEXT NOT NULL)"
            )
            memory._conn.execute(
                "CREATE TABLE IF NOT EXISTS qq_runtime (id INTEGER PRIMARY KEY CHECK(id=1),state TEXT NOT NULL)"
            )
            memory._conn.execute(
                "CREATE TABLE IF NOT EXISTS qq_degraded_messages (message_id INTEGER PRIMARY KEY)"
            )
            memory._conn.execute(
                "CREATE TABLE IF NOT EXISTS qq_turn_metrics (receipt_key TEXT PRIMARY KEY, created_at REAL NOT NULL, total_ms REAL NOT NULL, analysis_ms REAL NOT NULL, degraded INTEGER NOT NULL)"
            )
            memory._conn.execute("CREATE TABLE IF NOT EXISTS qq_context_info (id INTEGER PRIMARY KEY CHECK(id=1), data TEXT NOT NULL)")
            memory._conn.execute("CREATE TABLE IF NOT EXISTS qq_turn_traces (receipt_key TEXT PRIMARY KEY, created_at REAL NOT NULL, data TEXT NOT NULL)")
            memory._conn.execute("INSERT OR REPLACE INTO qq_context_info VALUES(1,?)", (json.dumps({
                'bot_id': message.bot_id, 'kind': message.kind, 'user_id': message.user_id,
                'target': message.target}, ensure_ascii=False),))
            memory._conn.commit()
            with memory.transaction():
                cached = memory._conn.execute(
                    "SELECT reply FROM qq_replies WHERE receipt_key=?",
                    (message.receipt_key,),
                ).fetchone()
                if cached:
                    return cached["reply"]
                cutoff = 0
                rows = memory._conn.execute(
                    "SELECT role,content FROM memory_messages WHERE session_id=? AND id>? "
                    "AND id NOT IN (SELECT message_id FROM qq_degraded_messages) "
                    "AND NOT (role='assistant' AND content IN (?,?)) ORDER BY id DESC LIMIT 20",
                    (message.context_key, cutoff, "我听见了，你可以继续说。", "我现在暂时无法生成完整回复，请稍后再试。"),
                ).fetchall()
                for row in ContextBudget().history([dict(row) for row in reversed(rows)]):
                    memory.add_short_term(row["role"], row["content"])
                if self.generate:
                    reply = self.generate(message, memory)
                else:
                    reply = self._avatar_reply(message, memory)
                reply = bounded_reply(reply)
                memory._conn.execute(
                    "INSERT INTO qq_replies VALUES(?,?)", (message.receipt_key, reply)
                )
                return reply
        finally:
            memory.close()

    def _avatar_reply(self, message, memory):
        from ...main import Avatar
        from ...brain.admin_store import AdminStore, initial_persona
        from .configuration import SharedConfiguration, admin_path
        from .tools import make_agent, tool_request
        from ...release_options import release_options

        shared = SharedConfiguration(self.management_db or admin_path(), message.text)
        local = AdminStore(memory)
        local.migrate(initial_persona())

        class ChannelStore(AdminStore):
            def current_persona(self):
                return shared.persona

        class ChannelAvatar(Avatar):
            reply_degraded = False
            analysis_ms = 0.0

            def _admin_store(self):
                # Business queries remain on this QQ scope's connection. Only
                # the approved global persona is shared, never personal facts.
                return ChannelStore(self.memory)

            def _system_prompt(self, decision, user_text=''):
                self._knowledge_context = shared.knowledge
                self._knowledge_degraded = shared.degraded
                prompt = super()._system_prompt(decision, user_text)
                hint = f'{decision.persona_hint}。\n'
                return prompt.replace(hint, '', 1) + '\n' + hint + EXPRESSION_HINT

            def _analyze(self, user_text):
                begin = time.monotonic()
                try:
                    return super()._analyze(user_text)
                finally:
                    self.analysis_ms += (time.monotonic() - begin) * 1000

            def _fallback_reply(self, text, decision, *, model_failed=False):
                self.reply_degraded = True
                logging.getLogger(__name__).warning('QQ reply degraded reason=%s',
                    'model_unconfigured' if not self._llm_available else 'model_reply_failed')
                return '我现在暂时无法生成完整回复，请稍后再试。'

        avatar = ChannelAvatar(memory=memory,
            llm=self.llm_factory() if self.llm_factory else None,
            session_id=message.context_key, **release_options())
        from ...brain.conversation_context import ConversationContextStore, ContextWindow
        class ChannelContext(ConversationContextStore):
            def read(self, **kwargs):
                window = super().read(**kwargs)
                excluded = {row[0] for row in self.conn.execute(
                    'SELECT message_id FROM qq_degraded_messages')}
                return ContextWindow(tuple(m for m in window.messages if m.message_id not in excluded), window.revision)
        avatar.conversation_context_store = ChannelContext(memory)
        started = time.monotonic()
        use_tools = tool_request(message.text)
        try:
            if use_tools:
                avatar.web_agent = (self.web_agent_factory(shared) if self.web_agent_factory
                                    else make_agent(shared))
            result = avatar.respond(message.text, use_tts=False, use_web=use_tools)
        finally:
            if self.llm_factory is None or self.owns_llm:
                client = getattr(avatar.llm, '_client', None)
                if client is not None:
                    client.close()
        trace = {
            'schema_version': 1, 'channel': 'qq',
            'persona_version': shared.persona['id'] if shared.persona else None,
            'management_degraded': shared.degraded,
            'knowledge_sources': result.get('knowledge_sources', []),
            'knowledge_retrieval_degraded': result.get('knowledge_retrieval_degraded', False),
            'recalled_ids': result.get('recalled_ids', []),
            'profile_keys': [] if use_tools else list(memory.get_user_profile()),
            'tool_mode': use_tools, 'strategy': result.get('strategy'),
            'boundary': result.get('boundary'), 'tool_calls': result.get('tool_calls', []),
            'sources': result.get('sources', []), 'web_error': result.get('web_error'),
            'generation_mode': result.get('generation_mode'),
            'reply_degraded': avatar.reply_degraded,
        }
        memory._conn.execute('INSERT OR REPLACE INTO qq_turn_traces VALUES(?,?,?)',
            (message.receipt_key, time.time(), json.dumps(trace, ensure_ascii=False)))
        memory._conn.execute('DELETE FROM qq_turn_traces WHERE receipt_key NOT IN '
            '(SELECT receipt_key FROM qq_turn_traces ORDER BY created_at DESC LIMIT 200)')
        if avatar.reply_degraded:
            memory._conn.execute('INSERT OR IGNORE INTO qq_degraded_messages '
                'SELECT id FROM memory_messages WHERE session_id=? AND role=\'assistant\' '
                'ORDER BY id DESC LIMIT 1', (message.context_key,))
        memory._conn.execute('INSERT OR REPLACE INTO qq_turn_metrics VALUES(?,?,?,?,?)',
            (message.receipt_key,time.time(),(time.monotonic()-started)*1000,
             avatar.analysis_ms,int(avatar.reply_degraded)))
        memory._conn.execute('DELETE FROM qq_turn_metrics WHERE receipt_key NOT IN '
            '(SELECT receipt_key FROM qq_turn_metrics ORDER BY created_at DESC LIMIT 1000)')
        # Compatibility marker only. The v2 role snapshot owns restoration;
        # old user observations and qq_runtime are never replayed.
        memory._conn.execute('INSERT OR REPLACE INTO qq_runtime VALUES(1,?)',
            (json.dumps({'saved_at':time.time(),'recovery':'v2-role-state'}),))
        return result['reply']
