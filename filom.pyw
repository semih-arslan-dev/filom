# -*- coding: utf-8 -*-
"""Filom: şirket araçları satınalma, kiralama ve gider takibi. Yalnız bu bilgisayarda çalışır."""
import ctypes
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
from ctypes import wintypes as W
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

import cekirdek
import ornek
from cekirdek import Hata, SEMA, SURUM, Depo

APP = "Filom"
YEREL = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
APP_DIR = os.environ.get("FILOM_DIR") or os.path.join(YEREL, APP)
BASE_DIR = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
PORT_FILE = os.path.join(APP_DIR, "calisiyor.json")
ICO = os.path.join(BASE_DIR, "filom.ico")
PROG_DIR = os.environ.get("FILOM_PROGRAM_DIR") or os.path.join(YEREL, "Programs", APP)
PROG_EXE = os.path.join(PROG_DIR, APP + ".exe")
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
UNINST_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\Filom"
NO_WINDOW = 0x08000000
TOKEN = ""
u32, k32, s32 = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True), ctypes.WinDLL("shell32")
LRESULT = ctypes.c_ssize_t
u32.DefWindowProcW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
u32.DefWindowProcW.restype = LRESULT
u32.CreateWindowExW.argtypes = [W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, W.HWND, W.HMENU, W.HINSTANCE, W.LPVOID]
u32.CreateWindowExW.restype = W.HWND
u32.LoadImageW.argtypes = [W.HINSTANCE, W.LPCWSTR, W.UINT, ctypes.c_int, ctypes.c_int, W.UINT]
u32.LoadImageW.restype = W.HANDLE
u32.CreatePopupMenu.restype = W.HMENU
u32.AppendMenuW.argtypes = [W.HMENU, W.UINT, ctypes.c_size_t, W.LPCWSTR]
u32.TrackPopupMenu.argtypes = [W.HMENU, W.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, W.HWND, W.LPVOID]
u32.DestroyMenu.argtypes = [W.HMENU]
u32.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
u32.SetForegroundWindow.argtypes = u32.IsIconic.argtypes = u32.IsWindowVisible.argtypes = [W.HWND]
u32.ShowWindow.argtypes = [W.HWND, ctypes.c_int]
u32.GetWindowTextW.argtypes = [W.HWND, W.LPWSTR, ctypes.c_int]
u32.GetClassNameW.argtypes = [W.HWND, W.LPWSTR, ctypes.c_int]
k32.GetModuleHandleW.argtypes = [W.LPCWSTR]
k32.GetModuleHandleW.restype = W.HMODULE
k32.CreateMutexW.argtypes = [W.LPVOID, W.BOOL, W.LPCWSTR]
k32.CreateMutexW.restype = W.HANDLE
k32.CloseHandle.argtypes = [W.HANDLE]
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)


class WNDCLASS(ctypes.Structure):
    _fields_ = [("style", W.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int), ("hInstance", W.HINSTANCE), ("hIcon", W.HANDLE), ("hCursor", W.HANDLE), ("hbrBackground", W.HANDLE), ("lpszMenuName", W.LPCWSTR), ("lpszClassName", W.LPCWSTR)]


class NID(ctypes.Structure):
    _fields_ = [("cbSize", W.DWORD), ("hWnd", W.HWND), ("uID", W.UINT), ("uFlags", W.UINT), ("uCallbackMessage", W.UINT), ("hIcon", W.HANDLE), ("szTip", W.WCHAR * 128), ("dwState", W.DWORD), ("dwStateMask", W.DWORD),
                ("szInfo", W.WCHAR * 256), ("uVersion", W.UINT), ("szInfoTitle", W.WCHAR * 64), ("dwInfoFlags", W.DWORD), ("guidItem", ctypes.c_byte * 16), ("hBalloonIcon", W.HANDLE)]


s32.Shell_NotifyIconW.argtypes = [W.DWORD, ctypes.POINTER(NID)]


# ------------------------------------------------------------------ uygulama durumu
class Uygulama:
    def __init__(self):
        self.depo = Depo(APP_DIR)
        self._ornek = None
        self.kilit = threading.Lock()
        self.url = ""
        self.tepsi = None
        self.bitti = threading.Event()

    def d(self, ornek_mi):
        if not ornek_mi:
            return self.depo
        with self.kilit:
            if not self._ornek:
                self._ornek = self._ornek_kur()
            return self._ornek

    def _ornek_kur(self):
        for f in os.listdir(APP_DIR):
            if f.startswith("ornek.db"):
                os.remove(os.path.join(APP_DIR, f))
        shutil.rmtree(os.path.join(APP_DIR, "ornek_ekler"), ignore_errors=True)
        d = Depo(APP_DIR, "ornek.db")
        ornek.doldur(d)
        return d

    def ornek_sifirla(self):
        with self.kilit:
            if self._ornek:
                self._ornek.kapat()
                self._ornek = None
            self._ornek = self._ornek_kur()

    def pencere(self, taze=False):
        if taze:  # önceki sürümden kalan pencereyi kapat, yenisini aç
            h = acik_pencere()
            if h:
                u32.PostMessageW(h, 0x0010, 0, 0)
                for _ in range(20):
                    if not acik_pencere():
                        break
                    time.sleep(.1)
        threading.Thread(target=pencere_ac, args=(self.url,), daemon=True).start()

    def kapat(self):
        self.bitti.set()

    def zamanlayici(self):
        """Günlük yedek ve günde bir kez hatırlatma bildirimi."""
        son = ""
        while not self.bitti.wait(3 if not son else 600):
            bugun = date.today().isoformat()
            if son == bugun:
                continue
            try:
                self.depo.yedek_al()
                if self.depo.ayarlar()["bildirim"] and self.tepsi:
                    u = [x for x in self.depo.durum()[2] if x["onem"] in ("kritik", "ciddi") and not x["ertelendi"]]
                    if u:
                        self.tepsi.balon(f"{len(u)} konu ilgi bekliyor", "\n".join(x["baslik"] for x in u[:4]))
            except Exception:
                traceback.print_exc()
            son = bugun


U = None


# ------------------------------------------------------------------ istekler
def yanit(d, tablolar=(), **ek):
    v, tur, uy = d.durum()
    return {"veri": {t: v[t] for t in tablolar}, "turev": tur, "uyarilar": uy, **ek}


def api(ad, g, d):
    if ad == "veri":
        ek = {"sema": SEMA, "esanlam": {".".join(k): v for k, v in cekirdek.ESANLAM.items()}, "ayar": d.ayarlar(), "surum": SURUM, "baslangic": acilista_mi(), "kurtarma": d.kurtarma, "ek_uzanti": sorted(cekirdek.EK_UZANTI)}
        d.kurtarma = ""
        return yanit(d, [t["ad"] for t in SEMA], **ek)
    if ad == "ping":
        return {"surum": SURUM}
    if ad == "filodan_cikar":
        return yanit(d, d.filodan_cikar(g))
    if ad == "kaydet":
        kid, dg = d.kaydet(g["tablo"], g["kayit"], bool(g.get("onay")))
        return yanit(d, dg, id=kid)
    if ad == "coklu_kaydet":  # toplu km girişi gibi: ya hepsi ya hiçbiri
        dg = set()
        with d.islem():
            for k in g["kayitlar"]:
                dg |= d.kaydet(g["tablo"], k)[1]
        return yanit(d, dg)
    if ad == "sil":
        return yanit(d, d.sil(g["tablo"], g["idler"]))
    if ad == "geri_al":
        return yanit(d, d.geri_al(g["tablo"], g["id"]))
    if ad == "cop":
        return {"cop": d.cop()}
    if ad == "gecmis":
        return {"gecmis": d.gecmis(g["tablo"], g["id"])}
    if ad == "teklif_sec":
        return yanit(d, d.teklif_sec(g["id"]))
    if ad == "teslim_al":
        ids, dg = d.teslim_al(g)
        return yanit(d, dg, idler=ids)
    if ad == "toplu":
        s, dg = d.toplu(g["tablo"], g["satirlar"], bool(g.get("yaz")), bool(g.get("kart_ac")))
        return yanit(d, dg, sonuc=s) if g.get("yaz") else {"sonuc": s}
    if ad == "ertele":
        with d.islem():
            if g.get("tarih"):
                d.c.execute("INSERT OR REPLACE INTO erteleme VALUES(?,?)", (g["anahtar"], g["tarih"]))
            else:
                d.c.execute("DELETE FROM erteleme WHERE anahtar=?", (g["anahtar"],))
        return yanit(d)
    if ad == "ayar":
        if g["ayar"].get("ek_yedek") and not os.path.isdir(g["ayar"]["ek_yedek"]):
            raise Hata("İkinci yedek klasörü bulunamadı")
        d.ayar_yaz(g["ayar"])
        return yanit(d, ayar=d.ayarlar())
    if ad == "baslangic":
        acilis_ayarla(bool(g["acik"]))
        return {"baslangic": acilista_mi()}
    if ad == "ek_ac":
        yol = d.ek_yolu(g["id"])
        if os.path.splitext(yol)[1].lower() not in cekirdek.EK_UZANTI:
            raise Hata("Bu dosya türü açılamaz")
        os.startfile(yol)
        return {}
    if ad == "yedekler":
        return {"yedekler": d.yedek_listesi(), "klasor": d.yedekler}
    if ad in ("yedek_al", "yedek_don", "klasor_ac") and d.ornek:
        raise Hata("Örnek veri modunda yedek işlemi yapılmaz")
    if ad == "yedek_al":
        return {"dosya": d.yedek_al(tam_yedek=True), "yedekler": d.yedek_listesi()}
    if ad == "yedek_don":
        ad_ = os.path.basename(g["ad"])
        if ad_ not in [y["ad"] for y in d.yedek_listesi()]:
            raise Hata("Yedek bulunamadı")
        d.yedekten_don(os.path.join(d.yedekler, ad_))
        return {}
    if ad == "klasor_ac":
        os.startfile(d.yedekler)
        return {}
    if ad == "ornek_sifirla":
        U.ornek_sifirla()
        return {}
    if ad == "quit":
        threading.Timer(.3, U.kapat).start()
        return {}
    raise Hata("Bilinmeyen istek")


class Istek(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 60

    def log_message(self, *a):
        pass

    def yolla(self, kod, veri, tip="application/json; charset=utf-8", **bas):
        if not isinstance(veri, bytes):
            veri = json.dumps(veri, ensure_ascii=False, separators=(",", ":")).encode()
        self.send_response(kod)
        self.send_header("Content-Type", tip)
        self.send_header("Content-Length", str(len(veri)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for k, v in bas.items():
            self.send_header(k.replace("_", "-"), v)
        self.end_headers()
        self.wfile.write(veri)

    def izin(self, q):
        t = self.headers.get("X-Token") or (q.get("t") or [""])[0]
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_address[1]}" and bool(TOKEN) and hmac.compare_digest(t.encode(), TOKEN.encode())

    def do_GET(self):
        p = urlparse(self.path)
        if p.path == "/filom.ico":
            with open(ICO, "rb") as f:
                return self.yolla(200, f.read(), "image/x-icon")
        if p.path != "/" or not self.izin(parse_qs(p.query)):
            return self.yolla(403, "Filom'u masaüstündeki kısayoldan açın.".encode(), "text/plain; charset=utf-8")
        with open(os.path.join(BASE_DIR, "arayuz.html"), "rb") as f:
            self.yolla(200, f.read(), "text/html; charset=utf-8", Content_Security_Policy="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")

    def do_POST(self):
        p = urlparse(self.path)
        q = parse_qs(p.query)
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = -1
        if not self.izin(q) or not 0 <= n <= 300_000_000:
            self.close_connection = True
            return self.yolla(403, {"hata": "İzin yok"})
        ham = self.rfile.read(n)
        try:
            d = U.d(self.headers.get("X-Ornek") == "1")
            ad = p.path.removeprefix("/api/")
            al = lambda k: unquote((q.get(k) or [""])[0])
            if ad == "tablo_oku":
                return self.yolla(200, {"sayfalar": cekirdek.tablo_oku(ham)})
            if ad == "ek_yukle":
                d.ek_ekle(al("tablo"), int(al("id")), al("ad"), ham)
                return self.yolla(200, yanit(d, ["ek"]))
            if ad == "yedek_yukle":
                if d.ornek:
                    raise Hata("Örnek veri modunda yedek yüklenmez")
                g = os.path.join(APP_DIR, "yuklenen.tmp")
                try:
                    with open(g, "wb") as f:
                        f.write(ham)
                    d.yedekten_don(g)
                finally:
                    if os.path.exists(g):
                        os.remove(g)
                return self.yolla(200, {})
            g = json.loads(ham or b"{}")
            if ad == "xlsx_yaz":
                return self.yolla(200, cekirdek.xlsx_yaz(g["sayfalar"]), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            return self.yolla(200, api(ad, g, d))
        except Hata as e:
            self.yolla(400, {"hata": str(e), "kod": e.kod})
        except (ConnectionError, TimeoutError):
            pass
        except Exception as e:
            traceback.print_exc()
            self.yolla(500, {"hata": f"Beklenmeyen hata: {e}. Ayrıntı hata.log dosyasında."})


def anahtar():
    """Kalıcı erişim anahtarı: Filom yeniden başlayınca açık kalan pencere çalışmayı sürdürür."""
    yol = os.path.join(APP_DIR, "anahtar.txt")
    try:
        with open(yol, encoding="ascii") as f:
            a = f.read().strip()
        if re.fullmatch(r"[\w-]{32}", a):
            return a
    except (OSError, UnicodeDecodeError):
        pass
    a = secrets.token_urlsafe(24)
    with open(yol, "w", encoding="ascii") as f:
        f.write(a)
    return a


def sunucu_baslat():
    global TOKEN
    TOKEN = anahtar()

    class S(ThreadingHTTPServer):
        allow_reuse_address = False
        daemon_threads = True
    for port in (47461, 47462, 47463, 47464, 0):
        try:
            s = S(("127.0.0.1", port), Istek)
            break
        except OSError:
            continue
    url = f"http://127.0.0.1:{s.server_address[1]}/?t={TOKEN}"
    with open(PORT_FILE + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"url": url, "pid": os.getpid()}, f)
    os.replace(PORT_FILE + ".tmp", PORT_FILE)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return url


# ------------------------------------------------------------------ pencere
def tarayici():
    for b in (os.environ.get("ProgramFiles(x86)", ""), os.environ.get("ProgramFiles", ""), YEREL):
        for r in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
            if os.path.isfile(os.path.join(b, r)):
                return os.path.join(b, r)


def acik_pencere():
    bulunan = []

    @ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def cb(h, _):
        if u32.IsWindowVisible(h):
            t, c = ctypes.create_unicode_buffer(80), ctypes.create_unicode_buffer(80)
            u32.GetWindowTextW(h, t, 80)
            u32.GetClassNameW(h, c, 80)
            if t.value == "Filom - Araç Yönetimi" and c.value.startswith("Chrome_WidgetWin"):
                bulunan.append(h)
                return False
        return True
    u32.EnumWindows(cb, 0)
    return bulunan[0] if bulunan else None


def one_getir(h):
    u32.ShowWindow(h, 9 if u32.IsIconic(h) else 5)
    if not u32.SetForegroundWindow(h):
        u32.keybd_event(0x12, 0, 0, 0)  # Alt: Windows'un öne getirme kısıtını aşar
        u32.keybd_event(0x12, 0, 2, 0)
        u32.SetForegroundWindow(h)


def pencere_ac(url):
    h = acik_pencere()
    if h:
        return one_getir(h)
    b = tarayici()
    if not b:
        import webbrowser
        return webbrowser.open(url)
    subprocess.Popen([b, f"--app={url}", f"--user-data-dir={os.path.join(APP_DIR, 'pencere')}", "--no-first-run", "--no-default-browser-check", "--disable-sync",
                      "--disable-features=Translate,msEdgeSidebarV2", "--window-size=1440,900", "--start-maximized", "--lang=tr"], creationflags=NO_WINDOW)
    for _ in range(40):
        time.sleep(.25)
        h = acik_pencere()
        if h:
            return one_getir(h)


# ------------------------------------------------------------------ tepsi simgesi
class Tepsi(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.h = None
        self.hazir = threading.Event()
        self.yeniden = u32.RegisterWindowMessageW("TaskbarCreated")

    def run(self):
        hi = k32.GetModuleHandleW(None)
        self._p = WNDPROC(self.olay)
        wc = WNDCLASS(lpfnWndProc=self._p, hInstance=hi, lpszClassName="FilomGizli")
        u32.RegisterClassW(ctypes.byref(wc))
        self.h = u32.CreateWindowExW(0, "FilomGizli", "Filom tepsi", 0, 0, 0, 0, 0, None, None, hi, None)
        self.simge = u32.LoadImageW(None, ICO, 1, 0, 0, 0x50)
        self.ekle()
        self.hazir.set()
        m = W.MSG()
        while u32.GetMessageW(ctypes.byref(m), None, 0, 0) > 0:
            u32.DispatchMessageW(ctypes.byref(m))

    def nid(self, **k):
        return NID(cbSize=ctypes.sizeof(NID), hWnd=self.h, uID=1, **k)

    def ekle(self):
        s32.Shell_NotifyIconW(0, ctypes.byref(self.nid(uFlags=7, uCallbackMessage=0x8001, hIcon=self.simge, szTip="Filom - Araç Yönetimi")))

    def kaldir(self):
        s32.Shell_NotifyIconW(2, ctypes.byref(self.nid()))

    def balon(self, baslik, metin):
        s32.Shell_NotifyIconW(1, ctypes.byref(self.nid(uFlags=0x10, szInfoTitle=baslik[:63], szInfo=metin[:255], dwInfoFlags=4)))

    def olay(self, h, m, w, l):
        try:
            if m == 0x8001:
                e = l & 0xFFFF
                if e in (0x0202, 0x0405):  # sol tık ya da bildirime tık
                    U.pencere()
                elif e == 0x0205:
                    self.menu()
                return 0
            if m == self.yeniden:
                self.ekle()
                return 0
        except Exception:
            traceback.print_exc()
        return u32.DefWindowProcW(h, m, w, l)

    def menu(self):
        m = u32.CreatePopupMenu()
        u32.AppendMenuW(m, 0, 1, "Filom'u aç")
        u32.AppendMenuW(m, 0, 2, "Şimdi yedek al")
        u32.AppendMenuW(m, 0x800, 0, None)
        u32.AppendMenuW(m, 0, 9, "Çıkış")
        p = W.POINT()
        u32.GetCursorPos(ctypes.byref(p))
        u32.SetForegroundWindow(self.h)
        c = u32.TrackPopupMenu(m, 0x120, p.x, p.y, 0, self.h, None)
        u32.PostMessageW(self.h, 0, 0, 0)
        u32.DestroyMenu(m)
        if c == 1:
            U.pencere()
        elif c == 2:
            threading.Thread(target=lambda: self.balon("Yedek alındı", U.depo.yedek_al(tam_yedek=True)), daemon=True).start()
        elif c == 9:
            U.kapat()


# ------------------------------------------------------------------ Windows açılışı, kurulum, kaldırma
def acilis_komutu():
    if getattr(sys, "frozen", False):
        return f'"{PROG_EXE if os.path.isfile(PROG_EXE) else sys.executable}" --arka'
    return f'"{os.path.join(os.path.dirname(sys.executable), "pythonw.exe")}" "{os.path.abspath(__file__)}" --arka'


def acilista_mi():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, APP)
        return True
    except OSError:
        return False


def acilis_ayarla(acik):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if acik:
            winreg.SetValueEx(k, APP, 0, winreg.REG_SZ, acilis_komutu())
        else:
            try:
                winreg.DeleteValue(k, APP)
            except OSError:
                pass


def ps(kod):
    return subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", kod], creationflags=NO_WINDOW, capture_output=True, timeout=60)


def kisayollar():
    taban = os.environ.get("FILOM_SHORTCUT_DIR")
    if taban:
        return [os.path.join(taban, "Masaustu", APP + ".lnk"), os.path.join(taban, "Baslat", APP + ".lnk")]
    out = []
    for c in (0x10, 0x02):
        b = ctypes.create_unicode_buffer(520)
        s32.SHGetFolderPathW(None, c, None, 0, b)
        out.append(os.path.join(b.value, APP + ".lnk"))
    return out


def calisani_kapat():
    try:
        with open(PORT_FILE, encoding="utf-8") as f:
            url = json.load(f)["url"]
        if not re.match(r"http://127\.0\.0\.1:\d+/\?t=", url):
            return
        urllib.request.urlopen(urllib.request.Request(url.replace("/?t=", "/api/quit?t="), data=b"{}", method="POST"), timeout=3).read()
        for _ in range(50):
            if not os.path.exists(PORT_FILE):
                break
            time.sleep(.2)
        time.sleep(.5)
    except Exception:
        q = PROG_EXE.replace("'", "''")
        ps(f"Get-CimInstance Win32_Process -Filter \"Name='{APP}.exe'\" | ? {{ $_.ExecutablePath -eq '{q}' -and $_.ProcessId -notin {os.getpid()},{os.getppid()} }} | % {{ Stop-Process -Id $_.ProcessId -Force }}")
        time.sleep(.5)


def kendini_kur():
    import winreg
    os.makedirs(PROG_DIR, exist_ok=True)
    calisani_kapat()
    for _ in range(40):
        try:
            shutil.copy2(sys.executable, PROG_EXE)
            break
        except PermissionError:
            time.sleep(.25)
    else:
        raise OSError("Kurulu Filom kapatılamadı")
    q = lambda x: "'" + x.replace("'", "''") + "'"
    for l in kisayollar():
        os.makedirs(os.path.dirname(l), exist_ok=True)
        ps(f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut({q(l)});$s.TargetPath={q(PROG_EXE)};$s.WorkingDirectory={q(PROG_DIR)};$s.IconLocation={q(PROG_EXE + ',0')};$s.Save()")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINST_KEY) as k:
        for n, v in {"DisplayName": APP, "DisplayVersion": SURUM, "Publisher": APP, "DisplayIcon": PROG_EXE, "InstallLocation": PROG_DIR, "UninstallString": f'"{PROG_EXE}" --kaldir'}.items():
            winreg.SetValueEx(k, n, 0, winreg.REG_SZ, v)
        for n in ("NoModify", "NoRepair"):
            winreg.SetValueEx(k, n, 0, winreg.REG_DWORD, 1)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEIPASS"))}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    subprocess.Popen([PROG_EXE] + (["--arka"] if "--arka" in sys.argv else []), env=env, cwd=PROG_DIR, close_fds=True)


def kaldir():
    import winreg
    r = u32.MessageBoxW(None, "Filom bu bilgisayardan kaldırılsın mı?\n\nAraç kayıtlarınız, evraklarınız ve yedekleriniz de silinsin mi?\n\nEvet: her şeyi sil (geri alınamaz)\nHayır: uygulamayı kaldır, verileri sakla\nİptal: vazgeç", "Filom'u kaldır", 0x3 | 0x20 | 0x100)
    if r not in (6, 7):
        return
    calisani_kapat()
    acilis_ayarla(False)
    for l in kisayollar():
        if os.path.exists(l):
            os.remove(l)
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINST_KEY)
    except OSError:
        pass
    if r == 6:
        shutil.rmtree(APP_DIR, ignore_errors=True)
    if os.path.isfile(PROG_EXE):
        subprocess.Popen(f'cmd /c ping 127.0.0.1 -n 4 >nul & del /q "{PROG_EXE}" & rmdir "{PROG_DIR}"', creationflags=NO_WINDOW, cwd=os.environ.get("TEMP") or "C:\\")
    u32.MessageBoxW(None, "Filom kaldırıldı." + ("" if r == 6 else " Verileriniz saklandı."), APP, 0x40)


def gunluk_ac():
    os.makedirs(APP_DIR, exist_ok=True)
    yol = os.path.join(APP_DIR, "hata.log")
    if os.path.exists(yol) and os.path.getsize(yol) > 1_000_000:
        os.replace(yol, yol + ".eski")
    f = open(yol, "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or f
    sys.stderr = sys.stderr or f


def main():
    global U
    gunluk_ac()
    if "--kaldir" in sys.argv:
        return kaldir()
    donmus = getattr(sys, "frozen", False)
    if donmus and os.path.normcase(os.path.abspath(sys.executable)) != os.path.normcase(PROG_EXE) and "--kurma" not in sys.argv:
        try:
            return kendini_kur()
        except Exception as e:
            traceback.print_exc()
            u32.MessageBoxW(None, f"Filom kurulamadı: {e}\n\nAçık Filom varsa saatin yanındaki simgeden kapatıp yeniden deneyin.", APP, 0x10)
            return
    m = k32.CreateMutexW(None, False, "Filom_" + hashlib.md5(APP_DIR.lower().encode()).hexdigest()[:12])
    if ctypes.get_last_error() == 183:
        for _ in range(20):
            if os.path.exists(PORT_FILE):
                break
            time.sleep(.25)
        if "--arka" not in sys.argv and os.path.exists(PORT_FILE):
            with open(PORT_FILE, encoding="utf-8") as f:
                pencere_ac(json.load(f)["url"])
        return
    try:
        U = Uygulama()
        U.url = sunucu_baslat()
    except Exception as e:
        traceback.print_exc()
        u32.MessageBoxW(None, f"Filom açılamadı: {e}\n\nAyrıntı: {os.path.join(APP_DIR, 'hata.log')}", APP, 0x10)
        return
    if "--sinama" not in sys.argv:
        U.tepsi = Tepsi()
        U.tepsi.start()
        U.tepsi.hazir.wait(5)
        if "--arka" not in sys.argv:
            U.pencere(taze=True)
    threading.Thread(target=U.zamanlayici, daemon=True).start()
    try:
        while not U.bitti.wait(1):
            pass
    finally:
        if U.tepsi:
            U.tepsi.kaldir()
        try:
            os.remove(PORT_FILE)
        except OSError:
            pass
        U.depo.kapat()
        k32.CloseHandle(m)


if __name__ == "__main__":
    main()
