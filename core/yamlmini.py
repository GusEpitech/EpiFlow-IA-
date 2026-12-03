"""Parseur YAML restreint (stdlib uniquement).

Sous-ensemble : mappings imbriques (indentation de 2 espaces), listes `- `
de scalaires, scalaires (str, int, bool, null), commentaires `#`, chaines
entre guillemets, listes inline `[a, b]`.
"""

import re


class YamlError(ValueError):
    """Erreur de syntaxe YAML ; le message contient le numero de ligne."""


_INT = re.compile(r"^[+-]?\d+$")
_KEY = re.compile(r"^([^\s:\[\]\"'#-][^:]*|\"[^\"]*\"|'[^']*'):(?:\s+(.*))?$")


def _err(lineno, msg):
    return YamlError("ligne %d : %s" % (lineno, msg))


def _strip_comment(s):
    quote = None
    skip = False
    for i, ch in enumerate(s):
        if skip:
            skip = False
        elif quote:
            if ch == "\\" and quote == '"':
                skip = True
            elif ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "#" and (i == 0 or s[i - 1] in " \t"):
            return s[:i]
    return s


def _scalar(tok, lineno):
    tok = tok.strip()
    if tok == "":
        return None
    if tok[0] in "\"'":
        if len(tok) < 2 or tok[-1] != tok[0]:
            raise _err(lineno, "guillemet non ferme")
        inner = tok[1:-1]
        if tok[0] == '"':
            inner = inner.replace('\\"', '"').replace("\\\\", "\\").replace("\\n", "\n")
        return inner
    if tok[0] == "[":
        if tok[-1] != "]":
            raise _err(lineno, "liste inline non fermee")
        return _inline_list(tok[1:-1], lineno)
    low = tok.lower()
    if low in ("null", "~"):
        return None
    if low == "true":
        return True
    if low == "false":
        return False
    if _INT.match(tok):
        return int(tok)
    return tok


def _inline_list(body, lineno):
    items, cur, quote, skip = [], [], None, False
    for ch in body:
        if skip:
            cur.append(ch)
            skip = False
        elif quote:
            cur.append(ch)
            if ch == "\\" and quote == '"':
                skip = True
            elif ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
            cur.append(ch)
        elif ch == ",":
            items.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    if quote:
        raise _err(lineno, "guillemet non ferme")
    items.append("".join(cur))
    if len(items) == 1 and not items[0].strip():
        return []
    return [_scalar(i, lineno) for i in items]


def _tokenize(text):
    lines = []
    for n, raw in enumerate(text.splitlines(), 1):
        stripped = _strip_comment(raw).rstrip()
        if not stripped.strip():
            continue
        indent = len(stripped) - len(stripped.lstrip(" "))
        if stripped[indent:indent + 1] == "\t":
            raise _err(n, "tabulation interdite pour l'indentation")
        lines.append((indent, stripped[indent:], n))
    return lines


def _parse_block(lines, i, indent):
    if lines[i][1].startswith("- ") or lines[i][1] == "-":
        return _parse_list(lines, i, indent)
    return _parse_map(lines, i, indent)


def _parse_list(lines, i, indent):
    out = []
    while i < len(lines) and lines[i][0] == indent:
        ind, content, n = lines[i]
        if not (content.startswith("- ") or content == "-"):
            break
        out.append(_scalar(content[1:], n))
        i += 1
    if i < len(lines) and lines[i][0] > indent:
        raise _err(lines[i][2], "indentation inattendue")
    return out, i


def _parse_map(lines, i, indent):
    out = {}
    while i < len(lines) and lines[i][0] == indent:
        _, content, n = lines[i]
        m = _KEY.match(content)
        if not m:
            raise _err(n, "ligne invalide (attendu 'cle: valeur')")
        key = _scalar(m.group(1), n)
        key = key if isinstance(key, str) else m.group(1).strip()
        if key in out:
            raise _err(n, "cle dupliquee '%s'" % key)
        rest = m.group(2)
        i += 1
        if rest is not None and rest.strip() != "":
            out[key] = _scalar(rest, n)
            continue
        if i < len(lines) and (
            lines[i][0] > indent
            or (lines[i][0] == indent and lines[i][1].startswith("- "))
        ):
            child_indent = lines[i][0]
            out[key], i = _parse_block(lines, i, child_indent)
        else:
            out[key] = None
    if i < len(lines) and lines[i][0] > indent:
        raise _err(lines[i][2], "indentation inattendue")
    return out, i


def loads(text):
    lines = _tokenize(text)
    if not lines:
        return {}
    if lines[0][0] != 0:
        raise _err(lines[0][2], "indentation inattendue")
    value, i = _parse_block(lines, 0, 0)
    if i < len(lines):
        raise _err(lines[i][2], "indentation incoherente")
    return value


_PLAIN_OK = re.compile(r"^[^\s\[\]\"'#,:-][^#:\[\]\"',]*$")


def _fmt(v):
    if v is None:
        return "null"
    if v is True:
        return "true"
    if v is False:
        return "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, list):
        return "[" + ", ".join(_fmt(x) for x in v) + "]"
    s = str(v)
    if (
        _PLAIN_OK.match(s)
        and s == s.strip()
        and _scalar(s, 0) == s
    ):
        return s
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def _dump_map(d, indent, out):
    pad = " " * indent
    for k, v in d.items():
        if isinstance(v, dict) and v:
            out.append("%s%s:" % (pad, _fmt(k)))
            _dump_map(v, indent + 2, out)
        elif isinstance(v, dict):
            raise YamlError("mapping vide non supporte pour '%s'" % k)
        else:
            out.append("%s%s: %s" % (pad, _fmt(k), _fmt(v)))


def dumps(data):
    out = []
    _dump_map(data, 0, out)
    return "\n".join(out) + "\n"
