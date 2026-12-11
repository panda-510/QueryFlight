import sqlglot

from app.analysis.fingerprint import VERSION, fingerprint
from app.analysis.models import AnalysisResponse
from app.analysis.parser import AnalysisFailure, parse_sql
from app.analysis.rules import RULES
from app.analysis.structure import extract


def analyze(sql: str) -> AnalysisResponse:
    tree = parse_sql(sql)
    findings = []
    for rule in RULES:
        for result in rule(tree):
            findings.append(result)
            if len(findings) > 100:
                raise AnalysisFailure(
                    "complexity_limit",
                    "Query produces more than 100 findings; analyze a smaller statement.",
                )
    digest, normalized = fingerprint(tree)
    return AnalysisResponse(
        engine_version=sqlglot.__version__,
        fingerprint_version=VERSION,
        fingerprint=digest,
        normalized_sql=normalized,
        structure=extract(tree),
        findings=findings,
        limitations=[
            "Static AST analysis only. No SQL execution, EXPLAIN, schema lookup or "
            "runtime verification occurred.",
            "Parsing is not PostgreSQL server validation. SQLGlot may accept syntax "
            "PostgreSQL rejects.",
            "Column references are syntactic; aliases, types, schemas, index existence "
            "and full lineage are not resolved.",
            "Join relationships report syntactic column equalities, not foreign-key "
            "proof. WHERE-based joins are conservatively excluded from Cartesian "
            "warnings.",
            "Fingerprint equivalence covers formatting, comments and literal values, not "
            "algebraic or semantic equivalence. NULL and quoted identifiers are "
            "preserved.",
            "Source locations are token anchors only where the parser provides them; "
            "fragments may be regenerated and truncated to 2,048 characters.",
        ],
    )
