"""Controls the WhatsApp desktop app: open chat, type, send, clear."""
import time

import pyautogui
import pyperclip

from whatsapp_common import find_whatsapp_window, find_composer

pyautogui.PAUSE = 0.1


def activate_whatsapp():
    """Bring WhatsApp to the front. Returns the window, or None."""
    window = find_whatsapp_window()
    if window is None:
        print("WhatsApp is not open.")
        return None
    try:
        try:
            if window.is_minimized():
                window.restore()
        except Exception:
            pass
        try:
            window.maximize()
        except Exception:
            pass
        window.set_focus()
        time.sleep(0.8)
        return window
    except Exception as e:
        print("Activation error:", e)
        return None


def open_chat(contact_name):
    window = activate_whatsapp()
    if window is None:
        return False
    try:
        pyautogui.hotkey("ctrl", "f")
        time.sleep(0.8)
        pyautogui.hotkey("ctrl", "a")          # replace any old search text
        pyperclip.copy(contact_name)
        pyautogui.hotkey("ctrl", "v")
        time.sleep(1.8)                        # let search results load
        pyautogui.press("down")
        pyautogui.press("enter")
        time.sleep(1.5)
        print(f"Opened chat for: {contact_name}")
        return True
    except Exception as e:
        print("Chat opening error:", e)
        return False


def type_message(message):
    """Put the message in the composer WITHOUT sending it."""
    window = activate_whatsapp()
    if window is None:
        return False
    try:
        composer = find_composer(window)
        if composer is None:
            print("WhatsApp message box not found!")
            return False
        composer.click_input()
        time.sleep(0.3)
        pyautogui.hotkey("ctrl", "a")
        pyautogui.press("backspace")
        pyperclip.copy(message)
        pyautogui.hotkey("ctrl", "v")
        time.sleep(0.6)
        print("Message typed. Waiting for approval; nothing sent.")
        return True
    except Exception as e:
        print("Message typing error:", e)
        return False


def send_prepared_message():
    window = activate_whatsapp()
    if window is None:
        return False
    try:
        composer = find_composer(window)
        if composer is None:
            return False
        composer.click_input()
        time.sleep(0.3)
        pyautogui.press("enter")
        time.sleep(0.5)
        return True
    except Exception as e:
        print("Send error:", e)
        return False


def clear_composer():
    window = activate_whatsapp()
    if window is None:
        return False
    try:
        composer = find_composer(window)
        if composer is None:
            return False
        composer.click_input()
        pyautogui.hotkey("ctrl", "a")
        pyautogui.press("backspace")
        return True
    except Exception as e:
        print("Clear error:", e)
        return False


if __name__ == "__main__":
    contact = input("WhatsApp contact name: ")
    if open_chat(contact):
        type_message(input("Message: "))
        if input("Send it? (y/n): ").lower().startswith("y"):
            send_prepared_message()
        else:
            clear_composer()
