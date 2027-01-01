"""Disposable, bounded parser. Only display metadata and request templates leave the worker."""

import json
import re
import sys
from urllib.parse import parse_qsl, urlsplit

import yaml

from app.http_target import allowed_header

METHODS = {"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"}
TYPES = ("application/json", "text/plain", "application/x-www-form-urlencoded")
VAR = re.compile(r"\{\{([a-zA-Z0-9_.-]{1,64})\}\}")


def require(ok):
    if not ok:
        raise ValueError("unsupported document")


def unique(items):
    data = dict(items)
    require(len(data) == len(items) and "__proto__" not in data)
    return data


class Loader(yaml.CBaseLoader):
    def construct_mapping(self, node, deep=False):
        return unique(self.construct_pairs(node, deep=deep))


def parse(raw):
    require(0 < len(raw) <= 262144)
    text = raw.decode("utf-8-sig")
    if text.lstrip().startswith(("{", "[")):
        doc = json.loads(text, object_pairs_hook=unique, parse_constant=lambda x: require(False))
    else:
        for i, t in enumerate(yaml.scan(text, Loader=Loader)):
            require(
                i < 30000
                and not isinstance(
                    t, (yaml.tokens.TagToken, yaml.tokens.AnchorToken, yaml.tokens.AliasToken)
                )
            )
        doc = yaml.load(text, Loader=Loader)
    count = 0
    remaining = 524288

    def expand(node, depth=0):
        nonlocal count, remaining
        count += 1
        require(depth <= 24 and count <= 12000)
        if isinstance(node, dict):
            require(all(isinstance(k, str) and len(k) <= 256 for k in node))
            if "$ref" in node:
                ref = node["$ref"]
                require(isinstance(ref, str) and ref.startswith("#/") and len(ref) <= 256)
                if len(node) > 1:
                    # Only inert reference annotations. Never merge schema constraints.
                    require(str(doc.get("openapi", "")).startswith("3.1."))
                    for key, annotation in node.items():
                        if key != "$ref":
                            require(
                                key in ("summary", "description") and isinstance(annotation, str)
                            )
                            expand(annotation, depth + 1)
                value = doc
                for part in ref[2:].split("/"):
                    value = value[part.replace("~1", "/").replace("~0", "~")]
                return expand(value, depth + 1)
            return {k: expand(v, depth + 1) for k, v in node.items()}
        if isinstance(node, list):
            return [expand(v, depth + 1) for v in node]
        size = len(str(node).encode())
        remaining -= size
        require(size <= 8192 and remaining >= 0)
        return node

    d = expand(doc)
    info = d["info"]
    result = []
    warnings = ["Re-enter values. Review paths, metadata and security before use."]

    def add(name, method, folder, build):
        require(len(result) < 100)
        require(isinstance(name, str) and isinstance(method, str))
        item = dict(name=str(name)[:80], method=method[:12], folder=folder[:256])
        try:
            require(method in METHODS)
            fields = build()
            require(isinstance(fields["base"], str) and isinstance(fields["key"], str))
            if fields["kind"] in ("query", "header"):
                require(re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", fields["key"]))
            names = [name.lower() for name in fields["headers"]]
            if fields["kind"] == "header":
                names.append(fields["key"].lower())
            require(len(names) == len(set(names)) and all(allowed_header(name) for name in names))
            require(not fields["body"] or method not in ("GET", "HEAD"))
            path = fields["path"]
            require(
                path.startswith("/")
                and not path.startswith("//")
                and len(path) <= 1536
                and not re.search(r"[?#@\\\s]", path)
            )
            fields["params"] = {k: "{{" + k + "}}" for k in re.findall(r"\{([\w.-]+)\}", path)}
            require(all(len(fields[k]) <= 32 for k in ("headers", "query", "params")))
            for k in ("headers", "query", "params"):
                require(
                    all(
                        re.fullmatch(r"[a-zA-Z0-9_.-]{1,64}", n) and n != "__proto__"
                        for n in fields[k]
                    )
                )
            require(len(fields["body"]) <= 16384 and fields["content_type"] in TYPES)
            item.update(fields)
        except (ValueError, KeyError, AttributeError, TypeError, IndexError, StopIteration):
            item["unsupported"] = (
                "Unsupported method, URL, parameter, authentication, script or body."
            )
        result.append(item)

    if "item" in d:
        require(re.search(r"/v2\.[01]\.0/", info["schema"]))
        title = info["name"]
        fmt = "Postman " + ("2.1" if "/v2.1." in info["schema"] else "2.0")

        def walk(items, folder, auth, script):
            for item in items:
                name = item["name"]
                scripted = bool(script or item.get("event"))
                inherited = item.get("auth", auth)
                if "item" in item:
                    walk(item["item"], folder + name + " / ", inherited, scripted)
                else:
                    r = item["request"]
                    if scripted:
                        warnings.append("Scripts are unsupported and never run.")
                    add(
                        name,
                        r.get("method", "GET").upper(),
                        folder,
                        lambda r=r, a=inherited, s=scripted: postman(r, a, s),
                    )

        walk(d["item"], "", d.get("auth"), d.get("event"))
    else:
        version = d.get("openapi", d.get("swagger", ""))
        require(version == "2.0" or re.fullmatch(r"3\.[01]\.\d+", version))
        title = info["title"]
        fmt = ("Swagger " if version == "2.0" else "OpenAPI ") + version
        for path, ops in d["paths"].items():
            for method, op in ops.items():
                if method in (
                    "parameters",
                    "summary",
                    "description",
                    "servers",
                ) or method.startswith("x-"):
                    continue
                name = op.get("summary") or op.get("operationId") or path
                add(
                    name,
                    method.upper(),
                    "",
                    lambda path=path, op=op, ops=ops: openapi(d, ops, op, path),
                )
    require(result and isinstance(title, str))
    output = dict(
        title=str(title)[:100],
        version=str(info.get("version", ""))[:40],
        format=fmt,
        items=result,
        warnings=list(dict.fromkeys(warnings)),
    )
    require(len(json.dumps(output)) <= 262144)
    return output


def base(value):
    require(
        isinstance(value, str) and not re.search(r"[?#@\\\s]", value) and not value.startswith("//")
    )
    if not value or value.startswith("/"):
        return value
    if re.fullmatch(r"\{\{[\w.-]+\}\}", value):
        return value
    u = urlsplit(value)
    require(
        u.scheme in ("http", "https")
        and u.hostname
        and "@" not in u.netloc
        and not u.query
        and not u.fragment
    )
    return value.rstrip("/")


def placeholder(name, value=""):
    return value if isinstance(value, str) and VAR.fullmatch(value) else "{{" + name + "}}"


def shape(obj):
    if isinstance(obj, dict):
        return {k: shape(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [shape(v) for v in obj[:1]]
    return placeholder("value", obj)


def authentication(s):
    kind = s.get("type", "none")
    if kind in ("none", "noauth"):
        return "none", ""
    if kind == "http":
        kind = s["scheme"].lower()
    if kind in ("basic", "bearer"):
        return kind, ""
    if kind == "apiKey":
        require(s["in"] in ("query", "header"))
        return s["in"], s["name"]
    if kind == "apikey":
        a = {pair["key"]: pair.get("value") for pair in s["apikey"]}
        require(a.get("in", "header") in ("header", "query"))
        return a.get("in", "header"), a["key"]
    raise ValueError


def media(value):
    return value.split(";", 1)[0].strip().lower()


def postman(r, inherited, script):
    require(not script)
    url = r["url"]
    raw = url if isinstance(url, str) else url["raw"]
    variable = VAR.match(raw)
    if variable:
        origin = variable[0]
        u = urlsplit(raw[variable.end() :])
        require(not u.netloc and not u.scheme)
    else:
        u = urlsplit(raw)
        origin = base(u.scheme + "://" + u.netloc)
    require(not u.fragment)
    path = re.sub(r"(?<=/):([\w.-]+)", r"{\1}", u.path or "/")
    path = VAR.sub(r"{\1}", path)
    query = unique(
        [
            (k, placeholder(k, v))
            for k, v in parse_qsl(u.query, keep_blank_values=True, max_num_fields=32)
        ]
    )
    if isinstance(url, dict) and "query" in url:
        query = pairs(url["query"])
    active = [entry for entry in r.get("header", []) if not entry.get("disabled")]
    headers = pairs(active)
    require(len({k.lower() for k in headers}) == len(headers))
    explicit = None
    for entry in active:
        if entry["key"].lower() == "content-type":
            headers.pop(entry["key"])
            explicit = media(entry["value"])
            require(explicit in TYPES)
    content = explicit or TYPES[0]
    auth, key = authentication(r.get("auth", inherited) or {})
    body = ""
    b = r.get("body") or {}
    if b:
        if b["mode"] == "urlencoded":
            require(explicit in (None, TYPES[2]))
            content = TYPES[2]
            body = "&".join(k + "=" + v for k, v in pairs(b["urlencoded"]).items())
        elif b["mode"] == "raw":
            raw = b["raw"]
            require(explicit != TYPES[2])
            is_json = b.get("options", {}).get("raw", {}).get("language") == "json"
            if explicit == TYPES[0] or (
                not explicit and (is_json or raw.lstrip().startswith(("{", "[")))
            ):
                body = json.dumps(shape(json.loads(raw, object_pairs_hook=unique)))
            else:
                content = "text/plain"
                body = placeholder("body", raw)
        else:
            raise ValueError
    return dict(
        base=origin,
        path=path,
        headers=headers,
        query=query,
        body=body,
        content_type=content,
        kind=auth,
        key=key,
        expected="200",
        description="Review expected status before running.",
    )


def pairs(items):
    return unique(
        [(p["key"], placeholder(p["key"], p.get("value"))) for p in items if not p.get("disabled")]
    )


def openapi(d, ops, op, path):
    servers = op.get("servers", ops.get("servers", d.get("servers", [])))
    origin = servers[0]["url"] if servers else ""
    if "host" in d:
        origin = d.get("schemes", ["https"])[0] + "://" + d["host"] + d.get("basePath", "")
    security = op.get("security", d.get("security", []))
    auth, key = "none", ""
    require(len(security) <= 1)
    if security and security[0]:
        require(len(security[0]) == 1)
        defs = d.get("securityDefinitions", d.get("components", {}).get("securitySchemes", {}))
        auth, key = authentication(defs[next(iter(security[0]))])
    headers = {}
    query = {}
    content = "application/json"
    body = ""
    params = ops.get("parameters", []) + op.get("parameters", [])
    require(len(params) <= 64)
    for p in params:
        k = p["name"]
        where = p["in"]
        if where == "body":
            content = media(op.get("consumes", d.get("consumes", [content]))[0])
            body = schema_body(p, content)
        elif where in ("header", "query"):
            (headers if where == "header" else query)[k] = placeholder(k)
        else:
            require(where == "path" and "{" + k + "}" in path)
    if "requestBody" in op:
        types = unique([(media(k), v) for k, v in op["requestBody"]["content"].items()])
        content = next(t for t in TYPES if t in types)
        body = schema_body(types[content], content)
    statuses = [k for k in op["responses"] if re.fullmatch(r"2\d\d", k)]
    return dict(
        base=base(origin),
        path=path,
        headers=headers,
        query=query,
        body=body,
        content_type=content,
        kind=auth,
        key=key,
        expected=",".join(statuses) or "200",
        description=str(op.get("description", ""))[:300],
    )


def schema_body(spec, content):
    schema = spec.get("schema", {})
    props = schema.get("properties", {})
    if content == TYPES[2]:
        return "&".join(k + "=" + placeholder(k) for k in props) or "{{body}}"
    if content == "text/plain":
        return "{{body}}"
    example = spec.get("example", schema.get("example"))
    if example is not None:
        return json.dumps(shape(example))
    return json.dumps({k: placeholder(k) for k in props}) if props else "{{body}}"


if __name__ == "__main__":
    try:
        print(json.dumps(parse(sys.stdin.buffer.read(262145))))
    except Exception:
        sys.exit(2)
