# my-test-app/routes/api.py
def register(Route):
    Route.get("/status", lambda: {"framework": "PyVLara", "status": "running"})