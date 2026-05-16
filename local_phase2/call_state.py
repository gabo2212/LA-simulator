import time
from dataclasses import dataclass


@dataclass
class CallRecord:
    call_sid: str
    created_at: float
    mode: str = "standard"
    followed_up: bool = False
    timeout_count: int = 0
    history: list = None

    def __post_init__(self):
        if self.history is None:
            self.history = []


class CallState:
    def __init__(self):
        self.calls = {}
        self.last_followup_at = 0.0
        self.outbound_count = 0

    def remember_call(self, call_sid, mode="standard"):
        if call_sid:
            record = self.calls.get(call_sid)
            if record:
                record.mode = mode
                return
            self.calls[call_sid] = CallRecord(call_sid=call_sid, created_at=time.time(), mode=mode)

    def can_send_outbound(self, max_outbound):
        return self.outbound_count < max_outbound

    def mark_outbound_sent(self):
        self.outbound_count += 1

    def can_follow_up(self, call_sid, cooldown_seconds):
        record = self.calls.setdefault(
            call_sid,
            CallRecord(call_sid=call_sid, created_at=time.time()),
        )
        if record.followed_up:
            return False
        if time.time() - self.last_followup_at < cooldown_seconds:
            return False
        return True

    def mark_followed_up(self, call_sid):
        record = self.calls.setdefault(
            call_sid,
            CallRecord(call_sid=call_sid, created_at=time.time()),
        )
        record.followed_up = True
        self.last_followup_at = time.time()

    def call_mode(self, call_sid):
        record = self.calls.get(call_sid)
        return record.mode if record else "standard"

    def add_history(self, call_sid, role, content, max_turns=10):
        record = self.calls.setdefault(
            call_sid,
            CallRecord(call_sid=call_sid, created_at=time.time(), mode="voice"),
        )
        record.history.append({"role": role, "content": content})
        record.history = record.history[-max_turns:]

    def get_history(self, call_sid):
        record = self.calls.get(call_sid)
        return list(record.history) if record else []

    def mark_timeout(self, call_sid):
        record = self.calls.setdefault(
            call_sid,
            CallRecord(call_sid=call_sid, created_at=time.time(), mode="voice"),
        )
        record.timeout_count += 1
        return record.timeout_count
