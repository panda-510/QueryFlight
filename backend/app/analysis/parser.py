import logging

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError, TokenError
from sqlglot.tokens import TokenType

MAX_NODES = 2000
MAX_DEPTH = 40


class AnalysisFailure(Exception):
    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(message)


def parse_sql(sql: str) -> exp.Expression:
    if not sql.strip():
        raise AnalysisFailure("empty_sql", "Enter a SQL statement.")
    try:
        size = len(sql.encode("utf-8"))
    except UnicodeError:
        raise AnalysisFailure("invalid_sql", "SQL must contain valid Unicode text.") from None
    if size > 32000:
        raise AnalysisFailure("input_limit", "SQL must be at most 32,000 UTF-8 bytes.")
    # SQLGlot's fallback warnings can contain submitted SQL. Never log it.
    logging.getLogger("sqlglot").disabled = True
    try:
        tokens = sqlglot.tokenize(sql, read="postgres")
        if len(tokens) > 4000:
            raise AnalysisFailure("complexity_limit", "SQL exceeds the 4,000-token limit.")
        depth = 0
        for token in tokens:
            if token.token_type == TokenType.L_PAREN:
                depth += 1
                if depth > MAX_DEPTH:
                    raise AnalysisFailure("complexity_limit", "SQL nesting exceeds 40 levels.")
            elif token.token_type == TokenType.R_PAREN:
                depth -= 1
        statements = [
            node
            for node in sqlglot.parse(sql, read="postgres")
            if node is not None and not isinstance(node, exp.Semicolon)
        ]
    except (ParseError, TokenError, RecursionError) as error:
        raise AnalysisFailure(
            "invalid_sql", "SQL could not be parsed as PostgreSQL syntax."
        ) from error
    if len(statements) != 1:
        raise AnalysisFailure("statement_count", "Submit exactly one SQL statement at a time.")
    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.SetOperation, exp.Insert, exp.Update, exp.Delete)):
        raise AnalysisFailure(
            "unsupported_sql",
            "Only SELECT, set operations, INSERT, UPDATE and DELETE are supported.",
        )
    stack = [(tree, 0)]
    count = 0
    while stack:
        node, depth = stack.pop()
        count += 1
        if depth > MAX_DEPTH or count > MAX_NODES:
            raise AnalysisFailure("complexity_limit", "SQL exceeds 2,000 AST nodes or 40 levels.")
        if isinstance(node, exp.Command):
            raise AnalysisFailure("unsupported_sql", "This SQL construct is not supported.")
        if isinstance(node, exp.Select) and not node.expressions:
            raise AnalysisFailure("invalid_sql", "SELECT requires a projection.")
        stack.extend((child, depth + 1) for child in node.iter_expressions())
    return tree


def fragment(node: exp.Expression | None) -> str | None:
    return node.sql(dialect="postgres", comments=False) if node is not None else None
