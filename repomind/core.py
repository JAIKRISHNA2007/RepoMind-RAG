"""Bounded, read-only repository ingestion, retrieval and Python analysis."""
from __future__ import annotations

import ast
import collections
import io
import math
import re
import stat
import zipfile
from pathlib import PurePosixPath

MAX_FILES = 120
MAX_FILE_BYTES = 60_000
MAX_SOURCE_BYTES = 500_000
MAX_ARCHIVE_BYTES = 8_000_000
MAX_CHUNKS = 600
EXTENSIONS = {".py", ".md", ".rst", ".txt", ".js", ".jsx", ".ts", ".tsx",
              ".json", ".yaml", ".yml", ".toml", ".html", ".css", ".sql",
              ".go", ".rs", ".java", ".c", ".h", ".cpp", ".sh"}
SKIP = {".git", ".github", "node_modules", "vendor", "dist", "build", ".venv",
        "venv", "__pycache__", ".idea", ".vscode", "coverage", "target"}
SECRET = re.compile(r"(?i)(?:^|[-_.])(?:secret[s]?|credential[s]?|private[-_]?key|id_rsa|id_ed25519)(?:$|[-_.])")
KEY_PATTERN = re.compile(r"(?i)(?:\b(?:api[_-]?key|password|secret|access[_-]?token|auth[_-]?token)\b\s*[:=]\s*['\"])[^'\"]{8,}(['\"])|\b(?:gsk_|sk-|ghp_|github_pat_)[A-Za-z0-9_\-]{12,}|-----BEGIN [A-Z ]*PRIVATE KEY-----")

def allowed(path: str) -> bool:
    p = PurePosixPath(path)
    return (not p.is_absolute() and ".." not in p.parts and "\\" not in path
            and not any(part in SKIP or part.startswith(".") or SECRET.search(part) for part in p.parts)
            and p.name.lower() not in {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock"}
            and (p.suffix.lower() in EXTENSIONS or p.name in {"Dockerfile", "Makefile"}))

def normalize_files(items):
    if not isinstance(items, list):
        raise ValueError("Invalid file list.")
    seen = set()
    out = []
    total = 0
    for item in items:
        if not isinstance(item, dict):
            continue
        path, content = item.get("path"), item.get("content")
        if not isinstance(path, str) or not isinstance(content, str) or len(path) > 240:
            continue
        if not allowed(path) or path in seen or "\x00" in content:
            continue
        size = len(content.encode("utf-8"))
        if size > MAX_FILE_BYTES or total + size > MAX_SOURCE_BYTES:
            continue
        if KEY_PATTERN.search(content):
            continue
        if len(out) >= MAX_FILES:
            break
        seen.add(path)
        total += size
        out.append({"path": path, "content": content})
    if not out:
        raise ValueError("No supported non-sensitive source files found.")
    return out

def archive_files(data: bytes, strip_root=False):
    if len(data) > MAX_ARCHIVE_BYTES:
        raise ValueError("ZIP must be 8 MB or smaller.")
    files = []
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            info = z.infolist()
            if len(info) > 5000:
                raise ValueError("ZIP contains too many entries.")
            paths = [x.filename for x in info if not x.is_dir()]
            roots = {p.split("/")[0] for p in paths if "/" in p}
            prefix = next(iter(roots)) + "/" if strip_root and len(roots) == 1 and all("/" in p for p in paths) else ""
            total = 0
            for entry in info:
                p = entry.filename
                p = p[len(prefix):] if prefix and p.startswith(prefix) else p
                if entry.is_dir() or stat.S_ISLNK(entry.external_attr >> 16) or not allowed(p):
                    continue
                if entry.file_size > MAX_FILE_BYTES or total + entry.file_size > MAX_SOURCE_BYTES:
                    continue
                if len(files) >= MAX_FILES:
                    break
                with z.open(entry) as f:
                    raw = f.read(MAX_FILE_BYTES + 1)
                if len(raw) > MAX_FILE_BYTES:
                    continue
                try:
                    content = raw.decode("utf-8")
                except UnicodeDecodeError:
                    continue
                if KEY_PATTERN.search(content) or "\x00" in content:
                    continue
                total += len(raw)
                files.append({"path": p, "content": content})
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError, OSError) as e:
        raise ValueError("Invalid, unsupported, or encrypted ZIP file.") from e
    return normalize_files(files)

def repo_identity(value):
    value = value.strip().removesuffix("/").removesuffix(".git")
    match = re.fullmatch(r"(?:https://github\.com/)?([A-Za-z0-9][A-Za-z0-9-]{0,38})/([A-Za-z0-9_.-]{1,100})", value)
    if not match or match[2] in {".", ".."}:
        raise ValueError("Enter a public GitHub repository as owner/name or https://github.com/owner/name.")
    return match[1], match[2]

def chunk_file(file):
    lines = file["content"].splitlines()
    if not lines:
        return []
    starts = [0]
    if file["path"].endswith(".py"):
        try:
            tree = ast.parse(file["content"])
            starts += [n.lineno - 1 for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
        except (SyntaxError, ValueError, RecursionError):
            pass
    starts = sorted(set(starts + [len(lines)]))
    out = []
    for lo, hi in zip(starts, starts[1:]):
        start = lo
        while start < hi:
            end = min(start + 44, hi)
            content = "\n".join(lines[start:end])
            if content.strip():
                out.append({"path": file["path"], "start": start+1, "end": end, "content": content})
            if end == hi:
                break
            start = end - 8
    return out

def chunks_for(files):
    result = []
    for f in files:
        result.extend(chunk_file(f))
        if len(result) >= MAX_CHUNKS:
            break
    return result[:MAX_CHUNKS]

STOP = set("a an the i me my you your it this that is are was were do does did how what where when which why can could should would please explain about code file function repository and or to in of for on with from by be as at".split())
SYNONYMS = [
    "auth authentication login signin password credential token access",
    "bug bugs error exception failure crash invalid defect issue",
    "divide division zero zerodivisionerror average mean",
    "database db storage persistence sql sqlite",
    "endpoint route api handler request response",
    "configuration config settings environment",
    "user users account profile member",
    "cache cached memo mutable state default",
    "input validation validate invalid sanitize",
]
def tokens(s):
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", s)
    return [t for t in re.findall(r"[a-zA-Z0-9]+", s.lower()) if t not in STOP and len(t) > 1]

def expanded(q):
    base = collections.Counter(tokens(q))
    for group in SYNONYMS:
        terms = set(group.split())
        if terms & base.keys():
            for term in terms - base.keys():
                base[term] = .35
    return base

def rank(chunks, question, limit=6, dense=None):
    if not chunks:
        return []
    query = expanded(question)
    symbols = {t for t in re.findall(r"\b[A-Za-z][A-Za-z0-9_]*\b", question) if "_" in t or re.search(r"[a-z][A-Z]", t)}
    docs = [collections.Counter(tokens(c["path"] + " " + c["content"])) for c in chunks]
    df = collections.Counter(t for d in docs for t in d)
    n = len(docs)
    avg = sum(map(lambda d: sum(d.values()), docs))/n or 1
    idf = {t: math.log(1+(n-v+.5)/(v+.5)) for t,v in df.items()}
    result = []
    for i,(c,doc) in enumerate(zip(chunks,docs)):
        bm = 0.0
        for t,qw in query.items():
            f = doc[t]
            if f:
                bm += qw * idf[t] * (f*2.2)/(f+1.2*(.25+.75*sum(doc.values())/avg))
        norm = math.sqrt(sum((v*idf[t])**2 for t,v in doc.items())) or 1
        qnorm = math.sqrt(sum((v*idf.get(t,0))**2 for t,v in query.items())) or 1
        cosine = sum(v*doc[t]*idf.get(t,0)**2 for t,v in query.items())/(norm*qnorm)
        path_hit = sum(w for t,w in query.items() if t in tokens(c["path"]))
        definition_hit = any(re.search(r"\b(?:def|class|function)\s+" + re.escape(symbol) + r"\b", c["content"]) for symbol in symbols)
        score = bm/(bm+4) + cosine + min(path_hit*.15,.4) + (.65 if definition_hit else 0)
        if dense is not None:
            score = .63*score + .37*max(0,dense[i])
        if score > .035:
            result.append((score,i,c))
    result.sort(key=lambda x:(-x[0],x[1]))
    picked = []
    for score,_,c in result:
        if sum(x["path"] == c["path"] for x in picked) >= 3:
            continue
        if any(x["path"] == c["path"] and min(x["end"], c["end"])-max(x["start"],c["start"])+1 > 20 for x in picked):
            continue
        picked.append({**c,"score":round(score,3)})
        if len(picked)>=limit:
            break
    return [{"id":f"S{i+1}",**c} for i,c in enumerate(picked)]

RULES = {
    "RM001": ("high","Syntax error","Fix the syntax before running the module."),
    "RM002": ("medium","Mutable default argument","Use None as the default and create a fresh collection inside the function."),
    "RM003": ("high","Dynamic code execution","Avoid eval/exec on untrusted inputs; use an explicit parser or allowlisted operations."),
    "RM004": ("medium","Exception silently swallowed","Handle the specific exception and report or recover from the failure."),
    "RM005": ("high","Literal division by zero","Guard the denominator or correct the constant before division."),
    "RM006": ("medium","Bare except clause","Catch specific exceptions; avoid swallowing system exit or interrupts."),
    "RM007": ("medium","Missing HTTP timeout","Set a bounded timeout on outbound HTTP requests."),
    "RM008": ("medium","Assertion used in application logic","Use an explicit validation check if behavior must survive optimized Python."),
    "RM009": ("high","Unsafe shell execution pattern","Prefer subprocess argument lists with shell=False and validate inputs."),
    "RM010": ("medium","Possible zero division from collection length","Handle empty collections before dividing by their length."),
}
def findings(files):
    result = []
    for f in files:
        if not f["path"].endswith(".py"):
            continue
        rows = f["content"].splitlines()
        def add(code,line,detail=""):
            severity,title,fix=RULES[code]
            result.append({"rule":code,"severity":severity,"title":title,"path":f["path"],
                           "line":line,"evidence":rows[line-1].strip()[:240] if 0<line<=len(rows) else "",
                           "detail":detail,"fix":fix})
        try:
            tree=ast.parse(f["content"])
        except SyntaxError as e:
            add("RM001",e.lineno or 1,e.msg)
            continue
        except (ValueError,RecursionError):
            continue
        for n in ast.walk(tree):
            if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)):
                for d in list(n.args.defaults)+[x for x in n.args.kw_defaults if x is not None]:
                    if isinstance(d,(ast.List,ast.Dict,ast.Set)) or (isinstance(d,ast.Call) and isinstance(d.func,ast.Name) and d.func.id in {"list","dict","set"}):
                        add("RM002",d.lineno,"The default object is reused across calls.")
            if isinstance(n,ast.ExceptHandler):
                if n.type is None:
                    add("RM006",n.lineno)
                if len(n.body)==1 and isinstance(n.body[0],ast.Pass):
                    add("RM004",n.lineno)
            if isinstance(n,ast.Assert) and not (f["path"].startswith("tests/") or PurePosixPath(f["path"]).name.startswith("test_")):
                add("RM008",n.lineno)
            if isinstance(n,ast.BinOp) and isinstance(n.op,(ast.Div,ast.FloorDiv,ast.Mod)):
                if isinstance(n.right,ast.Constant) and n.right.value==0:
                    add("RM005",n.lineno)
                elif isinstance(n.right,ast.Call) and isinstance(n.right.func,ast.Name) and n.right.func.id=="len":
                    add("RM010",n.lineno,"Check whether an empty collection can reach this expression.")
            if isinstance(n,ast.Call):
                if isinstance(n.func,ast.Name) and n.func.id in {"eval","exec"}:
                    add("RM003",n.lineno)
                if isinstance(n.func,ast.Attribute) and isinstance(n.func.value,ast.Name):
                    obj,method=n.func.value.id,n.func.attr
                    if obj in {"requests","httpx"} and method in {"get","post","put","delete","patch","request","head"} and not any(k.arg=="timeout" for k in n.keywords):
                        add("RM007",n.lineno)
                    if obj=="subprocess" and any(k.arg=="shell" and isinstance(k.value,ast.Constant) and k.value.value is True for k in n.keywords):
                        add("RM009",n.lineno)
    return sorted(result,key=lambda r:({"high":0,"medium":1}[r["severity"]],r["path"],r["line"],r["rule"]))[:100]

def summary(files):
    return {"files":len(files),"lines":sum(len(f["content"].splitlines()) for f in files),
            "chunks":len(chunks_for(files)),"python_files":sum(f["path"].endswith(".py") for f in files)}
