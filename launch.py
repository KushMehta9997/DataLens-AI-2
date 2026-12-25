"""Open the local DataLens app using a loopback-only server."""
import json,threading,time,urllib.request,webbrowser,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
URL="http://127.0.0.1:8765"
def ready():
    try:
        with urllib.request.urlopen(URL+"/api/health",timeout=1) as r:
            return json.load(r).get("version")=="2.0.0"
    except Exception:return False
def open_when_ready():
    for _ in range(50):
        if ready():
            webbrowser.open(URL);return
        time.sleep(.4)
if __name__=="__main__":
    if ready():webbrowser.open(URL);sys.exit(0)
    if not (ROOT/"frontend/dist/index.html").exists():
        print("Build the frontend first: cd frontend, npm ci, npm run build.")
        sys.exit(1)
    sys.path.insert(0,str(ROOT/"backend"))
    import uvicorn
    threading.Thread(target=open_when_ready,daemon=True).start()
    print("Starting local DataLens. Close the console or press Ctrl+C to stop.")
    uvicorn.run("datalens.main:app",host="127.0.0.1",port=8765,access_log=False)

