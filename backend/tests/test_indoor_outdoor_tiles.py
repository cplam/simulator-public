"""
Test that all tiles in the map have valid indoor/outdoor status.
Ensures the palette entries include indoor property from backend.
"""
import pytest
import json
import os
from src.SandboxMap import SandboxMap


class TestIndoorOutdoorTiles:
    """Test suite for verifying indoor/outdoor properties across all map tiles."""
    
    @pytest.fixture
    def sandbox_map(self):
        """Create SandboxMap instance for testing."""
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        map_path = os.path.join(base_dir, 'database', 'world_map.json')
        config_path = os.path.join(base_dir, 'database', 'map_config.json')
        return SandboxMap(file_path=map_path, config_path=config_path)
    
    def test_all_tiles_have_indoor_status(self, sandbox_map):
        """Test that all unique tile IDs in the map have a valid indoor status."""
        # Get all unique tile IDs from the map
        unique_tiles = set()
        for row in sandbox_map.grids:
            for tile_id in row:
                unique_tiles.add(abs(tile_id))
        
        print(f"\nTotal unique tile IDs: {len(unique_tiles)}")
        print(f"Unique tiles: {sorted(unique_tiles)}")
        
        # Test each tile ID
        missing_indoor = []
        for tile_id in unique_tiles:
            indoor_status = sandbox_map._get_area_type_indoor_status(tile_id)
            if indoor_status is None:
                missing_indoor.append(tile_id)
            # indoor_status should be a boolean
            assert isinstance(indoor_status, bool), \
                f"Tile ID {tile_id} has invalid indoor status: {indoor_status} (type: {type(indoor_status)})"
        
        assert len(missing_indoor) == 0, \
            f"The following tile IDs have missing indoor status: {missing_indoor}"
    
    def test_get_tiles_includes_indoor_property(self, sandbox_map):
        """Test that get_tiles() returns palette entries with indoor property."""
        tiles_data = sandbox_map.get_tiles()
        palette = tiles_data.get('palette', [])
        
        assert len(palette) > 0, "Palette should not be empty"
        
        # Check that all palette entries have indoor property
        missing_indoor = []
        for entry in palette:
            tile_id = entry.get('tileId')
            indoor = entry.get('indoor')
            
            if indoor is None:
                missing_indoor.append(tile_id)
            else:
                # indoor should be a boolean
                assert isinstance(indoor, bool), \
                    f"Tile ID {tile_id} has invalid indoor property: {indoor} (type: {type(indoor)})"
        
        assert len(missing_indoor) == 0, \
            f"The following palette entries are missing indoor property: {missing_indoor}"
    
    def test_specific_problematic_tiles(self, sandbox_map):
        """Test specific tiles that were reported as problematic."""
        problematic_positions = [
            (43, 15),  # Reported by user: apartment 101
            (46, 27),  # Reported by user: park
        ]
        
        for x, y in problematic_positions:
            tile_id = sandbox_map.grids[y][x]
            indoor_status = sandbox_map._get_area_type_indoor_status(tile_id)
            
            # Should have a valid boolean indoor status
            assert isinstance(indoor_status, bool), \
                f"Position ({x}, {y}) with tile ID {tile_id} has invalid indoor status: {indoor_status}"
            
            # Verify it's in palette from get_tiles
            tiles_data = sandbox_map.get_tiles()
            palette_entry = next(
                (p for p in tiles_data['palette'] if p['tileId'] == abs(tile_id)),
                None
            )
            assert palette_entry is not None, \
                f"Tile ID {tile_id} not found in palette"
            assert 'indoor' in palette_entry, \
                f"Tile ID {tile_id} palette entry missing 'indoor' property"
            assert isinstance(palette_entry['indoor'], bool), \
                f"Tile ID {tile_id} palette entry has invalid indoor property: {palette_entry['indoor']}"
            
            print(f"Position ({x}, {y}): Tile ID {tile_id}, Indoor: {indoor_status}")
    
    def test_indoor_outdoor_consistency(self, sandbox_map):
        """Test that indoor/outdoor status is consistent with area types."""
        # Known indoor types
        indoor_types = {'apartment', 'school', 'supermarket', 'hospital', 'cafe', 'library', 'sports_center'}
        # Known outdoor types
        outdoor_types = {'road', 'grass', 'water', 'park', 'basketball_court', 'bridge'}
        
        tiles_data = sandbox_map.get_tiles()
        
        for entry in tiles_data['palette']:
            tile_id = entry['tileId']
            area_type = entry.get('type', '')
            indoor = entry.get('indoor')
            
            if area_type in indoor_types:
                assert indoor is True, \
                    f"Tile ID {tile_id} ({area_type}) should be indoor but is: {indoor}"
            elif area_type in outdoor_types:
                assert indoor is False, \
                    f"Tile ID {tile_id} ({area_type}) should be outdoor but is: {indoor}"
