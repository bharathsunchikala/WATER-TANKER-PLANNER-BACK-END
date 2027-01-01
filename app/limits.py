"""Limits for the "try it" box, so that strangers can't run up the AI bill (SPEC.md, T5).

The counts stay in memory. They are never saved, and a restart forgets them.
"""

from collections import Counter, defaultdict
from datetime import timedelta
from threading import Lock

from app.forecast import INDIA

MESSAGES_AN_HOUR = 30
AI_READS_A_DAY = 5
AI_READS_A_DAY_FOR_ALL = 50
ONE_HOUR = timedelta(hours=1)


class Limits:
    def __init__(self, messages=MESSAGES_AN_HOUR, ai_reads=AI_READS_A_DAY, ai_reads_for_all=AI_READS_A_DAY_FOR_ALL):
        self.most_messages, self.most_ai_reads, self.most_ai_reads_for_all = messages, ai_reads, ai_reads_for_all
        self.lock = Lock()  # several requests can come at the same moment
        self.messages = defaultdict(list)  # visitor -> times of the messages in the last hour
        self.cleaned = None
        self.ai_day = None
        self.ai_reads = Counter()  # visitor -> AI reads today

    def may_send(self, visitor, now):
        with self.lock:
            self.forget_old(now)
            recent = [time for time in self.messages[visitor] if now - time < ONE_HOUR]
            allowed = len(recent) < self.most_messages
            self.messages[visitor] = [*recent, now] if allowed else recent
            return allowed

    def forget_old(self, now):
        """Once an hour, drop the visitors who have been quiet for an hour."""
        if self.cleaned and now - self.cleaned < ONE_HOUR:
            return
        self.cleaned = now
        for visitor in [v for v, times in self.messages.items() if now - times[-1] >= ONE_HOUR]:
            del self.messages[visitor]

    def may_ask_ai(self, visitor, now):
        with self.lock:
            today = now.astimezone(INDIA).date()
            if today != self.ai_day:
                self.ai_day, self.ai_reads = today, Counter()
            if self.ai_reads[visitor] >= self.most_ai_reads or self.ai_reads.total() >= self.most_ai_reads_for_all:
                return False
            self.ai_reads[visitor] += 1
            return True
