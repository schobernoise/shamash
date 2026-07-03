import marimo

__generated_with = "0.23.6"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    import math

    return math, mo


@app.cell
def _(math):
    def kelvin_to_rgb(kelvin):
        """Approximate color temperature → RGB."""
        temp = kelvin / 100

        # Red
        if temp <= 66:
            red = 255
        else:
            red = temp - 60
            red = 329.698727446 * (red ** -0.1332047592)

        # Green
        if temp <= 66:
            green = 99.4708025861 * math.log(temp) - 161.1195681661
        else:
            green = temp - 60
            green = 288.1221695283 * (green ** -0.0755148492)

        # Blue
        if temp >= 66:
            blue = 255
        elif temp <= 19:
            blue = 0
        else:
            blue = temp - 10
            blue = 138.5177312231 * math.log(blue) - 305.0447927307

        clamp = lambda x: max(0, min(255, int(x)))
        return clamp(red), clamp(green), clamp(blue)


    return (kelvin_to_rgb,)


@app.cell
def _(mo):
    star_form = (

    mo.md('''
    ## Star

    ### Mass
    Input your stars mass, in solar masses, here. Our sun = 1 Msol = 
    1.989E30 kg

    The approximate mass ranges for main sequence stars are as follows:

    O Star: ~16+ Msol	
    B Star: ~2.19 - 16 Msol	
    A Star: ~1.44 - 2.19 Msol	
    F Star: ~1.06 - 1.44 Msol	
    G Star: ~0.84 - 1.06 Msol	
    K Star: ~0.47 - 0.84 Msol	
    M Star: ~0.075 - 0.47 Msol	

    Stars between 0.5 Msol and 1.4 Msol are considered habitable, i.e, the most suitable for earth-like life.

        {mass}

    ### Current Age

    Input the age of your star, in billions of earth years, here.

    The value chosen must be less than the Maximum Age.

        {current_age}
    ''')

    .batch(

    # mass=mo.ui.text(label="Mass | Msol", placeholder="0.95"),

    mass = mo.ui.number(
        start=0.5,
        stop=1.4,
        step=0.001,
        value=0.95,
        label="Mass | Msol"
    ),


    current_age = mo.ui.number(
        start=3.5,
        stop=100.0,
        step=0.001,
        value=4.55,
        label="Current Age | Gyr"
    )
    )

    .form(show_clear_button=True, bordered=False)
    )
    star_form
    return (star_form,)


@app.cell
def _(mo, star_form):
    # Luminosity

    if star_form.value["mass"] < 0.43:
        star_luminosity = 0.23 * star_form.value["mass"]**2.3
    elif star_form.value["mass"] < 2:
        star_luminosity = star_form.value["mass"]**4
    else:
        star_luminosity = 1.4 * star_form.value["mass"]**3.5

    mo.md(f"""### Luminosity
    The amount of light your star emits in solar luminosities. 
    Our sun = 1 Lsol = 3.846E26 watts

    **{star_luminosity} Lsol**
    """)
    return (star_luminosity,)


@app.cell
def _(mo, star_form, star_luminosity):
    # Maximum Age

    star_max_age = (star_form.value["mass"]/star_luminosity)*10

    mo.md(f"""### Maximum Age
    How long your star will remain on the main sequence, in billions of earth years.

    **{star_max_age} Gyr**
    """)
    return


@app.cell
def _(mo, star_form):
    # Radius
    # =IF(C6<1,C6^0.8, C6^0.57)

    if star_form.value["mass"] < 1:
        star_radius = star_form.value["mass"]**0.8
    else:
        star_radius = star_form.value["mass"]**0.57

    mo.md(f"""### Radius
    How big your star is in solar radii. 
    Our sun = 1 Rsol = 695,700 km.

    **{star_radius} Rsol**
    """)
    return (star_radius,)


@app.cell
def _(mo, star_form, star_radius):
    # Density

    star_density = (star_form.value["mass"]/star_radius)**3

    mo.md(f"""### Density
    How dense your star is. Our sun = 1 Dsol = 1.41 g/cm³.

    **{star_density} Dsol**
    """)
    return


@app.cell
def _(kelvin_to_rgb, mo, star_luminosity, star_radius):
    # Temperature
    star_temperature = ((star_luminosity/star_radius**2)**0.25)*5776

    r, g, b = kelvin_to_rgb(star_temperature)
    mo.md(f"""### Temperature
    The effective temperature of your star, in kelvin.

    **{round(star_temperature)} K**

    <div style="
    width:100px;height:100px;  background: rgb({r},{g},{b});  border: 1px solid #888;  border-radius: 8px;"></div>

    RGB = ({r}, {g}, {b})
    """)

    return


@app.cell
def _(math, mo, star_luminosity):
    ## Habitable Zone


    habitable_zone = (round(math.sqrt(star_luminosity / 1.1), 3),round(math.sqrt(star_luminosity / 0.53), 3))

    mo.md(f"""### Habitable Zone
    A planet orbiting within this region of space will receive Earth-like levels of heating. Earth-like habitable planets must orbit within this zone.

    1 AU = the distance from earth to the sun = ~150,000,000 km

    **{habitable_zone[0]} - {habitable_zone[1]} AU**
    """)
    return (habitable_zone,)


@app.cell
def _(mo, star_form):
    # Earth Like Life
    # =IF(AND(C6>=0.5,C6<=1.4),IF(C7>=3.5,"Yes","Star Too Young"),"No")

    if star_form.value["mass"] > 0.5 and star_form.value["mass"] < 1.4:
        if star_form.value["current_age"] > 3.5:
            star_life = True
        else:
            star_life = False # Star Too Young
    else:
        star_life = False

    mo.md(f"""### Earth Like Life
    Yes: A planet with a biosphere comparable to modern-day Earth may, if you so desire, orbit this star.

    No: A planet with a biosphere comparable to modern-day Earth CANNOT orbit this star.

    Star Too Young: A planet comparable to pre-Cambrian Earth may, if you so desire, orbit your star.

    **Earth-Like Life: {star_life}**
    """)
    return


@app.cell
def _(mo):
    planet_form = (

    mo.md('''
    ## Planet

    ### Mass

    Input your planet's mass, in Earth masses, here. Earth = 1 MEarth = 5.972E24 kg

    Terrestrial planets should have masses between 0.1 and 10 Earth masses.

    Habitable Earth-like planets should have masses between 0.1 and 3.5 Earth masses.

        {mass}

    ### Core Mass Fraction

    Input the Core Mass Fraction—the percentage of your planet's mass contained within its iron core—here.

    For habitable Earth-like planets, it is recommended to chose a CMF value close to Earth's CMF (~33%). This will ensure that your planets is capable of generating a sufficiently protective magnetic field, thus making your planet habitable.

        {core_mass_fraction}

    ### Relationship of Axes

    {planet_axis_ratio}

    ### Axial Tilt

    Input your planets axial tilt, in degrees, here. 

    Axial tilt is a measure of how tilted a planet's rotational axis is with respect to the orbital plane. Values range from 0 to 180º. 

    Planets with axial tilts between 0 and 90º spin in a prograde manner, i.e., in the same direction as their parent star.

    Planets with axial tilts between 90 and 180º spin in a retrograde manner, i.e., in the opposite direction to their parent star.

    Planets with tilts exactly equal to 90º are said to have undefined spins, they spin in neither a prograde nor a retrograde manner with respect to their parent star.

    The higher the axial tilt, the more severe seasonality on your planet will be. Planets with axial tilts of 0º/180º will not experience any seasons.

    Habitable earth-like planets should have axial tilts between 0 and 90º. Ideally, between 0 and 45º

    Earth = 23.5º

    {planet_axial_tilt}

    ### Albedo (Bond)

    Input your planet's albedo here. Albedo is a measure of how reflective a planet is, on a scale of 0 to 1.

    0 = a perfect absorber, i.e, the planet absorbs 100% of the radiation it receives.

    1 = a perfect reflector, i.,e the planet reflects 100% of the radiation it receives.

    Mercury = 0.088
    Venus = 0.689
    Earth = 0.306
    Moon = 0.136
    Mars = 0.25
    Jupiter = 0.503
    Saturn = 0.342
    Uranus = 0.3
    Neptune = 0.29
    Pluto = 0.49

    {planet_albedo}

    ### Greenhouse Effect

    Input how potent your planet's greenhouse effect is. The scale here goes from 0 to 500.

    0 = No atmosphere so no greenhouse effect

    1 = Greenhouse effect equivalent to Earth

    200 = Greenhouse effect equivalent to Venus.

    {planet_greenhouse_effect}

    ### Height of Observer

    {planet_height_observer}

    ''')

    .batch(

    mass = mo.ui.number(
        start=0.1,
        stop=10,
        step=0.001,
        value=0.97,
        label="Mass | MEarth"
    ),

    core_mass_fraction = mo.ui.slider(start=1, stop=100, step=0.1,value=33, label="Core Mass Fraction | %", full_width=True),

    planet_axis_ratio = mo.ui.slider(start=0.800, stop=1.200, step=0.001,value=1.000, label="Axis ratio (a/b)", full_width=True),

    planet_axial_tilt = mo.ui.slider(start=0, stop=180, step=0.01,value=23.5, label="Axial Tilt | Degrees", full_width=True),

    planet_albedo = mo.ui.slider(start=0, stop=1, step=0.001,value=0.306, label="Albedo", full_width=True),

    planet_greenhouse_effect = mo.ui.slider(start=0, stop=200, step=1,value=1, label="Greenhouse Effect Factor", full_width=True),

    planet_height_observer = mo.ui.number(
        start=0.01,
        stop=10,
        step=0.01,
        value=1.8,
        label="Height of Observer | meter"
    ))

    .form(show_clear_button=True, bordered=False)
    )
    planet_form
    return (planet_form,)


@app.cell
def _(mo, planet_form):
    # Density

    x = planet_form.value["mass"]
    y = planet_form.value["core_mass_fraction"] / 100  # convert once for clarity

    base = 5.51 * x**0.189 / (1.07 - 0.21 * y)**3
    threshold = 3.5 + 4.37 * y

    if planet_form.value["mass"] > 0.6:
        planet_density = base
    else:
        planet_density = base if base > threshold else threshold

    mo.md(f"""### Density
    The average density of your planet. Earth = 5.51 g/cm³

    The density of silicate rock is ~ 3 g/cm³ and the density of iron is ~ 8 g/cm³. The density of a habitable Earth-like planet should fall within this range, indicating the presence of an iron core and a silicate mantle.

    **{planet_density} g/cm³**
    """)
    return (planet_density,)


@app.cell
def _(mo, planet_density, planet_form):
    # Radius
    # =(C11/(C13/5.51))^(1/3)

    planet_radius_factor = (planet_form.value["mass"]/(planet_density/5.51))**(1/3)
    planet_radius = planet_radius_factor*6371

    mo.md(f"""### Radius
    The radius of your planet in Earth radii. Earth = 1 REarth = 6371 km.

    Terrestrial planets should have radii less than about 1.6 Earth radii

    Habitable Earth-like planets should have radii between 0.5 and 1.5 Earth radii.

    **{planet_radius_factor} REarth**\n
    *{planet_radius} Km*
    """)
    return planet_radius, planet_radius_factor


@app.cell
def _(math, mo, planet_form, planet_radius, planet_radius_factor):
    # Semi-major and semi-minor axes

    planet_semi_minor_factor = planet_radius_factor / math.sqrt(planet_form.value["planet_axis_ratio"])
    planet_semi_major_factor = planet_radius_factor * math.sqrt(planet_form.value["planet_axis_ratio"])

    planet_semi_minor_axis = planet_radius * planet_semi_minor_factor
    planet_semi_major_axis = planet_radius * planet_semi_major_factor

    mo.md(f"""### Semi-major and semi-minor axes

    Very rarely (never?), a planet is a perfect sphere. It mostly gets descriped as ellipsoid (more precise: a geoid). Two distinct geometric axis describe the length of the shortest and the longest axis. Those will most likely line up with the axis of rotation and therefor the magnetic poles.

    **Semi-major axis (Equator Radius): {planet_semi_major_axis} Km**\n
    **Semi-minor axis (Polar Radius): {planet_semi_minor_axis} Km**
    """
    )
    return


@app.cell
def _(mo, planet_form, planet_radius_factor):
    # Gravity

    planet_gravity = planet_form.value["mass"]/planet_radius_factor**2

    mo.md(f"""### Gravity
    The surface gravity at sea level on your planet. Earth = 1g = 9.8 m/s²

    Habitable Earth-like planets should surface gravities between 0.4 and 1.6 g.

    **{planet_gravity} g**
    """)
    return


@app.cell
def _(mo, planet_form, planet_radius_factor):
    # Escape Velocity

    planet_escape_velocity = (planet_form.value["mass"]/planet_radius_factor)**2

    mo.md(f"""### Escape Velocity
    How fast a spacecraft would need to travelling in order to escape the planet's gravitational pull. Earth = 1 VEarth = 11.2 km/s

    The higher the escape velocity the harder and more costly spaceflight will be.

    **{planet_escape_velocity} VEarth**
    """)
    return


@app.cell
def _(mo, planet_form):
    # Rotation Direction

    # =IF(C17=90, "Undefined", IF(AND(C17>=0,C17<90), "Prograde", "Retrograde")

    if planet_form.value["planet_axial_tilt"] == 90:
        planet_rotation_direction = "undefined"
    elif planet_form.value["planet_axial_tilt"] < 90:
        planet_rotation_direction = "prograde"
    else:
        planet_rotation_direction = "retrograde"

    mo.md(f"""### Rotation Direction
    The direction your planet spins with respect the its star. Earth = Prograde

    Prograde = planet has an axial tilt between 0º and 90º and therefor spins in the same direction as its star. Sun rises in the 'east' and sets in the 'west'.

    Retrograde = planet has an axial tilt between 90º and 180º and therefor spins in the opposite direction as it stars. Sun rises in the 'west' sets in the 'east'

    Undefined = planet has an axial tilt of exactly 90º. Therefor, by convention, its spin is neither prograde nor retrograde.

    **Rotation Direction: {planet_rotation_direction}**
    """)
    return


@app.cell
def _(habitable_zone, mo):
    planet_orbital_form = (

    mo.md('''
    ### Rotation Period

    Input how fast your planet spins about it's axis, in Earth hours, here. Aka input your planet's day length.

    Habitable Earth-like planets should have days between about 6 and 48 hours.

    {planet_rotation_period}

    ### Semi-Major-Axis of Orbit

    Input how far out from your star, in AU, your planet orbits. Earth = 1 AU = ~150,000,000 km

    Min/Max is restricted to Habitable Zone.

    {planet_orbital_semi_major_axis}

    ### Eccentricity

    Input your planet's orbital eccentricity here. This is a measure of how elliptical your planets orbit is. The scale goes from 0 to 1.

    0 = orbit is a perfect circle
    1 = orbit is a parabola

    Habitable Earth-like planets should have very low eccentricities to ensure that they orbit within the habitable zone at all times.

    Earth's orbital eccentricity = 0.0167

    {planet_orbital_eccentricity}

    ### Inclination

    How inclined your planets orbit is respect to your primary habitable world's orbital plane.

    Primary habitable world = 0º
    All other worlds = 0 - 180º (the lower the inclination value the better)

    {planet_orbital_inclination}

    ### Longitude of Periapsis

    Input your geocentric longitude of periapsis, in degrees, here. The range here is between 0 and 360 degrees.

    Earth = ~283º

    This is one of the values needed to compute daylight hours (cell C42). You don't really need to know what this is beyond that it, in part, defines the position of your planet's orbit in 3D space.

    You're basically free to choose whatever value you want - as long as it's in the range given above.

    {planet_longitude_periapsis}

    ### Subsolar Longitude

    Input your longitude of the subsolar point at the vernal equinox, in degrees, here. The range here is between 0 and 360 degrees.

    This is another one of the values needed to compute daylight hours (cell C42). The sub solar point is a location on your planet where the star is perceived to be directly overhead in the sky. The subsolar longitude is the line of longitude upon which that point lies. And for the purposes of calculating daylight hours we only care about the point's location at the vernal equinox.

    As above you don't really need to worry too much about the technical stuff here. Just input whatever value you want - as long as it's in the range given above.

    {planet_subsolar_longitude}

    ''')

    .batch(

    planet_rotation_period = mo.ui.slider(start=4, stop=48, step=0.1,value=24, label="Planet's Rotation Period | Earth Hours", full_width=True),

    planet_orbital_semi_major_axis = mo.ui.slider(start=habitable_zone[0], stop=habitable_zone[1], step=0.01,value=1, label="Semi-Major Axis of Orbit | AU", full_width=True),

    planet_orbital_eccentricity = mo.ui.slider(start=0, stop=1, step=0.001,value=0.0167, label="Eccentricity", full_width=True),

    planet_orbital_inclination = mo.ui.slider(start=0, stop=180, step=1,value=0, label="Inclination | Degrees", full_width=True),

    planet_longitude_periapsis = mo.ui.slider(start=0, stop=360, step=1,value=283, label="Core Mass Fraction | %", full_width=True),

    planet_subsolar_longitude = mo.ui.slider(start=0, stop=360, step=1,value=15, label="Subsolar Longitude | Degrees", full_width=True))

    .form(show_clear_button=True, bordered=False)
    )
    planet_orbital_form


    return


@app.cell
def _(mo):
    planet_Athmosphere_form = (

    mo.md('''
    ### Atmospheric Pressure

    Input your planets atmospheric pressure at sea level, in standard atmospheres, here. Earth = 1 atm

    For habitable Earth-like planets, the atmospheric pressure will depend on how much Oxygen is in the atmosphere. Choose an appropriate value for the following list

    10% 02 = 0.75 - 3.40 atm
    20% 02 = 0.48 - 2.72 atm
    30% 02 = 0.34 - 1.84 atm
    40% 02 = 0.27 - 1.36 atm
    50% 02 = 0.23 - 1.09 atm
    60% 02 = 0.20 - 0.88 atm
    70% 02 = 0.18 - 0.75 atm
    80% 02 = 0.16 - 0.68 atm
    90% 02 = 0.15 - 0.65 atm
    100% 02 = 0.14 - 0.61 atm

    {planet_atm_pressure}

    ## Atmospheric Gas Composition

    {planet_atm_o2}
    {planet_atm_co2}
    {planet_atm_ar}

    ''')

    .batch(


    planet_atm_pressure = mo.ui.slider(start=1, stop=100, step=0.1,value=1, label="Atmospheric Pressure | atm", full_width=True),

    planet_atm_o2 = mo.ui.slider(start=1, stop=100, step=0.1,value=33, label="Oxygen O2 | %", full_width=True),
    
    planet_atm_co2 = mo.ui.slider(start=1, stop=100, step=0.1,value=33, label="Carbon Dioxide CO2 | %", full_width=True),
    
    planet_atm_ar = mo.ui.slider(start=1, stop=100, step=0.1,value=33, label="Argon Ar | %", full_width=True))

    .form(show_clear_button=True, bordered=False)
    )
    planet_Athmosphere_form
    return


if __name__ == "__main__":
    app.run()
