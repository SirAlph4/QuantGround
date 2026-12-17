"""Exercise the quick start with a development or isolated installed package."""

import re
from pathlib import Path


def test_examples() -> None:
    readme = Path(__file__).resolve().parents[1] / "README.md"
    examples = re.findall(r"```python\n(.*?)\n```", readme.read_text(encoding="utf-8"), re.S)
    assert examples
    for example in examples:
        exec(compile(example, str(readme), "exec"), {})


if __name__ == "__main__":
    test_examples()
