import os
import atexit
# Suppress tokenizers parallelism warning from Flask fork
os.environ.setdefault('TOKENIZERS_PARALLELISM', 'false')
# Disable auto-planning on agent init for faster startup (plans generated on-demand via API)
os.environ.setdefault('SIM_DISABLE_AUTOPLAN', '1')
# Disable embeddings initialization for faster startup (can be enabled if needed for semantic search)
os.environ.setdefault('SIM_DISABLE_EMBEDDINGS', '1')

from flask import Flask
from src.Sandbox import Sandbox
from src.AgentManager import AgentManager
from src.ws import init_app as init_ws
from flask_cors import CORS
from pathlib import Path
import logging
from src.SimulationLogger import SimulationLogger


# Initialize simulation logger (captures all output to file)
logger = SimulationLogger.get_logger("SimulationBackend")

# Create Flask app and register blueprints for cleaner route management
app = Flask(
    __name__,
    static_folder="static",
    template_folder="templates",
)
logging.getLogger('werkzeug').disabled = True
# Initialize WebSocket support
init_ws(app)
# (In production you may want to restrict origins.)
# CORS(app, resources={r"/api/*": {"origins": "*"}})
CORS(app, 
     resources={r"/api/*": {"origins": "*"}}, 
     supports_credentials=True,
     allow_headers=["Content-Type", "Authorization"],
     methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"])

# Register API blueprint(s)
#from src.routes.routes import ui_bp, world_status_bp, agent_bp  # noqa: E402
from src.routes.ui import ui_bp  # noqa: E402
from src.routes.world_status import world_status_bp  # noqa: E402
from src.routes.agent import agent_bp  # noqa: E402
from src.routes.statistics import statistics_bp  # noqa: E402
from src.routes.saveload import saveload_bp  # noqa: E402
app.register_blueprint(ui_bp)
app.register_blueprint(world_status_bp)
app.register_blueprint(agent_bp)
app.register_blueprint(statistics_bp)
app.register_blueprint(saveload_bp)

# Centralized object creation (single place to track instances)
sandbox = Sandbox()
app.config['SANDBOX'] = sandbox
app.config['AGENT_MANAGER'] = sandbox.agent_manager


def _graceful_shutdown() -> None:
    try:
        # Suppress logging errors during finalization (handlers may be closed)
        import logging
        logging.raiseExceptions = False
        sandbox.shutdown(finalize=True)
    except Exception:
        pass
    finally:
        # Re-enable logging exception handling
        import logging
        logging.raiseExceptions = True


atexit.register(_graceful_shutdown)

_backend_root = Path(__file__).resolve().parent
app.config.setdefault('DATABASE_DIR', _backend_root / "database")
app.config.setdefault('WORLD_MAP_FILE', app.config['DATABASE_DIR'] / "world_map.json")
app.config.setdefault('WORLD_MAP_DEFAULT_FILE', app.config['DATABASE_DIR'] / "world_map_default.json")
app.config.setdefault('WORLD_MAP_BACKUP_DIR', app.config['DATABASE_DIR'] / "world_map_backups")
app.config.setdefault('WORLD_MAP_PREVIEW_DIR', app.config['DATABASE_DIR'] / "world_map_previews")
app.config.setdefault('WORLD_MAP_PREVIEW_MAX_DIM', 256)
app.config.setdefault('WORLD_MAP_CACHE', None)

if __name__ == "__main__":
    # Run the development server
    # Port 5001 to avoid conflict with macOS AirPlay Receiver on port 5000
    # Enable threading to handle concurrent requests (WebSocket, SSE, polling)
    app.run(debug=True, port=5001, host='127.0.0.1', use_reloader=False, threaded=True)

