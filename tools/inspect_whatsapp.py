"""One debugging tool replacing debug.py, tes.py, inspect_whatsapp.py, inspect_debug_backup.py.

  python tools/inspect_whatsapp.py windows    # list open windows
  python tools/inspect_whatsapp.py tree       # full WhatsApp UI tree
  python tools/inspect_whatsapp.py chats      # parsed chat list rows
  python tools/inspect_whatsapp.py composer   # check the message box is detected
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pywinauto import Desktop
from whatsapp_common import find_whatsapp_window, find_chat_list, find_composer
from whatsapp_watcher import get_whatsapp_chats


def windows():
    for i, w in enumerate(Desktop(backend="uia").windows()):
        try:
            print(i, repr(w.window_text()), w.class_name(), w.is_visible())
        except Exception:
            pass


def need_window():
    w = find_whatsapp_window()
    if w is None:
        raise SystemExit("WhatsApp window not found. Is it open (and not minimized)?")
    return w


def tree():
    for c in need_window().descendants():
        try:
            i = c.element_info
            print(i.control_type, "|", repr(c.window_text()[:80]), "|", i.class_name, "|", i.automation_id)
        except Exception:
            pass


def chats():
    chat_list = find_chat_list(need_window())
    if chat_list is None:
        raise SystemExit("Chat list not found.")
    for sender, d in get_whatsapp_chats(chat_list).items():
        print(f"#{d['position']} {sender!r} | {d['time']} | {d['message'][:60]!r}")


def composer():
    c = find_composer(need_window())
    print("Composer found:", c.rectangle() if c else "NOT FOUND")


if __name__ == "__main__":
    modes = {"windows": windows, "tree": tree, "chats": chats, "composer": composer}
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    modes.get(mode, lambda: print(__doc__))()
