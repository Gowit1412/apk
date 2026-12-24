# main.py — Smart OSM Auto Report v2
import calendar
import datetime
import json
import os
import random
import threading
import time

import requests
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.properties import BooleanProperty, ListProperty, StringProperty, NumericProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.checkbox import CheckBox
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import ScreenManager, Screen, SlideTransition
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput

# ---------------- Theme ----------------
BG_COLOR    = (0.051, 0.051, 0.051, 1)
CARD_COLOR  = (0.09, 0.09, 0.09, 1)
INPUT_BG    = (0.12, 0.12, 0.12, 1)
ACCENT_RED  = (1.0, 0.176, 0.176, 1)
ACCENT_GLOW = (1.0, 0.176, 0.176, 0.35)
TEXT_COLOR  = (0.918, 0.918, 0.918, 1)
MUTED_TEXT  = (0.6, 0.6, 0.6, 1)
GREEN_COLOR = (0.18, 0.85, 0.45, 1)
RED_COLOR   = (1.0, 0.25, 0.25, 1)
YELLOW_COLOR= (1.0, 0.82, 0.2, 1)

AUTH_BASE = "https://api-thaiphc.hss.moph.go.th/api/v1"
OSM_BASE  = "https://api-smartosm.hss.moph.go.th/api/v1"
CLIENT_ID = "6421518e-078d-4dba-8ab3-9c775a9b4479"

WEEK_DAYS = {1: 1, 2: 8, 3: 15, 4: 22}

Window.clearcolor = BG_COLOR


# ---------------- Reusable widgets ----------------
class CyberButton(Button):
    bg_color = ListProperty([0.14, 0.14, 0.14, 1])
    border_color = ListProperty(list(ACCENT_RED))

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        self.color = TEXT_COLOR
        self.bold = True
        self.font_size = dp(13)
        self.bind(pos=self._redraw, size=self._redraw, state=self._redraw)
        self._redraw()

    def _redraw(self, *args):
        self.canvas.before.clear()
        with self.canvas.before:
            if self.state == "down":
                Color(*ACCENT_GLOW)
                RoundedRectangle(
                    pos=(self.x - dp(2), self.y - dp(2)),
                    size=(self.width + dp(4), self.height + dp(4)),
                    radius=[dp(10)],
                )
                Color(*ACCENT_RED)
            else:
                Color(*self.bg_color)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(8)])
            Color(*self.border_color)
            Line(rounded_rectangle=(self.x, self.y, self.width, self.height, dp(8)),
                 width=1.2)


class CardBox(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.bind(pos=self._redraw, size=self._redraw)
        self._redraw()

    def _redraw(self, *args):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(*CARD_COLOR)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
            Color(1.0, 0.176, 0.176, 0.35)
            Line(rounded_rectangle=(self.x, self.y, self.width, self.height, dp(10)),
                 width=1.0)


class StatusDot(BoxLayout):
    online = BooleanProperty(False)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.size_hint = (None, None)
        self.size = (dp(14), dp(14))
        self.bind(pos=self._redraw, size=self._redraw, online=self._redraw)
        self._redraw()

    def _redraw(self, *args):
        self.canvas.clear()
        with self.canvas:
            Color(*(GREEN_COLOR if self.online else RED_COLOR))
            Ellipse(pos=self.pos, size=self.size)


class StatusBadge(BoxLayout):
    """Small pill badge: green=ส่งแล้ว, red=ยังไม่ส่ง, yellow=เลยกำหนด"""
    label = StringProperty("")
    tone = StringProperty("muted")   # muted | ok | bad | warn

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.size_hint = (None, None)
        self.height = dp(22)
        self.padding = [dp(8), 0, dp(8), 0]
        self.bind(text=self.text_setter if hasattr(self, 'text_setter') else self._mk,
                  tone=self._redraw, size=self._redraw, pos=self._redraw)
        self._lbl = Label(text="", font_size=dp(11), bold=True, color=TEXT_COLOR,
                          halign="center", valign="middle")
        self.add_widget(self._lbl)
        self._mk()

    def _mk(self, *a):
        self._lbl.text = self.label
        self.width = max(dp(70), (len(self.label) + 4) * dp(7))
        self._redraw()

    def _redraw(self, *args):
        self.canvas.before.clear()
        col = {
            "ok":    (0.10, 0.35, 0.20, 1),
            "bad":   (0.40, 0.10, 0.10, 1),
            "warn":  (0.40, 0.32, 0.05, 1),
            "muted": (0.16, 0.16, 0.16, 1),
        }.get(self.tone, (0.16, 0.16, 0.16, 1))
        with self.canvas.before:
            Color(*col)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(11)])


class HouseRow(CardBox):
    """One household row with house-no, location, week-status badges."""

    def __init__(self, household, status_map, **kwargs):
        super().__init__(orientation="vertical", size_hint_y=None,
                         height=dp(78), padding=dp(10), spacing=dp(4), **kwargs)
        self._lbl_title = Label(
            text="", markup=True, font_size=dp(15),
            color=TEXT_COLOR, halign="left", valign="middle",
            size_hint_y=None, height=dp(22),
        )
        self._lbl_title.bind(size=self._lbl_title.setter("text_size"))

        self._lbl_sub = Label(
            text="", markup=True, font_size=dp(11),
            color=MUTED_TEXT, halign="left", valign="middle",
            size_hint_y=None, height=dp(16),
        )
        self._lbl_sub.bind(size=self._lbl_sub.setter("text_size"))

        badge_row = BoxLayout(orientation="horizontal", spacing=dp(4),
                              size_hint_y=None, height=dp(22))

        self.add_widget(self._lbl_title)
        self.add_widget(self._lbl_sub)
        self.add_widget(badge_row)

        # populate
        ld = household.get("location_data") or {}
        name = ld.get("name") or "-"
        sub = ld.get("sublocality") or ld.get("city") or ""
        dist = ld.get("district") or ""
        prov = ld.get("region") or ""
        line2 = " · ".join([x for x in (sub, dist, prov) if x]) or "-"
        self._lbl_title.text = f"[b][color=#ff2d2d]บ{name}[/color][/b]"
        self._lbl_sub.text = line2

        for w in (1, 2, 3, 4):
            st = status_map.get(w, "—")
            if st == "done":
                txt, tone = f"W{w} ส่งแล้ว", "ok"
            elif st == "due":
                txt, tone = f"W{w} ยังไม่ส่ง", "bad"
            elif st == "future":
                txt, tone = f"W{w} ยังไม่ถึง", "muted"
            else:
                txt, tone = f"W{w} —", "muted"
            b = StatusBadge(label=txt, tone=tone)
            badge_row.add_widget(b)


# ---------------- Screens ----------------
class LoginScreen(Screen):
    def __init__(self, app_ref, **kwargs):
        super().__init__(**kwargs)
        self.app_ref = app_ref

        root = BoxLayout(orientation="vertical", padding=dp(16), spacing=dp(12))

        # Top bar
        top = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(10))
        self.status_dot = StatusDot(pos_hint={"center_y": 0.5})
        logo = Label(text="[b][color=#ff2d2d]SMART[/color] OSM[/b]",
                     markup=True, font_size=dp(24),
                     halign="left", valign="middle", color=TEXT_COLOR)
        logo.bind(size=logo.setter("text_size"))
        top.add_widget(self.status_dot)
        top.add_widget(logo)
        root.add_widget(top)

        # Card
        card = CardBox(orientation="vertical", padding=dp(14), spacing=dp(10))
        card.add_widget(Label(text="LOGIN", color=MUTED_TEXT, font_size=dp(12),
                              halign="left", size_hint_y=None, height=dp(18),
                              bold=True))
        card.add_widget(Label(text="USERNAME", color=MUTED_TEXT, font_size=dp(11),
                              halign="left", size_hint_y=None, height=dp(16)))
        self.ti_user = TextInput(
            hint_text="เลขบัตรประชาชน / รหัสผู้ใช้", multiline=False,
            background_normal="", background_active="",
            background_color=INPUT_BG, foreground_color=TEXT_COLOR,
            hint_text_color=MUTED_TEXT, cursor_color=ACCENT_RED,
            padding=[dp(10), dp(10)], font_size=dp(14),
            size_hint_y=None, height=dp(42),
        )
        card.add_widget(self.ti_user)

        card.add_widget(Label(text="PASSWORD", color=MUTED_TEXT, font_size=dp(11),
                              halign="left", size_hint_y=None, height=dp(16)))
        self.ti_pass = TextInput(
            hint_text="รหัสผ่าน", password=True, multiline=False,
            background_normal="", background_active="",
            background_color=INPUT_BG, foreground_color=TEXT_COLOR,
            hint_text_color=MUTED_TEXT, cursor_color=ACCENT_RED,
            padding=[dp(10), dp(10)], font_size=dp(14),
            size_hint_y=None, height=dp(42),
        )
        card.add_widget(self.ti_pass)

        rem_row = BoxLayout(size_hint_y=None, height=dp(30), spacing=dp(6))
        self.remember_cb = CheckBox(active=True, size_hint_x=None, width=dp(30),
                                    color=ACCENT_RED)
        rem_lbl = Label(text="Remember me", font_size=dp(13), color=TEXT_COLOR,
                        halign="left", valign="middle")
        rem_lbl.bind(size=rem_lbl.setter("text_size"))
        rem_row.add_widget(self.remember_cb)
        rem_row.add_widget(rem_lbl)
        card.add_widget(rem_row)

        root.add_widget(card)

        # Buttons
        btn_row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        self.btn_save = CyberButton(text="SAVE CRED")
        self.btn_save.bind(on_release=self._on_save)
        self.btn_login = CyberButton(text="LOGIN", bg_color=[0.45, 0.06, 0.06, 1])
        self.btn_login.bind(on_release=self._on_login)
        btn_row.add_widget(self.btn_save)
        btn_row.add_widget(self.btn_login)
        root.add_widget(btn_row)

        # small footer
        self.lbl_msg = Label(text="", color=MUTED_TEXT, font_size=dp(11),
                             halign="center", valign="middle",
                             size_hint_y=None, height=dp(30))
        self.lbl_msg.bind(size=self.lbl_msg.setter("text_size"))
        root.add_widget(self.lbl_msg)

        root.add_widget(BoxLayout())  # spacer
        self.add_widget(root)

        self._load_cred()

    def set_status(self, msg, tone="muted"):
        col = {"ok": GREEN_COLOR, "bad": RED_COLOR, "warn": YELLOW_COLOR}.get(tone, MUTED_TEXT)
        self.lbl_msg.text = msg
        self.lbl_msg.color = col

    def _load_cred(self):
        p = self.app_ref.cred_path
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    d = json.load(f)
                if d.get("remember", True):
                    self.ti_user.text = d.get("username", "")
                    self.ti_pass.text = d.get("password", "")
                    self.remember_cb.active = True
            except Exception:
                pass

    def _on_save(self, _):
        try:
            self.app_ref.save_cred(
                self.ti_user.text.strip(),
                self.ti_pass.text,
                self.remember_cb.active,
            )
            self.set_status("บันทึก cred แล้ว", "ok")
        except Exception as e:
            self.set_status(f"save error: {e}", "bad")

    def _on_login(self, _):
        u = self.ti_user.text.strip()
        p = self.ti_pass.text
        if not u or not p:
            self.set_status("กรอก username และ password ก่อน", "bad")
            return
        if self.remember_cb.active:
            try:
                self.app_ref.save_cred(u, p, True)
            except Exception:
                pass
        self.status_dot.online = False
        self.set_status("กำลัง login...", "warn")
        threading.Thread(target=self._login_worker, args=(u, p), daemon=True).start()

    def _login_worker(self, u, p):
        try:
            resp = requests.post(
                f"{AUTH_BASE}/auth/login/json",
                json={
                    "username": u, "password": p,
                    "client_id": CLIENT_ID, "user_type": "osm",
                    "scope": ["openid", "profile"],
                },
                timeout=20,
            )
            if resp.status_code != 200:
                raise RuntimeError(f"Login HTTP {resp.status_code}: {resp.text[:150]}")
            data = resp.json()
            token = data.get("access_token") or data.get("token")
            if not token:
                raise RuntimeError("No access_token in response")

            me_resp = requests.get(
                f"{AUTH_BASE}/auth/me",
                headers={"Authorization": f"Bearer {token}"},
                timeout=20,
            )
            if me_resp.status_code != 200:
                raise RuntimeError(f"/auth/me HTTP {me_resp.status_code}")
            body = me_resp.json()
            # ✅ FIX: /auth/me returns {"success": true, "data": {...}}
            me = body.get("data") if isinstance(body, dict) and isinstance(body.get("data"), dict) else body

            self.app_ref.set_session(token, me)
            self.status_dot.online = True
            self.set_status(f"ยินดีต้อนรับ {me.get('name', u)}", "ok")

            Clock.schedule_once(lambda dt: self._go_home(), 0.1)
        except Exception as e:
            self.status_dot.online = False
            self.set_status(f"login error: {e}", "bad")

    def _go_home(self):
        self.app_ref.sm.transition = SlideTransition(direction="left")
        self.app_ref.sm.current = "home"
        self.app_ref.home_screen.enter()


class HomeScreen(Screen):
    def __init__(self, app_ref, **kwargs):
        super().__init__(**kwargs)
        self.app_ref = app_ref

        root = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))

        # Header: app title + user name + logout
        hdr = BoxLayout(size_hint_y=None, height=dp(60), spacing=dp(8))
        left = BoxLayout(orientation="vertical")
        title = Label(text="[b][color=#ff2d2d]SMART[/color] OSM[/b]",
                      markup=True, font_size=dp(18),
                      halign="left", valign="middle", color=TEXT_COLOR)
        title.bind(size=title.setter("text_size"))
        self.lbl_user = Label(text="—", color=MUTED_TEXT, font_size=dp(11),
                              halign="left", valign="middle")
        self.lbl_user.bind(size=self.lbl_user.setter("text_size"))
        left.add_widget(title)
        left.add_widget(self.lbl_user)

        self.btn_logout = CyberButton(text="LOGOUT", size_hint_x=None, width=dp(90),
                                      bg_color=[0.30, 0.05, 0.05, 1])
        self.btn_logout.bind(on_release=self._on_logout)

        hdr.add_widget(left)
        hdr.add_widget(self.btn_logout)
        root.add_widget(hdr)

        # Sub-header: week status summary + refresh
        sub = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(8))
        self.lbl_week = Label(text="", color=TEXT_COLOR, font_size=dp(12),
                              halign="left", valign="middle")
        self.lbl_week.bind(size=self.lbl_week.setter("text_size"))
        self.btn_refresh = CyberButton(text="REFRESH", size_hint_x=None,
                                       width=dp(96), bg_color=[0.06, 0.20, 0.10, 1])
        self.btn_refresh.bind(on_release=lambda *a: self.enter())
        sub.add_widget(self.lbl_week)
        sub.add_widget(self.btn_refresh)
        root.add_widget(sub)

        # List of houses
        self.list_card = CardBox(orientation="vertical", padding=dp(6), spacing=dp(6))
        self.scroll = ScrollView(do_scroll_x=False)
        self.list_box = BoxLayout(orientation="vertical", spacing=dp(6),
                                  size_hint_y=None)
        self.list_box.bind(minimum_height=self.list_box.setter("height"))
        self.scroll.add_widget(self.list_box)
        self.list_card.add_widget(self.scroll)
        root.add_widget(self.list_card)

        self.add_widget(root)

    def enter(self):
        me = self.app_ref.me or {}
        name = me.get("name", "-")
        hosp = (me.get("hospital") or {}).get("name_th", "")
        self.lbl_user.text = f"{name} · {hosp}" if hosp else name
        self.list_box.clear_widgets()
        self.lbl_week.text = "กำลังโหลดข้อมูล..."

        threading.Thread(target=self._load_data, daemon=True).start()

    def _load_data(self):
        try:
            token = self.app_ref.token
            if not token:
                raise RuntimeError("no token")

            headers = {
                "accept": "application/json, text/plain, */*",
                "authorization": f"Bearer {token}",
                "accept-encoding": "gzip",
                "user-agent": "okhttp/4.12.0",
            }

            today = datetime.date.today()
            buddhist_year = today.year + 543
            max_day = calendar.monthrange(today.year, today.month)[1]

            # Determine current week (based on today's day)
            # week 1 -> day<=7, week 2 -> 8..14, week 3 -> 15..21, week 4 -> 22..
            if today.day <= 7:
                cur_week = 1
            elif today.day <= 14:
                cur_week = 2
            elif today.day <= 21:
                cur_week = 3
            else:
                cur_week = 4

            # Fetch households (paginated)
            households = []
            skip = 0
            limit = 100
            while True:
                r = requests.get(f"{OSM_BASE}/mosquito-larvae/households",
                                 headers=headers,
                                 params={"skip": skip, "limit": limit,
                                         "_t": int(time.time() * 1000)},
                                 timeout=25)
                if r.status_code != 200:
                    raise RuntimeError(f"households HTTP {r.status_code}")
                payload = r.json()
                items = payload if isinstance(payload, list) else payload.get("items", payload.get("data", []))
                if not items:
                    break
                households.extend(items)
                if len(items) < limit:
                    break
                skip += limit

            # Fetch existing reports (best-effort)
            existing = set()   # (household_id, week, month)
            try:
                r = requests.get(f"{OSM_BASE}/mosquito-larvae/reports",
                                 headers=headers,
                                 params={"limit": 1000, "_t": int(time.time() * 1000)},
                                 timeout=20)
                if r.status_code == 200:
                    payload = r.json()
                    items = payload if isinstance(payload, list) else payload.get("items", payload.get("data", []))
                    for it in items:
                        hid = it.get("household_id")
                        wk = it.get("week_number")
                        mo = it.get("month")
                        if hid and wk and mo:
                            existing.add((hid, int(wk), int(mo)))
            except Exception:
                pass

            def _cb(_dt):
                # sort by house name
                hh_sorted = sorted(households, key=lambda h: (
                    ((h.get("location_data") or {}).get("name") or "").lower()
                ))
                self.list_box.clear_widgets()
                for hh in hh_sorted:
                    hh_id = hh.get("household_id") or hh.get("id")
                    status_map = {}
                    for w in (1, 2, 3, 4):
                        day = min(WEEK_DAYS[w], max_day)
                        rd = datetime.date(today.year, today.month, day)
                        if (hh_id, w, today.month) in existing:
                            status_map[w] = "done"
                        elif rd > today:
                            status_map[w] = "future"
                        else:
                            status_map[w] = "due"
                    self.list_box.add_widget(HouseRow(hh, status_map))

                # summary line
                n_done = sum(1 for h in households
                             if (h.get("household_id") or h.get("id"),
                                 cur_week, today.month) in existing)
                self.lbl_week.text = (
                    f"[b]สัปดาห์ {cur_week}[/b] · ส่งแล้ว {n_done}/{len(households)} หลัง"
                    f"  ·  {today.isoformat()}"
                )

            Clock.schedule_once(_cb, 0)

        except Exception as e:
            def _err(_dt):
                self.lbl_week.text = f"[color=#ff4040]error: {e}[/color]"
            Clock.schedule_once(_err, 0)

    def _on_logout(self, _):
        self.app_ref.logout()
        self.app_ref.sm.transition = SlideTransition(direction="right")
        self.app_ref.sm.current = "login"


# ---------------- App ----------------
class SmartOSMApp(App):
    token = StringProperty("")
    me = None

    def build(self):
        self.title = "Smart OSM Auto Report"
        self.cred_path = os.path.join(self.user_data_dir, "cred.json")

        self.sm = ScreenManager()
        self.login_screen = LoginScreen(self, name="login")
        self.home_screen  = HomeScreen(self, name="home")
        self.sm.add_widget(self.login_screen)
        self.sm.add_widget(self.home_screen)
        self.sm.current = "login"
        return self.sm

    def save_cred(self, user, pw, remember=True):
        os.makedirs(os.path.dirname(self.cred_path), exist_ok=True)
        if remember:
            data = {"username": user, "password": pw, "remember": True}
        else:
            data = {"username": "", "password": "", "remember": False}
        with open(self.cred_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def set_session(self, token, me):
        self.token = token
        self.me = me

    def logout(self):
        self.token = ""
        self.me = None
        self.home_screen.list_box.clear_widgets()


if __name__ == "__main__":
    SmartOSMApp().run()