import json
import os
import random
from typing import List, Dict, Any, Optional
import heapq
from .Facility import Facility

# Default config file name
CONFIG_FILE = 'map_config.json'

class SandboxMap:
    def __init__(self, sandbox, file_path: str, config_path: Optional[str] = None):
        self.sandbox = sandbox
        self.load(file_path, config_path)

    def load(self, file_path: str, config_path: Optional[str] = None):
        '''
            Load and parse the map from a JSON file and its associated config.
            - file_path: str, path to the world map JSON file
            - config_path: str, optional path to the map config JSON file
        '''
        with open(file_path, 'r') as file:
            data = json.load(file)

        # Determine config path
        base_dir = os.path.dirname(file_path)
        if config_path is None:
            config_ref = data.get('config_ref', CONFIG_FILE)
            config_path = os.path.join(base_dir, config_ref)
        
        ###                Handle config file loading               ###
        # Load config file
        self.config: Dict[str, Any] = {}
        self.area_types: Dict[str, Any] = {}
        self.facility_definitions: Dict[str, Any] = {}
        self.categories: Dict[str, Any] = {}
        
        if os.path.exists(config_path):
            with open(config_path, 'r') as config_file:
                self.config = json.load(config_file)
                self.area_types = self.config.get('area_types', {})
                self.facility_definitions = self.config.get('facility_definitions', {})
                self.categories = self.config.get('categories', {})
        else:
            raise FileNotFoundError(f"Map config file not found: {config_path}")
        
        # Build reverse lookup: id -> area_type_key
        self._id_to_area_type: Dict[int, str] = {}
        for area_key, area_config in self.area_types.items():
            area_id = area_config.get('id')
            if area_id is not None:
                self._id_to_area_type[area_id] = area_key
        
        self.height: int = len(data['grids'])
        self.width: int = len(data['grids'][0]) if self.height > 0 else 0

        self.grids: List[List[int]] = data['grids']
        self.map_name: str = data.get('name', 'Unknown Map')
        self.map_description: str = data.get('description', '')

        # Build palette from map's 'areas' section + area_types config
        # New format: "areas" maps custom IDs to area type keys using the unified field name `type`
        self.palette: Dict[int, Dict[str, Any]] = {}

        # First, add base area types (road=0, grass=1) from config
        for area_key, area_config in self.area_types.items():
            area_id = area_config.get('id')
            if area_id is not None and area_id < 100:  # Base types have ID < 100
                self.palette[area_id] = {
                    'type': area_key,  # area type key (naming standard)
                    'display_name': area_config.get('display_name', area_key),
                    'colour': area_config.get('colour', [0.5, 0.5, 0.5]),
                    'walled': area_config.get('walled', True),
                    'category': area_config.get('category', 'unknown'),
                }

        ###                Handle actual map data              ###
        # Then, add custom areas from map's 'areas' section
        for key, value in (data.get('areas') or data.get('palette') or {}).items():
            tile_id = int(key)
            area_type_key = value.get('area_type')
            if area_type_key not in self.area_types:
                raise ValueError(f"Area type '{area_type_key}' referenced by area id {tile_id} not found in config")

            area_config = self.area_types.get(area_type_key, {})

            # Merge area config with palette entry. `type` is always the area type key; `display_name` is the human label.
            self.palette[tile_id] = {
                'type': area_type_key,
                'display_name': value.get('name', area_config.get('display_name', str(tile_id))),
                'colour': area_config.get('colour', [0.5, 0.5, 0.5]),
                'walled': area_config.get('walled', True),
                'category': area_config.get('category', 'unknown'),
            }
        
        # Allow missing facility list in map JSON
        self.facilities: List = data.get('facility', []) if isinstance(data.get('facility', []), list) else []

        facilities = []
        for f in self.facilities:
            properties = self.facility_definitions[f.get("name")]
            facilities.append(Facility(self, properties, **f))

        self.facilities = facilities

        try:
            self.validate()
        except ValueError as e:
            pass

    def get_raw(self) -> dict:
        '''
            Get the raw map data as a dictionary.
            Returns a dictionary containing "grids", "palette", "facility_definitions", and "facility".
        '''
        return {
            "grids": self.grids,
            "palette": self.palette,
            "facility_definitions": self.facility_definitions,
            "facility": self.get_facilities_raw(),
            "area_types": self.area_types,
            "categories": self.categories,
            "width": self.width,
            "height": self.height,
            "name": self.map_name,
            "description": self.map_description
        }
    
    def get_config(self) -> dict:
        '''
            Get the map configuration (area types, facility definitions, categories).
            Returns the configuration data for frontend to dynamically load.
        '''
        return {
            "version": self.config.get('version', 1),
            "area_types": self.area_types,
            "facility_definitions": self.facility_definitions,
            "categories": self.categories
        }
    
    def get_random_coordinate(self) -> List[int]:
        '''
            Get a random valid location (x, y) on the map that is not walled.
            Returns a list [x, y] representing the coordinates.
        '''
        valid_positions = []
        for y in range(self.height):
            for x in range(self.width):
                tile_id = self.grids[y][x]
                tile_info = self.palette.get(abs(tile_id), {})
                if self.is_grid_occupied(x, y):
                    continue
                if tile_info and not tile_info.get("walled", True):
                    valid_positions.append([x, y])
        
        if not valid_positions:
            raise ValueError("No valid non-walled positions found on the map.")
        
        return random.choice(valid_positions)

    def get_areas(self) -> List:
        '''
            Extract and return all defined areas from the map.
            Returns a list of area dictionaries from the palette with id >= 100.
        '''
        areas = self.palette.items()
        areas = [area for id, area in areas if id >= 100]
        areas = [(area.get("display_name", "unknown"), area.get("type", "unknown")) for area in areas]
        areas = [dict([("area", name), ("facilities_in_area", self.get_area_info(area)) ]) for name, area in areas]
        return areas
    
    def get_area_info(self, area_name: str) -> List:
        '''
            Get all facilities located within a specific area.
            - area_name: str, the name of the area to check
            Returns a list of facility instances within the specified area.
        '''
        area_name = self.get_area_type_by_name(area_name)
        facilities_in_area = []
        for facility in self.facilities:
            x, y = facility.x, facility.y
            if not self.is_position_in_bounds(x, y):
                continue
            tile_id = self.grids[y][x]
            tile_id = abs(tile_id)  # Handle negative IDs for entries
            area_info = self.palette.get(tile_id, {})
            if area_info.get("type") == area_name or area_info.get("display_name") == area_name:
                # Avoid duplicates
                if not facility.display_name in facilities_in_area:
                    facilities_in_area.append(facility.display_name)
        facilities_in_area.append(area_name)
        return facilities_in_area
    
    def get_facilities_raw(self) -> List:
        values = []
        for facility in self.facilities:
            values.append({
                "name": facility.name,
                "x": facility.x,
                "y": facility.y,
                "rotation": facility.rotation,
                "display_name": facility.display_name,
                "colour": facility.colour,
                "dimension": facility.dimension,
                "center": facility.center,
                "allowed_category": facility.allowed_category,
                "category": facility.category
            })
        return values
    
    def get_area_type_by_name(self, name: str) -> Optional[str]:
        for area_id, area_info in self.palette.items():
            if area_info.get("display_name") == name or area_info.get("type") == name:
                return area_info.get("type")
        return name

    def get_coordinate(self, area_name: str, facility_name: str) -> List[int]:
        '''
            Get the coordinates of a specific facility within a given area.
            - area_name: str, the name of the area
            - facility_name: str, the name of the facility
            Returns a list [x, y] representing the coordinates, or [0, 0] if not found.
        '''
        # print(f"Getting coordinate for area: {area_name}, facility: {facility_name}")
        area_name = self.get_area_type_by_name(area_name)
        area_name = area_name.strip().lower()
        facility_name = facility_name.strip().lower()

        # Exact match search
        for facility in self.facilities:
            x, y = facility.x, facility.y
            if not self.is_position_in_bounds(x, y):
                continue
            tile_id = self.grids[y][x]
            tile_id = abs(tile_id)  # Handle negative IDs for entries
            area_info = self.palette.get(tile_id, {})
            if area_info.get("type", "").strip().lower() == area_name or area_info.get("display_name", "").strip().lower() == area_name:
                if facility.name.strip().lower() == facility_name or facility.display_name.strip().lower() == facility_name:
                    return facility.get_random_available_grid()

        # Fallback: return random coordinate within the area
        candidates = []
        secondary_candidates = []
        for y in range(len(self.grids)):
            for x in range(len(self.grids[y])):
                tile_id = self.grids[y][x]
                tile_id = abs(tile_id)
                area_info = self.palette.get(tile_id, {})
                if area_info.get("type", "").strip().lower() == area_name or area_info.get("display_name", "").strip().lower() == area_name:
                    if self.get_facility_on_grid(x, y):
                        continue
                    if self.is_grid_occupied(x, y):
                        continue
                    if not self.is_grid_flavoured(x, y):
                        secondary_candidates.append([x, y])
                        continue
                    candidates.append([x, y])
        if candidates:
            return random.choice(candidates)
        if secondary_candidates:
            return random.choice(secondary_candidates)
        raise ValueError(f"Facility {facility_name} in area {area_name} not found on the map. Try call get_map_info to check available areas and facilities.")

    def validate(self):
        '''
            Validate the map structure and contents.
            Raises ValueError if any validation check fails.
        '''
        if len(self.grids) != self.height: raise ValueError(f"Map height {len(self.grids)} does not match expected height {self.height}")
        for y in range(self.height):
            if len(self.grids[y]) != self.width: raise ValueError(f"Row {y} length {len(self.grids[y])} does not match expected width {self.width}")
            for x in range(self.width):
                # print("Validating tile at:", x, y)
                tile_id = self.grids[y][x]
                if tile_id < 0:
                    enterable = False
                    for x2, y2 in [(y-1, x), (y+1, x), (y, x-1), (y, x+1)]:
                    # Beware: x and y are flipped in grids[y][x]!!!
                        if not self.is_position_in_bounds(y2, x2): continue
                        neighbor_id = abs(self.grids[x2][y2])
                        neighbor_info = self.palette.get(neighbor_id)
                        if (neighbor_info and not neighbor_info.get("walled")) or self.grids[x2][y2] < 0:
                            enterable = True
                            break
                    if not enterable:
                        raise ValueError(f"Entry tile at position (x = {x}, y = {y}) is not adjacent to any non-walled tile")
                tile_id = abs(tile_id)  # Handle negative IDs for entries
                if not any(id == tile_id for id in self.palette.keys()):
                    raise ValueError(f"Tile ID {tile_id} at position (x = {x}, y = {y}) not found in palette")

        occupied_cells: Dict[tuple, str] = {}

        for facility in self.facilities:
            if not self.is_facility_instance(facility):
                raise ValueError(f"Facility instance {facility} is not valid")
            name = facility.name
            x, y = facility.x, facility.y
            rotation = facility.rotation
            if not self.is_facility_placeable(name, x, y, rotation):
                raise ValueError(f"Facility {name} at position ({x}, {y}) with rotation {rotation} cannot be placed on the map")

            # Collision/out-of-bounds check using occupied footprint
            for cell in self._facility_cells(name, x, y, rotation):
                cx, cy = cell
                if not self.is_position_in_bounds(cx, cy):
                    raise ValueError(f"Facility {name} occupies out-of-bounds cell ({cx}, {cy})")
                if cell in occupied_cells:
                    other = occupied_cells[cell]
                    raise ValueError(f"Facility {name} at ({x}, {y}) overlaps with facility {other} at cell ({cx}, {cy})")
                occupied_cells[cell] = name
    
    def is_position_in_bounds(self, x: int, y: int) -> bool:
        '''
            Check if a position is within the map bounds.
            - x: int, x-coordinate
            - y: int, y-coordinate
            Returns True if within bounds, False otherwise.
        '''
        return 0 <= x < self.width and 0 <= y < self.height
    
    def is_grid_occupied(self, x: int, y: int) -> bool:
    #     if not hasattr(self.sandbox, 'agent_objects'):
    #         return False
        if not hasattr(self.sandbox, 'agent_objects'):
            return False
        for agent in self.sandbox.agent_objects:
            if agent.current_position:
                if (agent.current_position[0], agent.current_position[1]) == (x, y):
                    return True
        return False
    
    def get_nearest_unoccupied(self, x: int, y: int) -> List[int]:
        area = self.grids[y][x]
        secondary_candidates = []

        for radius in range(1, 3):
            for dy in range(-radius, radius + 1):
                for dx in range(-radius, radius + 1):
                    # use manhattan distance for radius
                    if abs(dx) + abs(dy) != radius:
                        continue
                    nx, ny = x + dx, y + dy
                    if not self.is_position_in_bounds(nx, ny):
                        continue
                    if self.grids[ny][nx] != area:
                        continue
                    if not self.is_grid_flavoured(nx, ny):
                        secondary_candidates.append((nx, ny))
                        continue
                    if not self.is_grid_occupied(nx, ny):
                        return [nx, ny]
                    
        # Choose a random unflavoured tile if no flavoured tile is available
        if secondary_candidates:
            return random.choice(secondary_candidates)
        return [x, y]  # fallback to original position if no unoccupied cell found nearby
    
    def is_grid_flavoured(self, x: int, y: int) -> bool:
        """ We define "flavoured" tiles as those that is not at boundary to avoid standing near walls. """
        tile_id = self.grids[y][x]
        for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1), (1, 1), (1, -1), (-1, 1), (-1, -1)]:
            nx, ny = x + dx, y + dy
            if not self.is_position_in_bounds(nx, ny):
                continue
            neighbor_id = self.grids[ny][nx]
            if neighbor_id != tile_id:
                return False
        return True

    def is_facility_defined(self, facility: str) -> bool:
        '''
            Check if a facility is defined in the facility_definitions section.
            A valid facility MUST have: center, dimension (both are required fields).
            - facility: str, name of the facility as defined in facility_definitions
            Returns True if defined and valid, False otherwise.
        '''
        if facility not in self.facility_definitions:
            return False
        
        fdef = self.facility_definitions[facility]
        
        # Check required fields: dimension and center
        dimension = fdef.get("dimension")
        if dimension is None or not isinstance(dimension, list) or len(dimension) != 2:
            return False
        
        center = fdef.get("center")
        if center is None or not isinstance(center, list) or len(center) != 2:
            return False
        
        # Validate center is within dimension bounds
        if center[0] < 0 or center[0] >= dimension[0]:
            return False
        if center[1] < 0 or center[1] >= dimension[1]:
            return False
        
        return True
    
    def is_facility_instance(self, facility_instance) -> bool:
        '''
            Check if a facility instance is valid.
            - facility_instance: dict, MUST contain "name", "x", "y", and "rotation"
            Returns True if valid, False otherwise.
        '''
        if not isinstance(facility_instance.name, str):
            return False
        if not isinstance(facility_instance.x, int) or not isinstance(facility_instance.y, int):
            return False
        if not isinstance(facility_instance.rotation, int) or facility_instance.rotation not in range(0, 4):
            return False
        return True

    def is_facility_placeable(self, facility: str, x: int, y: int, rotation: int) -> bool:
        '''
            Check if a facility can be placed at a given position with a given rotation.
            Also validates that ALL parts of the facility are within the same area.
            - facility: str, name of the facility as defined in the "facility" section
            - x: int, x-coordinate on the map (center position)
            - y: int, y-coordinate on the map (center position)
            - rotation: int, 0 (N), 1 (E), 2 (S), 3 (W)
            Returns True if placeable, False otherwise.
        '''
        if not self.is_position_in_bounds(x, y):
            return False
        if rotation not in range(0, 4):
            return False

        if not self.is_facility_defined(facility):
            return False
        
        center = self.facility_definitions[facility]["center"]
        dimension = self.facility_definitions[facility]["dimension"]
        allowed_categories = self.facility_definitions[facility].get("allowed_category", [])

        palette_id = self.grids[y][x]

        # Facility with negative palette_id is an entry and cannot be placed
        if palette_id < 0:
            return False
        
        # Get the area info at center position
        center_area_info = self.palette.get(abs(palette_id), {})
        center_category = center_area_info.get("category", "")
        # Check if facility is allowed in this area category
        if allowed_categories and center_category not in allowed_categories:
            return False 

        for j in range(dimension[1]):
            for i in range(dimension[0]):
                # Each rotation step rotates 90 degrees clockwise
                _x = i - center[0]
                _y = j - center[1]
                if rotation == 1:  # 90 degrees clockwise
                    _x, _y = _y, -_x
                elif rotation == 2:  # 180 degrees
                    _x, _y = -_x, -_y
                elif rotation == 3:  # 270 degrees clockwise
                    _x, _y = -_y, _x
                _x += x
                _y += y
                
                # Check if position is within map bounds
                if not self.is_position_in_bounds(_x, _y):
                    return False
                
                # Get the tile at this position
                cell_palette_id = self.grids[_y][_x]
                
                # Cannot place on entry tiles (negative IDs)
                if cell_palette_id < 0:
                    return False
                
                # Check that ALL parts of the facility are within the SAME area instance
                # This ensures facilities don't span across different areas
                if abs(cell_palette_id) != abs(palette_id):
                    return False
                
                # Additionally check that the area type allows this facility
                cell_area_info = self.palette.get(abs(cell_palette_id), {})
                cell_category = cell_area_info.get("category", "")
                if allowed_categories and cell_category not in allowed_categories:
                    return False

        return True
    
    def get_facility_on_grid(self, x: int, y: int):
        for f in self.facilities:
            if f.grid_in_facility(x, y):
                return f
        return None

    def _facility_cells(self, facility: str, x: int, y: int, rotation: int) -> List[tuple]:
        '''Return all grid cells occupied by the facility (after rotation).'''
        fdef = self.facility_definitions[facility]
        dimension = fdef.get("dimension", [1, 1])
        center = fdef.get("center", [0, 0])
        occupied_cells: List[tuple] = []

        for j in range(dimension[1]):
            for i in range(dimension[0]):
                _x = i - center[0]
                _y = j - center[1]
                if rotation == 1:  # 90 degrees anticlockwise
                    _x, _y = _y, -_x
                elif rotation == 2:  # 180 degrees
                    _x, _y = -_x, -_y
                elif rotation == 3:  # 270 degrees anticlockwise
                    _x, _y = -_y, _x
                _x += x
                _y += y
                occupied_cells.append((_x, _y))
        return occupied_cells
    
    # -- Navigation Tools -- #
    def pathfind(self, start: List[int], end: List[int]) -> List[List[int]]:
        '''
            Find a path from start to end using A* algorithm.
            - start: List[int], [x, y] starting position
            - end: List[int], [x, y] ending position
            Returns a list of [x, y] positions representing the path, or empty list if no path found.
        '''
        if (
            start is None
            or end is None
            or not isinstance(start, (list, tuple))
            or not isinstance(end, (list, tuple))
            or len(start) < 2
            or len(end) < 2
        ):
            raise ValueError(f"Invalid start/end position for pathfind: start={start}, end={end}")

        if not self.is_position_in_bounds(end[0], end[1]):
            return []
        if not self.is_position_in_bounds(start[0], start[1]):
            return [[end[0], end[1]]]

        def heuristic(a, b) -> int:
            return abs(a[0] - b[0]) + abs(a[1] - b[1])
        
        def cost_function(cx, cy, nx, ny):
            # Base cost: Manhattan distance
            dx = abs(nx - cx)
            dy = abs(ny - cy)
            base_cost = dx + dy

            if self.get_facility_on_grid(nx, ny):
                base_cost += 10  # Penalty for going through facilities

            if not self.is_grid_flavoured(nx, ny):
                base_cost += 1  # Additional penalty for non-flavoured tiles

            # Area of the same ID is passable
            tile_c = self.grids[ny][nx]
            tile_n = self.grids[cy][cx]
            if abs(int(self.grids[cy][cx])) == abs(int(self.grids[ny][nx])):
                return base_cost
            
            # Walled tiles are impassable
            if (self.palette.get(abs(tile_c), {}).get("walled") and tile_c >= 0) or (self.palette.get(abs(tile_n), {}).get("walled") and tile_n >= 0):
                return float('inf')
            
            return base_cost
        
        # Neighbor grids
        directions = [(0,1), (1,0), (0,-1), (-1,0)]  # cardinal directions

        # Priority queue: (f_score, g_score, x, y, parent)
        open_set = []
        heapq.heappush(open_set, (0 + heuristic(start, end), 0, start[0], start[1], None))
        
        # Track visited nodes and their best cost
        came_from = {}
        g_score = {(start[0], start[1]): 0}
        visited = set()
        
        while open_set:
            _, current_g, x, y, parent = heapq.heappop(open_set)
            
            if (x, y) == (end[0], end[1]):
                # Reconstruct path (return as list of [x, y] for JSON consistency)
                path = []
                current = (x, y)
                while current is not None:
                    cx, cy = current
                    path.append([cx, cy])
                    current = came_from.get(current)
                return path[::-1]  # reverse to get start -> goal
            
            if (x, y) in visited:
                continue
            visited.add((x, y))
            came_from[(x, y)] = parent if parent else None
            
            for dx, dy in directions:
                nx, ny = x + dx, y + dy
                
                if not self.is_position_in_bounds(nx, ny):
                    continue
                if (nx, ny) in visited:
                    continue
                    
                move_cost = cost_function(x, y, nx, ny)
                if move_cost == float('inf'):
                    continue  # impassable
                tentative_g = current_g + move_cost
                
                if (nx, ny) not in g_score or tentative_g < g_score[(nx, ny)]:
                    g_score[(nx, ny)] = tentative_g
                    f_score = tentative_g + heuristic((nx, ny), end)
                    came_from[(nx, ny)] = (x, y)
                    heapq.heappush(open_set, (f_score, tentative_g, nx, ny, (x, y)))

        import logging
        logging.getLogger(__name__).warning(f"No path found between {start} and {end} (possible map design error or blocked tile)")
        return []  # No path found

    def _get_area_type_indoor_status(self, tile_id: int) -> bool:
        """
            Get whether an area type is indoor or outdoor.
            - tile_id: int, the tile ID (sign is ignored)
            Returns True if indoor, False if outdoor.
        """
        abs_tile_id = abs(tile_id)
        palette_info = self.palette.get(abs_tile_id, {})
        area_type_key = palette_info.get("type", "")
        
        # Get indoor status from area_types config
        if area_type_key and area_type_key in self.area_types:
            area_config = self.area_types[area_type_key]
            return area_config.get("indoor", False)
        
        # Fallback: if no area type found, return False (outdoor)
        return False
    
    def is_blocked(self, x: int, y: int) -> bool:
        """
            Check if a position is blocked (walled or out of bounds).
            This is a basic check for impassability.
        """
        if not (0 <= x < self.width and 0 <= y < self.height):
            return True
        tile_id = self.grids[y][x]
        return self.palette.get(abs(tile_id), {}).get("walled", True)

    def has_line_of_sight(self, start: List[int], end: List[int]) -> bool:
        """
            Check line of sight between two positions using Bresenham's Line Algorithm.
            
            Rules:
            - Indoor tiles (id >= 100): Block when moving between different area IDs,
              UNLESS there's a sign change (entry passage: -ve to +ve or +ve to -ve).
            - Outdoor tiles (id < 100): Block when moving to a different area ID,
              UNLESS the target is also outdoor OR there's a sign change.
            
            - start: List[int], [x, y] starting position
            - end: List[int], [x, y] ending position
            Returns True if there's line of sight, False otherwise.
        """
        x0, y0 = start
        x1, y1 = end
        
        # Get the starting tile's area info
        start_tile_id = self.grids[y0][x0]
        start_is_indoor = self._get_area_type_indoor_status(start_tile_id)
        
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        x, y = x0, y0
        sx = -1 if x0 > x1 else 1
        sy = -1 if y0 > y1 else 1
        
        prev_tile_id = start_tile_id
        
        if dx > dy:
            err = dx / 2.0
            while x != x1:
                # Move to next position
                err -= dy
                if err < 0:
                    y += sy; err += dx
                x += sx
                
                # Check if blocked
                if not (0 <= x < self.width and 0 <= y < self.height):
                    return False
                
                current_tile_id = self.grids[y][x]
                
                # Check if there's a blocking transition
                if not self._can_traverse(prev_tile_id, current_tile_id):
                    return False
                
                prev_tile_id = current_tile_id
        else:
            err = dy / 2.0
            while y != y1:
                # Move to next position
                err -= dx
                if err < 0:
                    x += sx; err += dy
                y += sy
                
                # Check if blocked
                if not (0 <= x < self.width and 0 <= y < self.height):
                    return False
                
                current_tile_id = self.grids[y][x]
                
                # Check if there's a blocking transition
                if not self._can_traverse(prev_tile_id, current_tile_id):
                    return False
                
                prev_tile_id = current_tile_id
                
        return True
    
    def _can_traverse(self, from_tile_id: int, to_tile_id: int) -> bool:
        """
            Check if traversal is allowed between two tiles.
            
            Rules:
            - Sign change (entry passage): Always allowed (-ve to +ve or +ve to -ve)
            - Same area ID: Always allowed (ignoring sign)
            - Different area IDs:
              * If source is indoor: Blocked (different ID)
              * If source is outdoor: Only blocked if target is also indoor
            
            - from_tile_id: int, the source tile ID (can be negative)
            - to_tile_id: int, the target tile ID (can be negative)
            Returns True if traversal is allowed, False if blocked.
        """
        # Sign change (entry): Always allowed
        from_sign = from_tile_id >= 0
        to_sign = to_tile_id >= 0
        if from_sign != to_sign:
            return True
        
        # Get absolute IDs
        from_abs_id = abs(from_tile_id)
        to_abs_id = abs(to_tile_id)
        
        # Same area: Always allowed
        if from_abs_id == to_abs_id:
            return True
        
        # Different area IDs
        from_is_indoor = self._get_area_type_indoor_status(from_tile_id)
        
        if from_is_indoor:
            # Indoor: blocked when moving to different ID
            return False
        else:
            # Outdoor: blocked only when moving to an indoor area
            to_is_indoor = self._get_area_type_indoor_status(to_tile_id)
            return not to_is_indoor

    def get_tiles(self) -> dict:
            '''
                Get the map data in tile-based format for frontend consumption.
                Returns a dictionary with tiles2D array and palette information.
            '''
            # Helper function to convert RGB float [0..1] to hex string
            def rgb_to_hex(rgb_list):
                if not isinstance(rgb_list, list) or len(rgb_list) < 3:
                    return None
                def to_byte(v):
                    try:
                        v = float(v)
                    except Exception:
                        v = 0.0
                    if v < 0: v = 0.0
                    if v > 1: v = 1.0
                    return int(round(v * 255))
                padded = (rgb_list + [0, 0, 0])[:3]
                r, g, b = [to_byte(c) for c in padded]
                return f"#{r:02x}{g:02x}{b:02x}"

            palette_array = []
            for tile_id, tile_info in self.palette.items():
                # Determine color: derive from 'colour' RGB list
                color_value = rgb_to_hex(tile_info.get("colour"))
                if not color_value:
                    color_value = "#3c8d2f"
                
                # Get indoor status from area_types config
                area_type_key = tile_info.get("type", "")
                indoor_status = False
                if area_type_key and area_type_key in self.area_types:
                    indoor_status = self.area_types[area_type_key].get("indoor", False)
                
                palette_array.append({
                    "tileId": tile_id,
                    "type": tile_info.get("type", "unknown"),  # area type key
                    "displayName": tile_info.get("display_name", str(tile_id)),
                    "color": color_value,
                    "walled": tile_info.get("walled", True),
                    "category": tile_info.get("category", "unknown"),
                    "indoor": indoor_status,
                })
            
            # Enrich facility instances with info from facility_definitions
            enriched_facilities = []
            for f in self.facilities:
                facility_name = f.name
                colour_hex = f.colour
                dimension = f.dimension
                center = f.center
                allowed_categories = f.allowed_category
                
                enriched = {
                    "name": f.name,
                    "x": f.x,
                    "y": f.y,
                    "rotation": f.rotation,
                    "colour": colour_hex or "#808080",
                    "displayName": f.display_name,
                    "dimension": dimension,
                    "center": center,
                    "allowedCategory": allowed_categories,
                    "category": f.category
                }
                enriched_facilities.append(enriched)
            
            return {
                "version": 1,
                "width": self.width,
                "height": self.height,
                "cellSize": 8,
                "tiles2D": self.grids,
                "palette": palette_array,
                "meta": {
                    "facility": enriched_facilities,
                    "facilityDefinitions": self._get_facility_definitions_for_frontend(),
                    "areaTypes": self._get_area_types_for_frontend(),
                    "name": self.map_name,
                    "description": self.map_description
                }
            }
        
    def _get_facility_definitions_for_frontend(self) -> dict:
        '''Helper to format facility definitions for frontend consumption'''
        def rgb_to_hex(rgb_list):
            if not isinstance(rgb_list, list) or len(rgb_list) < 3:
                return "#808080"
            def to_byte(v):
                try:
                    v = float(v)
                except Exception:
                    v = 0.0
                if v < 0: v = 0.0
                if v > 1: v = 1.0
                return int(round(v * 255))
            padded = (rgb_list + [0, 0, 0])[:3]
            r, g, b = [to_byte(c) for c in padded]
            return f"#{r:02x}{g:02x}{b:02x}"
        
        result = {}
        for name, fdef in self.facility_definitions.items():
            allowed_categories = fdef.get("allowed_category", [])
            result[name] = {
                "displayName": fdef.get("display_name", name),
                "colour": rgb_to_hex(fdef.get("colour")),
                "dimension": fdef.get("dimension", [1, 1]),
                "center": fdef.get("center", [0, 0]),
                "allowedCategory": allowed_categories,
                "category": fdef.get("category", "unknown"),
            }
        return result
        
    def _get_area_types_for_frontend(self) -> dict:
        '''Helper to format area types for frontend consumption'''
        def rgb_to_hex(rgb_list):
            if not isinstance(rgb_list, list) or len(rgb_list) < 3:
                return "#808080"
            def to_byte(v):
                try:
                    v = float(v)
                except Exception:
                    v = 0.0
                if v < 0: v = 0.0
                if v > 1: v = 1.0
                return int(round(v * 255))
            padded = (rgb_list + [0, 0, 0])[:3]
            r, g, b = [to_byte(c) for c in padded]
            return f"#{r:02x}{g:02x}{b:02x}"
        
        result = {}
        for name, atype in self.area_types.items():
            result[name] = {
                "displayName": atype.get("display_name", name),
                "colour": rgb_to_hex(atype.get("colour")),
                "walled": atype.get("walled", True),
                "category": atype.get("category", "unknown"),
            }
        return result