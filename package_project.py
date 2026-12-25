"""Create a source-only private/publication-ready ZIP with no user uploads or keys."""
from pathlib import Path
import zipfile,re
ROOT=Path(__file__).resolve().parent
files=[ROOT/x for x in ("README.md","requirements.txt",".gitignore",".env.example","run.ps1","Start-DataLens.cmd","launch.py","pytest.ini","package_project.py","frontend/package.json","frontend/package-lock.json","frontend/index.html","frontend/tsconfig.json","frontend/vite.config.ts","docs/architecture.md","samples/retail_demo.csv")]
files += list((ROOT/"backend/datalens").glob("*.py"))+list((ROOT/"backend/tests").glob("*.py"))
files += [x for x in (ROOT/"frontend/src").rglob("*") if x.is_file()]
# Only screenshots of the synthetic demo, when present.
files += list((ROOT/"docs/screenshots").glob("*.png"))
patterns=[r"AIza[A-Za-z0-9_-]{30,}",r"gh[pousr]_[A-Za-z0-9]{20,}",r"github_pat_[A-Za-z0-9_]{20,}",r"-----BEGIN [A-Z ]+PRIVATE KEY-----",r"postgres(?:ql)?(?:\+\w+)?://[^\s:/@]+:[^\s/@]+@"]
for f in files:
    if not f.is_file():raise FileNotFoundError(f)
    if f.suffix!=".png" and f.name!="package_project.py":
        t=f.read_text(encoding="utf-8-sig")
        if any(re.search(rx,t) for rx in patterns):raise ValueError("Possible credential in "+str(f.relative_to(ROOT)))
target=ROOT/"github-ready.zip"
with zipfile.ZipFile(target,"w",zipfile.ZIP_DEFLATED,compresslevel=7) as z:
    for f in sorted(set(files)):z.write(f,f.relative_to(ROOT).as_posix())
with zipfile.ZipFile(target) as z:
    assert z.testzip() is None
    assert not any(re.search(r"(^|/)(?:node_modules|\.venv|dist|\.env$|__pycache__)(?:/|$)",n) for n in z.namelist())
    print(f"{len(z.namelist())} reviewed source/documentation files; {target.stat().st_size:,} bytes")

