"""
⚡ TIME SYNCHRONIZER v1.5
CDT/ATD Receiver • System Clock • Offset • Sync • Relay
Made by Chiranjib Kar

Packet Format (27 bytes, 20 Hz):
  ATD: DDD:HH:MM:SS:mmm   (16 bytes)
  SEP: \\r  (0x0D)          (1 byte)
  CDT: HH:MM:SS:X          (10 bytes)
    X = D (Countdown / T-)
    X = H (Hold)
    X = U (Countup / T+)
"""

import tkinter as tk
from tkinter import messagebox
import socket
import threading
import ctypes
import ctypes.wintypes
import sys
import os
from datetime import datetime, timedelta, timezone

# ─── COLORS ───────────────────────────────────────
BG       = "#0b0b12"
CARD     = "#111119"
CYAN     = "#00f0ff"
GREEN    = "#39ff14"
MAGENTA  = "#ff00ff"
PURPLE   = "#b026ff"
ORANGE   = "#ff6600"
RED      = "#ff1744"
YELLOW   = "#ffea00"
WHITE    = "#e0e0f0"
DIM      = "#4a4a6a"
MID      = "#7a7a9a"
ENTRY_BG = "#16161e"
BTN_BG   = "#1a1a2e"

# CDT status colors
CDT_COLORS = {
    "D": {"color": RED,    "label": "T−  COUNTDOWN",  "glow": "#ff173444"},
    "H": {"color": YELLOW, "label": "▐▐  HOLD",       "glow": "#ffea0044"},
    "U": {"color": GREEN,  "label": "T+  COUNTUP",    "glow": "#39ff1444"},
}

# ─── GLOBALS ──────────────────────────────────────
latest_packet = None
udp_running = False
relay_targets = []
listen_sock = None
relay_sock = None
latest_atd_utc = None


def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except:
        return os.geteuid() == 0


def sync_system_time(dt_utc):
    """Set Windows system clock to given UTC datetime."""
    class SYSTEMTIME(ctypes.Structure):
        _fields_ = [
            ("wYear", ctypes.wintypes.WORD), ("wMonth", ctypes.wintypes.WORD),
            ("wDayOfWeek", ctypes.wintypes.WORD), ("wDay", ctypes.wintypes.WORD),
            ("wHour", ctypes.wintypes.WORD), ("wMinute", ctypes.wintypes.WORD),
            ("wSecond", ctypes.wintypes.WORD), ("wMilliseconds", ctypes.wintypes.WORD),
        ]
    st = SYSTEMTIME()
    st.wYear, st.wMonth, st.wDay = dt_utc.year, dt_utc.month, dt_utc.day
    st.wHour, st.wMinute, st.wSecond = dt_utc.hour, dt_utc.minute, dt_utc.second
    st.wMilliseconds = dt_utc.microsecond // 1000
    return ctypes.windll.kernel32.SetSystemTime(ctypes.pointer(st)) != 0


def parse_packet(data):
    """
    Parse 27-byte timing packet.
    Format: ATD\\rCDT:X
      ATD = DDD:HH:MM:SS:mmm  (16 bytes)
      \\r  = separator          (1 byte)
      CDT = HH:MM:SS:X        (10 bytes)
        X = D (countdown), H (hold), U (countup)
    """
    try:
        if isinstance(data, bytes):
            raw = data
        else:
            raw = data.encode("ascii")

        if b'\r' not in raw:
            return None, None

        parts = raw.split(b'\r', 1)
        atd_str = parts[0].decode("ascii").strip()
        cdt_raw = parts[1].decode("ascii").strip()

        # ── Parse ATD: DDD:HH:MM:SS:mmm ──
        ap = atd_str.split(":")
        if len(ap) != 5:
            return None, None
        atd = {
            "doy": int(ap[0]),
            "h": int(ap[1]),
            "m": int(ap[2]),
            "s": int(ap[3]),
            "ms": int(ap[4]),
        }

        # ── Parse CDT: HH:MM:SS:X ──
        # Last 2 chars are :X where X is status flag
        if len(cdt_raw) < 3 or cdt_raw[-2] != ":":
            return None, None

        status = cdt_raw[-1].upper()  # D, H, or U
        cdt_time = cdt_raw[:-2]      # HH:MM:SS

        cp = cdt_time.split(":")
        if len(cp) != 3:
            return None, None
        cdt = {
            "h": int(cp[0]),
            "m": int(cp[1]),
            "s": int(cp[2]),
            "status": status,  # D=countdown, H=hold, U=countup
        }

        return cdt, atd

    except Exception as e:
        print(f"Parse error: {e}")
        return None, None


def atd_to_utc(atd):
    try:
        base = datetime(datetime.now(timezone.utc).year, 1, 1, tzinfo=timezone.utc)
        return base + timedelta(days=atd["doy"] - 1, hours=atd["h"], minutes=atd["m"],
                                seconds=atd["s"], milliseconds=atd["ms"])
    except:
        return None


def resource_path(relative_path):
    try:
        base = sys._MEIPASS
    except AttributeError:
        base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, relative_path)


def format_offset(delta):
    total_sec = delta.total_seconds()
    sign = "+" if total_sec >= 0 else "-"
    total_sec = abs(total_sec)
    hours = int(total_sec // 3600)
    minutes = int((total_sec % 3600) // 60)
    seconds = int(total_sec % 60)
    ms = int((total_sec * 1000) % 1000)

    if hours > 0:
        return f"{sign}{hours:02d}h {minutes:02d}m {seconds:02d}s {ms:03d}ms"
    elif minutes > 0:
        return f"{sign}{minutes:02d}m {seconds:02d}s {ms:03d}ms"
    else:
        return f"{sign}{seconds:02d}s {ms:03d}ms"


# ═══════════════════════════════════════════════════
#  MAIN APP CLASS
# ═══════════════════════════════════════════════════
class TimeSyncApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Time Sync v1.5")
        self.root.configure(bg=BG)
        self.root.geometry("540x880")
        self.root.minsize(500, 830)
        self.root.resizable(True, True)

        try:
            self.root.iconbitmap(resource_path("clock.ico"))
        except:
            pass

        self.listening = False
        self.ist_mode = tk.BooleanVar(value=False)
        self.port_var = tk.StringVar(value="7000")
        self.relay_ip = tk.StringVar()
        self.relay_port = tk.StringVar(value="7000")
        self.cdt_var = tk.StringVar(value="--:--:--")
        self.cdt_status_var = tk.StringVar(value="-- WAITING --")
        self.atd_var = tk.StringVar(value="--:--:--:---")
        self.day_var = tk.StringVar(value="DAY ---")
        self.sys_time_var = tk.StringVar(value="--:--:--:---")
        self.sys_date_var = tk.StringVar(value="----/--/--")
        self.offset_var = tk.StringVar(value="-- No Data --")
        self.offset_status_var = tk.StringVar(value="Waiting for timing data...")
        self.status_var = tk.StringVar(value="⏸ Idle")
        self.pkt_count = 0
        self.current_cdt_status = None
        self.last_offset = None  # computed at packet arrival

        self.typewriter_text = "Made by Chiranjib Kar"
        self.typewriter_index = 0

        self._build()
        self.root.after(800, self._typewriter_tick)
        self._update_system_clock()

    # ─── SYSTEM CLOCK UPDATER ─────────────────────
    def _update_system_clock(self):
        now = datetime.now()

        # Always show local system time (what the PC actually shows)
        self.sys_date_var.set(now.strftime('%Y / %m / %d'))
        self.sys_time_var.set(
            f"{now.hour:02d}:{now.minute:02d}:{now.second:02d}:{now.microsecond // 1000:03d}"
        )

        # Display stored offset (computed at packet arrival in _update_display)
        if self.last_offset is not None:
            self.offset_var.set(format_offset(self.last_offset))

            total_sec = abs(self.last_offset.total_seconds())
            if total_sec < 1:
                self.offset_label.configure(fg=GREEN)
                self.offset_status_var.set("✅ In Sync — Drift < 1s")
                self.offset_status_label.configure(fg=GREEN)
            elif total_sec < 5:
                self.offset_label.configure(fg=YELLOW)
                self.offset_status_var.set("⚠ Minor Drift — Consider Sync")
                self.offset_status_label.configure(fg=YELLOW)
            elif total_sec < 30:
                self.offset_label.configure(fg=ORANGE)
                self.offset_status_var.set("⚠ Noticeable Drift — Sync Recommended")
                self.offset_status_label.configure(fg=ORANGE)
            else:
                self.offset_label.configure(fg=RED)
                self.offset_status_var.set("🚨 Major Drift — Sync Required!")
                self.offset_status_label.configure(fg=RED)

        self.root.after(100, self._update_system_clock)

    # ─── TYPEWRITER ───────────────────────────────
    def _typewriter_tick(self):
        if self.typewriter_index <= len(self.typewriter_text):
            current = self.typewriter_text[:self.typewriter_index]
            if self.typewriter_index < len(self.typewriter_text):
                self.credit_label.configure(text=current + "▌")
            else:
                self.credit_label.configure(text=current)
                self.root.after(500, self._blink_cursor, 0)
                return
            self.typewriter_index += 1
            self.root.after(70, self._typewriter_tick)

    def _blink_cursor(self, count):
        if count >= 6:
            self.credit_label.configure(text=self.typewriter_text)
            return
        if count % 2 == 0:
            self.credit_label.configure(text=self.typewriter_text + "▌")
        else:
            self.credit_label.configure(text=self.typewriter_text)
        self.root.after(300, self._blink_cursor, count + 1)

    # ─── UI HELPERS ───────────────────────────────
    def _lbl(self, p, txt, fg=CYAN, sz=10, bold=False, bg_=None):
        return tk.Label(p, text=txt, fg=fg, bg=bg_ or BG, font=("Consolas", sz, "bold" if bold else "normal"))

    def _entry(self, p, var, w=8):
        return tk.Entry(p, textvariable=var, fg=GREEN, bg=ENTRY_BG, insertbackground=GREEN,
                        font=("Consolas", 10), relief="flat", width=w,
                        highlightthickness=1, highlightbackground="#2a2a3e", highlightcolor=CYAN)

    def _btn(self, p, txt, cmd, fg=CYAN, w=10):
        return tk.Button(p, text=txt, command=cmd, fg=fg, bg=BTN_BG, activeforeground=BG,
                         activebackground=fg, font=("Consolas", 9, "bold"), relief="flat",
                         cursor="hand2", width=w, pady=3, highlightthickness=1, highlightbackground=fg)

    def _card(self, parent, color=CYAN):
        outer = tk.Frame(parent, bg=color, padx=2, pady=2)
        inner = tk.Frame(outer, bg=CARD, padx=10, pady=8)
        inner.pack(fill="both", expand=True)
        return outer, inner

    def _sep(self, parent, color):
        tk.Frame(parent, bg=color, height=1).pack(fill="x", pady=(3, 6))

    # ─── BUILD UI ─────────────────────────────────
    def _build(self):
        m = tk.Frame(self.root, bg=BG)
        m.pack(fill="both", expand=True, padx=12, pady=8)

        # Header
        self._lbl(m, "⚡ TIME SYNCHRONIZER", CYAN, 16, True).pack(pady=(2, 0))
        self.credit_label = tk.Label(m, text="", fg=MAGENTA, bg=BG, font=("Consolas", 9, "italic"))
        self.credit_label.pack(pady=(0, 1))
        self._lbl(m, "CDT • ATD • System Clock • Offset • Sync • Relay", DIM, 7).pack(pady=(0, 6))

        # Port Config
        po, pi = self._card(m, PURPLE)
        po.pack(fill="x", pady=3)
        pr = tk.Frame(pi, bg=CARD)
        pr.pack(fill="x")
        self._lbl(pr, "🔌 PORT", PURPLE, 9, True, CARD).pack(side="left")
        self._entry(pr, self.port_var, 6).pack(side="left", padx=(10, 8))
        self.listen_btn = self._btn(pr, "▶ START", self.toggle_listen, GREEN, 10)
        self.listen_btn.pack(side="right")

        # Status
        self.status_lbl = tk.Label(m, textvariable=self.status_var, fg=ORANGE, bg=BG, font=("Consolas", 8))
        self.status_lbl.pack(pady=2)

        # CDT — with dynamic color border
        self.cdt_outer = tk.Frame(m, bg=DIM, padx=2, pady=2)
        self.cdt_outer.pack(fill="x", pady=3)
        self.cdt_inner = tk.Frame(self.cdt_outer, bg=CARD, padx=10, pady=8)
        self.cdt_inner.pack(fill="both", expand=True)

        self.cdt_header_row = tk.Frame(self.cdt_inner, bg=CARD)
        self.cdt_header_row.pack(fill="x")
        self.cdt_title_lbl = self._lbl(self.cdt_header_row, "⏱ COUNT DOWN TIME (CDT)", DIM, 9, True, CARD)
        self.cdt_title_lbl.pack(side="left")
        self.cdt_status_label = tk.Label(self.cdt_header_row, textvariable=self.cdt_status_var,
                                         fg=DIM, bg=CARD, font=("Consolas", 9, "bold"))
        self.cdt_status_label.pack(side="right")

        self.cdt_sep = tk.Frame(self.cdt_inner, bg=DIM, height=1)
        self.cdt_sep.pack(fill="x", pady=(3, 6))

        self.cdt_display = tk.Label(self.cdt_inner, textvariable=self.cdt_var, fg=DIM, bg=CARD,
                                    font=("Consolas", 32, "bold"))
        self.cdt_display.pack()
        self._lbl(self.cdt_inner, "HH : MM : SS", DIM, 8, bg_=CARD).pack()

        # ATD
        ao, ai = self._card(m, CYAN)
        ao.pack(fill="x", pady=3)
        ah = tk.Frame(ai, bg=CARD)
        ah.pack(fill="x")
        self._lbl(ah, "🌐 ABSOLUTE TIME (ATD)", CYAN, 9, True, CARD).pack(side="left")
        self.tz_lbl = self._lbl(ah, "UTC", YELLOW, 9, True, CARD)
        self.tz_lbl.pack(side="right")
        self._sep(ai, CYAN)
        tk.Label(ai, textvariable=self.day_var, fg=YELLOW, bg=CARD, font=("Consolas", 11, "bold")).pack()
        tk.Label(ai, textvariable=self.atd_var, fg=CYAN, bg=CARD, font=("Consolas", 32, "bold")).pack()
        self._lbl(ai, "DDD : HH : MM : SS : ms", DIM, 8, bg_=CARD).pack()

        # System Clock
        so, si = self._card(m, WHITE)
        so.pack(fill="x", pady=3)
        sh = tk.Frame(si, bg=CARD)
        sh.pack(fill="x")
        self._lbl(sh, "🖥 SYSTEM CLOCK", WHITE, 9, True, CARD).pack(side="left")
        self.sys_tz_lbl = self._lbl(sh, "LOCAL", MID, 9, True, CARD)
        self.sys_tz_lbl.pack(side="right")
        self._sep(si, WHITE)
        tk.Label(si, textvariable=self.sys_date_var, fg=MID, bg=CARD, font=("Consolas", 10)).pack()
        tk.Label(si, textvariable=self.sys_time_var, fg=WHITE, bg=CARD, font=("Consolas", 28, "bold")).pack()
        self._lbl(si, "HH : MM : SS : ms", DIM, 8, bg_=CARD).pack()

        # Offset
        oo, oi = self._card(m, YELLOW)
        oo.pack(fill="x", pady=3)
        self._lbl(oi, "📊 OFFSET (System − ATD)", YELLOW, 9, True, CARD).pack(anchor="w")
        self._sep(oi, YELLOW)
        self.offset_label = tk.Label(oi, textvariable=self.offset_var, fg=DIM, bg=CARD,
                                     font=("Consolas", 22, "bold"))
        self.offset_label.pack()
        self.offset_status_label = tk.Label(oi, textvariable=self.offset_status_var, fg=DIM, bg=CARD,
                                            font=("Consolas", 8))
        self.offset_status_label.pack(pady=(2, 0))

        # IST + Sync
        ar = tk.Frame(m, bg=BG)
        ar.pack(fill="x", pady=4)
        tk.Checkbutton(ar, text="🇮🇳 IST (UTC+05:30)", variable=self.ist_mode, fg=YELLOW, bg=BG,
                       activebackground=BG, activeforeground=YELLOW, selectcolor=CARD,
                       font=("Consolas", 9, "bold"), command=self._ist_toggle, cursor="hand2"
                       ).pack(side="left")
        self._btn(ar, "🔄 SYNC PC", self.sync_time, MAGENTA, 12).pack(side="right")

        # Relay
        ro, ri = self._card(m, ORANGE)
        ro.pack(fill="x", pady=3)
        self._lbl(ri, "📡 RELAY TO OTHER PCs", ORANGE, 9, True, CARD).pack(anchor="w")
        self._sep(ri, ORANGE)
        rr = tk.Frame(ri, bg=CARD)
        rr.pack(fill="x", pady=(0, 4))
        self._lbl(rr, "IP:", MID, 9, bg_=CARD).pack(side="left")
        self._entry(rr, self.relay_ip, 14).pack(side="left", padx=(3, 8))
        self._lbl(rr, "Port:", MID, 9, bg_=CARD).pack(side="left")
        self._entry(rr, self.relay_port, 6).pack(side="left", padx=(3, 6))
        self._btn(rr, "➕", self.add_relay, ORANGE, 3).pack(side="right")

        self.relay_list = tk.Listbox(ri, fg=ORANGE, bg=ENTRY_BG, font=("Consolas", 9),
                                     height=2, relief="flat", highlightthickness=1,
                                     highlightbackground="#2a2a3e", selectbackground=ORANGE, selectforeground=BG)
        self.relay_list.pack(fill="x", pady=(0, 3))
        rb = tk.Frame(ri, bg=CARD)
        rb.pack(fill="x")
        self._btn(rb, "🗑 DEL", self.del_relay, RED, 6).pack(side="left")
        self.relay_status = self._lbl(rb, "No targets", DIM, 8, bg_=CARD)
        self.relay_status.pack(side="right")

        # Footer
        self._lbl(m, "Telemetry Department • Offline Tool • v1.5", DIM, 7).pack(pady=(5, 2))
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    # ─── CDT COLOR UPDATE ─────────────────────────
    def _update_cdt_color(self, status):
        """Update CDT card color based on status flag."""
        if status == self.current_cdt_status:
            return  # no change needed

        self.current_cdt_status = status
        info = CDT_COLORS.get(status, CDT_COLORS["D"])
        color = info["color"]
        label = info["label"]

        # Update border
        self.cdt_outer.configure(bg=color)
        # Update separator
        self.cdt_sep.configure(bg=color)
        # Update title
        self.cdt_title_lbl.configure(fg=color)
        # Update time display
        self.cdt_display.configure(fg=color)
        # Update status badge
        self.cdt_status_var.set(label)
        self.cdt_status_label.configure(fg=color)

    # ─── LISTENER ─────────────────────────────────
    def toggle_listen(self):
        if self.listening: self.stop_listen()
        else: self.start_listen()

    def start_listen(self):
        global udp_running, listen_sock, relay_sock
        try:
            port = int(self.port_var.get())
            assert 1 <= port <= 65535
        except:
            messagebox.showerror("Error", "Invalid port (1-65535)")
            return
        try:
            listen_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            listen_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listen_sock.bind(("0.0.0.0", port))
            listen_sock.settimeout(1.0)
            relay_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            udp_running = True
            self.listening = True
            self.listen_btn.configure(text="⏹ STOP", fg=RED, highlightbackground=RED)
            self.status_var.set(f"🟢 Listening on :{port}")
            self.status_lbl.configure(fg=GREEN)
            threading.Thread(target=self._listen_loop, daemon=True).start()
        except OSError as e:
            messagebox.showerror("Error", f"Cannot bind port {port}:\n{e}")

    def stop_listen(self):
        global udp_running, listen_sock, relay_sock
        udp_running = False
        self.listening = False
        for s in [listen_sock, relay_sock]:
            if s:
                try: s.close()
                except: pass
        listen_sock = relay_sock = None
        self.listen_btn.configure(text="▶ START", fg=GREEN, highlightbackground=GREEN)
        self.status_var.set("⏸ Stopped")
        self.status_lbl.configure(fg=ORANGE)

    def _listen_loop(self):
        global latest_packet, udp_running
        while udp_running and listen_sock:
            try:
                data, _ = listen_sock.recvfrom(512)
                if data:
                    latest_packet = data
                    self.pkt_count += 1
                    self._relay(data)
                    self.root.after(0, self._update_display, data)
            except socket.timeout: continue
            except OSError: break
            except: continue

    def _update_display(self, data):
        global latest_atd_utc
        cdt, atd = parse_packet(data)
        if not cdt or not atd:
            self.status_var.set("⚠ Bad packet")
            self.status_lbl.configure(fg=RED)
            return

        # Update CDT time + color
        self.cdt_var.set(f"{cdt['h']:02d}:{cdt['m']:02d}:{cdt['s']:02d}")
        self._update_cdt_color(cdt["status"])

        # Update ATD
        dt_utc = atd_to_utc(atd)
        if dt_utc:
            latest_atd_utc = dt_utc

            # ── OFFSET: Compare system UTC vs ATD UTC at this exact moment ──
            # System's idea of current UTC
            sys_utc_now = datetime.now(timezone.utc).replace(tzinfo=None)
            # ATD's idea of current UTC (from timing department)
            atd_utc_now = dt_utc.replace(tzinfo=None)
            # Difference = how far system clock is from truth
            self.last_offset = sys_utc_now - atd_utc_now

        if self.ist_mode.get() and dt_utc:
            ist = dt_utc + timedelta(hours=5, minutes=30)
            self.atd_var.set(f"{ist.hour:02d}:{ist.minute:02d}:{ist.second:02d}:{atd['ms']:03d}")
            self.day_var.set(f"DAY {ist.timetuple().tm_yday:03d}")
        else:
            self.atd_var.set(f"{atd['h']:02d}:{atd['m']:02d}:{atd['s']:02d}:{atd['ms']:03d}")
            self.day_var.set(f"DAY {atd['doy']:03d}")

        self.status_var.set(f"🟢 Rx: {self.pkt_count} pkts @ 20Hz")
        self.status_lbl.configure(fg=GREEN)

    def _ist_toggle(self):
        if self.ist_mode.get():
            self.tz_lbl.configure(text="IST")
        else:
            self.tz_lbl.configure(text="UTC")

    # ─── SYNC ─────────────────────────────────────
    def sync_time(self):
        global latest_packet
        if not latest_packet:
            messagebox.showwarning("No Data", "No packet received yet!")
            return
        _, atd = parse_packet(latest_packet)
        if not atd:
            messagebox.showerror("Error", "Bad packet data")
            return
        dt = atd_to_utc(atd)
        if not dt:
            messagebox.showerror("Error", "Conversion failed")
            return
        ist = dt + timedelta(hours=5, minutes=30)
        if not messagebox.askyesno("Sync Time",
                f"Set system clock to:\n\nUTC: {dt:%Y-%m-%d %H:%M:%S}\nIST: {ist:%Y-%m-%d %H:%M:%S}\n\nProceed?"):
            return
        if sync_system_time(dt):
            messagebox.showinfo("Done", "✅ System time synced!")
        else:
            messagebox.showerror("Failed", "Could not set time.\nRun as Administrator.")

    # ─── RELAY ────────────────────────────────────
    def add_relay(self):
        ip = self.relay_ip.get().strip()
        try:
            p = int(self.relay_port.get())
            assert 1 <= p <= 65535
        except:
            messagebox.showerror("Error", "Invalid port")
            return
        if not ip:
            messagebox.showerror("Error", "Enter IP address")
            return
        t = (ip, p)
        if t in relay_targets: return
        relay_targets.append(t)
        self.relay_list.insert(tk.END, f" 📡 {ip}:{p}")
        self.relay_ip.set("")
        self.relay_status.configure(text=f"{len(relay_targets)} target(s)", fg=GREEN)

    def del_relay(self):
        sel = self.relay_list.curselection()
        if not sel: return
        i = sel[0]
        relay_targets.pop(i)
        self.relay_list.delete(i)
        self.relay_status.configure(
            text=f"{len(relay_targets)} target(s)" if relay_targets else "No targets",
            fg=GREEN if relay_targets else DIM)

    def _relay(self, data):
        if not relay_targets or not relay_sock: return
        for ip, p in relay_targets:
            try: relay_sock.sendto(data, (ip, p))
            except: pass

    def on_close(self):
        global udp_running
        udp_running = False
        self.stop_listen()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    TimeSyncApp(root)
    root.mainloop()
