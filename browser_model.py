"""Bridge the synchronous planner to an asynchronous WebAssembly inference pass."""
class ModelRequest(BaseException):
    """Bypass the desktop planner's Exception-based offline fallback."""

class BrowserModel:
    def __init__(self):
        self.enabled = False
        self.result = None

    def ask(self, system, user, schema):
        if not self.enabled:
            raise RuntimeError('No browser model selected')
        if self.result is None:
            raise ModelRequest(system, user, schema)
        return self.result

model = BrowserModel()
