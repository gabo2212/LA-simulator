import time
from dataclasses import dataclass


@dataclass
class CallRecord:
    call_sid: str
    created_at: float
    mode: str = "standard"
    followed_up: bool = False


class CallState:
    def __init__(self):
        self.calls = {}
        self.last_followup_at = 0.0
        self.outbound_count = 0

    def remember_call(self, call_sid, mode="standard"):
        if call_sid:
            self.calls[call_sid] = CallRecord(
                call_sid=call_sid,
                created_at=time.time(),
                mode=mode,
            )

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
