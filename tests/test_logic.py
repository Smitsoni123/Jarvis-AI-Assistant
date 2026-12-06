"""Run: python tests/test_logic.py  (no microphone / WhatsApp needed)"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from intents import (parse_whatsapp_command as p, parse_approval as a,
                     strip_wake_word, contains_wake_word)
from whatsapp_watcher import parse_chat_row, detect_new_messages

# --- WhatsApp commands
assert p("send message to rahul saying hello bro") == ("send", "rahul", "hello bro")
assert p("send a message to rahul that i am late") == ("send", "rahul", "i am late")
assert p("message mom saying on my way") == ("send", "mom", "on my way")
assert p("send this to rahul: hi there") == ("send", "rahul", "hi there")
assert p("message rahul about dinner tonight") == ("draft", "rahul", "dinner tonight")
assert p("reply") == ("reply", None)
assert p("reply to him") == ("reply", None)
assert p("reply with okay see you") == ("reply", "okay see you")
assert p("ignore") == ("ignore",)
assert p("read the message") == ("read",)
assert p("what is coding") is None
assert p("update my phone") is None and p("what time is it") is None

# --- approval
assert a("yes please") is True and a("yes send it") is True
assert a("no") is False and a("don't send") is False and a("do not send it") is False
assert a("maybe later") is None

# --- wake word
assert strip_wake_word("jarvis what time is it") == "what time is it"
assert strip_wake_word("hey jarvis, open google") == "open google"
assert contains_wake_word("wake up jarvis") and not contains_wake_word("hello there")

# --- chat row parsing
s, d = parse_chat_row("Rahul 10:42 PM hey are you free", 0)
assert s == "Rahul" and d["time"] == "10:42 PM" and d["message"] == "hey are you free"
assert parse_chat_row("View status updates") is None and parse_chat_row("") is None
s, d = parse_chat_row("Mom 22:15 call me", 1)
assert s == "Mom" and d["message"] == "call me"            # 24-hour clock works too

# --- new-message detection
def row(t, m, pos): return {"time": t, "message": m, "full_text": t + m, "position": pos}
prev = {"Rahul": row("10:00 PM", "hi", 0), "Mom": row("9:00 PM", "ok", 1)}
cur = {"Rahul": row("10:05 PM", "you there?", 0), "Mom": row("9:00 PM", "ok", 1)}
assert detect_new_messages(prev, cur) == [("Rahul", "you there?")]
cur = {"Rahul": row("10:06 PM", "You: yes", 0), "Mom": row("9:00 PM", "ok", 1)}
assert detect_new_messages(prev, cur) == []                 # my own message ignored
cur = {"Rahul": row("10:00 PM", "typing...", 0), "Mom": row("9:00 PM", "ok", 1)}
assert detect_new_messages(prev, cur) == []                 # typing indicator ignored
cur = {"Neha": row("10:07 PM", "hello", 0), **prev}
assert detect_new_messages(prev, cur) == [("Neha", "hello")]  # brand-new sender
cur = {**prev, "Old": row("1:00 PM", "x", 9)}
assert detect_new_messages(prev, cur) == []                 # scrolled-in old chat ignored
assert detect_new_messages(prev, prev) == []                # nothing changed

print("All logic tests passed.")
