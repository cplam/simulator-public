import pytest, os, sys

# Ensure backend root on path
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# Disable heavy initializations during tests
os.environ.setdefault('SIM_DISABLE_EMBEDDINGS', '1')
os.environ.setdefault('SIM_DISABLE_AUTOPLAN', '1')
# Lazy import app within fixture to allow env to take effect and avoid heavy init during module import

@pytest.fixture(scope='session')
def app():
    os.environ.setdefault('SIM_DISABLE_EMBEDDINGS', '1')
    os.environ.setdefault('SIM_DISABLE_AUTOPLAN', '1')
    from app import app as flask_app
    return flask_app

@pytest.fixture(scope='session')
def client(app):
    return app.test_client()
