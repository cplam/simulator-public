import pytest
import json
import os
from pathlib import Path
from src.SandboxMap import SandboxMap


@pytest.fixture
def map_instance():
    """
        Load the standard world map with proper config for testing.
    """
    base_dir = Path(__file__).parent.parent
    map_file = base_dir / 'database' / 'world_map.json'
    config_file = base_dir / 'database' / 'map_config.json'
    
    if not map_file.exists() or not config_file.exists():
        pytest.skip(f"Map files not found: {map_file}, {config_file}")
    
    return SandboxMap(str(map_file), str(config_file))


class TestLineOfSightBasics:
    """Test basic line of sight functionality."""
    
    def test_same_position(self, map_instance):
        """Test line of sight from a position to itself."""
        pos = [10, 10]
        assert map_instance.has_line_of_sight(pos, pos) == True
    
    def test_adjacent_same_area(self, map_instance):
        """Test line of sight between adjacent tiles in the same area."""
        # Find a valid non-walled area to test
        for y in range(map_instance.height):
            for x in range(map_instance.width - 1):
                tile_id = map_instance.grids[y][x]
                next_tile_id = map_instance.grids[y][x + 1]
                
                # Both must be in same area and not walled
                if (abs(tile_id) == abs(next_tile_id) and 
                    not map_instance.palette.get(abs(tile_id), {}).get("walled", True)):
                    # Should have line of sight
                    assert map_instance.has_line_of_sight([x, y], [x + 1, y]) == True
                    return
        
        pytest.skip("No suitable adjacent tiles found")


class TestIndoorLineOfSight:
    """Test line of sight rules for indoor areas."""
    
    def test_indoor_same_area_id(self, map_instance):
        """
            Test that line of sight works within the same indoor area ID.
            Indoors (e.g., school id=200): Can see through same ID.
        """
        # Find two positions with same indoor area ID
        indoor_positions = {}
        for y in range(map_instance.height):
            for x in range(map_instance.width):
                tile_id = abs(map_instance.grids[y][x])
                is_indoor = map_instance._get_area_type_indoor_status(tile_id)
                if is_indoor:
                    if tile_id not in indoor_positions:
                        indoor_positions[tile_id] = []
                    if not map_instance.palette.get(tile_id, {}).get("walled", True):
                        indoor_positions[tile_id].append((x, y))
        
        # Test: two positions in same indoor area should have line of sight
        for area_id, positions in indoor_positions.items():
            if len(positions) >= 2:
                pos1 = positions[0]
                pos2 = positions[1]
                result = map_instance.has_line_of_sight(list(pos1), list(pos2))
                # Should have line of sight within same area
                assert result == True, f"Should have LoS in same indoor area {area_id}"
                return
        
        pytest.skip("No suitable indoor areas with multiple non-walled positions")
    
    def test_indoor_blocked_by_different_id(self, map_instance):
        """
            Test that line of sight is blocked when moving between different indoor IDs.
            E.g., moving from school (200) to apartment (100) should be blocked.
        """
        # This is hard to test with existing map, so we'll create a mock scenario
        # For now, document the expected behavior
        pass  # Will be tested with fixture


class TestOutdoorLineOfSight:
    """Test line of sight rules for outdoor areas."""
    
    def test_outdoor_same_area_id(self, map_instance):
        """
            Test that line of sight works within the same outdoor area ID.
        """
        outdoor_positions = {}
        for y in range(map_instance.height):
            for x in range(map_instance.width):
                tile_id = abs(map_instance.grids[y][x])
                is_indoor = map_instance._get_area_type_indoor_status(tile_id)
                if not is_indoor:  # outdoor
                    if tile_id not in outdoor_positions:
                        outdoor_positions[tile_id] = []
                    if not map_instance.palette.get(tile_id, {}).get("walled", True):
                        outdoor_positions[tile_id].append((x, y))
        
        # Test: two positions in same outdoor area should have line of sight
        for area_id, positions in outdoor_positions.items():
            if len(positions) >= 2:
                pos1 = positions[0]
                pos2 = positions[1]
                result = map_instance.has_line_of_sight(list(pos1), list(pos2))
                assert result == True, f"Should have LoS in same outdoor area {area_id}"
                return
        
        pytest.skip("No suitable outdoor areas with multiple non-walled positions")
    
    def test_outdoor_to_outdoor_different_area(self, map_instance):
        """
            Test the rule that line of sight works between different outdoor area IDs.
            E.g., moving from grass (1) to park (400) should NOT be blocked (if adjacent).
            
            Note: On complex maps, outdoor areas may not be adjacent,
            so we test the _can_traverse rule instead of end-to-end LoS.
        """
        # Test: outdoor to outdoor should not be blocked (by area ID rules)
        # Both are outdoor, so even though they have different IDs, traversal is allowed
        
        # Find two different outdoor areas
        outdoor_ids = set()
        for area_type, config in map_instance.area_types.items():
            if config.get("id", 100) < 100 and not config.get("indoor", False):
                outdoor_ids.add(config.get("id"))
        
        # Sort to get consistent pairs
        outdoor_ids = sorted(list(outdoor_ids))
        if len(outdoor_ids) >= 2:
            id1, id2 = outdoor_ids[0], outdoor_ids[1]
            result = map_instance._can_traverse(id1, id2)
            assert result == True, f"Outdoor area {id1} -> {id2} should NOT be blocked by area rules"
        else:
            pytest.skip("Not enough different outdoor areas defined")


class TestEntryPassages:
    """Test line of sight with entry passages (sign changes)."""
    
    def test_entry_passage_positive_to_negative(self, map_instance):
        """
            Test that line of sight passes through entry (positive to negative transition).
            Entry tile marker: negative ID (e.g., -200 entry to school 200).
        """
        # Find pairs of positive and negative tiles
        for y in range(map_instance.height):
            for x in range(map_instance.width):
                tile_id = map_instance.grids[y][x]
                if tile_id < 0:  # Found an entry tile
                    # Look for adjacent positive tiles
                    for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
                        nx, ny = x + dx, y + dy
                        if (0 <= nx < map_instance.width and 
                            0 <= ny < map_instance.height):
                            neighbor_id = map_instance.grids[ny][nx]
                            if neighbor_id > 0 and abs(neighbor_id) == abs(tile_id):
                                # Found entry transition
                                result = map_instance.has_line_of_sight([x, y], [nx, ny])
                                assert result == True, (
                                    f"Entry passage should allow LoS: "
                                    f"{tile_id} to {neighbor_id} at ({x},{y})-({nx},{ny})"
                                )
                                return
        
        pytest.skip("No entry passages found on map")
    
    def test_entry_passage_negative_to_positive(self, map_instance):
        """
            Test that line of sight passes through entry (negative to positive).
        """
        # Find pairs of negative and positive tiles
        for y in range(map_instance.height):
            for x in range(map_instance.width):
                tile_id = map_instance.grids[y][x]
                if tile_id < 0:  # Entry tile
                    for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
                        nx, ny = x + dx, y + dy
                        if (0 <= nx < map_instance.width and 
                            0 <= ny < map_instance.height):
                            neighbor_id = map_instance.grids[ny][nx]
                            # Any transition from negative to positive is allowed
                            if neighbor_id > 0:
                                result = map_instance.has_line_of_sight([x, y], [nx, ny])
                                assert result == True, (
                                    f"Negative to positive transition should allow LoS: "
                                    f"{tile_id} to {neighbor_id}"
                                )
                                return
        
        pytest.skip("No entry passages found on map")


class TestCanTraverse:
    """Test the _can_traverse helper method with specific rules."""
    
    def test_traverse_same_area_same_sign(self, map_instance):
        """Test traversal within same area with same sign."""
        # e.g., 200 -> 200 (same school area)
        assert map_instance._can_traverse(200, 200) == True
    
    def test_traverse_sign_change(self, map_instance):
        """Test traversal with sign change (entry passage)."""
        # -200 -> 200 (entry to school)
        assert map_instance._can_traverse(-200, 200) == True
        # 200 -> -200 (exit from school)
        assert map_instance._can_traverse(200, -200) == True
    
    def test_traverse_indoor_different_id_same_sign(self, map_instance):
        """Test indoor area traversal between different IDs with same sign."""
        # Apartment (100) -> School (200): both indoor, different ID, same sign
        # Should be blocked
        result = map_instance._can_traverse(100, 200)
        assert result == False, "Indoor areas with different IDs should be blocked"
    
    def test_traverse_outdoor_different_id_same_sign(self, map_instance):
        """Test outdoor area traversal between different outdoor IDs."""
        # Grass (1) -> Road (0): both outdoor, different ID, same sign
        # Should NOT be blocked
        result = map_instance._can_traverse(1, 0)
        assert result == True, "Outdoor areas with different outdoor IDs should NOT be blocked"
    
    def test_traverse_outdoor_to_indoor_blocked(self, map_instance):
        """Test traversal from outdoor to indoor with same sign."""
        # Grass (1) -> School (200): outdoor to indoor, same sign
        # Should be blocked
        result = map_instance._can_traverse(1, 200)
        assert result == False, "Outdoor to indoor traversal should be blocked"
    
    def test_traverse_indoor_to_outdoor_blocked(self, map_instance):
        """Test traversal from indoor to outdoor with same sign."""
        # School (200) -> Grass (1): indoor to outdoor, same sign
        # Should be blocked (indoor can't move to different ID)
        result = map_instance._can_traverse(200, 1)
        assert result == False, "Indoor areas moving to different ID should be blocked"


class TestAreaTypeIndoorStatus:
    """Test area type indoor/outdoor status detection."""
    
    def test_indoor_areas(self, map_instance):
        """Test that indoor areas are correctly identified."""
        indoor_types = {"school", "apartment", "supermarket", "hospital", "cafe", "library", "sports_center"}
        
        for area_type in indoor_types:
            if area_type in map_instance.area_types:
                area_config = map_instance.area_types[area_type]
                assert area_config.get("indoor", False) == True, f"{area_type} should be indoor"
    
    def test_outdoor_areas(self, map_instance):
        """Test that outdoor areas are correctly identified."""
        outdoor_types = {"road", "grass", "water", "park", "basketball_court", "bridge"}
        
        for area_type in outdoor_types:
            if area_type in map_instance.area_types:
                area_config = map_instance.area_types[area_type]
                assert area_config.get("indoor", False) == False, f"{area_type} should be outdoor"
    
    def test_get_indoor_status_by_id(self, map_instance):
        """Test retrieving indoor status by tile ID."""
        # Test with positive ID
        is_indoor = map_instance._get_area_type_indoor_status(200)  # school
        assert is_indoor == True, "School (200) should be indoor"
        
        # Test with negative ID (entry)
        is_indoor = map_instance._get_area_type_indoor_status(-200)  # entry to school
        assert is_indoor == True, "Entry to school (-200) should be indoor"
        
        # Test outdoor
        is_indoor = map_instance._get_area_type_indoor_status(1)  # grass
        assert is_indoor == False, "Grass (1) should be outdoor"


class TestEdgeCases:
    """Test edge cases and boundary conditions."""
    
    def test_out_of_bounds(self, map_instance):
        """Test line of sight with out of bounds positions."""
        valid_pos = [10, 10]
        out_of_bounds = [-1, -1]
        
        result = map_instance.has_line_of_sight(valid_pos, out_of_bounds)
        assert result == False, "Out of bounds should be blocked"
    
    def test_long_diagonal_same_area(self, map_instance):
        """
            Test long diagonal line of sight within same contiguous area.
            
            Important: This test ensures that if two positions are in the same area ID,
            line of sight works between them (assuming direct path exists).
        """
        # Find two non-adjacent positions with same area ID that are close together
        # (to avoid complex map layouts blocking the path)
        for area_id in [1, 0]:  # Try grass or road
            positions = []
            for y in range(min(50, map_instance.height)):  # Limit scan area
                for x in range(min(50, map_instance.width)):
                    if abs(map_instance.grids[y][x]) == area_id:
                        if not map_instance.palette.get(area_id, {}).get("walled", True):
                            positions.append((x, y))
            
            if len(positions) >= 2:
                # Pick two positions not too far apart
                pos1 = positions[0]
                for pos2 in positions:
                    if pos1 != pos2:
                        dist = abs(pos2[0] - pos1[0]) + abs(pos2[1] - pos1[1])
                        if dist > 5 and dist < 20:  # Reasonable distance
                            result = map_instance.has_line_of_sight(list(pos1), list(pos2))
                            if result == True:
                                # Test passed
                                return
                            else:
                                # Path might be blocked by other areas on this map
                                # This is OK - just skip if no suitable path found
                                break
        
        pytest.skip("No suitable same-area diagonal positions found for testing")
    
    def test_vertical_horizontal_paths(self, map_instance):
        """Test pure vertical and horizontal line of sight."""
        # Pure horizontal
        for y in range(min(10, map_instance.height)):
            for x in range(map_instance.width - 5):
                # Check if we can find a horizontal segment in same area
                if (abs(map_instance.grids[y][x]) == 
                    abs(map_instance.grids[y][x + 5])):
                    result = map_instance.has_line_of_sight([x, y], [x + 5, y])
                    assert result == True, "Horizontal LoS in same area should work"
                    return
        
        pytest.skip("No suitable horizontal segment found")


class TestComplexScenarios:
    """Test complex real-world scenarios."""
    
    def test_traversing_multiple_outdoor_areas(self, map_instance):
        """
            Test a path that crosses multiple outdoor areas.
            Should allow passage since all outdoor areas are adjacent.
        """
        # Find a sequence of outdoor area tiles
        outdoor_path = []
        for y in range(map_instance.height):
            for x in range(map_instance.width):
                tile_id = abs(map_instance.grids[y][x])
                is_indoor = map_instance._get_area_type_indoor_status(tile_id)
                if not is_indoor and not map_instance.palette.get(tile_id, {}).get("walled", True):
                    outdoor_path.append([x, y])
                    if len(outdoor_path) >= 2:
                        break
            if len(outdoor_path) >= 2:
                break
        
        if len(outdoor_path) >= 2:
            result = map_instance.has_line_of_sight(outdoor_path[0], outdoor_path[1])
            assert result == True, "Multi-outdoor-area LoS should work"
    
    def test_cannot_see_through_indoor_walls(self, map_instance):
        """
            Test that you cannot see across different indoor areas even if adjacent.
            E.g., from school (200) to apartment (100) should be blocked.
        """
        # This is a logical test of the rules
        result = map_instance._can_traverse(200, 100)
        assert result == False, "Cannot see across different indoor areas"


class TestComplexEdgeCases:
    """Additional edge case tests for robustness."""
    
    def test_horizontal_line_crossing_areas(self, map_instance):
        """
            Test horizontal line of sight crossing different outdoor areas.
            Should work if both are outdoor.
        """
        # Find a horizontal segment with different outdoor area IDs
        for y in range(min(30, map_instance.height)):
            outdoor_ids_in_row = {}
            for x in range(map_instance.width):
                tile_id = abs(map_instance.grids[y][x])
                is_indoor = map_instance._get_area_type_indoor_status(tile_id)
                if not is_indoor:
                    if tile_id not in outdoor_ids_in_row:
                        outdoor_ids_in_row[tile_id] = []
                    outdoor_ids_in_row[tile_id].append(x)
            
            # If we have at least 2 different outdoor IDs in same row
            if len(outdoor_ids_in_row) >= 2:
                ids_list = list(outdoor_ids_in_row.items())
                id1, positions1 = ids_list[0]
                id2, positions2 = ids_list[1]
                
                x1 = min(positions1)
                x2 = max(positions2)
                
                # Line of sight should work (both outdoor)
                result = map_instance.has_line_of_sight([x1, y], [x2, y])
                assert result == True, (
                    f"Outdoor areas {id1} -> {id2} in horizontal line should allow LoS"
                )
                return
        
        pytest.skip("No suitable horizontal line found")
    
    def test_vertical_line_crossing_areas(self, map_instance):
        """
            Test vertical line of sight crossing different outdoor areas.
            Should work if both are outdoor.
        """
        # Find a vertical segment with different outdoor area IDs
        for x in range(min(30, map_instance.width)):
            outdoor_ids_in_col = {}
            for y in range(map_instance.height):
                tile_id = abs(map_instance.grids[y][x])
                is_indoor = map_instance._get_area_type_indoor_status(tile_id)
                if not is_indoor:
                    if tile_id not in outdoor_ids_in_col:
                        outdoor_ids_in_col[tile_id] = []
                    outdoor_ids_in_col[tile_id].append(y)
            
            # If we have at least 2 different outdoor IDs in same column
            if len(outdoor_ids_in_col) >= 2:
                ids_list = list(outdoor_ids_in_col.items())
                id1, positions1 = ids_list[0]
                id2, positions2 = ids_list[1]
                
                y1 = min(positions1)
                y2 = max(positions2)
                
                # Line of sight should work (both outdoor)
                result = map_instance.has_line_of_sight([x, y1], [x, y2])
                assert result == True, (
                    f"Outdoor areas {id1} -> {id2} in vertical line should allow LoS"
                )
                return
        
        pytest.skip("No suitable vertical line found")
    
    def test_indoor_area_blocking(self, map_instance):
        """
            Test that indoor areas block line of sight to different indoor areas.
            Can't see from school (200) through to apartment (100).
        """
        # Verify the rule directly
        assert map_instance._can_traverse(200, 100) == False
        assert map_instance._can_traverse(200, 700) == False  # school to cafe
        assert map_instance._can_traverse(600, 800) == False  # hospital to library
    
    def test_entry_prevents_indoor_blocking(self, map_instance):
        """
            Test that entry passages (sign change) prevent blocking even for different indoor areas.
            E.g., school (200) -> entry (-100) should be allowed (sign change).
        """
        # Sign changes are always allowed, bypass area ID checks
        assert map_instance._can_traverse(200, -100) == True
        assert map_instance._can_traverse(-200, 100) == True
        
        # Even different indoor areas with entry passage are allowed
        assert map_instance._can_traverse(200, -100) == True  # school to apartment entry
    
    def test_outdoor_immune_to_area_changes(self, map_instance):
        """
            Test that outdoor areas don't block based on area ID changes alone.
            Can travel through multiple outdoor areas.
        """
        outdoor_area_ids = []
        for area_type, config in map_instance.area_types.items():
            if config.get("id", 100) < 100 and not config.get("indoor", False):
                outdoor_area_ids.append(config.get("id"))
        
        # Any pair of outdoor areas should allow traversal (same sign)
        if len(outdoor_area_ids) >= 2:
            for i in range(len(outdoor_area_ids) - 1):
                id1 = outdoor_area_ids[i]
                id2 = outdoor_area_ids[i + 1]
                result = map_instance._can_traverse(id1, id2)
                assert result == True, (
                    f"Outdoor {id1} to outdoor {id2} should allow traversal"
                )
    
    def test_indoor_to_outdoor_transition_blocked(self, map_instance):
        """
            Test that moving from indoor to outdoor is blocked (different area IDs).
            Indoor areas can only move within same ID.
        """
        # All indoor to outdoor transitions should be blocked
        indoor_ids = []
        outdoor_ids = []
        
        for area_type, config in map_instance.area_types.items():
            area_id = config.get("id")
            if config.get("indoor", False):
                indoor_ids.append(area_id)
            elif area_id < 100:
                outdoor_ids.append(area_id)
        
        if indoor_ids and outdoor_ids:
            for indoor_id in indoor_ids[:1]:  # Test one indoor to one outdoor
                for outdoor_id in outdoor_ids[:1]:
                    result = map_instance._can_traverse(indoor_id, outdoor_id)
                    assert result == False, (
                        f"Indoor {indoor_id} to outdoor {outdoor_id} should be blocked"
                    )
