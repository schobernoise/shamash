import re
import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QSizePolicy,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

import shamash as sh

from shamash_gui import info, jobs, pipeline
from shamash_gui import project as projects
from shamash_gui.info import InfoPane, InfoView
from shamash_gui.jobs import Job
from shamash_gui.pages import KEYS, MENU, PAGES, PARENTS, reachable
from shamash_gui.widgets import ConfirmButton, FunctionBar, LogView, set_state

LOG_HEIGHT = 90
TITLE_LOGO = Path(__file__).parent / "logo" / "logo-black.svg"
TITLE_LOGO_SIZE = 28
STEP = re.compile(r"^\[(\d+)/(\d+)\] (.+)$")
REBUILD = "update the layers, export, QGIS and Blender"


class TitleBar(QFrame):
    def __init__(self):
        super().__init__(objectName="title-bar")

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.window().windowHandle().startSystemMove()


class Window(QWidget):
    def __init__(self, directory: Path):
        super().__init__(
            objectName="window",
            windowFlags=Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.FramelessWindowHint,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setWindowTitle("shamash")
        self.setFixedSize(450, 800)
        self.job = None
        self.after_job = None
        self.rebuild_after = False
        self.started = 0.0
        self.inkscapes = {}
        self.programs = {}
        self.rebuilt = set()
        self.menu = MENU
        self.project = projects.load(directory.resolve())
        self.watcher = projects.ProjectWatcher()
        self.watcher.changed.connect(self.reload_project)
        self.project_name = QLabel(objectName="project-name")
        self.changed_marker = QLabel(objectName="changed-marker")
        self.log_view = LogView()
        self.info_pane = InfoPane()
        self.footer = QStackedWidget()
        self.footer.addWidget(self.log_view)
        self.footer.addWidget(self.info_pane)
        self.footer.setFixedHeight(LOG_HEIGHT)
        self.footer_title = QPushButton("log +", objectName="log-toggle", clicked=self.toggle_log)
        self.last_line = QLabel(objectName="last-line")
        self.last_line.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.expanded, self.shown_info = False, None
        self.info_view = InfoView(self.show_info, lambda: self.busy, self.show_docs)
        QApplication.instance().installEventFilter(self.info_view)
        self.job_state = QLabel(objectName="job-state")
        self.progress = QProgressBar(objectName="progress", textVisible=True, maximum=1)
        self.progress.setFormat("idle")
        self.clock = QTimer(interval=1000, timeout=self.show_job_state)
        self.stack = QStackedWidget()
        self.bar = FunctionBar(self, KEYS, reachable)
        for key, page, *_ in KEYS:
            QShortcut(QKeySequence(key), self, activated=lambda page=page: self.go(page))
        self.pages = {name: page(self) for name, page in PAGES.items()}
        for page in self.pages.values():
            self.stack.addWidget(page)
        title_bar = TitleBar()
        header = QHBoxLayout(title_bar)
        logo = QLabel(objectName="title-logo")
        logo.setPixmap(QIcon(str(TITLE_LOGO)).pixmap(TITLE_LOGO_SIZE, TITLE_LOGO_SIZE))
        header.addWidget(logo)
        header.addWidget(QLabel("shamash", objectName="title"))
        header.addStretch()
        header.addWidget(self.changed_marker)
        header.addWidget(self.project_name)
        header.addWidget(QPushButton("_", objectName="window-button", toolTip="minimise", clicked=self.showMinimized))
        header.addWidget(QPushButton("×", objectName="window-button", toolTip="close", clicked=self.close))
        panel = QFrame(objectName="panel")
        QVBoxLayout(panel).addWidget(self.stack)
        log_panel = QFrame(objectName="panel")
        log_bar = QFrame(objectName="panel-bar")
        bar = QHBoxLayout(log_bar)
        bar.addWidget(self.footer_title)
        bar.addWidget(self.last_line, 1)
        bar.addWidget(self.job_state)
        footer = QVBoxLayout(log_panel)
        footer.setContentsMargins(0, 0, 0, 0)
        footer.setSpacing(0)
        footer.addWidget(log_bar)
        footer.addWidget(self.progress)
        footer.addWidget(self.footer)
        layout = QVBoxLayout(self)
        layout.addWidget(title_bar)
        layout.addWidget(panel, 1)
        layout.addWidget(log_panel)
        layout.addWidget(self.bar)
        self.arrange_footer()
        self.bar.show_current("home")
        self.retried = False
        self.show_project(self.project)
        self.seen = self.snapshot()
        if self.project.stale:
            self.rebuild()

    @property
    def busy(self) -> bool:
        return self.job is not None

    def closeEvent(self, event) -> None:
        if self.busy:
            sh.logger.warning("still running %s; close shamash when it is done", self.job.description)
            event.ignore()

    def open_directory(self, directory: Path) -> None:
        self.show_project(projects.load(directory.resolve()))
        self.seen = self.snapshot()
        if self.project.stale:
            self.rebuild()

    def reload_project(self) -> None:
        if self.busy:
            return
        self.show_project(projects.load(self.project.directory))
        if self.snapshot() == self.seen:
            return
        self.seen = self.snapshot()
        self.rebuild()

    def reload_quietly(self) -> None:
        self.show_project(projects.load(self.project.directory))
        self.seen = self.snapshot()

    def snapshot(self) -> dict:
        drawn = [self.project.svg(body_id) for body_id in self.project.bodies]
        inputs = drawn + ([self.project.world] if self.project.world else [])
        return {path: path.stat().st_mtime_ns for path in inputs if path.is_file()}

    def show_project(self, project: projects.Project) -> None:
        self.project = project
        self.watcher.watch(project)
        self.project_name.setText(project.directory.name)
        self.changed_marker.setText("~" if project.stale or project.mismatches else "")
        info.attach(self.changed_marker, info.of_gui("out of date", tuple("{}: {}".format(reason, projects.STALE_REASONS[reason]) for reason in project.stale) + tuple(
            "{}: rerun that step, or choose the matching variant with shamash map choose".format(m) for m in project.mismatches
        )))
        self.show_job_state()
        for page in self.pages.values():
            page.show_project(project)
        states = pipeline.body_states(project, project.planet) if project.is_project and project.planet else None
        self.bar.show_states(project, states, self.busy)

    def show_page(self, name: str) -> None:
        for button in self.findChildren(ConfirmButton):
            button.disarm()
        self.stack.setCurrentWidget(self.pages[name])
        self.bar.show_current(PARENTS.get(name, name))

    def go(self, page: str) -> None:
        if self.bar.keys[page][0].isEnabled():
            self.show_page(page)

    def show_info(self, shown) -> None:
        self.shown_info = shown
        if shown is not None:
            self.info_pane.show_info(shown)
        self.arrange_footer()

    def toggle_log(self) -> None:
        if self.shown_info is not None:
            self.info_view.dismiss()
            return
        self.expanded = not self.expanded
        self.arrange_footer()

    def arrange_footer(self) -> None:
        shown = self.shown_info
        self.footer.setCurrentWidget(self.log_view if shown is None else self.info_pane)
        self.footer.setVisible(shown is not None or self.expanded)
        self.progress.setVisible(shown is None)
        self.footer.setFixedHeight(LOG_HEIGHT if shown is None else LOG_HEIGHT + self.progress.height())
        self.footer_title.setText("info" if shown is not None else "log -" if self.expanded else "log +")

    def show_docs(self, page: Path) -> None:
        self.pages["about"].show_docs(page)
        self.show_page("about")

    def show_job_state(self) -> None:
        if not self.busy:
            self.job_state.setText("● idle")
            return
        self.job_state.setText("▶ {} {:.0f} s".format(self.job.description, time.monotonic() - self.started))

    def log(self, level: str, message: str) -> None:
        self.log_view.add(level, message)
        failed = level in ("ERROR", "CRITICAL")
        self.last_line.setText(self.last_line.fontMetrics().elidedText(message, Qt.TextElideMode.ElideRight, self.last_line.width()))
        set_state(self.last_line, "bad" if failed else "")
        if failed and not self.expanded:
            self.toggle_log()
        step = STEP.match(message)
        if step and self.busy:
            number, total, label = int(step[1]), int(step[2]), step[3]
            self.progress.setRange(0, total)
            self.progress.setValue(number - 1)
            self.progress.setFormat("[{}/{}] {}".format(number, total, label))

    def run_job(self, description: str, action, then=None, rebuild: bool = True) -> None:
        self.job = Job(description, action)
        self.after_job = then
        self.rebuild_after = rebuild and self.project.is_project
        self.started = time.monotonic()
        self.progress.setRange(0, 0)
        self.progress.setFormat(description)
        self.job.finished.connect(self.job_over)
        self.info_view.refresh()
        self.show_project(self.project)
        self.job.start()
        self.clock.start()

    def job_over(self) -> None:
        self.job.wait()
        succeeded, then, description = self.job.ok, self.after_job, self.job.description
        rebuild = self.rebuild_after and succeeded
        self.job, self.after_job = None, None
        self.info_view.refresh()
        self.clock.stop()
        self.progress.setRange(0, 1)
        self.progress.setValue(1 if succeeded else 0)
        self.progress.setFormat("{}: {}".format("done" if succeeded else "failed", description))
        if succeeded and description == REBUILD:
            self.rebuilt = {name for name, process in self.programs.items() if process.poll() is None}
        self.reload_quietly()
        retry = succeeded and description == REBUILD and bool(self.project.stale) and not self.retried
        if rebuild or retry:
            self.rebuild(then, retried=retry)
        elif succeeded and then:
            then()

    def world_edited(self) -> None:
        self.reload_quietly()
        self.rebuild()

    def rebuild(self, then=None, retried: bool = False) -> None:
        if not self.project.is_project or self.busy:
            return
        self.retried = retried
        self.run_job(REBUILD, jobs.build(self.project.directory, sh.services.build.LAYERS), then=then, rebuild=False)

    def inkscape_warning(self) -> str | None:
        open_svgs = [svg for svg, process in self.inkscapes.items() if process.poll() is None]
        if not open_svgs:
            return None
        names = ", ".join(str(svg.relative_to(self.project.directory)) for svg in open_svgs)
        return "Save and close {} in Inkscape first: this rewrites it, and Inkscape would overwrite the change when it saves.".format(names)
