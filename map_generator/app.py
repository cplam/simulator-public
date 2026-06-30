import pandas as pd
def print_grid_array(file_path):
    """
    Read Excel file and print the 2D array exactly as shown in the example
    """
    try:
        # Read the Excel file
        df = pd.read_excel(file_path, header=None)

        # Skip the first 3 rows (metadata rows)
        df = df.iloc[1:, 1:].reset_index(drop=True)

        # Convert to 2D array (list of lists)
        grid = []
        for _, row in df.iterrows():
            # Get all non-null values from the row
            row_values = []
            for val in row:
                if pd.isna(val):  # Stop when we encounter NaN/empty
                    break
                row_values.append(int(val) if isinstance(val, (int, float)) and val == int(val) else val)
            if row_values:  # Only add non-empty rows
                grid.append(row_values)

        # Print the array in the exact format
        print('"grids": [')
        for i, row in enumerate(grid):
            # Format each row
            row_str = "  [" + ", ".join(str(int(val)) if isinstance(val, (int, float)) and val == int(val) else str(val) for val in row) + "]"

            # Add comma for all but last row
            if i < len(grid) - 1:
                row_str += ","

            print(row_str)
        print(']')

        return grid

    except Exception as e:
        print(f"Error reading Excel file: {e}")
        return None

# Run it
grid = print_grid_array("map_grid.xlsx")


with open("map_grid.txt", "w") as f:
    f.write('[\n')
    for i, row in enumerate(grid):
        row_str = "[" + ", ".join(str(int(val)) if isinstance(val, (int, float)) and val == int(val) else str(val) for val in row) + "]"
        if i < len(grid) - 1:
            row_str += ","
        f.write(row_str + "\n")
    f.write(']')