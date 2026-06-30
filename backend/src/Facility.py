

'''
Docstring for backend.src.Facility
A class representing a facility in the simulation.
  "name": "tree",
  "x": 36,
  "y": 27,
  "rotation": 0
  "table": {
    "display_name": "Table",
    "colour": [0.7, 0.5, 0.3],
    "dimension": [2, 2],
    "center": [0, 0],
    "allowed_category": ["residential", "education", "commercial"],
    "category": "furniture"
  },
'''

import math
from src.SimulationLogger import get_logger


class Facility:
  def __init__(self, sandbox_map, properties: dict, **kwargs):
    self.name: str = kwargs.get("name", "")
    self.x: int = kwargs.get("x", 0)
    self.y: int = kwargs.get("y", 0)
    self.rotation = kwargs.get("rotation", 0)

    if not self.name or not self.x or not self.y:
      raise ValueError("Facility must have 'name', 'x', and 'y' defined.")

    self.display_name = properties.get("display_name", self.name)
    self.colour = properties.get("colour", [1, 1, 1])
    self.dimension = properties.get("dimension", [1, 1])
    self.center = properties.get("center", [0, 0])
    self.allowed_category = properties.get("allowed_category", [])
    self.category = properties.get("category", "unknown")
    
    self.map = sandbox_map

    # Optional properties
    self.max_agents = properties.get("max_agents", -1)
    self.emit_events = properties.get("emit_events", [])
    self.end_events = properties.get("end_events", [])

    if self.rotation == 0:
      self.start_x = self.x - self.center[0]
      self.start_y = self.y - self.center[1]
    elif self.rotation == 1:
      self.start_x = self.x - self.center[1]
      self.start_y = self.y + self.center[0]
    elif self.rotation == 2:
      self.start_x = self.x + self.center[0]
      self.start_y = self.y + self.center[1]
    elif self.rotation == 3:
      self.start_x = self.x + self.center[1]
      self.start_y = self.y - self.center[0]

  def grid_in_facility(self, x: int, y: int) -> bool:
    if self.start_x <= x < self.start_x + self.dimension[0] and self.start_y <= y < self.start_y + self.dimension[1]:
      return True
    return False

  def get_grids_in_range(self):
    available_grids = []
    # Iterate through the facility dimension to find available grids
    if self.max_agents > 0:
      for x in range(self.start_x, self.start_x + self.dimension[0]):
        for y in range(self.start_y, self.start_y + self.dimension[1]):
          if self.map.grids[y][x] == self.map.grids[self.y][self.x]:
            available_grids.append((x, y))
    else:
      # Set the available grids to the surrounding grids
      for x in range(self.start_x - 1, self.start_x + self.dimension[0] + 1):
        for y in range(self.start_y - 1, self.start_y + self.dimension[1] + 1):
          # Skip grids inside the facility
          if self.grid_in_facility(x, y): continue
          # Skip corners
          if x == self.start_x - 1 and y == self.start_y - 1: continue
          if x == self.start_x + self.dimension[0] and y == self.start_y - 1: continue
          if x == self.start_x - 1 and y == self.start_y + self.dimension[1]: continue
          if x == self.start_x + self.dimension[0] and y == self.start_y + self.dimension[1]: continue
          # Check if the grid is walkable
          if self.map.grids[y][x] == self.map.grids[self.y][self.x]:
            available_grids.append((x, y))
    # print(f"Grids in range for facility {self.name} at ({self.x}, {self.y}): {available_grids}")
    return available_grids

  def get_random_available_grid(self):
    available_grids = self.get_grids_in_range()
    agent_count = 0
    for grid in available_grids:
      if self.map.is_grid_occupied(grid[0], grid[1]):
        available_grids.remove(grid)
        agent_count += 1
        print(f"Grid {grid} is occupied, removing from available grids. Current agent count: {agent_count}")
      if grid[0] != self.x and grid[1] != self.y and self.map.get_facility_on_grid(grid[0], grid[1]) is not None:
        available_grids.remove(grid)
      if self.max_agents > 0 and agent_count >= self.max_agents:
        get_logger().warning(f"Facility {self.name} at ({self.x}, {self.y}) has reached max agents limit.")
        return None
    if not available_grids:
      return None
    if (self.x, self.y) in available_grids:
      get_logger().debug(f"Facility {self.name} at ({self.x}, {self.y}) returning its own position as available grid.")
      return (self.x, self.y)
    def selection_criteria(coord):
      # Prefer downwards (pi/2) direction
      facility_facing = ((self.rotation + 1) * math.pi / 2) % (2 * math.pi)
      rotation_score = (math.atan2(coord[1] - self.y, coord[0] - self.x) - facility_facing) % (2 * math.pi)
      alignment_score = 0 if rotation_score % math.pi == 0 else 1
      flavour_score = 0 if self.map.is_grid_flavoured(coord[0], coord[1]) else 1
      alignment_score *= 10
      flavour_score *= 100
      return rotation_score + alignment_score + flavour_score

    # Sort by angle (downwards preference) and rotation
    available_grids.sort(key=selection_criteria)
    # print(f"Available grids for facility {self.name} at ({self.x}, {self.y}): {available_grids}")
    get_logger().debug(f"Sorted available grids for facility {self.name} at ({self.x}, {self.y}): {available_grids}")
    return available_grids[0]