from pathlib import Path

from shamash_gui.pages.about import AboutPage
from shamash_gui.pages.add import AddPage
from shamash_gui.pages.climate import ClimatePage
from shamash_gui.pages.home import HomePage
from shamash_gui.pages.init import InitPage
from shamash_gui.pages.mapping import MappingPage
from shamash_gui.pages.networks import NetworksPage
from shamash_gui.pages.objects import ObjectsPage
from shamash_gui.pages.plantcolour import PlantColourPage
from shamash_gui.pages.rivers import RiversPage
from shamash_gui.pages.tectonics import TectonicsPage
from shamash_gui.pages.topography import TopographyPage
from shamash_gui.pages.wizard import WizardPage
from shamash_gui.pages.worldmap import WorldMapPage

PAGES = {
    "home": HomePage,
    "init": InitPage,
    "wizard": WizardPage,
    "mapping": MappingPage,
    "worldmap": WorldMapPage,
    "objects": ObjectsPage,
    "add": AddPage,
    "tectonics": TectonicsPage,
    "topography": TopographyPage,
    "climate": ClimatePage,
    "rivers": RiversPage,
    "networks": NetworksPage,
    "plantcolour": PlantColourPage,
    "about": AboutPage,
}
MENU = [
    ("Generate World Map", "worldmap", "map"),
    ("Object Manager", "objects", "objects"),
    ("Simulate Tectonics", "tectonics", "plates"),
    ("Shape Topography", "topography", "terrain"),
    ("Simulate Climate Zones", "climate", "climate"),
    ("Erosion, Rivers & Deserts", "rivers", "rivers"),
    ("Draw Networks", "networks", "roads"),
    ("Plant Colour", "plantcolour", "plants"),
    ("About", "about", "about"),
]
ICONS = Path(__file__).resolve().parent.parent / "icons"
HOME_ICON = Path(__file__).resolve().parent.parent / "logo" / "logo-yellow.svg"
KEYS = [("Esc", "home", "home", "Home", HOME_ICON)] + [
    ("F{}".format(number), page, label, title, ICONS / "{}.svg".format(page))
    for number, (title, page, label) in enumerate(MENU, start=2)
]
PARENTS = {"add": "objects", "init": "home", "wizard": "home", "mapping": "home"}
WORLD_PAGES = {"objects", "about"}


def reachable(page: str, project, busy: bool) -> bool:
    if page == "home":
        return True
    return not busy and (project.is_project or page in WORLD_PAGES and project.world is not None or page == "about")
