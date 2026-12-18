# -*- coding: utf-8 -*-
"""WebSocket 服务端 — flask-sock 驱动, 双向实时通信, 30s 心跳超时自动断开。"""

import queue
import threading
import json


# 每客户端发送队列上限: 超出视为慢客户端, 断开 (与 SSE 满队列丢弃语义一致, P0-B)
_MAX_QUEUE = 64


class _WsSender:
    """每客户端发送器: 有界队列 + 独立发送线程。

    将 ws.send 从广播调用线程 (测试引擎/API) 隔离:
      - 广播侧只 put_nowait (O(1), 永不阻塞引擎线程);
      - 队列满 (慢客户端) 直接断开该客户端, 防止发送缓冲无限增长;
      - 发送线程异常/关闭时自动从 hub 移除, 死连接不残留。
    """

    def __init__(self, ws, hub):
        self.ws = ws
        self._hub = hub
        self._q = queue.Queue(maxsize=_MAX_QUEUE)
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.name = 'ws-sender-%s' % self._thread.name
        self._thread.start()

    def _run(self):
        try:
            while True:
                msg = self._q.get()
                if msg is None:
                    break
                try:
                    self.ws.send(msg)
                except Exception:
                    break
        finally:
            # 发送线程退出 (发送异常/关闭哨兵) → 从 hub 移除, 清理死连接
            self._hub.remove_client(self)

    def send(self, msg):
        """入队待发送消息; 队列满 (慢客户端) 抛 ConnectionError。"""
        try:
            self._q.put_nowait(msg)
        except queue.Full:
            raise ConnectionError('slow ws client')

    def close(self):
        """停止发送线程 (丢弃未发送消息, 幂等)。"""
        try:
            while True:
                self._q.get_nowait()
        except queue.Empty:
            pass
        try:
            self._q.put_nowait(None)  # 哨兵: 线程退出并自动从 hub 移除
        except queue.Full:  # 刚清空, 理论不可达
            pass


class WebSocketHub:
    """管理所有 WebSocket 客户端，统一广播"""

    def __init__(self):
        self._clients = set()  # {_WsSender}
        self._lock = threading.Lock()

    def add_client(self, ws):
        sender = _WsSender(ws, self)
        with self._lock:
            self._clients.add(sender)
        return sender

    def remove_client(self, sender):
        with self._lock:
            self._clients.discard(sender)

    def broadcast(self, event, data):
        """广播事件到所有客户端 (非阻塞; 发送失败/慢客户端则移除该客户端)"""
        if not event:
            return
        msg = json.dumps({'event': event, 'data': data}, ensure_ascii=False)
        with self._lock:
            clients = list(self._clients)
        if not clients:
            return
        dead = []
        for sender in clients:
            try:
                sender.send(msg)
            except Exception:
                dead.append(sender)
        if dead:
            with self._lock:
                for sender in dead:
                    self._clients.discard(sender)
                    sender.close()

    def client_count(self):
        with self._lock:
            return len(self._clients)

    def close_all(self):
        with self._lock:
            clients = list(self._clients)
            self._clients.clear()
        for sender in clients:
            sender.close()
            try:
                sender.ws.close()
            except Exception:
                pass


ws_hub = WebSocketHub()


def handle_ws(ws):
    """WebSocket 连接处理函数 (flask-sock 调用), 阻塞循环直到客户端断开或超时。"""
    sender = ws_hub.add_client(ws)
    try:
        while True:
            try:
                msg = ws.receive(timeout=30)
            except Exception:
                break
            if msg is None:
                break
            try:
                data = json.loads(msg) if msg else {}
            except (ValueError, TypeError):
                data = {}
            msg_type = data.get('type')
            if msg_type == 'ping':
                resp = {'event': 'pong'}
            elif msg_type == 'request_status':
                resp = {'event': 'status', 'data': 'requested'}
            else:
                continue
            try:
                ws.send(json.dumps(resp))
            except Exception:
                break
    except Exception:
        pass
    finally:
        sender.close()
