# Jarvis (fixed version)

## Setup (Windows)
1. `pip install -r requirements.txt`
2. Install Ollama and run `ollama pull qwen2.5:3b`
3. Copy `.env.example` to `.env`, add `NEWS_API_KEY` (optional)
4. Open the WhatsApp desktop app (keep it open, not minimized to tray)
5. `python main.py`

## Voice commands
Say "Jarvis" to wake. Then:
- `send message to Rahul saying I'll be late` -> types it, reads it back, asks yes/no
- `message Rahul about dinner tonight` -> AI drafts it, you approve
- When a message arrives Jarvis announces it. Then: `reply` (AI drafts), `reply with okay` (your words), `read the message`, `ignore`
- `play goat`, `open youtube`, `open notepad`, `what time is it`, `news`, `go to sleep`, `goodbye`
- Messages that arrive while asleep are announced when you wake Jarvis.

## Debugging WhatsApp
`python tools/inspect_whatsapp.py chats|composer|tree|windows`
`python tests/test_logic.py` runs the offline logic tests.

## Notes
- Nothing is sent without a spoken yes. Move the mouse to a screen corner to abort pyautogui.
- Contact search presses Down+Enter on the first result, so use full, unique names.
- The chat list only shows visible rows; keep WhatsApp's window open with the list visible.
- Rotate any API keys that were in your old client.py / main.py.
