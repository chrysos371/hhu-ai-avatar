"""Single-user loopback management UI. Run: python -m avatar.web."""

from __future__ import annotations

import argparse
import json
import secrets
import re
import logging
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
from pathlib import Path
from urllib.parse import parse_qs, urlsplit, unquote

from .brain.emotion import EmotionEngine
from .brain.boundaries import BoundaryPolicy
from .brain.memory import MemoryStore
from .brain.reminders import ReminderStore
from .brain.summaries import SummaryStore
from .brain.operations import OperationError
from .turns import TurnCoordinator
from .web_state import automatic_emotion_snapshot

logger = logging.getLogger(__name__)


def _public(row):
    return (
        {k: v for k, v in row.items() if k != "content_vector"}
        if row is not None
        else None
    )


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, status, data, *, html=False, content_type=None):
        # Successful writes have committed by this point. Wake revision waiters
        # before returning API acknowledgement; other DB connections are watched
        # by the single shared monitor, independent of request volume.
        if 200 <= status < 300 and hasattr(self.server, 'conversation_changes'):
            self.server.conversation_changes.check()
        if (
            self.path.startswith("/api/v1/")
            and isinstance(data, dict)
            and "request_id" not in data
        ):
            error = data.get("error")
            data = {
                "data": None if error else data,
                "error": (
                    {"code": "request_rejected", "message": error} if error else None
                ),
                "request_id": getattr(self, "request_id", secrets.token_hex(12)),
            }
        body = (
            data
            if isinstance(data, bytes)
            else (
                data.encode("utf-8")
                if html
                else json.dumps(data, ensure_ascii=False, allow_nan=False).encode(
                    "utf-8"
                )
            )
        )
        self.send_response(status)
        self.send_header(
            "Content-Type",
            content_type
            or (
                "text/html; charset=utf-8"
                if html
                else "application/json; charset=utf-8"
            ),
        )
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self' blob:; media-src 'self' blob:; img-src 'self' data: blob:; font-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'",
        )
        try:
            self.end_headers()
            self.wfile.write(body)
        except (ConnectionError, TimeoutError):
            # Cancellation can close the browser socket while TTS is finishing.
            pass

    def _request(self, post=False):
        self.request_id = secrets.token_hex(12)
        expected_host = f"127.0.0.1:{self.server.server_port}"
        if self.headers.get("Host") != expected_host:
            return self._send(403, {"error": "invalid host"})
        origin = self.headers.get("Origin")
        if origin and origin != "http://" + expected_host:
            return self._send(403, {"error": "invalid origin"})
        parsed = urlsplit(self.path)
        if parsed.path == "/healthz" and not post:
            return self._send(200, {"status": "ok", "mode": "single-user-local"})
        if not parsed.path.startswith("/api/"):
            if not post:
                return self._static(parsed.path)
            return self._send(404, {"error": "not found"})
        token = self.headers.get("X-Avatar-Token", "")
        if not secrets.compare_digest(token.encode(), self.server.token.encode()):
            return self._send(403, {"error": "请使用启动终端提供的完整链接打开页面。"})
        memory = None
        try:
            self.server.turns.refresh_privacy()
            if not post and parsed.path == '/api/v1/conversation/changes':
                try:
                    return self._conversation_changes(parsed)
                except OperationError as exc:
                    return self._send(exc.status, {'data': None,
                        'error': {'code': exc.code, 'message': exc.message}, 'request_id': self.request_id})
            if not post and re.fullmatch(r'/api/v1/turns/[A-Za-z0-9_-]{20,100}/events', parsed.path):
                return self._turn_events(parsed)
            if not post and parsed.path.startswith("/api/v1/speech/audio/"):
                audio, content_type = self.server.speech.read(parsed.path.rsplit("/", 1)[-1])
                return self._send(200, audio, content_type=content_type)
            if post and parsed.path == '/api/v1/avatars/import':
                return self._avatar_upload(parsed)
            if not post and (asset_match := re.fullmatch(r'/api/v1/avatars/([a-f0-9]{64})/(file|thumbnail)', parsed.path)):
                from .avatar_library import library_for
                memory = MemoryStore(self.server.db_path, embedder=None)
                raw, mime = library_for(self.server, memory).read(asset_match[1], thumbnail=asset_match[2] == 'thumbnail')
                return self._send(200, raw, content_type=mime)
            if post and parsed.path == "/api/v1/speech/transcribe":
                if (self.headers.get_content_type() != "audio/wav"
                        or self.headers.get("Transfer-Encoding")
                        or len(self.headers.get_all("Content-Length", [])) != 1):
                    raise OperationError(422, "invalid_audio", "仅支持带长度的 PCM WAV 上传。")
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= self.server.transcription.MAX_BYTES:
                    raise OperationError(422, "invalid_audio", "音频为空或超过 6 MiB。")
                self.connection.settimeout(5)
                raw = self.rfile.read(length)
                if len(raw) != length:
                    raise OperationError(422, "invalid_audio", "音频上传不完整。")
                result = self.server.transcription.transcribe(raw)
                return self._send(200, {"data": result, "error": None, "request_id": self.request_id})
            data = {}
            if post:
                if parsed.path == "/api/v1/knowledge/preview-file":
                    return self._knowledge_upload(parsed)
                if self.headers.get_content_type() != "application/json":
                    raise ValueError("Content-Type must be application/json")
                if (
                    self.headers.get("Transfer-Encoding")
                    or len(self.headers.get_all("Content-Length", [])) != 1
                ):
                    raise ValueError("single Content-Length required")
                length = int(self.headers.get("Content-Length", "0"))
                limit = (
                    (5 * 1024 * 1024 + 4096)
                    if parsed.path == "/api/v1/knowledge/preview-text"
                    else 16384
                )
                if not 0 < length <= limit:
                    raise ValueError("request body must be 1..16384 bytes")
                self.connection.settimeout(5)
                raw = self.rfile.read(length)
                if len(raw) != length:
                    raise ValueError("incomplete body")
                data = json.loads(raw.decode("utf-8"))
                if not isinstance(data, dict):
                    raise ValueError("JSON object required")
            if parsed.path.startswith("/api/v1/"):
                from .web_api import V1API
                memory = MemoryStore(
                    self.server.db_path, embedder=self.server.knowledge_embedder
                )
                try:
                    code, result = V1API(self.server, memory, self._chat).handle(
                        post,
                        parsed.path[len("/api/v1") :],
                        parse_qs(parsed.query),
                        data,
                    )
                    self.server.turns.refresh_privacy()
                    return self._send(
                        code,
                        {"data": result, "error": None, "request_id": self.request_id},
                    )
                except OperationError as exc:
                    return self._send(
                        exc.status,
                        {
                            "data": None,
                            "error": {"code": exc.code, "message": exc.message},
                            "request_id": self.request_id,
                        },
                    )
                except (ValueError, TypeError, KeyError):
                    return self._send(
                        422,
                        {
                            "data": None,
                            "error": {
                                "code": "invalid_request",
                                "message": "请检查输入字段、范围或文件格式。",
                            },
                            "request_id": self.request_id,
                        },
                    )
            if post and not self.server.legacy_writes:
                return self._send(
                    410,
                    {"error": "旧写入接口已关闭，请使用带预览和确认的 /api/v1 接口。"},
                )

            def ident():
                value = data.get("id")
                if type(value) is not int or value <= 0:
                    raise ValueError("positive integer id required")
                return value

            def text(field):
                value = data.get(field)
                if not isinstance(value, str) or not value.strip() or len(value) > 4000:
                    raise ValueError("non-empty text up to 4000 characters required")
                return value.strip()

            path = parsed.path
            if post and path == "/api/chat":
                user_text = text("text")
                use_web = data.get("use_web", False)
                if type(use_web) is not bool:
                    raise ValueError("use_web must be boolean")
                return self._send(200, self._chat(user_text, use_web))
            memory = MemoryStore(self.server.db_path)
            reminders = ReminderStore(memory)
            query = parse_qs(parsed.query)
            if not post and path == "/api/memories":
                result = {
                    "memories": [
                        _public(row) | {"strength": memory.memory_strength(row)}
                        for row in memory.list_memories(
                            include_history=query.get("history") == ["1"], limit=5000
                        )
                    ]
                }
            elif not post and path == "/api/memory":
                result = {
                    "memory": _public(memory.inspect(int(query.get("id", ["0"])[0])))
                }
            elif not post and path == "/api/reminders":
                result = {"reminders": reminders.list()}
            elif not post and path == "/api/summary":
                result = {"summary": SummaryStore(memory).read(self.server.session_id)}
            elif not post and path == "/api/state":
                state = automatic_emotion_snapshot(self.server, memory)
                result = {
                    "energy": state['energy'],
                    **state['automatic'],
                    "mode": "单用户本机模式",
                }
            elif post and path == "/api/correct":
                result = {"id": memory.correct(ident(), text("content"))}
                with self.server.state_lock:
                    self.server.short_term = []
            elif post and path == "/api/forget":
                memory.forget(ident())
                with self.server.state_lock:
                    self.server.short_term = []
                result = {"ok": True}
            elif post and path == "/api/forget-summary-source":
                SummaryStore(memory).forget_source(self.server.session_id, ident())
                with self.server.state_lock:
                    self.server.short_term = []
                result = {"ok": True}
            elif post and path == "/api/badhit":
                memory.report_irrelevant(ident())
                result = {"ok": True}
            elif post and path == "/api/reminders":
                result = {"reminder": reminders.create(text("text"))}
            elif post and path == "/api/reminder-status":
                reminders.set_status(ident(), text("status"))
                result = {"ok": True}
            elif post and path == "/api/delete-reminder":
                reminders.delete(ident())
                result = {"ok": True}
            elif post and path == "/api/due":
                result = {"reminders": reminders.claim_due()}
            else:
                return self._send(404, {"error": "not found"})
            self.server.turns.refresh_privacy()
            self._send(200, result)
        except OperationError as exc:
            self._send(exc.status, {"error": exc.message})
        except (ValueError, TypeError, UnicodeError) as exc:
            self._send(400, {"error": str(exc)})
        except Exception as exc:
            logger.error('request failed (%s):\n%s', type(exc).__name__, ''.join(traceback.format_tb(exc.__traceback__)))
            self._send(500, {"error": "操作失败，请检查数据库或模型服务。"})
        finally:
            if memory is not None:
                memory.close()

    def do_GET(self):
        self._request()

    def do_POST(self):
        self._request(post=True)

    def _chat(self, user_text, use_web=False, *, mode='chat'):
        return run_chat(self.server, user_text, use_web, **({'mode': mode} if mode != 'chat' else {}))

    def _conversation_changes(self, parsed):
        from .conversation_changes import WatchDisconnected
        import select
        import socket

        query = parse_qs(parsed.query, keep_blank_values=True)
        try:
            if (set(query) not in ({'instance_id', 'revision'}, {'instance_id', 'revision', 'context_cursor'})
                    or any(len(values) != 1 for values in query.values())):
                raise ValueError()
            instance = query['instance_id'][0]
            raw = query['revision'][0]
            if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', instance) or not re.fullmatch(r'[0-9]{1,19}', raw):
                raise ValueError()
            revision = int(raw)
            if revision > 2**63-1:
                raise ValueError()
            cursor = None
            if 'context_cursor' in query:
                raw_cursor = query['context_cursor'][0]
                if not re.fullmatch(r'[0-9]{1,19}', raw_cursor): raise ValueError()
                cursor = int(raw_cursor)
                if cursor > 2**63-1: raise ValueError()
        except ValueError:
            raise OperationError(422, 'invalid_watch_cursor', '版本等待参数无效。') from None

        def disconnected():
            try:
                readable, _, _ = select.select([self.connection], [], [], 0)
                return bool(readable) and not self.connection.recv(1, socket.MSG_PEEK)
            except OSError:
                return True
        try:
            result = self.server.conversation_changes.wait(instance, revision, context_cursor=cursor, disconnected=disconnected)
            return self._send(200, result)
        except WatchDisconnected:
            return

    def _turn_events(self, parsed):
        job = self.server.turns.get(parsed.path.split('/')[-2])
        query = parse_qs(parsed.query, keep_blank_values=True)
        try:
            if set(query) - {'after'} or len(query.get('after',['-1'])) != 1:
                raise ValueError()
            cursor = int(query.get('after', ['-1'])[0])
            if cursor < -1:
                raise ValueError()
        except ValueError:
            raise OperationError(422, 'invalid_cursor', '事件游标无效。') from None
        with job.changed:
            if cursor >= len(job.events):
                raise OperationError(422, 'invalid_cursor', '事件游标超出当前范围。')
            if job.subscribers >= 2:
                raise OperationError(429, 'too_many_subscribers', '本轮已有事件连接。')
            job.subscribers += 1
        disconnected = False
        try:
            self.connection.settimeout(20)
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream; charset=utf-8')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            while True:
                with job.changed:
                    pending = job.events[cursor+1:]
                    terminal = job.status in ('completed', 'cancelled', 'failed', 'expired', 'redacted')
                    if not pending and not terminal:
                        job.changed.wait(10)
                        pending = job.events[cursor+1:]
                        terminal = job.status in ('completed', 'cancelled', 'failed', 'expired', 'redacted')
                for event in pending:
                    if job.redacted:
                        break
                    self.wfile.write(('id: '+str(event['id'])+'\nevent: '+event['event']+'\ndata: '
                        +json.dumps(event['data'], ensure_ascii=False, allow_nan=False)+'\n\n').encode())
                    self.wfile.flush()
                    cursor = event['id']
                if terminal:
                    break
                if not pending:
                    self.wfile.write(b': heartbeat\n\n')
                    self.wfile.flush()
        except (ConnectionError, TimeoutError):
            disconnected = True
        finally:
            with job.changed:
                job.subscribers -= 1
                if disconnected and job.subscribers == 0 and job.status not in ('completed','cancelled','failed','redacted','expired'):
                    job.token.cancel()

    def _avatar_upload(self, parsed):
        from .avatar_library import MAX_UPLOAD, UPLOAD_SLOT, library_for
        query = parse_qs(parsed.query, keep_blank_values=True)
        if (set(query) - {'filename', 'name'} or 'filename' not in query
                or any(len(values) != 1 for values in query.values())
                or self.headers.get('Transfer-Encoding')
                or len(self.headers.get_all('Content-Length', [])) != 1
                or self.headers.get_content_type() not in ('application/octet-stream', 'image/png', 'image/jpeg', 'image/webp')):
            raise OperationError(422, 'invalid_avatar_upload', '请选择VRM、PNG、JPG或WebP文件。')
        length = int(self.headers.get('Content-Length', '0'))
        if not 0 < length <= MAX_UPLOAD:
            raise OperationError(413, 'avatar_file_too_large', 'VRM最多64 MiB，图片最多10 MiB。')
        if not UPLOAD_SLOT.acquire(blocking=False):
            raise OperationError(409, 'avatar_upload_busy', '正在导入另一个形象，请稍后重试。')
        memory = None
        try:
            self.connection.settimeout(30)
            raw = self.rfile.read(length)
            if len(raw) != length: raise OperationError(422, 'avatar_upload_incomplete', '文件上传未完成。')
            memory = MemoryStore(self.server.db_path, embedder=None)
            result = library_for(self.server, memory).import_file(query['filename'][0], raw, query.get('name', [''])[0])
            return self._send(201, {'data': result, 'error': None, 'request_id': self.request_id})
        finally:
            if memory is not None: memory.close()
            UPLOAD_SLOT.release()

    def _knowledge_upload(self, parsed):
        from .brain.knowledge import KnowledgeService, MAX_BYTES
        from .brain.admin_store import AdminStore, initial_persona
        from .brain.operations import OperationService

        query = parse_qs(parsed.query)
        filename = query.get("filename", [""])[0]
        length = int(self.headers.get("Content-Length", "0"))
        try:
            KnowledgeService.validate_filename(filename)
        except ValueError:
            return self._send(422, {"error": "文件名无效；仅支持.txt和.md。"})
        expected_mime = (
            "text/markdown" if filename.lower().endswith(".md") else "text/plain"
        )
        if (
            set(query) != {"filename"}
            or len(query["filename"]) != 1
            or self.headers.get("Transfer-Encoding")
            or len(self.headers.get_all("Content-Length", [])) != 1
            or not 0 < length <= MAX_BYTES
            or self.headers.get_content_type() != expected_mime
        ):
            return self._send(422, {"error": "仅接受不超过5 MiB的UTF-8 .txt/.md文件。"})
        self.connection.settimeout(5)
        raw = self.rfile.read(length)
        with_memory = MemoryStore(
            self.server.db_path, embedder=self.server.knowledge_embedder
        )
        try:
            store = AdminStore(with_memory)
            store.migrate(initial_persona())
            KnowledgeService.validate_filename(filename)
            if len(raw) != length:
                raise ValueError("incomplete upload")
            text = raw.decode("utf-8-sig")
            draft = OperationService(store).create_draft(
                "knowledge.import", {"title": filename, "text": text}
            )
            preview = json.loads(
                store.conn.execute(
                    "SELECT parameters_json FROM operation_drafts WHERE id=?",
                    (draft.draft_id,),
                ).fetchone()[0]
            )["prepared_preview"]
            return self._send(
                201,
                {
                    "data": {"preview": preview, "draft": draft.data()},
                    "error": None,
                    "request_id": self.request_id,
                },
            )
        except (ValueError, UnicodeError, TypeError):
            return self._send(
                422,
                {"error": "文件解析失败或没有可导入的新内容；仅接受有效UTF-8文本。"},
            )
        finally:
            with_memory.close()

    def _static(self, path):
        root = self.server.frontend_dir
        decoded = unquote(path)
        if (
            any(part in (".", "..") for part in decoded.split("/"))
            or "%" in decoded
            or "\\" in decoded
        ):
            return self._send(404, {"error": "not found"})
        if decoded.startswith("/assets/"):
            target = (root / decoded.lstrip("/")).resolve()
            types = {
                ".js": "text/javascript; charset=utf-8",
                ".css": "text/css; charset=utf-8",
                ".svg": "image/svg+xml",
                ".png": "image/png",
                ".woff2": "font/woff2",
                ".ico": "image/x-icon",
                ".vrm": "application/octet-stream",
            }
            if (
                not target.is_relative_to(root)
                or not target.is_relative_to(root / "assets")
                or target.suffix not in types
                or not target.is_file()
            ):
                return self._send(404, {"error": "not found"})
            return self._send(
                200, target.read_bytes(), content_type=types[target.suffix]
            )
        if decoded not in {
            "/",
            "/chat",
            "/persona",
            "/emotion",
            "/memory",
            "/knowledge",
            "/reminders",
            "/tools",
            "/audit",
            "/qq",
            "/avatars",
        }:
            return self._send(404, {"error": "not found"})
        try:
            index = root / "index.html"
            if not index.resolve().is_relative_to(root):
                raise ValueError("invalid index")
            content = index.read_text(encoding="utf-8")
            for asset in re.findall(
                r"(?:src|href)=[\"\'](/assets/[^\"\']+)[\"\']", content
            ):
                target = (root / asset.lstrip("/")).resolve()
                if not target.is_relative_to(root) or not target.is_file():
                    raise ValueError("missing asset")
            if "<html" not in content.lower():
                raise ValueError("invalid index")
        except (OSError, UnicodeError, ValueError):
            content = '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>Mission Control 安装</title><body><h1>前端尚未构建</h1><p>在项目目录执行 npm --prefix frontend ci，然后执行 npm --prefix frontend run build，再刷新。</p></body></html>'
        return self._send(200, content, html=True)


def run_chat(server, user_text, use_web=False, *, job=None, mode='chat'):
    from .main import Avatar
    token = job.token if job else None
    while not server.state_lock.acquire(timeout=0.05):
        if token:
            token.checkpoint()
    avatar = None
    try:
        if token:
            token.checkpoint()
        avatar = Avatar(db_path=server.db_path, session_id=server.session_id, fast_analysis=job is not None,
                        subject_prompt_enabled=server.identity_grounding,
                        profile_grounding_enabled=server.profile_grounding,
                        task_contract_enabled=server.task_delivery_check,
                        delivery_check_enabled=server.task_delivery_check,
                        literal_composition_enabled=server.literal_composition,
                        capability_contract_enabled=getattr(server, 'capability_contract_enabled', False),
                        role_state_enabled=getattr(server, 'role_state_enabled', False))
        memory = avatar.memory
        avatar.emotion, avatar.boundaries = server.emotion, server.boundaries
        avatar.speaker_scope = server.speaker_scope
        from .brain.speaker_context import SpeakerContextStore
        avatar.speaker_context_store = SpeakerContextStore(memory)
        avatar.conversation_context_store = None
        if server.context_revision != memory.context_revision:
            server.short_term = []
        if getattr(server, 'recover_context', False) and not any((server.identity_grounding,
                server.profile_grounding, server.task_delivery_check, server.literal_composition)):
            from .brain.conversation_context import ConversationContextStore
            avatar.conversation_context_store = ConversationContextStore(memory)
        else:
            for message in server.short_term:
                memory.add_short_term(message['role'], message['content'])
                # Experimental task reconstruction stays on its existing path.
                # This is pure parsing: never replay tools, reminders or model calls.
                if server.task_delivery_check and message['role'] == 'user':
                    avatar.tasks.update(message['content'])
        actual_mode = job.mode if job else mode
        result = avatar.respond(user_text, use_web=use_web,
            **({'mode': actual_mode} if actual_mode != 'chat' else {}), **(
            {'cancel': token, 'on_delta': lambda text: job.emit('text', {'text': text}),
             **({'source_precondition': lambda: avatar.speaker_context_store.require_context(
                 job.expected_context, server.session_id)} if job.expected_context is not None else {})} if job else {}))
        if job:
            from .web_api import enrich_chat_result
            result = enrich_chat_result(server, memory, result)
        elif result.get('conversation'):
            # Sync callers also need a completed source pair before a subsequent
            # request. Public enrichment may replace this row with its full trace.
            from .brain.conversations import ConversationStore
            ConversationStore(memory).record_result(result)
        return result
    finally:
        if avatar:
            server.speaker_scope = avatar.speaker_scope
            server.short_term = avatar.memory.get_short_term()
            server.context_revision = avatar.memory.context_revision
            avatar.memory.close()
            if hasattr(avatar.llm, 'close'):
                avatar.llm.close()
        server.state_lock.release()


class AvatarHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def __init__(self, address, handler, *, max_connections=32, header_timeout=10):
        self.max_connections = max_connections
        self.header_timeout = header_timeout
        self._connection_gate = threading.BoundedSemaphore(max_connections)
        super().__init__(address, handler)

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(self.header_timeout)
        return connection, address

    def process_request(self, request, client_address):
        if not self._connection_gate.acquire(blocking=False):
            try:
                request.sendall(b'HTTP/1.1 503 Service Unavailable\r\nContent-Length: 0\r\nConnection: close\r\n\r\n')
            except (ConnectionError, TimeoutError):
                pass
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self._connection_gate.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._connection_gate.release()

    def server_close(self):
        if hasattr(self, 'conversation_changes'):
            self.conversation_changes.close()
        if hasattr(self, 'turns'):
            self.turns.close()
        if hasattr(self, 'speech'):
            self.speech.close()
        super().server_close()


def create_server(
    db_path: str,
    *,
    port: int = 8765,
    frontend_dir: str | Path | None = None,
    legacy_writes: bool = True,
    knowledge_embedder=None,
    speech_engine=None,
    asr_engine=None,
    max_connections=32,
    header_timeout=10,
    identity_grounding=False,
    profile_grounding=False,
    task_delivery_check=False,
    literal_composition=False,
    recover_context=True,
    role_state_enabled=False,
    capability_contract_enabled=False,
) -> ThreadingHTTPServer:
    if type(recover_context) is not bool:
        raise ValueError('recover_context must be a boolean')
    if type(role_state_enabled) is not bool:
        raise ValueError('role_state_enabled must be a boolean')
    if type(capability_contract_enabled) is not bool:
        raise ValueError('capability_contract_enabled must be a boolean')
    if literal_composition and not task_delivery_check:
        raise ValueError('Literal composition requires task delivery checks')
    server = AvatarHTTPServer(("127.0.0.1", port), Handler,
                               max_connections=max_connections, header_timeout=header_timeout)
    # Binding failure must not create/migrate a user's database. Binding alone
    # starts no request handler; state is ready before serve_forever is called.
    initial_emotion = EmotionEngine()
    try:
        if role_state_enabled:
            from .brain.role_state import RoleStateStore
            memory = MemoryStore(db_path)
            try:
                RoleStateStore(memory).restore(initial_emotion, scope=None)
            finally:
                memory.close()
    except BaseException:
        server.server_close()
        raise
    server.daemon_threads = True
    server.state_lock = threading.RLock()
    from .speech import SpeechService
    server.speech = SpeechService(speech_engine)
    from .transcription import TranscriptionService
    server.transcription = TranscriptionService(asr_engine)
    server.db_path = db_path
    server.identity_grounding = identity_grounding
    server.profile_grounding = profile_grounding
    server.task_delivery_check = task_delivery_check
    server.literal_composition = literal_composition
    server.recover_context = recover_context
    server.role_state_enabled = role_state_enabled
    server.capability_contract_enabled = capability_contract_enabled
    server.legacy_writes = legacy_writes
    server.knowledge_embedder = knowledge_embedder
    server.chat_events = []
    from .application_assets import frontend_directory
    server.frontend_dir = Path(frontend_dir if frontend_dir is not None else frontend_directory()).resolve()
    server.token = secrets.token_urlsafe(32)
    server.nonce = secrets.token_urlsafe(24)
    server.session_id = secrets.token_hex(16)
    server.short_term = []
    server.context_revision = None
    server.emotion = initial_emotion
    server.boundaries = BoundaryPolicy()
    from .brain.speaker_scope import SpeakerScope
    server.speaker_scope = SpeakerScope()
    server.turns = TurnCoordinator(db_path, lambda job: run_chat(server, job.text, job.use_web, job=job),
                                   on_invalidate=server.speech.clear)
    from .conversation_changes import ConversationChanges
    server.conversation_changes = ConversationChanges(db_path, server.session_id, limit=min(4, max(0, max_connections-1)))
    return server


def main(argv=None):
    from .config import config

    parser = argparse.ArgumentParser(description="Avatar 单用户本机管理页面")
    parser.add_argument("--db", default=config.memory_db_path)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--asr-model", help="已安装的本机 FunASR 模型目录；默认不启用识别")
    parser.add_argument('--asr-backend', choices=('funasr', 'faster-whisper'), default='funasr')
    parser.add_argument('--asr-device', choices=('cpu', 'cuda'), default='cpu',
                        help='CUDA 设备可见性由 CUDA_VISIBLE_DEVICES 显式控制')
    parser.add_argument('--profile-grounding', action='store_true',
                        help='实验性已确认资料查询与偏好归属纠正；启用后模型文本整段检查再发送，默认关闭')
    parser.add_argument('--identity-grounding', action='store_true',
                        help='启用已验证画像的身份约束提示；需先在目标模型完成评测')
    parser.add_argument('--task-delivery-check', action='store_true',
                        help='实验性写作原文约束与一次交付修正，默认关闭；从当前短期窗口恢复任务')
    parser.add_argument('--literal-composition', action='store_true',
                        help='实验性固定原文槽位修正，需同时开启--task-delivery-check及模型JSON schema支持')
    parser.add_argument('--no-context-recovery', action='store_true',
                        help='不从持久历史续接模型上下文；本进程仍保留临时对话窗口')
    args = parser.parse_args(argv)
    if args.literal_composition and not args.task_delivery_check:
        parser.error('--literal-composition 需要 --task-delivery-check')
    if not 0 <= args.port <= 65535:
        parser.error("--port 必须在 0–65535 之间，0 表示自动分配空闲端口")
    from .brain.embeddings import OllamaEmbeddingProvider

    embedder = (
        OllamaEmbeddingProvider(
            config.embedding.base_url, config.embedding.model, config.embedding.timeout
        )
        if config.embedding.model
        else None
    )
    asr = None
    if args.asr_model:
        model = Path(args.asr_model).expanduser().resolve()
        if not model.is_dir():
            parser.error("--asr-model 必须指向已安装的本机模型目录")
        if args.asr_backend == 'faster-whisper':
            from .ears.asr import FasterWhisperEngine
            asr = FasterWhisperEngine(str(model), device=args.asr_device)
        else:
            from .ears.asr import FunASREngine
            asr = FunASREngine(model=str(model), device=args.asr_device)
    try:
        from .release_options import release_options
        server = create_server(args.db, port=args.port, legacy_writes=False,
                               **release_options(),
                               knowledge_embedder=embedder, asr_engine=asr,
                               identity_grounding=args.identity_grounding,
                               profile_grounding=args.profile_grounding,
                               task_delivery_check=args.task_delivery_check,
                               literal_composition=args.literal_composition,
                               recover_context=not args.no_context_recovery)
    except OSError as exc:
        parser.exit(2, f"无法监听 127.0.0.1:{args.port}（{exc.strerror}）；请用 --port 指定空闲端口。\n")
    print(
        f"本机管理页面：http://127.0.0.1:{server.server_port}/#{server.token}",
        flush=True,
    )
    print("保持程序和页面运行以轮询提醒；当前为单用户模式。Ctrl+C 退出。", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
