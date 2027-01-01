import hmac
import secrets
from collections import OrderedDict
from hashlib import sha256
from threading import Lock

import sqlglot
from sqlglot import exp
from sqlglot.tokens import TokenType

from ..analysis.fingerprint import VERSION, fingerprint
from ..analysis.parser import parse_sql

_QUOTED_KEY = secrets.token_bytes(32)


class SQLNormalizer:
    """Bounded cache stores digest keys and sanitized values, never raw input."""

    def __init__(self):
        self._cache = OrderedDict()
        self._lock = Lock()

    def normalize(self, statement: str) -> tuple[str | None, str | None, str | None]:
        if len(statement) > 4096:
            return None, None, None
        key = sha256(statement.encode()).digest()
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
                return self._cache[key]
        try:
            # Sanitize token spans before parsing: SQLGlot can move string values
            # into JSONPathKey/Var nodes which ordinary Literal transforms miss.
            string_types = {
                TokenType[name]
                for name in (
                    "STRING",
                    "BIT_STRING",
                    "HEX_STRING",
                    "BYTE_STRING",
                    "NATIONAL_RAW_STRING",
                    "NATIONAL_STRING",
                    "RAW_STRING",
                    "HEREDOC_STRING",
                    "UNICODE_STRING",
                )
            }
            parts = []
            quoted = []
            end = 0
            for token in sqlglot.tokenize(statement, read="postgres"):
                gap = statement[end : token.start]
                parts.append(gap if not gap.strip() else " ")  # Discard comments/hints.
                if token.token_type in string_types:
                    parts.append("'redacted'")
                elif token.token_type == TokenType.NUMBER:
                    parts.append("0")
                elif token.token_type == TokenType.IDENTIFIER:
                    quoted.append(token.text.encode())
                    parts.append('"redacted_identifier"')
                else:
                    parts.append(statement[token.start : token.end + 1])
                end = token.end + 1
            tree = parse_sql("".join(parts))

            def sanitize(node):
                if isinstance(
                    node,
                    (
                        exp.BitString,
                        exp.ByteString,
                        exp.HexString,
                        exp.RawString,
                        exp.UnicodeString,
                    ),
                ):
                    return exp.Literal.string("redacted")
                if isinstance(node, (exp.Placeholder, exp.Parameter)):
                    return exp.Placeholder(this="parameter")
                if isinstance(node, exp.Identifier) and node.args.get("quoted"):
                    return exp.Identifier(this="redacted_identifier", quoted=True)
                return node

            digest, normalized = fingerprint(tree.transform(sanitize))
            version = "qf-runtime-v2/" + VERSION
            if quoted:
                # Keep the public rendering redacted. Separate shapes locally without
                # publishing a reusable dictionary of hashes of sensitive names.
                shape = hmac.new(_QUOTED_KEY, digest.encode(), sha256)
                for name in quoted:
                    shape.update(len(name).to_bytes(4, "big"))
                    shape.update(name)
                digest = shape.hexdigest()
                version = "qf-runtime-v3-local/" + VERSION
            result = (normalized, digest, version)
            if len(normalized) > 4096:
                result = (None, None, None)
        except Exception:
            result = (None, None, None)
        with self._lock:
            self._cache[key] = result
            while len(self._cache) > 128:
                self._cache.popitem(last=False)
        return result
