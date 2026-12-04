# Magnetosphere.magnetic_pole_longitude (input)

The longitude, −180–180°, that the north magnetic pole leans towards.
Optional, default 0°. It matters only once `magnetic_pole_offset` is above
0°.

Earth's is −72.68° (north of Canada's Ellesmere Island) in 2020, from the
same IGRF-13 dipole terms as `magnetic_pole_offset`: atan2(h₁¹, g₁¹) + 180°.
