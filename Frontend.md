# Changes for the Frontend

- "GIF Animations" was only a helper expression. They look nice as they are, but in the background we do not necessarily need a GIF. In the browser a live animation would be much more feasable. 
  - GIF can be implemented as an export functionality later on.
- The Animation should also contain the habitable zone.
- The Objects in the Animation should resemble the color, if there is a color property.
  - Star -> Star Color, Planet - Sky Color
  - Moons per default grey
  - Planets without atmosphere a darker grey
- Make another tab "Live View", which shows the Solar System Animation Fullscreen and displays information about the objects on hover tooltips.
- Add a second row to the menu for Commands, such as 
  - "Load World"
  - "Save World"
  - "Load Default"



# Additions to the backend

- The Atmosphere Model needs a "sky_color" property, which calculates the color of the sky, seen from the ground. 
