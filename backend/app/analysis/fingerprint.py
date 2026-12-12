import hashlib

import sqlglot
from sqlglot import exp

VERSION = f"qf-static-v1/sqlglot-{sqlglot.__version__}"


def fingerprint(tree: exp.Expression) -> tuple[str, str]:
    def replace(node: exp.Expression) -> exp.Expression:
        if (
            isinstance(node, exp.Neg)
            and isinstance(node.this, exp.Literal)
            and not node.this.is_string
        ):
            return exp.Placeholder(this="number")
        if isinstance(node, exp.Literal):
            return exp.Placeholder(this="string" if node.is_string else "number")
        if isinstance(node, exp.Boolean):
            return exp.Placeholder(this="boolean")
        return node

    normalized = tree.transform(replace).sql(dialect="postgres", normalize=True, comments=False)
    digest = hashlib.sha256((VERSION + "\n" + normalized).encode()).hexdigest()
    return digest, normalized
