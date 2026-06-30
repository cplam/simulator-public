# simulator
Disclaimer: Sorry a lot for the API key without any balance 😔

## Getting Started

### Frontend

1. Go to the frontend directory:
    ```sh
    cd frontend
    ```
2. Install dependencies:
    ```sh
    npm install
    ```
3. Start the frontend development server:
    ```sh
    npm run dev
    ```
   Default URL: [http://localhost:5173](http://localhost:5173)

---

### Backend

1. Go to the backend directory:
    ```sh
    cd backend
    ```
2. Create and activate a virtual environment (recommended):
    ```sh
    python3 -m venv ../.venv
    source ../.venv/bin/activate
    ```
3. Install Python dependencies:
    ```sh
    python3 -m pip install --upgrade pip
    python3 -m pip install -r requirements.txt
    ```
4. Start the backend server:
    ```sh
    python app.py
    ```
    or
    ```sh
    python3 app.py
    ```
   Default URL: [http://localhost:5001](http://localhost:5001)
                                                                                       
#### API Checker UI
- Open http://localhost:5001/ to use the backend API checker UI.
- For usage and how to add new menu items/endpoints, see `backend/docs/api/API_CHECKER.md`.

---

## Metrics Scripts Notes

- The metrics plotting pipeline uses `matplotlib` and `pyparsing`.
- If you encounter `ModuleNotFoundError: No module named 'pyparsing'` when importing `matplotlib`, run:

```sh
source .venv/bin/activate
python -m ensurepip --upgrade --default-pip
python -m pip install --no-cache-dir --force-reinstall pyparsing matplotlib
```

- To validate metrics scripts locally:

```sh
cd backend
../.venv/bin/pytest tests/test_metrics_scripts.py -q
```