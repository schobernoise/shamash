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
    ("Generate World Map", "worldmap"),
    ("Object Manager", "objects"),
    ("Simulate Tectonics", "tectonics"),
    ("Shape Topography", "topography"),
    ("Simulate Climate Zones", "climate"),
    ("Erosion, Rivers & Deserts", "rivers"),
    ("Draw Networks", "networks"),
    ("Plant Colour", "plantcolour"),
    ("About", "about"),
]
