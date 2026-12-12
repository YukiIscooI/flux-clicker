import math

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFont, QFontMetricsF, QPen
from PySide6.QtWidgets import QHBoxLayout, QScrollArea, QSizePolicy, QVBoxLayout, QWidget

from .. import __version__
from ..config import config_dir
from ..macros import new_macro
from ..names import binding_text, input_label
from .core import (DANGER, DIM, MUTED, PALETTES, TEXT, Anim, T, alpha, clamp, ease_out, font,
                   make_painter, mix, ticker)
from .icons import draw_icon
from .widgets import (BindButton, Card, IconButton, InputMonitor, Label, LiveGraph, NumberBox,
                      PillButton, PowerButton, Segmented, Slider, Stat, TextBox, Toggle, glow,
                      rounded)

W = QFont.Weight
NOPEN = Qt.PenStyle.NoPen

BUTTONS = ["left", "right", "middle"]
CLICK_TYPES = ["single", "double"]
PRESETS = [5, 10, 20, 50, 100, 250]
MODES = ["once", "hold", "toggle"]
MODE_NAMES = {"once": "Once", "hold": "While held", "toggle": "Toggle loop"}
STEP_TYPES = ["tap", "down", "up", "wait"]
STEP_NAMES = {"tap": "Tap", "down": "Hold down", "up": "Release", "wait": "Wait"}
SOURCES = ["mouse:left", "mouse:right", "mouse:middle", "mouse:x1", "mouse:x2"]

SCROLL_STYLE = """
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { width: 8px; background: transparent; margin: 4px 0; }
QScrollBar::handle:vertical { background: rgba(255,255,255,0.14); border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: rgba(255,255,255,0.24); }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: none; }
"""


def scroller(widget):
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setStyleSheet(SCROLL_STYLE)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    area.viewport().setAutoFillBackground(False)
    area.setWidget(widget)
    return area


def hbox(*items, spacing=10, margins=(0, 0, 0, 0)):
    lay = QHBoxLayout()
    lay.setContentsMargins(*margins)
    lay.setSpacing(spacing)
    for it in items:
        if it is None:
            lay.addStretch()
        elif isinstance(it, int):
            lay.addSpacing(it)
        elif isinstance(it, tuple):
            lay.addWidget(it[0], it[1])
        else:
            lay.addWidget(it)
    return lay


def text_block(title, desc):
    box = QVBoxLayout()
    box.setSpacing(1)
    box.addWidget(Label(title, 14, TEXT, W.DemiBold))
    if desc:
        box.addWidget(Label(desc, 12, MUTED, wrap=True))
    return box


class Page(QWidget):
    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl

    def reload(self):
        pass


class ClickerPage(Page):
    def __init__(self, ctl):
        super().__init__(ctl)
        s = ctl.cfg.data["clicker"]
        root = QHBoxLayout(self)
        root.setContentsMargins(26, 4, 26, 24)
        root.setSpacing(22)

        left_w = QWidget()
        left_w.setFixedWidth(330)
        left = QVBoxLayout(left_w)
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(6)
        left.addStretch(1)
        self.power = PowerButton()
        self.power.clicked.connect(ctl.power_pressed)
        left.addWidget(self.power, 0, Qt.AlignmentFlag.AlignHCenter)
        self.state = Label("Ready", 20, TEXT, W.Bold, center=True)
        self.hint = Label("", 12, MUTED, center=True)
        left.addWidget(self.state)
        left.addWidget(self.hint)
        left.addSpacing(14)
        self.s_session = Stat("Session")
        self.s_live = Stat("Live CPS", decimals=1)
        self.s_total = Stat("All time")
        left.addLayout(hbox(self.s_session, self.s_live, self.s_total, spacing=8))
        left.addStretch(2)
        root.addWidget(left_w)

        right = QVBoxLayout()
        right.setSpacing(14)
        speed = Card("Speed", "clicks per second")
        self.cps = Slider(1, 500, s["cps"], log=True, suffix=" cps")
        self.cps_box = NumberBox(0.1, 1000, s["cps"], decimals=1)
        self.presets = Segmented([str(v) for v in PRESETS], self._preset_index(s["cps"]))
        speed.body.addLayout(hbox(self.cps, self.cps_box, spacing=14))
        speed.body.addWidget(self.presets)
        right.addWidget(speed)

        mouse = Card("Mouse")
        self.button = Segmented(["Left", "Right", "Middle"], BUTTONS.index(s["button"]))
        self.ctype = Segmented(["Single", "Double"], CLICK_TYPES.index(s["click_type"]))
        mouse.body.addWidget(Label("Button", 12, MUTED))
        mouse.body.addWidget(self.button)
        mouse.body.addWidget(Label("Click type", 12, MUTED))
        mouse.body.addWidget(self.ctype)
        mouse.body.addStretch()

        feel = Card("Feel")
        self.jitter = Slider(0, 50, s["jitter"], suffix=" %")
        self.hold = Slider(1, 80, s["hold_ms"], suffix=" ms")
        self.limit = NumberBox(0, 1_000_000, s["limit"], width=96)
        feel.body.setSpacing(4)
        feel.body.addWidget(Label("Randomize timing", 12, MUTED))
        feel.body.addWidget(self.jitter)
        feel.body.addWidget(Label("Press duration", 12, MUTED))
        feel.body.addWidget(self.hold)
        feel.body.addSpacing(6)
        self.limit.setToolTip("Stop automatically after this many clicks. 0 keeps going.")
        feel.body.addLayout(hbox(Label("Click limit (0 = off)", 12, MUTED), self.limit))
        right.addLayout(hbox(mouse, feel, spacing=14))

        activity = Card("Activity", "live clicks per second")
        self.graph = LiveGraph()
        activity.body.addWidget(self.graph)
        right.addWidget(activity, 1)
        root.addLayout(right, 1)

        self.cps.valueChanged.connect(lambda v: self._set_cps(v, "slider"))
        self.cps_box.valueChanged.connect(lambda v: self._set_cps(v, "box"))
        self.presets.changed.connect(lambda i: self._set_cps(PRESETS[i], "preset"))
        self.button.changed.connect(lambda i: self._set("button", BUTTONS[i]))
        self.ctype.changed.connect(lambda i: self._set("click_type", CLICK_TYPES[i]))
        self.jitter.valueChanged.connect(lambda v: self._set("jitter", v))
        self.hold.valueChanged.connect(lambda v: self._set("hold_ms", v))
        self.limit.valueChanged.connect(lambda v: self._set("limit", int(v)))
        self.refresh_hint()

    def _preset_index(self, v):
        return PRESETS.index(int(v)) if float(v).is_integer() and int(v) in PRESETS else -1

    def _set(self, key, value):
        self.ctl.cfg.data["clicker"][key] = value
        self.ctl.save_later()

    def _set_cps(self, v, origin):
        v = round(float(v), 1)
        self._set("cps", v)
        if origin != "slider":
            self.cps.setValue(v)
        if origin != "box":
            self.cps_box.setValue(v)
        if origin != "preset":
            self.presets.setIndex(self._preset_index(v))

    def reload(self):
        s = self.ctl.cfg.data["clicker"]
        self._set_cps(s["cps"], "")
        self.button.setIndex(BUTTONS.index(s["button"]))
        self.ctype.setIndex(CLICK_TYPES.index(s["click_type"]))
        self.jitter.setValue(s["jitter"])
        self.hold.setValue(s["hold_ms"])
        self.limit.setValue(s["limit"])
        self.refresh_hint()

    def refresh_hint(self):
        b = self.ctl.cfg.data["bindings"]
        bits = []
        if b.get("toggle"):
            bits.append(f"{binding_text(b['toggle'])} toggles")
        if b.get("hold"):
            bits.append(f"hold {binding_text(b['hold'])} to click")
        if not self.ctl.engine.active:
            self.hint.setText(" · ".join(bits) or "Set a hotkey in the Hotkeys tab")

    def set_active(self, active, source):
        self.power.setActive(active)
        if active:
            names = {"hold": "while held", "toggle": "toggled by hotkey", "button": "started here"}
            self.state.setText("Clicking", animate=True)
            self.hint.setText(names.get(source, ""), animate=True)
        else:
            self.state.setText("Ready", animate=True)
            self.refresh_hint()

    def set_countdown(self, left):
        self.power.setCountdown(left)
        if left > 0:
            self.state.setText("Get ready", animate=self.state.text() != "Get ready")
            self.hint.setText("move your cursor where you want to click")

    def live(self, cps, new, session, total):
        self.power.cps = cps
        self.power.target = float(self.ctl.cfg.data["clicker"]["cps"])
        self.graph.push(cps)
        self.s_live.setValue(cps)
        self.s_session.setValue(session)
        self.s_total.setValue(total)
        if new:
            self.power.spark(min(new, 6))


class BindRow(QWidget):
    def __init__(self, title, desc, button, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 2, 0, 2)
        lay.addLayout(text_block(title, desc), 1)
        lay.addSpacing(16)
        lay.addWidget(button, 0, Qt.AlignmentFlag.AlignVCenter)


class HotkeysPage(Page):
    ACTIONS = [
        ("toggle", "Toggle clicking", "Press once to start, press again to stop."),
        ("hold", "Hold to click", "Clicks only while this is held down. Mouse Forward is a good fit."),
        ("stop", "Emergency stop", "Stops the clicker and every running macro."),
    ]

    def __init__(self, ctl):
        super().__init__(ctl)
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 4, 26, 24)
        root.setSpacing(14)
        card = Card("Clicker hotkeys", "right click a binding to clear it")
        self.buttons = {}
        for key, title, desc in self.ACTIONS:
            btn = BindButton(ctl.cfg.data["bindings"].get(key, ""))
            btn.setMinimumWidth(240)
            btn.requestCapture.connect(lambda b, k=key: ctl.capture(b, lambda v, k=k: self._bound(k, v)))
            btn.cleared.connect(lambda k=key: self._bound(k, ""))
            self.buttons[key] = btn
            card.body.addWidget(BindRow(title, desc, btn))
        root.addWidget(card)

        beh = Card("Trigger behaviour")
        self.block = Toggle(ctl.cfg.data["block_triggers"])
        desc = ("Keeps Mouse Back / Forward / Middle from also doing their normal job "
                "(like browser back) while they are bound here.")
        if ctl.backend_kind == "x11":
            desc += " Not available with the X11 backend."
        beh.body.addWidget(BindRow("Block trigger buttons", desc, self.block))
        self.block.toggled.connect(self._block)
        root.addWidget(beh)

        mon = Card("Input monitor", "live view of what Flux receives")
        self.monitor = InputMonitor()
        mon.body.addWidget(self.monitor)
        root.addWidget(mon)
        root.addStretch()
        ctl.bridge.input_event.connect(
            lambda k, n, pressed: self.monitor.feed(k, n, pressed, input_label(f"{k}:{n}")))

    def _bound(self, key, value):
        self.ctl.cfg.data["bindings"][key] = value
        self.buttons[key].setBinding(value)
        self.ctl.bindings_changed()
        if value:
            title = dict((k, t) for k, t, _ in self.ACTIONS)[key]
            self.ctl.toast(f"{title} set", binding_text(value), "ok")

    def _block(self, on):
        self.ctl.cfg.data["block_triggers"] = on
        self.ctl.bindings_changed()

    def reload(self):
        for key, btn in self.buttons.items():
            btn.setBinding(self.ctl.cfg.data["bindings"].get(key, ""), flash=False)
        self.block.setChecked(self.ctl.cfg.data["block_triggers"])


class MacroList(QWidget):
    selected = Signal(int)
    ROW = 56

    def __init__(self, ctl, parent=None):
        super().__init__(parent)
        self.ctl = ctl
        self.index = 0
        self.sel = Anim(self, 0, 340, QEasingCurve.Type.OutCubic)
        self.hover_i = -1
        self.hover = Anim(self, 0, 160)
        self.t = 0.0
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        ticker().tick.connect(self._tick)
        self.refresh()

    @property
    def macros(self):
        return self.ctl.cfg.data["macros"]

    def refresh(self):
        self.setFixedHeight(max(1, len(self.macros)) * self.ROW + 4)
        self.update()

    def select(self, i, emit=True):
        self.index = i
        self.sel.to(i)
        if emit:
            self.selected.emit(i)

    def _tick(self, dt):
        self.t += dt
        if any(self.ctl.player.is_running(m["id"]) for m in self.macros) and self.isVisible():
            self.update()

    def mouseMoveEvent(self, e):
        i = int(e.position().y() // self.ROW)
        if i != self.hover_i:
            self.hover_i = i
            self.hover.set(0)
            self.hover.to(1)

    def leaveEvent(self, e):
        self.hover_i = -1
        self.update()

    def mousePressEvent(self, e):
        i = int(e.position().y() // self.ROW)
        if 0 <= i < len(self.macros):
            self.select(i)

    def paintEvent(self, e):
        p = make_painter(self)
        w = self.width()
        if not self.macros:
            p.setFont(font(12))
            p.setPen(DIM)
            p.drawText(QRectF(0, 0, w, self.ROW), Qt.AlignmentFlag.AlignCenter, "No macros yet")
            return
        if 0 <= self.hover_i < len(self.macros) and self.hover_i != self.index:
            p.setPen(NOPEN)
            p.setBrush(QColor(255, 255, 255, int(12 * self.hover.value)))
            p.drawRoundedRect(QRectF(2, self.hover_i * self.ROW + 3, w - 4, self.ROW - 6), 8, 8)
        pill = QRectF(2, self.sel.value * self.ROW + 3, w - 4, self.ROW - 6)
        p.setPen(QPen(QColor(255, 255, 255, 22), 1))
        p.setBrush(QColor(255, 255, 255, 14))
        p.drawRoundedRect(pill, 8, 8)
        for i, m in enumerate(self.macros):
            y = i * self.ROW
            running = self.ctl.player.is_running(m["id"])
            active = clamp(1 - abs(i - self.sel.value))
            name = QFontMetricsF(font(13, W.DemiBold)).elidedText(
                m.get("name") or "Untitled", Qt.TextElideMode.ElideRight, w - 60)
            p.setFont(font(13, W.DemiBold))
            p.setPen(mix(MUTED, TEXT, 0.5 + 0.5 * active))
            p.drawText(QPointF(16, y + 25), name)
            p.setFont(font(11))
            p.setPen(MUTED)
            trig = binding_text(m.get("trigger", "")) if m.get("trigger") else "no trigger"
            p.drawText(QPointF(16, y + 42), f"{trig} · {MODE_NAMES.get(m.get('mode'), '')}")
            if running:
                beat = 0.5 + 0.5 * math.sin(self.t * 10)
                c = QPointF(w - 22, y + self.ROW / 2)
                p.setPen(NOPEN)
                p.setBrush(alpha(T.a, 0.3 * beat))
                p.drawEllipse(c, 7, 7)
                p.setBrush(T.a)
                p.drawEllipse(c, 3.5, 3.5)


class StepList(QWidget):
    selected = Signal(int)
    deleted = Signal(int)
    ROW = 40

    def __init__(self, ctl, parent=None):
        super().__init__(parent)
        self.ctl = ctl
        self.steps = []
        self.index = -1
        self.sel = Anim(self, 0, 300, QEasingCurve.Type.OutCubic)
        self.show_sel = Anim(self, 0, 200)
        self.hover_i = -1
        self.births = {}
        self.macro_id = None
        self.playing = -1
        self.play_y = Anim(self, 0, 120)
        self.t = 0.0
        self.setMouseTracking(True)
        ticker().tick.connect(self._tick)

    def setSteps(self, steps, macro_id, fresh=None):
        self.steps = steps
        self.macro_id = macro_id
        if fresh is not None:
            self.births[id(steps[fresh])] = 0.0
        self.setFixedHeight(max(1, len(steps)) * self.ROW + 6)
        if self.index >= len(steps):
            self.select(len(steps) - 1, emit=False)
        self.update()

    def animate_all(self):
        for i, st in enumerate(self.steps[:30]):
            self.births[id(st)] = -i * 0.035

    def select(self, i, emit=True):
        self.index = i
        if i >= 0:
            if self.show_sel.value < 0.05:
                self.sel.set(i)
            else:
                self.sel.to(i)
        self.show_sel.to(1 if i >= 0 else 0)
        if emit:
            self.selected.emit(i)

    def _tick(self, dt):
        self.t += dt
        dirty = False
        for k in list(self.births):
            self.births[k] += dt
            dirty = True
            if self.births[k] > 0.6:
                del self.births[k]
        pos = self.ctl.player.position.get(self.macro_id, -1) if self.macro_id else -1
        if pos != self.playing:
            self.playing = pos
            if pos >= 0:
                self.play_y.to(pos)
        if (dirty or pos >= 0) and self.isVisible():
            self.update()

    def mouseMoveEvent(self, e):
        i = int(e.position().y() // self.ROW)
        if i != self.hover_i:
            self.hover_i = i
            self.update()

    def leaveEvent(self, e):
        self.hover_i = -1
        self.update()

    def mousePressEvent(self, e):
        i = int(e.position().y() // self.ROW)
        if not 0 <= i < len(self.steps):
            return
        if e.position().x() > self.width() - 38:
            self.deleted.emit(i)
        else:
            self.select(i)

    def paintEvent(self, e):
        p = make_painter(self)
        w = self.width()
        if not self.steps:
            p.setFont(font(12))
            p.setPen(DIM)
            p.drawText(QRectF(0, 0, w, self.ROW), Qt.AlignmentFlag.AlignCenter,
                       "Empty. Record something or add steps below.")
            return
        ss = self.show_sel.value
        if ss > 0.01:
            pill = QRectF(2, self.sel.value * self.ROW + 3, w - 4, self.ROW - 6)
            p.setOpacity(ss)
            p.setPen(QPen(QColor(255, 255, 255, 22), 1))
            p.setBrush(QColor(255, 255, 255, 14))
            p.drawRoundedRect(pill, 8, 8)
            p.setOpacity(1)
        if self.playing >= 0:
            bar = QRectF(4, self.play_y.value * self.ROW + 8, 3, self.ROW - 16)
            p.setPen(NOPEN)
            p.setBrush(T.a)
            p.drawRoundedRect(bar, 1.5, 1.5)
        for i, st in enumerate(self.steps):
            age = self.births.get(id(st))
            k = 1.0 if age is None else ease_out(clamp(age / 0.45))
            if k <= 0:
                continue
            y = i * self.ROW
            p.save()
            p.setOpacity(k)
            p.translate(28 * (1 - k), 0)
            if i == self.hover_i and i != self.index:
                p.setPen(NOPEN)
                p.setBrush(QColor(255, 255, 255, 12))
                p.drawRoundedRect(QRectF(2, y + 3, w - 4, self.ROW - 6), 8, 8)
            p.setFont(font(11, W.DemiBold))
            p.setPen(DIM)
            p.drawText(QRectF(10, y, 26, self.ROW), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                       str(i + 1))
            kind = st.get("type")
            inp = st.get("input", "")
            icon = "wait" if kind == "wait" else ("mouse" if inp.startswith("mouse") else "key")
            col = MUTED if kind in ("wait", "up") else TEXT
            chip = QRectF(46, y + 9, 22, 22)
            p.setPen(QPen(QColor(255, 255, 255, 24), 1))
            p.setBrush(QColor(255, 255, 255, 8))
            p.drawRoundedRect(chip, 6, 6)
            draw_icon(p, icon, chip.adjusted(4, 4, -4, -4), col, 1.5)
            p.setFont(font(13, W.DemiBold))
            p.setPen(TEXT)
            p.drawText(QPointF(80, y + 25), STEP_NAMES.get(kind, kind))
            tx = 80 + QFontMetricsF(font(13, W.DemiBold)).horizontalAdvance(STEP_NAMES.get(kind, kind)) + 10
            p.setFont(font(13))
            p.setPen(MUTED)
            detail = f"{int(st.get('ms', 0))} ms" if kind == "wait" else input_label(inp)
            p.drawText(QPointF(tx, y + 25), detail)
            if i == self.hover_i:
                draw_icon(p, "close", QRectF(w - 28, y + 14, 12, 12), DANGER, 1.8)
            p.restore()


class MacrosPage(Page):
    def __init__(self, ctl):
        super().__init__(ctl)
        self.current = None
        root = QHBoxLayout(self)
        root.setContentsMargins(26, 4, 26, 24)
        root.setSpacing(14)

        lst = Card("Macros")
        lst.setFixedWidth(250)
        self.list = MacroList(ctl)
        lst.body.addWidget(scroller(self.list), 1)
        add = PillButton("New macro", "plus", "primary")
        lst.body.addWidget(add)
        root.addWidget(lst)

        right = QVBoxLayout()
        right.setSpacing(14)
        ed = Card("Editor")
        self.name = TextBox()
        self.name.setPlaceholderText("Macro name")
        self.trash = IconButton("trash")
        self.trash.setToolTip("Delete macro")
        ed.body.addLayout(hbox((self.name, 1), self.trash))
        self.trigger = BindButton()
        self.trigger.setFixedWidth(210)
        self.mode = Segmented([MODE_NAMES[m] for m in MODES])
        trig_label = Label("Trigger", 12, MUTED)
        trig_label.setFixedWidth(self.trigger.minimumWidth())
        ed.body.addLayout(hbox(trig_label, (Label("Mode", 12, MUTED), 1)))
        ed.body.addLayout(hbox(self.trigger, (self.mode, 1), spacing=10))
        self.repeat = NumberBox(1, 9999, 1, width=80)
        self.record = PillButton("Record", "record", "danger")
        self.play = PillButton("Play", "play", "primary")
        self.repeat_label = Label("Repeat", 12, MUTED)
        self.repeat_label.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        ed.body.addLayout(hbox(self.repeat_label, self.repeat, None, self.record, self.play))
        right.addWidget(ed)

        steps = Card("Steps")
        self.steps_card = steps
        self.steps = StepList(ctl)
        steps.body.addWidget(scroller(self.steps), 1)
        self.add_click = PillButton("Click", "plus")
        self.add_key = PillButton("Key", "plus")
        self.add_wait = PillButton("Wait", "plus")
        self.up = IconButton("chev_up")
        self.down = IconButton("chev_down")
        steps.body.addLayout(hbox(self.add_click, self.add_key, self.add_wait, None, self.up, self.down))
        self.step_type = Segmented([STEP_NAMES[t] for t in STEP_TYPES])
        self.source = Segmented(["Left", "Right", "Mid", "M4", "M5", "Key"])
        self.key_bind = BindButton()
        self.key_bind.setMinimumWidth(150)
        self.ms = NumberBox(1, 600000, 50, suffix=" ms", width=90)
        self.ms_label = Label("ms", 12, MUTED)
        self.ms_label.setFixedWidth(22)
        self.editor_row = QWidget()
        er = hbox(self.step_type, self.source, self.key_bind, self.ms, self.ms_label, spacing=8)
        self.editor_row.setLayout(er)
        steps.body.addWidget(self.editor_row)
        right.addWidget(steps, 1)
        root.addLayout(right, 1)

        add.clicked.connect(self._new)
        self.list.selected.connect(self._open)
        self.name.textEdited.connect(self._rename)
        self.trash.clicked.connect(self._delete)
        self.trigger.requestCapture.connect(lambda b: ctl.capture(b, self._set_trigger))
        self.trigger.cleared.connect(lambda: self._set_trigger(""))
        self.mode.changed.connect(self._set_mode)
        self.repeat.valueChanged.connect(lambda v: self._edit_macro("repeat", int(v)))
        self.record.clicked.connect(self._record)
        self.play.clicked.connect(self._play)
        self.add_click.clicked.connect(lambda: self._add({"type": "tap", "input": "mouse:left"}))
        self.add_key.clicked.connect(lambda: self._add({"type": "tap", "input": "key:e"}))
        self.add_wait.clicked.connect(lambda: self._add({"type": "wait", "ms": 50}))
        self.up.clicked.connect(lambda: self._move(-1))
        self.down.clicked.connect(lambda: self._move(1))
        self.steps.selected.connect(self._select_step)
        self.steps.deleted.connect(self._delete_step)
        self.step_type.changed.connect(self._set_step_type)
        self.source.changed.connect(self._set_source)
        self.key_bind.requestCapture.connect(lambda b: ctl.capture(b, self._set_key))
        self.ms.valueChanged.connect(self._set_ms)
        ctl.bridge.macro_state.connect(self._macro_state)
        self.reload()

    @property
    def macros(self):
        return self.ctl.cfg.data["macros"]

    def reload(self):
        self.list.refresh()
        self.list.select(0 if self.macros else -1, emit=False)
        self._open(0 if self.macros else -1)

    def _open(self, i):
        self.current = self.macros[i] if 0 <= i < len(self.macros) else None
        m = self.current
        enabled = m is not None
        for w in (self.name, self.trash, self.trigger, self.mode, self.repeat, self.record, self.play,
                  self.add_click, self.add_key, self.add_wait):
            w.setEnabled(enabled)
        if not m:
            self.name.setText("")
            self.steps.setSteps([], None)
            self._select_step(-1)
            return
        self.name.setText(m.get("name", ""))
        self.trigger.setBinding(m.get("trigger", ""), flash=False)
        self.mode.setIndex(MODES.index(m.get("mode", "once")))
        self.repeat.setValue(m.get("repeat", 1))
        self._mode_ui()
        self.steps.select(-1, emit=False)
        self.steps.setSteps(m["steps"], m["id"])
        self.steps.animate_all()
        self._select_step(-1)
        self._play_ui()
        self._title()

    def _title(self):
        if not self.current:
            return
        st = self.current["steps"]
        total = sum(int(s.get("ms", 0)) for s in st if s.get("type") == "wait")
        self.steps_card.subtitle = f"{len(st)} steps · {total} ms of waits"
        self.steps_card.update()

    def _changed(self):
        self.list.refresh()
        self._title()
        self.ctl.save_later()

    def _edit_macro(self, key, value):
        if self.current is not None:
            self.current[key] = value
            self._changed()

    def _new(self):
        m = new_macro(f"Macro {len(self.macros) + 1}")
        self.macros.append(m)
        self.list.refresh()
        self.list.select(len(self.macros) - 1)
        self.ctl.save_later()
        self.ctl.toast("Macro created", "Record it or add steps by hand", "ok")

    def _rename(self, text):
        self._edit_macro("name", text)

    def _delete(self):
        if self.current is None:
            return
        self.ctl.player.stop(self.current["id"])
        idx = self.macros.index(self.current)
        name = self.current.get("name", "")
        del self.macros[idx]
        self.ctl.bindings_changed()
        self.list.refresh()
        self.list.select(min(idx, len(self.macros) - 1))
        if not self.macros:
            self._open(-1)
        self.ctl.toast("Macro deleted", name, "warn")

    def _set_trigger(self, value):
        if self.current is None:
            return
        self.current["trigger"] = value
        self.trigger.setBinding(value)
        self.ctl.bindings_changed()
        self._changed()

    def _set_mode(self, i):
        self._edit_macro("mode", MODES[i])
        self._mode_ui()

    def _mode_ui(self):
        once = self.current is not None and self.current.get("mode") == "once"
        self.repeat.setEnabled(once)
        self.repeat_label.color = MUTED if once else DIM
        self.repeat_label.update()

    def _record(self):
        rec = self.ctl.recorder
        if rec.recording:
            steps = rec.stop()
            self.record.setText("Record")
            self.record.pulsing = False
            if self.current is not None:
                self.current["steps"] = steps
                self.steps.setSteps(steps, self.current["id"])
                self.steps.animate_all()
                self._changed()
            self.ctl.toast("Recording saved", f"{len(steps)} steps captured", "ok")
        else:
            if self.current is None:
                return
            self.ctl.player.stop_all()
            self.ctl.engine.stop()
            rec.start()
            self.record.setText("Stop recording")
            self.record.setIcon("stop")
            self.record.pulsing = True
            self.ctl.toast("Recording", "Your keys and clicks are being captured", "error")
            return
        self.record.setIcon("record")

    def _play(self):
        if self.current is None:
            return
        mid = self.current["id"]
        if self.ctl.player.is_running(mid) or self.ctl.countdown_target == mid:
            self.ctl.cancel_countdown()
            self.ctl.player.stop(mid)
            self._play_ui()
            return
        macro = self.current
        self.ctl.start_countdown(mid, lambda: self.ctl.player.play(macro, loop=macro.get("mode") != "once"),
                                 self._countdown)

    def _countdown(self, left):
        if left > 0:
            self.play.setText(f"Starting in {math.ceil(left)}")
            self.play.setIcon("wait")
        else:
            self._play_ui()

    def _macro_state(self, mid, running):
        self.list.update()
        if self.current and self.current["id"] == mid:
            self._play_ui()
            if running:
                self.play.disarm()

    def _play_ui(self):
        running = self.current is not None and self.ctl.player.is_running(self.current["id"])
        self.play.setText("Stop" if running else "Play")
        self.play.setIcon("stop" if running else "play")

    # steps
    def _step(self):
        i = self.steps.index
        if self.current is None or not 0 <= i < len(self.current["steps"]):
            return None
        return self.current["steps"][i]

    def _add(self, step):
        if self.current is None:
            return
        st = self.current["steps"]
        at = self.steps.index + 1 if self.steps.index >= 0 else len(st)
        st.insert(at, step)
        self.steps.setSteps(st, self.current["id"], fresh=at)
        self.steps.select(at)
        self._changed()

    def _delete_step(self, i):
        st = self.current["steps"]
        del st[i]
        self.steps.setSteps(st, self.current["id"])
        if self.steps.index >= len(st):
            self.steps.select(len(st) - 1)
        else:
            self._select_step(self.steps.index)
        self._changed()

    def _move(self, d):
        i = self.steps.index
        st = self.current["steps"] if self.current else []
        j = i + d
        if 0 <= i < len(st) and 0 <= j < len(st):
            st[i], st[j] = st[j], st[i]
            self.steps.setSteps(st, self.current["id"])
            self.steps.select(j)
            self._changed()

    def _select_step(self, i):
        step = self._step()
        self.editor_row.setVisible(step is not None)
        self.up.setEnabled(step is not None)
        self.down.setEnabled(step is not None)
        if step is None:
            return
        kind = step.get("type")
        self.step_type.setIndex(STEP_TYPES.index(kind))
        wait = kind == "wait"
        self.source.setVisible(not wait)
        self.ms.setVisible(wait)
        self.ms_label.setVisible(wait)
        inp = step.get("input", "mouse:left")
        is_key = inp.startswith("key:")
        self.key_bind.setVisible(not wait and is_key)
        if wait:
            self.ms.setValue(step.get("ms", 50))
        else:
            self.source.setIndex(5 if is_key else SOURCES.index(inp) if inp in SOURCES else 0)
            if is_key:
                self.key_bind.setBinding(inp, flash=False)

    def _refresh_steps(self):
        self.steps.update()
        self._select_step(self.steps.index)
        self._changed()

    def _set_step_type(self, i):
        step = self._step()
        if step is None:
            return
        step["type"] = STEP_TYPES[i]
        if step["type"] == "wait":
            step.setdefault("ms", 50)
        else:
            step.setdefault("input", "mouse:left")
        self._refresh_steps()

    def _set_source(self, i):
        step = self._step()
        if step is None:
            return
        if i < 5:
            step["input"] = SOURCES[i]
        elif not step.get("input", "").startswith("key:"):
            step["input"] = "key:e"
        self._refresh_steps()

    def _set_key(self, value):
        step = self._step()
        if step is None or not value:
            return
        # modifiers are not stored on steps, only the key itself
        step["input"] = value[value.find("key:"):] if "key:" in value else value
        self.key_bind.setBinding(step["input"])
        self._refresh_steps()

    def _set_ms(self, v):
        step = self._step()
        if step is not None:
            step["ms"] = int(v)
            self.steps.update()
            self._changed()


class Swatches(QWidget):
    picked = Signal(str)

    def __init__(self, current, parent=None):
        super().__init__(parent)
        self.names = list(PALETTES)
        self.index = self.names.index(current) if current in self.names else 0
        self.sel = Anim(self, self.index, 380, QEasingCurve.Type.OutCubic)
        self.hovers = [Anim(self, 0, 200) for _ in self.names]
        self.hover_i = -1
        self.setFixedHeight(84)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def _x(self, i):
        return 30 + i * 64

    def _hit(self, pos):
        i = int((pos.x() - 4) // 64)
        return i if 0 <= i < len(self.names) else -1

    def mouseMoveEvent(self, e):
        i = self._hit(e.position())
        if i != self.hover_i:
            if self.hover_i >= 0:
                self.hovers[self.hover_i].to(0)
            if i >= 0:
                self.hovers[i].to(1)
            self.hover_i = i

    def leaveEvent(self, e):
        for h in self.hovers:
            h.to(0)
        self.hover_i = -1

    def mousePressEvent(self, e):
        i = self._hit(e.position())
        if i >= 0 and i != self.index:
            self.index = i
            self.sel.to(i)
            self.picked.emit(self.names[i])

    def setCurrent(self, name):
        if name in self.names:
            self.index = self.names.index(name)
            self.sel.to(self.index)

    def paintEvent(self, e):
        p = make_painter(self)
        from PySide6.QtGui import QLinearGradient
        cy = 30
        for i, name in enumerate(self.names):
            a, b = (QColor(c) for c in PALETTES[name])
            h = self.hovers[i].value
            rad = 15 + 2 * h
            c = QPointF(self._x(i), cy)
            p.setPen(QPen(QColor(0, 0, 0, 80), 1))
            p.setBrush(a)
            p.drawEllipse(c, rad, rad)
            near = clamp(1 - abs(i - self.sel.value))
            p.setFont(font(11, W.DemiBold if near > 0.5 else W.Normal))
            p.setPen(mix(MUTED, TEXT, max(near, h)))
            p.drawText(QRectF(c.x() - 32, cy + 26, 64, 18), Qt.AlignmentFlag.AlignCenter, name)
        sx = self._x(0) + (self._x(1) - self._x(0)) * self.sel.value
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 200), 1.5))
        p.drawEllipse(QPointF(sx, cy), 21, 21)


class SettingsPage(Page):
    def __init__(self, ctl):
        super().__init__(ctl)
        d = ctl.cfg.data
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 4, 26, 24)
        root.setSpacing(14)

        accent = Card("Accent colour")
        self.swatches = Swatches(d["accent"])
        self.swatches.picked.connect(self._accent)
        accent.body.addWidget(self.swatches)
        root.addWidget(accent)

        ui = Card("Interface")
        self.reduced = Toggle(d["reduced_motion"])
        self.hud = Toggle(d["hud"])
        self.top = Toggle(d["always_on_top"])
        ui.body.addWidget(BindRow("Reduced motion", "Quicker, shorter animations.",
                                  self.reduced))
        ui.body.addWidget(BindRow("Floating status pill",
                                  "A small always on top pill while the clicker runs.", self.hud))
        ui.body.addWidget(BindRow("Keep window on top", "Stay above games and other windows.", self.top))
        self.reduced.toggled.connect(self._reduced)
        self.hud.toggled.connect(lambda v: self._flag("hud", v))
        self.top.toggled.connect(self._top)
        root.addWidget(ui)

        row = QHBoxLayout()
        row.setSpacing(14)
        inp = Card("Input backend")
        inp.body.addWidget(Label(ctl.backend.name, 15, TEXT, W.DemiBold))
        note = ctl.backend_note or "Everything is working. Clicks and hotkeys work in every app."
        inp.body.addWidget(Label(note, 12, MUTED, wrap=True))
        inp.body.addStretch()
        row.addWidget(inp, 1)

        about = Card("About")
        about.body.addWidget(Label(f"Flux {__version__}", 15, TEXT, W.DemiBold))
        about.body.addWidget(Label(f"Settings live in {config_dir()}", 12, MUTED, wrap=True))
        open_btn = PillButton("Open folder", "folder")
        reset_btn = PillButton("Reset", "reset")
        open_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(config_dir()))))
        reset_btn.clicked.connect(ctl.reset)
        about.body.addLayout(hbox(open_btn, reset_btn, None))
        row.addWidget(about, 1)
        root.addLayout(row)
        root.addStretch()

    def _flag(self, key, value):
        self.ctl.cfg.data[key] = value
        self.ctl.save_later()

    def _accent(self, name):
        T.set_palette(name)
        self._flag("accent", name)
        self.ctl.toast("Accent updated", name, "")

    def _reduced(self, on):
        self._flag("reduced_motion", on)
        self.ctl.apply_motion()

    def _top(self, on):
        self._flag("always_on_top", on)
        self.ctl.apply_on_top()

    def reload(self):
        d = self.ctl.cfg.data
        self.swatches.setCurrent(d["accent"])
        self.reduced.setChecked(d["reduced_motion"])
        self.hud.setChecked(d["hud"])
        self.top.setChecked(d["always_on_top"])
