"""Hearing and speaking, all on this laptop. Sound is never saved or sent anywhere.

Hearing: wait for speech, cut out that piece, turn it into text with Whisper on the processor, then look for "Clicky".
Speaking: a Piper voice, or the built-in Windows voice."""
import collections, difflib, queue, re, subprocess, threading, time
import numpy as np

RATE, BLOCK = 16000, 480                      # 30 ms blocks
SPOKEN = ('clicky', 'clickie', 'klicky', 'clicki', 'cliky', 'click e', 'click he', 'clique', 'clicking', 'quickie', 'kliki', 'clickey')


def after_wake_word(text):
    """'Hey Clicky, open Notepad' -> 'open Notepad'. 'Clicky' -> ''. Anything else -> None. Only counts at the start of what was said."""
    m = re.match(r"\W*(?:(?:hey|hi|ok|okay|hello)\W+)?((?:click (?:e|he|key|ie))|[\w']+)\W*(.*)$", text.strip(), re.I | re.S)
    if not m: return None
    w = m[1].lower(); near = w in SPOKEN or w == 'click key' or w == 'click ie' or (w not in ('click', 'clicks', 'clicked', 'quick', 'quickly', 'tricky', 'sticky') and difflib.SequenceMatcher(None, w, 'clicky').ratio() >= .8)
    return m[2].strip() if near else None


class Speaker:
    """Reads replies aloud with a Piper voice, or the built-in Windows voice if the file is missing."""
    PS = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer;"
          "[Console]::InputEncoding = [Text.Encoding]::UTF8; $s.Speak([Console]::In.ReadToEnd())")

    def __init__(self, voice=None):
        self.path, self.voice = voice, None; self.words = queue.Queue(); self.cancel = threading.Event(); self.talking = 0; self.quiet_at = 0
        threading.Thread(target=self.work, daemon=True).start()

    def load(self):
        if not self.voice and self.path and self.path.exists():
            from piper import PiperVoice
            self.voice = PiperVoice.load(str(self.path))

    def work(self):
        try: self.load()                                  # now, so the first reply is not late
        except Exception as e: print('could not load the voice, using the Windows one:', e); self.path = None
        while True:
            text = self.words.get()
            try: self.cancel.is_set() or self.speak(text)
            except Exception as e: print('could not speak:', e)
            self.talking = max(0, self.talking - 1); self.quiet_at = time.time()

    def speak(self, text):
        if not (self.path and self.path.exists()):
            p = subprocess.Popen(['powershell', '-NoProfile', '-Command', self.PS], stdin=subprocess.PIPE, text=True, encoding='utf8', creationflags=subprocess.CREATE_NO_WINDOW)
            p.stdin.write(text); p.stdin.close()
            while p.poll() is None:
                if self.cancel.wait(.05): p.kill()
            return
        import sounddevice as sd
        self.load()
        for c in self.voice.synthesize(text):
            if self.cancel.is_set(): return
            sd.play(c.audio_float_array, c.sample_rate); end = time.time() + len(c.audio_float_array) / c.sample_rate + .05
            while time.time() < end:
                if self.cancel.wait(.03): sd.stop(); return

    def say(self, text):
        text = ' '.join(str(text).split())[:600]
        if text: self.cancel.clear(); self.talking += 1; self.words.put(text)

    def hush(self):
        self.cancel.set()
        while not self.words.empty():
            try: self.words.get_nowait(); self.talking = max(0, self.talking - 1)
            except queue.Empty: break

    def busy(self): return self.talking > 0 or time.time() - self.quiet_at < .5     # do not listen to ourselves


class Cutter:
    """Finds where speech starts and ends by comparing loudness with the room's background noise."""
    def __init__(self, end=.7, longest=15):
        self.noise = .004; self.before = collections.deque(maxlen=12); self.parts = []; self.on = False; self.still = 0; self.loud = 0; self.end = int(end * RATE / BLOCK); self.longest = int(longest * RATE / BLOCK)

    def feed(self, block):
        level = float(np.sqrt(np.mean(block ** 2))); loud = level > max(.008, self.noise * 3)
        if not self.on:
            self.before.append(block); self.loud = self.loud + 1 if loud else 0
            if not loud: self.noise = .97 * self.noise + .03 * level
            if self.loud >= 4: self.on = True; self.parts = list(self.before); self.still = 0
            return None
        self.parts.append(block); self.still = 0 if loud else self.still + 1
        if self.still >= self.end or len(self.parts) >= self.longest:
            sound = np.concatenate(self.parts); self.on = False; self.parts = []; self.before.clear(); self.loud = 0
            return sound if len(sound) > .25 * RATE + self.end * BLOCK else None
        return None


class Ears:
    """heard(kind, text): 'wake' (command, or '' for just the name), 'said' (push to talk or a follow-up), 'error'."""
    def __init__(self, heard, speaker, model='base.en'):
        self.heard, self.speaker, self.name = heard, speaker, model; self.whisper = None; self.stream = None; self.lock = threading.Lock()
        self.wake = False; self.hold = None; self.follow_until = 0; self.level = 0; self.jobs = queue.Queue(maxsize=4); self.cut = Cutter()
        threading.Thread(target=self.work, daemon=True).start()

    def load(self):
        with self.lock:
            if self.whisper is None:
                from faster_whisper import WhisperModel
                self.whisper = WhisperModel(self.name, device='cpu', compute_type='int8', cpu_threads=4)
        return self.whisper

    def text(self, sound):
        segs, _ = self.load().transcribe(sound, language='en', beam_size=1, vad_filter=True, initial_prompt='Clicky, open Notepad. Hey Clicky.', condition_on_previous_text=False, without_timestamps=True)
        return ' '.join(s.text.strip() for s in segs if s.no_speech_prob < .7).strip()

    def open(self):
        if self.stream: return
        import sounddevice as sd
        def block(data, *_):
            b = data[:, 0].copy(); self.level = float(np.sqrt(np.mean(b ** 2)))
            if self.hold is not None: self.hold.append(b); return
            if self.speaker.busy() or not (self.wake or time.time() < self.follow_until): self.cut = Cutter(); return
            s = self.cut.feed(b)
            if s is not None:
                try: self.jobs.put_nowait(('auto', s, time.time() < self.follow_until))
                except queue.Full: pass
        try: self.stream = sd.InputStream(samplerate=RATE, blocksize=BLOCK, channels=1, dtype='float32', callback=block); self.stream.start()
        except Exception as e: self.stream = None; self.heard('error', f'I cannot use the microphone: {e}')

    def close(self):
        if self.stream: self.stream.stop(); self.stream.close(); self.stream = None

    def set_wake(self, on):
        self.wake = on
        if on: self.open(); threading.Thread(target=self.load_safely, daemon=True).start()
        else: self.close()                                # microphone is off unless it is needed

    def load_safely(self):
        try: self.load()
        except Exception as e: self.heard('error', f'I could not load speech recognition: {e}')

    def listen_once(self, seconds=8): self.open(); self.cut = Cutter(); self.follow_until = time.time() + seconds
    def press(self): self.speaker.hush(); self.open(); self.hold = []

    def release(self, use=True):
        parts, self.hold = self.hold or [], None
        if not self.wake: self.close()
        if use and len(parts) * BLOCK > .4 * RATE: self.jobs.put(('held', np.concatenate(parts), True))

    def work(self):
        while True:
            kind, sound, follow = self.jobs.get()
            try: t = self.text(sound)
            except Exception as e: self.heard('error', f'I could not understand the sound: {e}'); continue
            w = after_wake_word(t)
            if kind == 'held': self.heard('said', t if w in (None, '') else w)
            elif w is not None: self.follow_until = 0; self.heard('wake', w)
            elif follow and t: self.follow_until = 0; self.heard('said', t)
            if not self.wake and self.hold is None and time.time() > self.follow_until: self.close()
