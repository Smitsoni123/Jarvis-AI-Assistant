try:
    import pywinauto  # noqa: F401  (import first so COM initialises correctly)
except ImportError:
    pass

import os
import queue
import re
import subprocess
import tempfile
import threading
import time
import webbrowser
from datetime import datetime

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame
import requests
import speech_recognition as sr
from gtts import gTTS

import config
import musicLibrary
import whatsapp_control
from intents import (contains_wake_word, parse_approval,
                     parse_whatsapp_command, strip_wake_word)
from jarvisbrain import BrainError, JarvisBrain
from whatsapp_watcher import WhatsAppMonitor

SITES = {
    "google": "https://google.com",
    "youtube": "https://youtube.com",
    "facebook": "https://facebook.com",
    "linkedin": "https://linkedin.com",
    "crunchyroll": "https://crunchyroll.com",
    "instagram": "https://instagram.com",
    "gmail": "https://mail.google.com",
}
APPS = {"notepad": "notepad.exe", "calculator": "calc.exe"}

PERSONAL = [
    (re.compile(r"\b(juwal|juval|herisa)\b|about (my )?sister"),
     "Sir, her name is Soni Herisa, eight months younger than you. Her pet name is Juval. "
     "She currently works in Bangkok in her father's company, My Thai, as an accountant."),
    (re.compile(r"tell me about mitul"),
     "Sir, Mitul is your brother. He lives in Kheralu and currently works with Netbounce in Visnagar."),
]

# ---------------------------------------------------------------- speech out
_speak_lock = threading.Lock()
_offline_engine = None


def _speak_offline(text):
    global _offline_engine
    try:
        import pyttsx3
        if _offline_engine is None:
            _offline_engine = pyttsx3.init()
        _offline_engine.say(text)
        _offline_engine.runAndWait()
    except Exception as e:
        print("Offline voice failed:", e)


def speak(text):
    text = re.sub(r"[*_`#]", "", str(text)).encode("ascii", "ignore").decode().strip()
    if not text:
        return
    print("Jarvis:", text)

    with _speak_lock:
        path = None
        try:
            fd, path = tempfile.mkstemp(suffix=".mp3")
            os.close(fd)
            gTTS(text, lang="en", tld="co.in").save(path)
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            pygame.mixer.music.load(path)
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy():
                pygame.time.Clock().tick(10)
        except Exception as e:
            print("Online voice failed, using offline voice:", e)
            _speak_offline(text)
        finally:
            try:
                if pygame.mixer.get_init():
                    pygame.mixer.music.unload()
            except Exception:
                pass
            if path and os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    pass


# ---------------------------------------------------------------- news
def get_headlines(limit=5):
    key = config.NEWS_API_KEY
    if not key:
        return None
    if key.startswith("pub_"):                       # NewsData.io key
        r = requests.get("https://newsdata.io/api/1/latest",
                         params={"apikey": key, "country": "in", "language": "en"}, timeout=10)
        r.raise_for_status()
        items = r.json().get("results", [])
    else:                                            # NewsAPI.org key
        r = requests.get("https://newsapi.org/v2/top-headlines",
                         params={"country": "in", "apiKey": key}, timeout=10)
        r.raise_for_status()
        items = r.json().get("articles", [])
    return [i["title"] for i in items if i.get("title")][:limit]


# ---------------------------------------------------------------- Jarvis
class Jarvis:
    def __init__(self):
        self.recognizer = sr.Recognizer()
        self.recognizer.dynamic_energy_threshold = True
        self.recognizer.pause_threshold = 0.8
        self.recognizer.phrase_threshold = 0.3
        self.recognizer.non_speaking_duration = 0.5

        self.brain = JarvisBrain()
        self.active = False
        self.running = True
        self.events = queue.Queue()      # watcher thread -> main thread
        self.last_message = None         # (sender, text) of newest incoming message
        self.missed = []                 # senders that wrote while Jarvis slept
        self.monitor = WhatsAppMonitor(
            lambda sender, msg: self.events.put((sender, msg)),
            config.WHATSAPP_POLL_INTERVAL,
        )

    # ------------------------------------------------ listening
    def listen_once(self, timeout, phrase_limit):
        try:
            with sr.Microphone() as source:
                audio = self.recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_limit)
        except sr.WaitTimeoutError:
            return None
        except OSError as e:
            print("Microphone error:", e)
            time.sleep(2)
            return None
        try:
            return self.recognizer.recognize_google(audio, language=config.SPEECH_LANGUAGE).lower().strip()
        except sr.UnknownValueError:
            return None
        except sr.RequestError as e:
            print("Speech service error:", e)
            time.sleep(2)
            return None

    def get_voice_approval(self, prompt):
        speak(prompt)
        for _ in range(3):
            answer = self.listen_once(timeout=6, phrase_limit=4)
            print("Approval heard:", answer)
            if answer:
                decision = parse_approval(answer)
                if decision is not None:
                    return decision
                speak("Please say yes or no.")
            else:
                speak("I didn't catch that. Please say yes or no.")
        speak("No confirmation received. Cancelling.")
        return False

    # ------------------------------------------------ WhatsApp: incoming
    def handle_events(self):
        while True:
            try:
                sender, message = self.events.get_nowait()
            except queue.Empty:
                return
            self.last_message = (sender, message)

            if not self.active:
                if sender not in self.missed:
                    self.missed.append(sender)
                continue

            if config.ANNOUNCE_MESSAGE_PREVIEW and message:
                speak(f"Sir, new WhatsApp message from {sender}. {message[:200]}. "
                      "Say reply to answer, or ignore.")
            else:
                speak(f"Sir, new WhatsApp message from {sender}. Say reply to answer.")

    def announce_missed(self):
        if self.missed:
            speak("While you were away, you got messages from " + ", ".join(self.missed) + ".")
            self.missed = []

    # ------------------------------------------------ WhatsApp: outgoing
    def send_whatsapp_message(self, name, message):
        name, message = name.strip(), message.strip()
        if not name or not message:
            speak("I need both a contact and a message, sir.")
            return

        self.monitor.pause()            # chat list changes while we search; don't misread it
        try:
            speak(f"Opening WhatsApp chat with {name}.")
            if not whatsapp_control.open_chat(name):
                speak("Sorry sir, I could not open that chat.")
                return
            if not whatsapp_control.type_message(message):
                speak("Sorry sir, I could not prepare the message.")
                return

            approved = self.get_voice_approval(
                f"I have prepared this message for {name}: {message}. Should I send it, sir?")

            if approved:
                if whatsapp_control.send_prepared_message():
                    speak(f"Message sent to {name}, sir.")
                else:
                    speak("Sorry sir, I could not press send.")
            else:
                whatsapp_control.clear_composer()
                speak("Message cancelled, sir.")
        finally:
            self.monitor.resume()

    def handle_whatsapp(self, cmd):
        kind = cmd[0]

        if kind == "send":
            self.send_whatsapp_message(cmd[1], cmd[2])

        elif kind == "draft":
            speak(f"Drafting a message to {cmd[1]}.")
            try:
                draft = self.brain.draft_message(cmd[1], cmd[2])
            except BrainError as e:
                speak(str(e))
                return
            self.send_whatsapp_message(cmd[1], draft)

        elif kind == "reply":
            if not self.last_message:
                speak("There is no recent message to reply to, sir.")
                return
            sender, incoming = self.last_message
            text = cmd[1]
            if not text:
                try:
                    text = self.brain.draft_reply(sender, incoming)
                except BrainError as e:
                    speak(str(e))
                    return
            self.send_whatsapp_message(sender, text)

        elif kind == "ignore":
            self.last_message = None
            speak("Ignored, sir.")

        elif kind == "read":
            if self.last_message:
                speak(f"{self.last_message[0]} said: {self.last_message[1]}")
            else:
                speak("There is no recent message, sir.")

    # ------------------------------------------------ commands
    def process_command(self, c):
        c = strip_wake_word(c.lower().strip(), config.WAKE_WORDS)
        if not c:
            return

        if re.search(r"\b(go to sleep|sleep jarvis|sleep mode)\b", c):
            speak("Going to sleep, sir. Call me when you need me.")
            self.active = False
            return

        if re.match(r"^(?:shut ?down|exit|quit|goodbye)(?:\s+jarvis)?$", c):
            speak("Goodbye, sir.")
            self.running = False
            return

        wa = parse_whatsapp_command(c)
        if wa:
            self.handle_whatsapp(wa)
            return

        for pattern, answer in PERSONAL:
            if pattern.search(c):
                speak(answer)
                return

        for name, url in SITES.items():
            if re.search(rf"\bopen {name}\b", c):
                speak(f"Opening {name}")
                webbrowser.open(url)
                return

        for name, exe in APPS.items():
            if re.search(rf"\bopen {name}\b", c):
                speak(f"Opening {name}")
                subprocess.Popen([exe])
                return

        if c.startswith("play"):
            song = c[4:].strip()
            link = musicLibrary.music.get(song)
            if link:
                speak(f"Okay sir, playing {song}")
                webbrowser.open(link)
            else:
                speak("I couldn't find that song, sir. I know: " + ", ".join(musicLibrary.music))
            return

        if re.search(r"\bwhat(?:'s|s| is)? the time\b|\bcurrent time\b|\btime is it\b|\bwhat time\b", c):
            speak(f"Sir, the current time is {datetime.now().strftime('%I:%M %p')}")
            return

        if re.search(r"\bwhat(?:'s|s| is)? the date\b|\btoday'?s date\b|\bcurrent date\b|\bwhat date\b|\bwhich day\b", c):
            speak(f"Sir, today's date is {datetime.now().strftime('%d %B %Y')}")
            return

        if re.search(r"\bnews\b", c):
            try:
                headlines = get_headlines()
            except requests.RequestException as e:
                print("News error:", e)
                speak("Sorry sir, I could not fetch the news.")
                return
            if headlines is None:
                speak("Sir, no news API key is configured. Add NEWS_API_KEY to the dot env file.")
            elif not headlines:
                speak("I found no headlines right now, sir.")
            else:
                for title in headlines:
                    speak(title)
            return

        speak(self.brain.think(c))

    # ------------------------------------------------ main loop
    def run(self):
        speak("Initializing Jarvis.")
        if not self.brain.is_available():
            speak("Sir, Ollama is not running. General chat will not work until you start it.")

        print("Calibrating microphone...")
        try:
            with sr.Microphone() as source:
                self.recognizer.adjust_for_ambient_noise(source, duration=1)
        except OSError as e:
            print("No working microphone:", e)
            return
        print("Microphone ready!")

        self.monitor.start()

        try:
            while self.running:
                self.handle_events()

                if self.active:
                    print("Jarvis active... listening")
                    text = self.listen_once(timeout=7, phrase_limit=12)
                else:
                    print("Sleeping... say 'Jarvis'")
                    text = self.listen_once(timeout=3, phrase_limit=4)

                if not text:
                    continue
                print("You said:", text)

                try:
                    if self.active:
                        self.process_command(text)
                    elif contains_wake_word(text, config.WAKE_WORDS):
                        self.active = True
                        speak("I'm awake sir. How can I help you?")
                        self.announce_missed()
                        remainder = strip_wake_word(text, config.WAKE_WORDS)
                        if remainder and not contains_wake_word(remainder, config.WAKE_WORDS):
                            self.process_command(remainder)
                except Exception as e:            # never let one bad command kill Jarvis
                    print("Command error:", repr(e))
                    speak("Sorry sir, something went wrong with that command.")
        except KeyboardInterrupt:
            print("\nStopping Jarvis.")
        finally:
            self.monitor.stop()


if __name__ == "__main__":
    Jarvis().run()
