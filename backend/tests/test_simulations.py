from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.experiments import Profile, classify
from app.sandbox import SandboxError
from app.simulations import Config, budget, statistics


def config(**changes):
    return Config(
        **(
            dict(
                sandbox_id=uuid4(),
                primary="sales",
                sql="SELECT * FROM sales",
                scales=[{"sales": 1000}, {"sales": 10000}],
                seed=42,
                distribution="uniform",
            )
            | changes
        )
    )


def test_limits():
    assert budget(config()) == (11000, 8)
    for counts in [[1000, 1000], [10000, 1000], [1000, 1500]]:
        with pytest.raises(SandboxError):
            budget(config(scales=[{"sales": n} for n in counts]))
    for second in (1, 600000):
        with pytest.raises(SandboxError):
            budget(
                config(
                    scales=[
                        dict(sales=1000, other=500000),
                        dict(sales=1000000 if second == 1 else 100000, other=second),
                    ]
                )
            )
    with pytest.raises(SandboxError):
        budget(
            config(
                scales=[dict(sales=n) for n in [1000, 10000, 100000, 1000000]],
                warmups=2,
                repetitions=7,
                candidate=dict(table="sales", columns=["id"]),
            )
        )


@pytest.mark.parametrize(
    "change",
    [
        dict(seed=True),
        dict(repetitions=4.5),
        dict(warmups=0),
        dict(url="private"),
        dict(parameters=["oops"]),
        dict(scales=[{"sales": "1"}, {"sales": 10000}]),
        dict(candidate=dict(table="sales", columns=["col;"])),
    ],
)
def test_reject_invalid_configuration(change):
    with pytest.raises(ValidationError):
        config(**change)


def test_measurement_summary():
    p = statistics(
        Profile(
            samples=[10, 12, 50],
            execution=12,
            planning=1,
            nodes=[
                dict(
                    kind="Seq Scan",
                    relation="sales",
                    candidate=False,
                    index=None,
                    estimated=1,
                    actual=3,
                    loops=1,
                    depth=0,
                )
            ],
            hits=2,
            reads=0,
        )
    )
    assert (p["mad"], p["minimum"], p["maximum"], p["count"], p["rows"]) == (2, 10, 50, 3, 3)
    assert classify([44.24, 9.534, 10.157], [0.292, 0.275, 0.248])[0] == "inconclusive"
    assert classify([0] * 3, [1] * 3)[2] is None
    assert classify([2] * 3, [3] * 3)[0] == "regressed"
    assert classify([2] * 3, [2] * 3)[0] == "no meaningful improvement"
