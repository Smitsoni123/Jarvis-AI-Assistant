"""Shared WhatsApp window lookup used by BOTH the watcher and the controller."""

try:                       # import in the main thread so COM starts in the right mode
    import pywinauto  # noqa: F401
    from pywinauto import Desktop
except ImportError:        # lets the offline tests run on non-Windows machines
    Desktop = None

WINDOW_TITLE = "WhatsApp"
WINDOW_CLASS = "WinUIDesktopWin32WindowClass"


def init_com():
    """Intentionally a no-op: pywinauto manages COM itself (calling CoInitialize
    in the watcher thread caused 'Revert to STA COM threading mode')."""
    return None


def find_whatsapp_window():
    if Desktop is None:
        return None
    desktop = Desktop(backend="uia")
    attempts = (
        {"title": WINDOW_TITLE, "class_name": WINDOW_CLASS},
        {"title": WINDOW_TITLE},
        {"title_re": r".*WhatsApp.*"},
    )
    for kwargs in attempts:
        try:
            windows = desktop.windows(**kwargs)
        except Exception as e:
            print(f"Window lookup {kwargs} failed: {e!r}")
            continue
        if windows:
            return windows[0]
    return None


def find_chat_list(window):
    """Find the 'Chat list' control. Tries a fast filtered search first, then a
    slower full scan (the method that worked in the original script)."""
    try:
        for control in window.descendants(control_type="DataGrid"):
            try:
                if control.window_text().strip().lower() == "chat list":
                    return control
            except Exception:
                continue
    except Exception as e:
        print("Filtered chat-list search failed:", repr(e))

    try:
        for control in window.descendants():
            try:
                if control.window_text().strip().lower() == "chat list":
                    return control
            except Exception:
                continue
    except Exception as e:
        print("Full chat-list scan failed:", repr(e))
    return None


def find_composer(window):
    """The message box is the wide, short Edit control lowest on the screen
    (the search box sits at the top)."""
    best, best_bottom = None, -1
    for control in window.descendants(control_type="Edit"):
        try:
            rect = control.rectangle()
            width, height = rect.width(), rect.height()
            if width < 300 or height <= 0 or height > 150:
                continue
            if rect.bottom > best_bottom:
                best, best_bottom = control, rect.bottom
        except Exception:
            continue
    return best
