"""Controller: call logic."""
from models import store
def load_calls(): return store.get("calls", [])
def save_calls(c): store.set("calls", c)
def load_settings(default): return store.get("settings", default)
def save_settings(v): store.set("settings", v)
