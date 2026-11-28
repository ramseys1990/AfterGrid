"""Bounded declarative theme packages; no executable or filesystem inputs."""
import json
import re

MAX_BYTES = 16384
MAX_CUSTOM = 16
KEYS = ("bg", "panel", "sidebar", "text", "muted", "accent", "onAccent", "border", "hero")
BUILTINS = ("overwatch", "outpost", "essential", "fortress")
HEX = re.compile(r"#[0-9a-fA-F]{6}")
IDENT = re.compile(r"(?:local|community)\.[a-z0-9]+(?:[.-][a-z0-9]+)*")

def valid_text(value, limit, required=True):
    return (isinstance(value, str) and len(value) <= limit
            and (not required or bool(value.strip()))
            and not any(ord(c) < 32 or 127 <= ord(c) <= 159 or 0xD800 <= ord(c) <= 0xDFFF for c in value))

def luminance(color):
    values = [int(color[i:i+2], 16) / 255 for i in (1, 3, 5)]
    values = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in values]
    return sum(a*b for a,b in zip(values, (.2126,.7152,.0722)))

def contrast(a,b):
    a,b = luminance(a),luminance(b)
    return (max(a,b)+.05)/(min(a,b)+.05)

def validate(package):
    if not isinstance(package,dict) or set(package) != {"schema_version","theme_api","version","author","license","theme"}:
        raise ValueError("Invalid theme package fields")
    if any(type(package[k]) is not int or package[k] != 1 for k in ("schema_version","theme_api")):
        raise ValueError("Unsupported theme schema or API")
    if not isinstance(package["version"],str) or not re.fullmatch(r"[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}",package["version"]):
        raise ValueError("Invalid version")
    if not all(valid_text(package[k],100) for k in ("author","license")):
        raise ValueError("Invalid author or license")
    t = package["theme"]
    if not isinstance(t,dict) or set(t) != {"id","name","description","radius","light","dark"}:
        raise ValueError("Invalid theme fields")
    if not isinstance(t["id"],str) or len(t["id"]) > 64 or not IDENT.fullmatch(t["id"]):
        raise ValueError("Use a unique local.* or community.* identifier")
    if not valid_text(t["name"],48) or not valid_text(t["description"],160,False):
        raise ValueError("Invalid theme metadata")
    if type(t["radius"]) is not int or not 0 <= t["radius"] <= 16:
        raise ValueError("Radius must be an integer from 0 to 16")
    for mode in ("light","dark"):
        p = t[mode]
        if not isinstance(p,dict) or set(p) != set(KEYS) or not all(isinstance(v,str) and HEX.fullmatch(v) for v in p.values()):
            raise ValueError("Only the nine six-digit hex color tokens are allowed")
        if any(contrast(p[fg],p[bg]) < 4.5 for fg in ("text","muted","accent") for bg in ("bg","panel","sidebar","hero")) or contrast(p["onAccent"],p["accent"]) < 4.5:
            raise ValueError("Both palettes must meet the 4.5:1 text contrast requirement")
    if len(json.dumps(package,ensure_ascii=False).encode("utf-8")) > MAX_BYTES:
        raise ValueError("Theme exceeds 16 KiB")
    return package

def parse(raw):
    if not isinstance(raw,bytes) or len(raw)>MAX_BYTES:
        raise ValueError("Theme must be JSON of at most 16 KiB")
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result: raise ValueError("Duplicate JSON field")
            result[key]=value
        return result
    try:
        return validate(json.loads(raw.decode("utf-8"),object_pairs_hook=unique))
    except (UnicodeError,RecursionError,TypeError,KeyError,ValueError) as exc:
        raise ValueError("Invalid theme package: "+str(exc)[:160]) from None

def packages(con):
    result=[]
    for row in con.execute("SELECT id,package FROM ui_themes ORDER BY id LIMIT ?",(MAX_CUSTOM,)):
        try:
            p=parse(row["package"].encode("utf-8"))
            if p["theme"]["id"] == row["id"]: result.append(p)
        except (ValueError,TypeError,AttributeError):
            continue
    return result

def default_theme(con,items):
    row=con.execute("SELECT theme FROM ui_appearance WHERE id=1").fetchone()
    valid=(*BUILTINS,*(p["theme"]["id"] for p in items))
    return row["theme"] if row and row["theme"] in valid else "overwatch"

def stylesheet(items):
    rules=[]
    for p in items:
        t=validate(p)["theme"]
        for mode in ("light","dark"):
            declarations=";".join("--ag-"+k+":"+t[mode][k] for k in KEYS)
            rules.append(':root[data-ag-theme="'+t["id"]+'"][data-ag-mode="'+mode+'"]{'+declarations+";--ag-radius:"+str(t["radius"])+"px;color-scheme:"+mode+"}")
    return "\n".join(rules)
