"""Watches the WhatsApp chat list and reports new incoming messages."""
import re
import threading
import time

from whatsapp_common import find_whatsapp_window, find_chat_list

TIME_PATTERN = re.compile(r"\b\d{1,2}:\d{2}(?:\s*[ap]\.?m\.?)?", re.IGNORECASE)
IGNORED_PREVIEWS = ("typing", "recording")


def parse_chat_row(text, position=0):
    """Return (sender, data) or None. Pure function, easy to test."""
    text = (text or "").strip()
    if not text or text.lower().startswith("view status"):
        return None
    match = TIME_PATTERN.search(text)
    if not match:
        return None
    sender = text[:match.start()].strip()
    if not sender:
        return None
    return sender, {
        "time": match.group().strip(),
        "message": text[match.end():].strip(),
        "full_text": text,
        "position": position,
    }


def detect_new_messages(previous, current):
    """Compare two scans; return [(sender, message)] for new incoming messages."""
    found = []
    for sender, data in current.items():
        message = data["message"]
        low = message.lower()

        if low.startswith("you:"):                       # my own message
            continue
        if low.startswith(IGNORED_PREVIEWS) and len(low) < 25:   # "typing..."
            continue

        old = previous.get(sender)
        if old is None:
            # unseen sender near the top of the list = brand new conversation
            if previous and data["position"] < 3:
                found.append((sender, message))
            continue

        if (data["time"], message) != (old["time"], old["message"]):
            found.append((sender, message))
    return found


def connect_chat_list():
    """Return (chat_list, problem). problem explains a failure in plain words."""
    window = find_whatsapp_window()
    if window is None:
        return None, ("WhatsApp window not found. Open the WhatsApp desktop app "
                      "(not the browser version) and keep it visible.")
    chat_list = find_chat_list(window)
    if chat_list is None:
        try:
            minimized = window.is_minimized()
        except Exception:
            minimized = False
        hint = "It is minimized: restore it." if minimized else \
               "Run: python tools/inspect_whatsapp.py tree"
        return None, f"WhatsApp window found, but its chat list was not. {hint}"
    return chat_list, None


def get_whatsapp_chats(chat_list):
    chats, position = {}, 0
    for item in chat_list.children():          # raises if the handle is stale
        try:
            text = item.window_text()
        except Exception:
            continue
        parsed = parse_chat_row(text, position)
        if parsed:
            chats[parsed[0]] = parsed[1]
            position += 1
    return chats


class WhatsAppMonitor:
    def __init__(self, on_message, poll_interval=2.0):
        self.on_message = on_message
        self.poll_interval = poll_interval
        self._stop = threading.Event()
        self._paused = threading.Event()
        self._settle_until = 0.0
        self._rebaseline = True
        self._thread = None

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()

    def pause(self):
        """Call before Jarvis drives the WhatsApp UI (search changes the chat list)."""
        self._paused.set()

    def resume(self):
        self._rebaseline = True
        self._settle_until = time.time() + 2.5
        self._paused.clear()

    def _run(self):
        print("WhatsApp monitor started.")
        chat_list, previous, empty_scans, last_problem = None, None, 0, None

        while not self._stop.is_set():
            if self._paused.is_set() or time.time() < self._settle_until:
                self._stop.wait(0.3)
                continue
            try:
                if chat_list is None:
                    chat_list, problem = connect_chat_list()
                    if chat_list is None:
                        if problem != last_problem:       # print each problem once
                            print("WhatsApp monitor:", problem)
                            last_problem = problem
                        self._stop.wait(5)
                        continue
                    last_problem, previous = None, None
                    print("WhatsApp monitor connected.")

                current = get_whatsapp_chats(chat_list)

                if not current:                       # minimized / re-rendering
                    empty_scans += 1
                    if empty_scans >= 5:
                        chat_list, empty_scans = None, 0
                    self._stop.wait(self.poll_interval)
                    continue
                empty_scans = 0

                if previous is None or self._rebaseline:
                    previous, self._rebaseline = current, False
                    self._stop.wait(self.poll_interval)
                    continue

                for sender, message in detect_new_messages(previous, current):
                    print(f"\nNEW MESSAGE from {sender}: {message}")
                    try:
                        self.on_message(sender, message)
                    except Exception as e:
                        print("Message callback error:", e)

                previous = current

            except Exception as e:
                print("Monitor error (reconnecting):", e)
                chat_list = None
                self._stop.wait(3)
                continue

            self._stop.wait(self.poll_interval)


def start_whatsapp_monitor(on_message, poll_interval=2.0):
    monitor = WhatsAppMonitor(on_message, poll_interval)
    monitor.start()
    return monitor


if __name__ == "__main__":
    start_whatsapp_monitor(lambda s, m: print(f"CALLBACK: {s} -> {m}"))
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
