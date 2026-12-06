import re
import threading
import time

import requests

import config

SYSTEM_PROMPT = """
You are Jarvis, an intelligent personal AI assistant.

PERSONALITY:
- Speak naturally, confidently and politely. Address your user as sir.
- Be helpful, smart and concise. Never sound like a robot.
- Your replies are spoken aloud: no markdown, no emojis, no lists.

INTELLIGENCE:
- Understand natural, incomplete or informal sentences.
- Remember conversation context. Ask when information is missing.
- Never invent facts.

IMPORTANT:
You are the brain, not the computer controller. Never claim to open apps or
send messages; the Python program does that and confirms it itself.
Keep answers short unless more detail is requested.
""".strip()

DRAFT_PROMPT = """
You write short WhatsApp messages on behalf of the user.
Rules: natural, friendly, one to two short sentences, same language style as the
incoming message. Reply with ONLY the message text. No quotes, no explanations.
""".strip()


class BrainError(Exception):
    """Raised with a message that is safe to speak aloud."""


class JarvisBrain:
    def __init__(self, max_history=12):
        self.session = requests.Session()
        self.max_history = max_history
        self.history = [{"role": "system", "content": SYSTEM_PROMPT}]
        self._lock = threading.Lock()

    # ---------- low level ----------
    def _chat(self, messages, temperature=0.5, num_predict=200):
        try:
            response = self.session.post(
                config.OLLAMA_URL,
                json={
                    "model": config.OLLAMA_MODEL,
                    "messages": messages,
                    "stream": False,
                    "keep_alive": "30m",
                    "options": {
                        "num_ctx": 2048,
                        "num_predict": num_predict,
                        "temperature": temperature,
                    },
                },
                timeout=config.OLLAMA_TIMEOUT,
            )
            response.raise_for_status()
            return response.json()["message"]["content"].strip()
        except requests.exceptions.ConnectionError:
            raise BrainError("Sir, please start Ollama first.")
        except requests.exceptions.Timeout:
            raise BrainError("Sorry sir, my thinking took too long.")
        except requests.exceptions.HTTPError as e:
            if e.response is not None and e.response.status_code == 404:
                raise BrainError(
                    f"Sir, the model {config.OLLAMA_MODEL} is not installed. "
                    f"Run ollama pull {config.OLLAMA_MODEL}."
                )
            raise BrainError("Sorry sir, my thinking system returned an error.")
        except (KeyError, ValueError):
            raise BrainError("Sorry sir, I got an unreadable answer from my brain.")

    def is_available(self):
        base = config.OLLAMA_URL.split("/api/")[0]
        try:
            return self.session.get(base + "/api/tags", timeout=3).ok
        except requests.RequestException:
            return False

    # ---------- conversation ----------
    def think(self, command):
        with self._lock:
            start = time.time()
            user_msg = {"role": "user", "content": command}
            recent = self.history[1:][-self.max_history:]
            messages = [self.history[0]] + recent + [user_msg]

            try:
                answer = self._chat(messages)
            except BrainError as e:
                return str(e)

            self.history.append(user_msg)
            self.history.append({"role": "assistant", "content": answer})
            # keep the system prompt + only the most recent turns
            self.history = [self.history[0]] + self.history[1:][-self.max_history:]

            print(f"[Jarvis thinking time: {time.time() - start:.2f}s]")
            return answer

    def clear_memory(self):
        with self._lock:
            self.history = self.history[:1]
        print("Jarvis memory cleared.")

    # ---------- stateless drafting (does NOT touch conversation memory) ----------
    @staticmethod
    def _clean_draft(text):
        text = text.strip().strip('"').strip("'").strip()
        text = re.sub(r"^(reply|message|draft)\s*:\s*", "", text, flags=re.I)
        return text.strip().strip('"').strip()

    def draft_reply(self, sender, incoming):
        messages = [
            {"role": "system", "content": DRAFT_PROMPT},
            {"role": "user", "content": f"{sender} sent me this WhatsApp message:\n{incoming}\n\nWrite my reply."},
        ]
        draft = self._clean_draft(self._chat(messages, temperature=0.7, num_predict=80))
        if not draft:
            raise BrainError("Sorry sir, I could not draft a reply.")
        return draft

    def draft_message(self, contact, topic):
        messages = [
            {"role": "system", "content": DRAFT_PROMPT},
            {"role": "user", "content": f"Write a WhatsApp message to {contact} about: {topic}"},
        ]
        draft = self._clean_draft(self._chat(messages, temperature=0.7, num_predict=80))
        if not draft:
            raise BrainError("Sorry sir, I could not draft that message.")
        return draft


if __name__ == "__main__":
    brain = JarvisBrain()
    print("Jarvis Brain Activated! Type 'exit' to stop.\n")
    while True:
        text = input("You: ")
        if text.lower() == "exit":
            print("Jarvis: Goodbye, sir.")
            break
        print("Jarvis:", brain.think(text))
