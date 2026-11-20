# Sample data

The sample Earth and Moon that `shamash map init earth DIR` starts from with
the seed world are built by `scripts/build_sample_data.sh` from these
sources, downsampled; none of them is shamash's own work.

| File | Source | Terms |
|---|---|---|
| `earth/surface.jpg` | NASA Earth Observatory, *Blue Marble: Next Generation*, March 2004 (Reto Stöckli), via the NASA Scientific Visualization Studio: https://svs.gsfc.nasa.gov/12564 | NASA imagery, not copyrighted in the U.S.; credit NASA |
| `earth/height.png` | NOAA National Centers for Environmental Information, *ETOPO 2022 15 Arc-Second Global Relief Model*, 60″ surface version, doi:10.25921/fd45-gt74 | U.S. government work, free for any use except navigation; credit NOAA NCEI |
| `earth/night.png` | NASA Earth Observatory, *Earth at Night (Black Marble) 2016*: https://earthobservatory.nasa.gov/features/NightLights | NASA imagery; credit NASA Earth Observatory |
| `earth/clouds.png` | NASA Visible Earth, *Blue Marble: Clouds*: https://visibleearth.nasa.gov/images/57747 | NASA imagery; credit NASA |
| `earth/land.path`, `earth/lakes.path` | Natural Earth, 1:50m physical vectors: https://www.naturalearthdata.com | Public domain |
| `earth_moon_1/surface.jpg`, `earth_moon_1/height.png` | NASA's Scientific Visualization Studio, *CGI Moon Kit* (Ernie Wright; Noah Petro), from the LRO LROC WAC colour mosaic and the LOLA DEM: https://svs.gsfc.nasa.gov/4720 | NASA imagery; credit NASA's Scientific Visualization Studio |

Heights are 8-bit greys in 80 m steps: Earth over −11200..+9200 m, sea level
on grey 140; the Moon over −9200..+11200 m, its datum (1737.4 km) on grey 115.

## The Local Group

`local_group.yml` holds the positions of seven Local Group galaxies, converted
from the Galactic longitude, latitude and heliocentric distance in Table 2 of
McConnachie 2012 (AJ 144, 4, doi:10.1088/0004-6256/144/1/4), and their stellar
masses from its Table 4. The Milky Way's mass is from Licquia & Newman 2015
(doi:10.1088/0004-637X/806/1/96), Andromeda's from Tamm et al. 2012
(doi:10.1051/0004-6361/201220065).
