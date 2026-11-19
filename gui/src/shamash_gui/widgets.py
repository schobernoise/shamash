import html
import math
import textwrap
import time

from PySide6.QtCore import QPoint, QPointF, QRect, QSize, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QIcon, QKeyEvent, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

import shamash as sh

from shamash_gui import info, pipeline


LOG_LINES = 1000
STRIP_MARKS = {pipeline.BUILT: "✓", pipeline.STALE: "~", pipeline.READY: "·", pipeline.BLOCKED: "!", pipeline.OFF: "-"}
FKEY_COLUMNS = 5
WORD_COLUMNS = 4
WORD_SHORT = 14
WORD_WRAP = 46
WORD_SPACING = 2
DIAL_SIZE = 48
DIAL_PAD = 3
STEP_GAP = 2
FADER_HEIGHT = 110
FADER_KNOB = 4
TILE_PAD = 4
TILE_SPACING = 2
TILE_COLUMNS = 3
COMPOSITION_HEIGHT = 24
COMPOSITION_GRIP = 6
FKEY_ICON = 16
FKEY_SPACING = 2
FKEY_DOT = 8
FKEY_DOT_INSET = 4
GAUGE_HEIGHT = 16
GAUGE_BAR_INSET = 4
GAUGE_TEXT_GAP = 6
GAUGE_MARKER_WIDTH = 3
GAUGE_BAND_INSET = 2
SYSTEM_HEIGHT = 70
SYSTEM_PAD = 6
SYSTEM_STAR = 8
SYSTEM_PLANET = 4
SYSTEM_MARGIN = 2.0
SYSTEM_ZONE_COLOUR = "#3a3310"
MOON_MARGIN = 1.3
MOON_DOT = 4
SKY_GROUND = 14
SKY_LARGEST = 40
SKY_SMALLEST = 2
SUN_FROM_EARTH = 0.53
CYCLE_PAD = 4
CYCLE_LABEL = 150
CYCLE_RATIO = 44
CYCLE_DENSEST = 4
PAD_HEIGHT = 150
PAD_INSET = 2
PAD_DOT = 2
GAUGE_COLOUR = "#f2c318"
GAUGE_DIM_COLOUR = "#8a7414"
ALERT_STYLE = "background-color:#f2c318;color:#000000"
DISABLED_COLOUR = "#5c5220"
ICON_PIXEL_RATIO = 2.0
CHOOSER_CHARACTERS = 8


class LogView(QPlainTextEdit):
    def __init__(self):
        super().__init__(readOnly=True, objectName="log", maximumBlockCount=LOG_LINES)

    def add(self, level: str, message: str) -> None:
        text = html.escape("{} {}".format(time.strftime("%H:%M:%S"), message))
        if level in ("ERROR", "CRITICAL"):
            self.appendHtml('<span style="{}">{}</span>'.format(ALERT_STYLE, text))
        else:
            self.appendHtml(("! " if level == "WARNING" else "") + text)
        self.verticalScrollBar().setValue(self.verticalScrollBar().maximum())


def scrolled(content: QWidget) -> QScrollArea:
    scroll = QScrollArea(
        widgetResizable=True,
        frameShape=QScrollArea.Shape.NoFrame,
        horizontalScrollBarPolicy=Qt.ScrollBarPolicy.ScrollBarAlwaysOff,
        verticalScrollBarPolicy=Qt.ScrollBarPolicy.ScrollBarAlwaysOn,
    )
    content.setSizePolicy(QSizePolicy.Policy.Ignored, content.sizePolicy().verticalPolicy())
    scroll.setWidget(content)
    return scroll


def tinted(pixmap: QPixmap, colour: str) -> QPixmap:
    tinted = QPixmap(pixmap)
    painter = QPainter(tinted)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    painter.fillRect(tinted.rect(), QColor(colour))
    painter.end()
    return tinted


def tinted_icon(path, size: int, colour: str | None = None) -> QIcon:
    normal = QIcon(str(path)).pixmap(QSize(size, size), ICON_PIXEL_RATIO)
    normal = tinted(normal, colour) if colour else normal
    icon = QIcon()
    icon.addPixmap(normal, QIcon.Mode.Normal)
    icon.addPixmap(tinted(normal, DISABLED_COLOUR), QIcon.Mode.Disabled)
    return icon


def breakable(path) -> str:
    return str(path).replace("\\", "\\\u200b").replace("/", "/\u200b")


def set_state(widget: QWidget, state: str) -> None:
    widget.setProperty("state", state)
    widget.style().unpolish(widget)
    widget.style().polish(widget)


class ConfirmButton(QPushButton):
    def __init__(self, text: str, action, consequences, **kwargs):
        super().__init__(text, **kwargs)
        self.action = action
        self.consequences = consequences
        self.warning = QLabel(wordWrap=True, objectName="caveat", visible=False)
        self.clicked.connect(self.press)

    @property
    def armed(self) -> bool:
        return self.property("state") == "armed"

    def press(self) -> None:
        if self.armed:
            self.disarm()
            self.action()
            return
        lines = [line for line in self.consequences() if line]
        if not lines:
            self.action()
            return
        self.warning.setText("\n".join(lines + ["press again to go on"]))
        self.warning.show()
        set_state(self, "armed")

    def disarm(self) -> None:
        self.warning.hide()
        set_state(self, "")

    def focusOutEvent(self, event) -> None:
        self.disarm()
        super().focusOutEvent(event)


class Gauge(QWidget):
    def __init__(self, low: float, high: float, scale: str, plausible: bool, band: tuple | None = None, edit: QLineEdit | None = None, whole: bool = False, bare: bool = False):
        super().__init__(objectName="gauge")
        self.bare = bare
        self.low, self.high, self.scale, self.plausible, self.band = low, high, scale, plausible, band
        self.edit, self.whole = edit, whole
        self.values = ()
        self.setFixedHeight(GAUGE_HEIGHT)
        if edit is not None:
            self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            self.setCursor(Qt.CursorShape.SizeHorCursor)

    def set_value(self, value: float | None) -> None:
        self.set_values(() if value is None else (value,))

    def set_values(self, values: tuple) -> None:
        self.values = values
        notes = ["outside the plausible range {:.3g} to {:.3g}".format(self.low, self.high)] if self.outside else []
        self.setProperty("note", notes[0] if notes else None)
        if self.band:
            notes.append("band: {} ({:.4g} to {:.4g})".format(self.band[2], self.band[0], self.band[1]))
        self.setToolTip("\n".join(notes))
        self.update()

    @property
    def value(self) -> float | None:
        return self.values[0] if self.values else None

    @property
    def outside(self) -> bool:
        return self.plausible and any(not self.low <= value <= self.high for value in self.values)

    def position(self, value: float) -> float:
        low, high = self.low, self.high
        if self.scale == "log":
            if value <= 0:
                return 0.0
            low, high, value = math.log10(low), math.log10(high), math.log10(value)
        return min(max((value - low) / (high - low), 0.0), 1.0)

    def value_at(self, share: float) -> float:
        share = min(max(share, 0.0), 1.0)
        if self.scale == "log":
            return self.low * (self.high / self.low) ** share
        return self.low + (self.high - self.low) * share

    def ends(self) -> tuple:
        return ("", "") if self.bare else ("{:.3g}".format(self.low), "{:.3g}".format(self.high))

    def bar(self) -> QRect:
        metrics, (low_text, high_text) = self.fontMetrics(), self.ends()
        gap = 0 if self.bare else GAUGE_TEXT_GAP
        return self.rect().adjusted(
            metrics.horizontalAdvance(low_text) + gap, GAUGE_BAR_INSET, -metrics.horizontalAdvance(high_text) - gap, -GAUGE_BAR_INSET
        )

    def share(self) -> float:
        return self.position(self.value) if self.value is not None else 0.0

    def set_share(self, share: float) -> None:
        value = self.value_at(share)
        text = str(round(value)) if self.whole else "{:g}".format(float("{:.3g}".format(value)))
        self.edit.setText(text)
        self.edit.textEdited.emit(text)

    def mousePressEvent(self, event) -> None:
        if self.edit is None:
            return super().mousePressEvent(event)
        self.dragged(event)

    def mouseMoveEvent(self, event) -> None:
        if self.edit is None or not event.buttons() & Qt.MouseButton.LeftButton:
            return super().mouseMoveEvent(event)
        self.dragged(event)

    def dragged(self, event) -> None:
        bar = self.bar()
        self.set_share((event.position().x() - bar.left()) / max(bar.width(), 1))

    def keyPressEvent(self, event) -> None:
        step = 0.1 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else 0.01
        moves = {
            Qt.Key.Key_Left: self.share() - step,
            Qt.Key.Key_Right: self.share() + step,
            Qt.Key.Key_Home: 0.0,
            Qt.Key.Key_End: 1.0,
        }
        if self.edit is None or event.key() not in moves:
            return super().keyPressEvent(event)
        self.set_share(moves[event.key()])

    def focusInEvent(self, event) -> None:
        self.update()
        super().focusInEvent(event)

    def focusOutEvent(self, event) -> None:
        self.update()
        super().focusOutEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        bright, dim, black = QColor(GAUGE_COLOUR), QColor(GAUGE_DIM_COLOUR), QColor("#000000")
        low_text, high_text = self.ends()
        bar = self.bar()
        painter.setPen(dim)
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, low_text)
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, high_text)
        painter.setPen(QPen(bright if self.plausible or self.hasFocus() else dim, 2 if self.hasFocus() else 1))
        painter.setBrush(bright if self.outside else Qt.BrushStyle.NoBrush)
        painter.drawRect(bar.adjusted(0, 0, -1, -1))
        if self.band:
            left, right = (bar.left() + round(self.position(end) * bar.width()) for end in self.band[:2])
            painter.fillRect(left, bar.top() + GAUGE_BAND_INSET, max(right - left, 1), bar.height() - 2 * GAUGE_BAND_INSET, dim)
        for value in self.values:
            x = bar.left() + round(self.position(value) * (bar.width() - GAUGE_MARKER_WIDTH))
            if self.outside:
                painter.fillRect(x - 1, self.rect().top(), GAUGE_MARKER_WIDTH + 2, self.height(), bright)
            painter.fillRect(x, self.rect().top(), GAUGE_MARKER_WIDTH, self.height(), black if self.outside else bright)
        painter.end()


class SystemStrip(QWidget):
    def __init__(self):
        super().__init__(objectName="system")
        self.system, self.selected = None, None
        self.setFixedHeight(SYSTEM_HEIGHT)

    def show_system(self, system: dict | None, selected: str | None) -> None:
        self.system, self.selected = system, selected
        self.update()

    def span(self) -> tuple:
        distances = [planet[1] for planet in self.system["planets"]] + list(self.system["zone"])
        return math.log10(min(distances) / SYSTEM_MARGIN), math.log10(max(distances) * SYSTEM_MARGIN)

    def x_of(self, distance: float, left: int, width: int) -> int:
        low, high = self.span()
        return left + round((math.log10(distance) - low) / (high - low) * width)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        bright, dim, black = QColor(GAUGE_COLOUR), QColor(GAUGE_DIM_COLOUR), QColor("#000000")
        painter.setPen(dim)
        painter.drawRect(self.rect().adjusted(0, 0, -1, -1))
        if self.system is None:
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "no star yet: add one in the Object Manager")
            painter.end()
            return
        middle = self.height() // 2
        star = QRect(SYSTEM_PAD, middle - SYSTEM_STAR, 2 * SYSTEM_STAR, 2 * SYSTEM_STAR)
        painter.setPen(bright)
        painter.setBrush(black if self.selected == self.system["star"] else bright)
        painter.drawEllipse(star)
        left = star.right() + SYSTEM_PAD
        width = self.width() - left - SYSTEM_PAD
        inner, outer = (self.x_of(d, left, width) for d in self.system["zone"])
        painter.fillRect(inner, SYSTEM_PAD, max(outer - inner, 1), self.height() - 2 * SYSTEM_PAD, QColor(SYSTEM_ZONE_COLOUR))
        painter.setPen(dim)
        painter.drawText(QRect(inner, 0, max(outer - inner, 1), SYSTEM_PAD + 12), Qt.AlignmentFlag.AlignCenter, "HZ")
        if not self.system["planets"]:
            painter.drawText(QRect(left, middle, width, middle), Qt.AlignmentFlag.AlignCenter, "no planet yet")
        for planet_id, distance, radius, companions in self.system["planets"]:
            x = self.x_of(distance, left, width)
            size = min(max(round(SYSTEM_PLANET + 2 * math.log10(max(radius, 1e-3))), 2), SYSTEM_STAR)
            chosen = self.selected == planet_id or self.selected in companions
            painter.setPen(bright)
            painter.setBrush(black if chosen else bright)
            painter.drawEllipse(QRect(x - size, middle - size, 2 * size, 2 * size))
            for index, _ in enumerate(companions[1:]):
                painter.fillRect(x - size + 3 * index, middle + size + 3, 2, 4, bright)
            if chosen:
                painter.drawText(QRect(x - 60, middle - size - 16, 120, 14), Qt.AlignmentFlag.AlignCenter, planet_id)
        low, high = self.span()
        painter.setPen(dim)
        painter.drawText(QRect(left, self.height() - 14, width, 12), Qt.AlignmentFlag.AlignLeft, "{:.2g} AU".format(10 ** low))
        painter.drawText(QRect(left, self.height() - 14, width, 12), Qt.AlignmentFlag.AlignRight, "{:.2g} AU".format(10 ** high))
        painter.end()


class MoonStrip(QWidget):
    def __init__(self):
        super().__init__(objectName="system")
        self.moons, self.selected = None, None
        self.setFixedHeight(SYSTEM_HEIGHT)

    def show_moons(self, moons: dict | None, selected: str | None) -> None:
        self.moons, self.selected = moons, selected
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        bright, dim, black = QColor(GAUGE_COLOUR), QColor(GAUGE_DIM_COLOUR), QColor("#000000")
        painter.setPen(dim)
        painter.drawRect(self.rect().adjusted(0, 0, -1, -1))
        if self.moons is None:
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "no moons yet")
            painter.end()
            return
        middle = self.height() // 2
        planet = QRect(SYSTEM_PAD, middle - SYSTEM_STAR, 2 * SYSTEM_STAR, 2 * SYSTEM_STAR)
        left = planet.right() + SYSTEM_PAD
        width = self.width() - left - SYSTEM_PAD
        high = math.log10(max([self.moons["outer"]] + [row[4] for row in self.moons["moons"]]) * MOON_MARGIN)

        def x_of(radii: float) -> int:
            return left + round(math.log10(max(radii, 1.0)) / high * width)

        inner, outer = x_of(self.moons["inner"]), x_of(self.moons["outer"])
        painter.fillRect(inner, SYSTEM_PAD, max(outer - inner, 1), self.height() - 2 * SYSTEM_PAD, QColor(SYSTEM_ZONE_COLOUR))
        painter.drawText(QRect(left, 0, max(inner - left, 1), SYSTEM_PAD + 12), Qt.AlignmentFlag.AlignCenter, "Roche")
        painter.drawText(QRect(inner, 0, max(outer - inner, 1), SYSTEM_PAD + 12), Qt.AlignmentFlag.AlignCenter, "stable")
        painter.setPen(bright)
        painter.setBrush(black if self.selected == self.moons["planet"] else bright)
        painter.drawEllipse(planet)
        for moon_id, orbit_id, periapsis, semi_major, apoapsis, stable in self.moons["moons"]:
            chosen = self.selected in (moon_id, orbit_id)
            painter.setPen(bright)
            painter.drawLine(x_of(periapsis), middle, x_of(apoapsis), middle)
            painter.setBrush(black if chosen or not stable else bright)
            x = x_of(semi_major)
            painter.drawEllipse(QRect(x - MOON_DOT, middle - MOON_DOT, 2 * MOON_DOT, 2 * MOON_DOT))
            if chosen:
                painter.drawText(QRect(x - 60, middle - MOON_DOT - 16, 120, 14), Qt.AlignmentFlag.AlignCenter, moon_id)
        painter.setPen(dim)
        painter.drawText(QRect(left, self.height() - 14, width, 12), Qt.AlignmentFlag.AlignLeft, "1")
        painter.drawText(QRect(left, self.height() - 14, width, 12), Qt.AlignmentFlag.AlignHCenter, "planet radii")
        painter.drawText(QRect(left, self.height() - 14, width - 2, 12), Qt.AlignmentFlag.AlignRight, "{:.3g}".format(10 ** high))
        painter.end()


class SkyStrip(QWidget):
    def __init__(self):
        super().__init__(objectName="system")
        self.sky = None
        self.setFixedHeight(SYSTEM_HEIGHT)

    def show_sky(self, sky: dict | None) -> None:
        self.sky = sky
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        dim = QColor(GAUGE_DIM_COLOUR)
        if self.sky is None:
            painter.setPen(dim)
            painter.drawRect(self.rect().adjusted(0, 0, -1, -1))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "no sky yet")
            painter.end()
            return
        painter.fillRect(self.rect(), QColor(self.sky["sky"] or "#000000"))
        text = QColor("#000000") if self.sky["sky"] else dim
        ground = self.height() - SKY_GROUND
        painter.setPen(dim)
        painter.drawLine(0, ground, self.width(), ground)
        star_id, star_size, star_colour = self.sky["star"]
        bodies = [(star_id, star_size, star_colour)] + self.sky["moons"]
        scale = SKY_LARGEST / max([size for _, size, _ in bodies] + [SUN_FROM_EARTH])
        slot = self.width() / (len(bodies) + 1)
        middle = ground // 2 + 2
        for index, (name, size, colour) in enumerate(bodies):
            centre = round(slot * (index + 0.5))
            radius = max(round(size * scale / 2), SKY_SMALLEST)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(colour))
            painter.drawEllipse(QRect(centre - radius, middle - radius, 2 * radius, 2 * radius))
            painter.setPen(text)
            painter.drawText(QRect(centre - slot // 2, ground, round(slot), SKY_GROUND), Qt.AlignmentFlag.AlignCenter, "{} {:.2f}°".format(name, size))
        centre, radius = round(slot * (len(bodies) + 0.5)), round(SUN_FROM_EARTH * scale / 2)
        painter.setPen(QPen(text, 1, Qt.PenStyle.DashLine))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QRect(centre - radius, middle - radius, 2 * radius, 2 * radius))
        painter.drawText(QRect(centre - slot // 2, ground, round(slot), SKY_GROUND), Qt.AlignmentFlag.AlignCenter, "Sun from Earth")
        painter.end()


class CycleStrip(QWidget):
    def __init__(self):
        super().__init__(objectName="system")
        self.cycles = None
        self.setFixedHeight(SYSTEM_HEIGHT)

    def show_cycles(self, cycles: dict | None) -> None:
        self.cycles = cycles
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        bright, dim = QColor(GAUGE_COLOUR), QColor(GAUGE_DIM_COLOUR)
        painter.setPen(dim)
        painter.drawRect(self.rect().adjusted(0, 0, -1, -1))
        if self.cycles is None:
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "no cycles yet: a planet needs a rotation and an orbit")
            painter.end()
            return
        channels = self.cycles["channels"]
        row = (self.height() - 2 * CYCLE_PAD) / len(channels)
        left, right = CYCLE_PAD + CYCLE_LABEL, self.width() - CYCLE_PAD - CYCLE_RATIO
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        for index, (label, _, period, per_window) in enumerate(channels):
            top = CYCLE_PAD + index * row
            middle, amplitude = top + row / 2, max(row / 2 - 2, 1)
            framed = QRect(CYCLE_PAD, round(top), CYCLE_LABEL, round(row))
            colour = bright if label == self.cycles["window"] else dim
            painter.setPen(colour)
            painter.drawText(framed, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, "{} {}".format(label, period))
            painter.drawText(QRect(right, round(top), CYCLE_RATIO, round(row)), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, "x{:.3g}".format(per_window))
            if (right - left) / per_window < CYCLE_DENSEST:
                painter.fillRect(QRect(left, round(middle - amplitude), right - left, round(2 * amplitude)), QBrush(colour, Qt.BrushStyle.Dense4Pattern))
                continue
            points = [
                QPointF(x, middle - amplitude * math.sin(2 * math.pi * per_window * (x - left) / (right - left)))
                for x in range(left, right + 1)
            ]
            painter.drawPolyline(points)
        painter.end()


def axis_share(value: float, low: float, high: float, scale: str) -> float:
    if scale == "log":
        if value <= 0:
            return 0.0
        low, high, value = math.log10(low), math.log10(high), math.log10(value)
    return (value - low) / (high - low)


def axis_value(share: float, low: float, high: float, scale: str) -> float:
    share = min(max(share, 0.0), 1.0)
    return low * (high / low) ** share if scale == "log" else low + (high - low) * share


class XYPad(QWidget):
    def __init__(self):
        super().__init__(objectName="pad")
        self.axes, self.marks = {}, {"references": [], "lines": []}
        self.setFixedHeight(PAD_HEIGHT)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.CrossCursor)

    def set_axis(self, axis: str, edit: QLineEdit, span: tuple) -> None:
        self.axes[axis] = (edit, span)
        edit.textChanged.connect(lambda _: self.update())
        self.update()

    def set_marks(self, marks: dict) -> None:
        self.marks = marks
        self.update()

    def area(self) -> QRect:
        return self.rect().adjusted(PAD_INSET, PAD_INSET, -PAD_INSET, -PAD_INSET)

    def point(self, x: float, y: float) -> QPointF:
        area, (_, xs), (_, ys) = self.area(), self.axes["x"], self.axes["y"]
        sx, sy = axis_share(x, xs[0], xs[1], xs[2]), axis_share(y, ys[0], ys[1], ys[2])
        return QPointF(area.left() + sx * area.width(), area.bottom() - sy * area.height())

    def current(self) -> tuple | None:
        try:
            return tuple(float(self.axes[axis][0].text()) for axis in ("x", "y"))
        except ValueError:
            return None

    def set_shares(self, sx: float, sy: float) -> None:
        for axis, share in (("x", sx), ("y", sy)):
            edit, span = self.axes[axis]
            text = "{:g}".format(float("{:.3g}".format(axis_value(share, span[0], span[1], span[2]))))
            edit.setText(text)
            edit.textEdited.emit(text)

    def shares(self) -> tuple:
        value = self.current()
        if value is None:
            return 0.5, 0.5
        (_, xs), (_, ys) = self.axes["x"], self.axes["y"]
        return axis_share(value[0], xs[0], xs[1], xs[2]), axis_share(value[1], ys[0], ys[1], ys[2])

    def mousePressEvent(self, event) -> None:
        self.dragged(event)

    def mouseMoveEvent(self, event) -> None:
        if event.buttons() & Qt.MouseButton.LeftButton:
            self.dragged(event)

    def dragged(self, event) -> None:
        if len(self.axes) < 2:
            return
        area = self.area()
        self.set_shares(
            (event.position().x() - area.left()) / max(area.width(), 1),
            (area.bottom() - event.position().y()) / max(area.height(), 1),
        )

    def keyPressEvent(self, event) -> None:
        step = 0.1 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else 0.01
        moves = {Qt.Key.Key_Left: (-step, 0), Qt.Key.Key_Right: (step, 0), Qt.Key.Key_Up: (0, step), Qt.Key.Key_Down: (0, -step)}
        if len(self.axes) < 2 or event.key() not in moves:
            return super().keyPressEvent(event)
        sx, sy = self.shares()
        dx, dy = moves[event.key()]
        self.set_shares(sx + dx, sy + dy)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        bright, dim = QColor(GAUGE_COLOUR), QColor(GAUGE_DIM_COLOUR)
        area = self.area()
        value = self.current()
        outside = value is not None and len(self.axes) == 2 and any(not 0.0 <= share <= 1.0 for share in self.shares())
        painter.setPen(QPen(bright if self.hasFocus() or outside else dim, 3 if outside else 2 if self.hasFocus() else 1))
        painter.drawRect(area)
        if len(self.axes) < 2:
            painter.end()
            return
        painter.setClipRect(area)
        metrics, taken = painter.fontMetrics(), []

        def label(text: str, at: QPointF, right_aligned: bool = False) -> bool:
            box = metrics.boundingRect(text).translated(at.toPoint())
            box.translate(-box.width() if right_aligned else 0, 0)
            if not area.contains(box) or any(box.intersects(other) for other in taken):
                return False
            taken.append(box)
            painter.drawText(box.bottomLeft() - QPoint(0, metrics.descent()), text)
            return True

        painter.setPen(dim)
        for name, x, y in self.marks["references"]:
            spot = self.point(x, y)
            painter.setBrush(dim)
            painter.drawEllipse(spot, PAD_DOT, PAD_DOT)
            label(name, spot + QPointF(PAD_DOT + 1, metrics.ascent() // 2))
        painter.setPen(QPen(dim, 1, Qt.PenStyle.DashLine))
        for text, points in self.marks["lines"]:
            drawn = [self.point(*point) for point in points]
            painter.drawPolyline(drawn)
            inside = [p for p in drawn if area.contains(p.toPoint())]
            if inside and not label(text, inside[-1] + QPointF(-4, metrics.ascent() + 2), right_aligned=True):
                label(text, inside[0] + QPointF(4, -2))
        if value is not None:
            spot = self.point(*value)
            spot = QPointF(min(max(spot.x(), area.left()), area.right()), min(max(spot.y(), area.top()), area.bottom()))
            painter.setPen(QPen(bright, 1))
            painter.drawLine(QPointF(area.left(), spot.y()), QPointF(area.right(), spot.y()))
            painter.drawLine(QPointF(spot.x(), area.top()), QPointF(spot.x(), area.bottom()))
            painter.setBrush(bright)
            painter.drawEllipse(spot, PAD_DOT + 2, PAD_DOT + 2)
        painter.end()


class StripStack(QStackedWidget):
    clicked = Signal()

    def mousePressEvent(self, event) -> None:
        self.clicked.emit()


class NextStep(QLabel):
    def __init__(self, main):
        super().__init__(wordWrap=True, objectName="caveat")
        self.titles = {page: title for title, page, _ in main.menu}
        self.runs = {}

    def run_by(self, name: str, *buttons) -> None:
        self.runs.setdefault(name, []).extend(buttons)

    def show_states(self, states: dict | None) -> None:
        for name, buttons in self.runs.items():
            state = states[name] if states else None
            for button in buttons:
                info.attach(button, info.of_step(state, self.titles.get(pipeline.page(state), pipeline.page(state))) if state else None)
        if states is None:
            self.setText("unknown while the world file does not load")
            return
        state = pipeline.first_open(states)
        if state is None:
            self.setText("everything is built")
            return
        self.setText("{}: {}: {}".format(
            "start here" if state.state == pipeline.BLOCKED else "next",
            self.titles.get(pipeline.page(state), state.step.name),
            state.reason or "ready to run",
        ))


def page_state(states: dict, page: str) -> pipeline.State | None:
    steps = [state for state in states.values() if pipeline.page(state) == page]
    if not steps:
        return None
    opened = [state for state in steps if state.state in (pipeline.BLOCKED, pipeline.READY, pipeline.STALE)]
    if opened:
        return opened[0]
    built = [state for state in steps if state.state == pipeline.BUILT]
    return built[0] if built else steps[0]


class FunctionKey(QToolButton):
    def __init__(self, icons: tuple):
        super().__init__(
            objectName="fkey",
            toolButtonStyle=Qt.ToolButtonStyle.ToolButtonTextUnderIcon,
            iconSize=QSize(FKEY_ICON, FKEY_ICON),
            sizePolicy=QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred),
        )
        self.icons, self.next_step, self.current = icons, False, False

    def show_current(self, current: bool) -> None:
        self.current = current
        self.setIcon(self.icons[1] if current else self.icons[0])
        self.setProperty("current", current)
        self.style().unpolish(self)
        self.style().polish(self)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if not self.next_step:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#000000" if self.current else GAUGE_COLOUR if self.isEnabled() else DISABLED_COLOUR))
        painter.drawEllipse(QRect(self.width() - FKEY_DOT - FKEY_DOT_INSET, FKEY_DOT_INSET, FKEY_DOT, FKEY_DOT))
        painter.end()


class FunctionBar(QFrame):
    def __init__(self, main, keys: list, reachable):
        super().__init__(objectName="fkeys")
        self.reachable = reachable
        self.keys = {}
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(FKEY_SPACING)
        for index, (key, page, label, title, icon) in enumerate(keys):
            button = FunctionKey((tinted_icon(icon, FKEY_ICON), tinted_icon(icon, FKEY_ICON, "#000000")))
            button.clicked.connect(lambda _=False, page=page: main.show_page(page))
            button.show_current(False)
            self.keys[page] = (button, key, label, title)
            grid.addWidget(button, index // FKEY_COLUMNS, index % FKEY_COLUMNS)

    def show_states(self, project, states: dict | None, busy: bool) -> None:
        first = pipeline.first_open(states) if states else None
        for page, (button, key, label, title) in self.keys.items():
            state = page_state(states, page) if states else None
            button.setText("{} {}{}".format(key, STRIP_MARKS[state.state] + " " if state else "", label))
            button.setEnabled(self.reachable(page, project, busy))
            button.next_step = first is not None and pipeline.page(first) == page
            set_state(button, state.state if state else "")
            button.update()
            info.attach(button, info.of_step(state, title) if state else info.Info(title, (), "{}: opens this page".format(key)))

    def show_current(self, page: str) -> None:
        for name, (button, *_) in self.keys.items():
            button.show_current(name == page)


def button_row(*buttons) -> QWidget:
    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    for button in buttons:
        button.setObjectName("tight")
        layout.addWidget(button)
    return row


def back_button(main, to: str = "home") -> QPushButton:
    return QPushButton("← back", objectName="back", clicked=lambda: main.show_page(to))


def refill(combo: QComboBox, items: list) -> None:
    selected = combo.currentText()
    combo.blockSignals(True)
    combo.clear()
    combo.addItems(items)
    if selected in items:
        combo.setCurrentText(selected)
    combo.blockSignals(False)


class BodyChooser(QComboBox):
    def __init__(self, **kwargs):
        super().__init__(
            sizeAdjustPolicy=QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon,
            minimumContentsLength=CHOOSER_CHARACTERS,
            **kwargs,
        )

    def show_bodies(self, bodies: list) -> None:
        refill(self, bodies)


def shown(value) -> str:
    return str(int(value)) if isinstance(value, float) and value.is_integer() and abs(value) >= 1e5 else str(value)


def drawn_areas(directory, body_id: str):
    try:
        return tuple((f["fid"], f["name"]) for f in sh.services.areas.area_features(directory, body_id))
    except (sh.core.exceptions.MapProjectError, ValueError) as error:
        sh.logger.error("%s", error)
        return ()


def show_areas(chooser, areas: tuple, chosen: int) -> None:
    chooser.blockSignals(True)
    chooser.clear()
    chooser.addItem("everywhere", 0)
    for fid, name in areas:
        chooser.addItem("{} {}".format(fid, name) if name else str(fid), fid)
    if chosen and chosen not in [fid for fid, _ in areas]:
        chooser.addItem("{} (not drawn)".format(chosen), chosen)
    chooser.setCurrentIndex(chooser.findData(chosen))
    chooser.blockSignals(False)


class Stepper(Gauge):
    def __init__(self, values: tuple, plausible: bool, edit: QLineEdit, whole: bool):
        super().__init__(values[0], values[-1], "linear", plausible, edit=edit, whole=whole)
        self.steps = values

    def index(self) -> int:
        value = self.value if self.value is not None else self.steps[0]
        return min(range(len(self.steps)), key=lambda index: abs(self.steps[index] - value))

    def set_index(self, index: int) -> None:
        value = self.steps[min(max(index, 0), len(self.steps) - 1)]
        text = str(round(value)) if self.whole else "{:g}".format(value)
        self.edit.setText(text)
        self.edit.textEdited.emit(text)

    def dragged(self, event) -> None:
        bar = self.bar()
        self.set_index(int((event.position().x() - bar.left()) / max(bar.width(), 1) * len(self.steps)))

    def keyPressEvent(self, event) -> None:
        moves = {
            Qt.Key.Key_Left: self.index() - 1,
            Qt.Key.Key_Right: self.index() + 1,
            Qt.Key.Key_Home: 0,
            Qt.Key.Key_End: len(self.steps) - 1,
        }
        if event.key() not in moves:
            return super().keyPressEvent(event)
        self.set_index(moves[event.key()])

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        bright, dim = QColor(GAUGE_COLOUR), QColor(GAUGE_DIM_COLOUR)
        low_text, high_text = self.ends()
        bar = self.bar()
        painter.setPen(dim)
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, low_text)
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, high_text)
        chosen = self.index() if self.value is not None else -1
        gap = STEP_GAP if bar.width() / len(self.steps) > 2 * STEP_GAP else 0
        for index in range(len(self.steps)):
            left = bar.left() + round(index * bar.width() / len(self.steps))
            right = bar.left() + round((index + 1) * bar.width() / len(self.steps)) - gap
            block = QRect(left, bar.top(), max(right - left, 1), bar.height())
            painter.fillRect(block, bright if index <= chosen else QBrush(dim, Qt.BrushStyle.Dense5Pattern))
        if self.hasFocus() or self.outside:
            painter.setPen(QPen(bright, 2 if self.hasFocus() else 1))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(bar.adjusted(-2, -2, 1, 1))
        painter.end()


class Fader(Gauge):
    def __init__(self, low: float, high: float, scale: str, plausible: bool, edit: QLineEdit):
        super().__init__(low, high, scale, plausible, edit=edit)
        self.setFixedHeight(FADER_HEIGHT)
        self.setCursor(Qt.CursorShape.SizeVerCursor)

    def bar(self) -> QRect:
        text = self.fontMetrics().height() + GAUGE_TEXT_GAP // 2
        middle = self.width() // 2
        return QRect(middle - GAUGE_HEIGHT // 2 + GAUGE_BAR_INSET, text, GAUGE_HEIGHT - 2 * GAUGE_BAR_INSET, self.height() - 2 * text)

    def dragged(self, event) -> None:
        bar = self.bar()
        self.set_share((bar.bottom() - event.position().y()) / max(bar.height(), 1))

    def keyPressEvent(self, event) -> None:
        turned = {Qt.Key.Key_Up: Qt.Key.Key_Right, Qt.Key.Key_Down: Qt.Key.Key_Left}.get(event.key())
        if turned is None:
            return super().keyPressEvent(event)
        super().keyPressEvent(QKeyEvent(event.type(), turned, event.modifiers()))

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        bright, dim, black = QColor(GAUGE_COLOUR), QColor(GAUGE_DIM_COLOUR), QColor("#000000")
        low_text, high_text = self.ends()
        bar = self.bar()
        painter.setPen(dim)
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, high_text)
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom, low_text)
        painter.setPen(QPen(bright if self.plausible or self.hasFocus() else dim, 2 if self.hasFocus() else 1))
        painter.setBrush(bright if self.outside else Qt.BrushStyle.NoBrush)
        painter.drawRect(bar.adjusted(0, 0, -1, -1))
        for value in self.values:
            y = bar.bottom() - round(self.position(value) * (bar.height() - GAUGE_MARKER_WIDTH))
            painter.fillRect(bar.left() - FADER_KNOB, y - GAUGE_MARKER_WIDTH, bar.width() + 2 * FADER_KNOB, GAUGE_MARKER_WIDTH, black if self.outside else bright)
        painter.end()


class Tile(QFrame):
    def __init__(self, name: str, value: str, gauge: Gauge):
        super().__init__(objectName="tile")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(TILE_PAD, TILE_PAD, TILE_PAD, TILE_PAD)
        layout.setSpacing(TILE_SPACING)
        layout.addWidget(QLabel(name.replace("_", " "), wordWrap=True, objectName="tile-name"))
        layout.addWidget(QLabel(value, wordWrap=True, objectName="tile-value"))
        layout.addWidget(gauge)


def parsed_mapping(text: str) -> dict | None:
    try:
        pairs = [part.split("=") for part in text.split(",") if part.strip()]
        return {key.strip(): float(value) for key, value in pairs}
    except ValueError:
        return None


class Composition(QWidget):
    def __init__(self, edit: QLineEdit, rest: str):
        super().__init__(objectName="composition")
        self.edit, self.rest = edit, rest
        self.shares, self.held = {}, None
        self.setFixedHeight(COMPOSITION_HEIGHT)
        self.setCursor(Qt.CursorShape.SplitHCursor)
        self.read(edit.text())
        edit.textChanged.connect(self.read)

    def read(self, text: str) -> None:
        self.shares = parsed_mapping(text) or {}
        self.update()

    def segments(self) -> list:
        listed = list(self.shares.items())
        return listed + [(self.rest, max(100.0 - sum(share for _, share in listed), 0.0))]

    def edges(self) -> list:
        segments = self.segments()
        total, right, edges = sum(share for _, share in segments) or 100.0, 0.0, []
        for _, share in segments:
            right += share
            edges.append(right / total)
        return edges

    def mousePressEvent(self, event) -> None:
        x = event.position().x() / max(self.width(), 1)
        edges = self.edges()[: len(self.shares)]
        nearest = min(range(len(edges)), key=lambda index: abs(edges[index] - x), default=None)
        self.held = nearest if nearest is not None and abs(edges[nearest] - x) * self.width() <= COMPOSITION_GRIP else None

    def mouseMoveEvent(self, event) -> None:
        if self.held is None:
            return
        names = list(self.shares)
        held = names[self.held]
        before = sum(self.shares[name] for name in names[: self.held])
        room = 100.0 - sum(share for name, share in self.shares.items() if name != held)
        share = min(max(event.position().x() / max(self.width(), 1) * 100.0 - before, 0.0), max(room, 0.0))
        self.shares[held] = float("{:.4g}".format(share))
        text = ", ".join("{}={:g}".format(name, value) for name, value in self.shares.items())
        self.edit.setText(text)
        self.edit.textEdited.emit(text)

    def mouseReleaseEvent(self, event) -> None:
        self.held = None

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        bright, dim, black = QColor(GAUGE_COLOUR), QColor(GAUGE_DIM_COLOUR), QColor("#000000")
        left = 0
        for index, ((name, _), edge) in enumerate(zip(self.segments(), self.edges())):
            right = round(edge * self.width())
            block = QRect(left, 0, max(right - left, 1), self.height())
            listed = index < len(self.shares)
            painter.fillRect(block, bright if listed and index % 2 == 0 else dim if listed else QBrush(dim, Qt.BrushStyle.Dense5Pattern))
            if block.width() > painter.fontMetrics().horizontalAdvance(name) + 4:
                painter.setPen(black if listed else bright)
                painter.drawText(block, Qt.AlignmentFlag.AlignCenter, name if listed else "{} (rest)".format(name))
            if index:
                painter.setPen(black)
                painter.drawLine(left, 0, left, self.height())
            left = right
        painter.setPen(dim)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(self.rect().adjusted(0, 0, -1, -1))
        painter.end()


def word(text: str, checked: bool = False) -> QPushButton:
    return QPushButton(text, checkable=True, checked=checked, autoExclusive=True, objectName="word")


class Toggle(QWidget):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.group = QButtonGroup(self)
        self.group.idToggled.connect(lambda _, checked: checked and self.changed.emit())
        self.values = []
        self.layout_ = QGridLayout(self)
        self.layout_.setContentsMargins(0, 0, 0, 0)
        self.layout_.setSpacing(WORD_SPACING)

    def buttons(self) -> list:
        return [self.group.button(index) for index in range(len(self.values))]

    def addItem(self, label: str, value) -> None:
        self.group.addButton(word(textwrap.fill(label, WORD_WRAP)), len(self.values))
        self.values.append(value)
        buttons = self.buttons()
        columns = WORD_COLUMNS if all(len(button.text()) <= WORD_SHORT for button in buttons) else 1
        for index, button in enumerate(buttons):
            self.layout_.removeWidget(button)
            self.layout_.addWidget(button, index // columns, index % columns)

    def clear(self) -> None:
        for button in self.buttons():
            self.group.removeButton(button)
            button.setParent(None)
        self.values = []

    def findData(self, value) -> int:
        return self.values.index(value) if value in self.values else -1

    def setCurrentIndex(self, index: int) -> None:
        if index >= 0:
            self.group.button(index).setChecked(True)

    def currentData(self):
        index = self.group.checkedId()
        return self.values[index] if index >= 0 else None


class Dial(Gauge):
    def __init__(self, low: float, high: float, edit: QLineEdit):
        super().__init__(low, high, "linear", False, edit=edit)
        self.sweep = 360.0 if high - low >= 359.0 else 180.0
        self.setFixedSize(DIAL_SIZE if self.sweep == 360.0 else DIAL_SIZE // 2 + DIAL_PAD, DIAL_SIZE)
        self.setCursor(Qt.CursorShape.CrossCursor)

    def centre(self) -> tuple:
        radius = DIAL_SIZE // 2 - DIAL_PAD
        x = self.width() // 2 if self.sweep == 360.0 else DIAL_PAD
        return x, self.height() // 2, radius

    def dragged(self, event) -> None:
        x, y, _ = self.centre()
        angle = math.degrees(math.atan2(event.position().x() - x, y - event.position().y())) % 360.0
        if self.sweep == 180.0 and angle > 180.0:
            angle = 0.0 if angle > 270.0 else 180.0
        self.set_share(angle / self.sweep)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        bright, dim = QColor(GAUGE_COLOUR), QColor(GAUGE_DIM_COLOUR)
        x, y, radius = self.centre()
        box = QRect(x - radius, y - radius, 2 * radius, 2 * radius)
        painter.setPen(QPen(bright if self.hasFocus() else dim, 2 if self.hasFocus() else 1))
        if self.sweep == 360.0:
            painter.drawEllipse(box)
        else:
            painter.drawArc(box, 90 * 16, -180 * 16)
            painter.drawLine(x, y - radius, x, y + radius)
        for tick in range(0, int(self.sweep) + 1, 90):
            dx, dy = math.sin(math.radians(tick)), -math.cos(math.radians(tick))
            painter.drawLine(round(x + dx * (radius - 4)), round(y + dy * (radius - 4)), round(x + dx * radius), round(y + dy * radius))
        if self.value is not None:
            angle = math.radians(self.position(self.value) * self.sweep)
            painter.setPen(QPen(bright, GAUGE_MARKER_WIDTH))
            painter.drawLine(x, y, round(x + math.sin(angle) * radius), round(y - math.cos(angle) * radius))
        painter.end()
