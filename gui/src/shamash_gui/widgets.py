import html
import math
import time

from PySide6.QtCore import QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFormLayout,
    QGridLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

import shamash as sh
from shamash.cli import number

from shamash_gui import pipeline


LOG_LINES = 1000
SLIDER_STEPS = 1000
SLIDER_SPANS = {
    ("tectonics", "duration"): (10.0, 1000.0, "log"),
    ("tectonics", "step"): (1.0, 50.0, "linear"),
    ("tectonics", "resolution"): (0.5, 5.0, "linear"),
    ("terrain", "resolution"): (0.05, 1.0, "linear"),
    ("climate", "resolution"): (0.25, 5.0, "linear"),
    ("climate", "itcz_reach"): (0.1, 1.0, "linear"),
    ("climate", "dry_damping"): (0.2, 1.0, "linear"),
    ("climate", "rainfall"): (1.0, 10.0, "linear"),
    ("climate", "humidity"): (0.3, 1.0, "linear"),
    ("climate", "inland_scale"): (500.0, 10000.0, "log"),
    ("climate", "mixed_layer"): (10.0, 200.0, "log"),
    ("hydrology", "river_discharge"): (10.0, 5000.0, "log"),
    ("erosion", "duration"): (0.0, 10.0, "linear"),
    ("erosion", "erodibility"): (0.1, 10.0, "log"),
    ("erosion", "deposition"): (0.0, 3.0, "linear"),
    ("erosion", "glacial"): (0.0, 5.0, "linear"),
    ("erosion", "steps"): (1.0, 50.0, "linear"),
    ("networks", "cities"): (1.0, 1000.0, "log"),
    ("networks", "largest"): (1e4, 1e8, "log"),
    ("networks", "zipf"): (0.5, 2.0, "linear"),
    ("networks", "spacing"): (0.0, 1000.0, "linear"),
    ("networks", "navigable"): (50.0, 10000.0, "log"),
    ("camera", "lat"): (-90.0, 90.0, "linear"),
    ("camera", "lon"): (-180.0, 180.0, "linear"),
    ("camera", "distance"): (1.2, 20.0, "log"),
    ("observer", "lat"): (-90.0, 90.0, "linear"),
    ("observer", "lon"): (-180.0, 180.0, "linear"),
    ("observer", "azimuth"): (0.0, 360.0, "linear"),
}
CHOICES = {
    ("terrain", "continents"): ((0, "reconstructed at 0 Ma"), (1, "drawn in continents.gpkg")),
    ("terrain", "fresh"): ((0, "on the existing topography"), (1, "a new one")),
    ("terrain", "clip"): ((1, "only in the area, sea level elsewhere"), (0, "over the whole globe")),
}
STRIP_STEPS = ("tectonics", "terrain", "climate", "erosion", "hydrology", "deserts", "networks", "export")
STRIP_LABELS = {"hydrology": "rivers"}
STRIP_MARKS = {pipeline.BUILT: "✓", pipeline.STALE: "~", pipeline.READY: "·", pipeline.BLOCKED: "!", pipeline.OFF: "-"}
STRIP_COLUMNS = 4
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


def tinted_icon(path, size: int) -> QIcon:
    normal = QIcon(str(path)).pixmap(QSize(size, size), ICON_PIXEL_RATIO)
    disabled = QPixmap(normal)
    painter = QPainter(disabled)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    painter.fillRect(disabled.rect(), QColor(DISABLED_COLOUR))
    painter.end()
    icon = QIcon()
    icon.addPixmap(normal, QIcon.Mode.Normal)
    icon.addPixmap(disabled, QIcon.Mode.Disabled)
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
    def __init__(self, low: float, high: float, scale: str, plausible: bool, band: tuple | None = None, edit: QLineEdit | None = None):
        super().__init__(objectName="gauge")
        self.low, self.high, self.scale, self.plausible, self.band = low, high, scale, plausible, band
        self.edit = edit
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
        return "{:.3g}".format(self.low), "{:.3g}".format(self.high)

    def bar(self) -> QRect:
        metrics, (low_text, high_text) = self.fontMetrics(), self.ends()
        gap = GAUGE_TEXT_GAP
        return self.rect().adjusted(
            metrics.horizontalAdvance(low_text) + gap, GAUGE_BAR_INSET, -metrics.horizontalAdvance(high_text) - gap, -GAUGE_BAR_INSET
        )

    def share(self) -> float:
        return self.position(self.value) if self.value is not None else 0.0

    def set_share(self, share: float) -> None:
        text = "{:g}".format(float("{:.3g}".format(self.value_at(share))))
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


class StepStrip(QWidget):
    def __init__(self, main):
        super().__init__()
        self.titles = {page: title for title, page in main.menu}
        pages = {step.name: step.page for step in pipeline.STEPS}
        grid = QGridLayout()
        self.cells = {}
        for index, name in enumerate(STRIP_STEPS):
            cell = QPushButton(objectName="step", clicked=lambda _=False, page=pages[name]: main.show_page(page))
            grid.addWidget(cell, index // STRIP_COLUMNS, index % STRIP_COLUMNS)
            self.cells[name] = cell
        self.next_label = QLabel(wordWrap=True, objectName="caveat")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(grid)
        layout.addWidget(self.next_label)

    def show_states(self, states: dict | None) -> None:
        first = pipeline.first_open(states) if states else None
        for name, cell in self.cells.items():
            state = states[name] if states else None
            label = STRIP_LABELS.get(name, name)
            cell.setText("{} {}".format(STRIP_MARKS[state.state], label) if state else label)
            cell.setToolTip((state.reason or state.state) if state else "")
            set_state(cell, "first" if state is first and first else state.state if state else "")
        if states is None:
            self.next_label.setText("unknown while the world file does not load")
            return
        state = first
        if state is None:
            self.next_label.setText("everything is built")
            return
        self.next_label.setText("{}: {}: {}".format(
            "start here" if state.state == pipeline.BLOCKED else "next",
            self.titles.get(state.step.page, state.step.name),
            state.reason or "ready to run",
        ))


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


def slider_position(value: float, span: tuple) -> int:
    low, high, scale = span
    value = min(max(value, low), high)
    share = (
        math.log(value / low) / math.log(high / low) if scale == "log" else (value - low) / (high - low)
    )
    return round(share * SLIDER_STEPS)


def slider_value(position: int, span: tuple, whole: bool) -> float:
    low, high, scale = span
    share = position / SLIDER_STEPS
    value = low * (high / low) ** share if scale == "log" else low + (high - low) * share
    return round(value) if whole else float("{:.3g}".format(value))


def shown(value) -> str:
    return str(int(value)) if isinstance(value, float) and value.is_integer() and abs(value) >= 1e5 else str(value)


def drawn_areas(directory, body_id: str):
    try:
        return tuple((f["fid"], f["name"]) for f in sh.services.areas.area_features(directory, body_id))
    except (sh.core.exceptions.MapProjectError, ValueError) as error:
        sh.logger.error("%s", error)
        return ()


def show_areas(chooser: QComboBox, areas: tuple, chosen: int) -> None:
    chooser.blockSignals(True)
    chooser.clear()
    chooser.addItem("everywhere", 0)
    for fid, name in areas:
        chooser.addItem("{} {}".format(fid, name) if name else str(fid), fid)
    if chosen and chosen not in [fid for fid, _ in areas]:
        chooser.addItem("{} (not drawn)".format(chosen), chosen)
    chooser.setCurrentIndex(chooser.findData(chosen))
    chooser.setToolTip("draw areas in QGIS's areas layer; they are labelled by fid")
    chooser.blockSignals(False)


class Toggle(QWidget):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.group = QButtonGroup(self)
        self.group.idToggled.connect(lambda _, checked: checked and self.changed.emit())
        self.values = []
        self.layout_ = QVBoxLayout(self)
        self.layout_.setContentsMargins(0, 0, 0, 0)

    def addItem(self, label: str, value) -> None:
        button = QRadioButton(label)
        self.group.addButton(button, len(self.values))
        self.values.append(value)
        self.layout_.addWidget(button)

    def findData(self, value) -> int:
        return self.values.index(value) if value in self.values else -1

    def setCurrentIndex(self, index: int) -> None:
        if index >= 0:
            self.group.button(index).setChecked(True)

    def currentData(self):
        index = self.group.checkedId()
        return self.values[index] if index >= 0 else None


def chooser() -> QComboBox:
    return QComboBox(
        sizeAdjustPolicy=QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon,
        minimumContentsLength=CHOOSER_CHARACTERS,
    )


class SettingsForm(QWidget):
    def __init__(self, section: str):
        super().__init__()
        self.section = section
        self.defaults = sh.services.cartography.PLACEMENTS[section]
        self.choices = {
            key: Toggle() if len(CHOICES[(section, key)]) == 2 else chooser()
            for key in self.defaults
            if (section, key) in CHOICES
        }
        for key, combo in self.choices.items():
            for value, label in CHOICES[(section, key)]:
                combo.addItem(label, value)
        self.edits = {key: QLineEdit() for key in self.defaults if key != "area" and key not in self.choices}
        self.area = chooser() if "area" in self.defaults else None
        self.areas = None
        self.sliders = {
            key: QSlider(Qt.Orientation.Horizontal, maximum=SLIDER_STEPS, objectName="setting")
            for key in self.defaults
            if (section, key) in SLIDER_SPANS
        }
        self.save_button = QPushButton("save {} settings".format(section), clicked=self.save)
        self.directory, self.body_id, self.current = None, None, None
        layout = QFormLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        for key, edit in self.edits.items():
            if key not in self.sliders:
                layout.addRow(key, edit)
                continue
            field = QWidget()
            stacked = QVBoxLayout(field)
            stacked.setContentsMargins(0, 0, 0, 0)
            stacked.addWidget(edit)
            stacked.addWidget(self.sliders[key])
            layout.addRow(key, field)
            self.sliders[key].valueChanged.connect(lambda position, key=key: self.slid(key, position))
            edit.textEdited.connect(lambda text, key=key: self.typed(key, text))
        for key, combo in self.choices.items():
            layout.addRow(key, combo)
        if self.area is not None:
            layout.addRow("area", self.area)
        layout.addRow(self.save_button)

    def show_settings(self, project, body_id: str) -> None:
        entry = project.manifest["bodies"].get(body_id, {}) if project.is_project else {}
        values = sh.services.cartography.placement(entry, self.section, self.defaults)
        areas = drawn_areas(project.directory, body_id) if self.area is not None else None
        if (project.directory, body_id, values, areas) == (self.directory, self.body_id, self.current, self.areas):
            return
        self.directory, self.body_id, self.current, self.areas = project.directory, body_id, values, areas
        for key, edit in self.edits.items():
            edit.setText(shown(values[key]))
            self.typed(key, edit.text())
        for key, combo in self.choices.items():
            combo.setCurrentIndex(combo.findData(int(values[key])))
        if self.area is not None:
            show_areas(self.area, areas, int(values["area"]))

    def slid(self, key: str, position: int) -> None:
        whole = isinstance(self.defaults[key], int)
        self.edits[key].setText(shown(slider_value(position, SLIDER_SPANS[(self.section, key)], whole)))

    def typed(self, key: str, text: str) -> None:
        if key not in self.sliders:
            return
        try:
            value = float(number(text))
        except ValueError:
            return
        slider = self.sliders[key]
        slider.blockSignals(True)
        slider.setValue(slider_position(value, SLIDER_SPANS[(self.section, key)]))
        slider.blockSignals(False)

    def save(self) -> None:
        if self.commit() == {}:
            sh.logger.info("%s settings unchanged", self.section)

    def commit(self) -> dict | None:
        try:
            typed = {key: number(edit.text()) for key, edit in self.edits.items()}
            typed.update({key: combo.currentData() for key, combo in self.choices.items()})
            if self.area is not None:
                typed["area"] = self.area.currentData()
            changed = {key: value for key, value in typed.items() if value != self.current[key]}
            if changed:
                sh.services.cartography.set_body_settings(self.directory, self.body_id, self.section, changed)
            return changed
        except (ValueError, sh.core.exceptions.MapProjectError) as error:
            sh.logger.error("%s", error)
            return None
