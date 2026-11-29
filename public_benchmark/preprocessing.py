"""Load and validate the pinned public laptop-choice CSV."""

import csv
from dataclasses import dataclass
import hashlib
import io
from pathlib import Path
import re
from urllib.request import urlopen


DATASET = "kantorowicz_2026_rights_computers"
SOURCE = f"https://itemresponsewarehouse.org/tables/{DATASET}/"
CSV_URL = f"https://redivis.com/api/v1/tables/datapages.irw_conjoint%3Av5_0.{DATASET}/rows?format=csv"
CSV_SHA256 = "bf61327ac1901f42bb25186321f5b33669697f7c496c6e360e198f6f94e86d5d"
CSV_SIZE = 3_190_311
PRODUCT_FIELDS = ("attr_price", "attr_brand", "attr_processor", "attr_ram", "attr_storage_capacity")
CONTRACT_FIELDS = ("attr_warranty", "attr_conflict_resolution", "attr_liability", "attr_privacy")
ALL_FIELDS = PRODUCT_FIELDS + CONTRACT_FIELDS


@dataclass(frozen=True)
class ChoicePair:
    respondent: str
    left: dict[str, str]
    right: dict[str, str]


def read_source(path: Path | None):
    if path is None:
        try:
            with urlopen(CSV_URL, timeout=30) as response:
                content = response.read(CSV_SIZE + 1)
        except OSError as exc:
            raise ValueError(f"Could not retrieve the IRW CSV. Use --input with the original CSV. {exc}") from exc
    else:
        with path.open("rb") as stream:
            content = stream.read(CSV_SIZE + 1)
    if hashlib.sha256(content).hexdigest() != CSV_SHA256:
        raise ValueError("CSV bytes differ from the pinned IRW v5.0 export. Supply the original download without resaving it.")
    return content


def parse_pairs(content: bytes):
    reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig"), newline=""))
    required = {"id", "task", "profile", "choice", *ALL_FIELDS}
    if not reader.fieldnames or len(reader.fieldnames) != len(required) or set(reader.fieldnames) != required:
        raise ValueError("Unexpected laptop-choice CSV columns")

    tasks = {}
    for line, raw in enumerate(reader, start=2):
        if None in raw or any(value is None or not value.strip() for value in raw.values()):
            raise ValueError(f"Missing or malformed laptop-choice fields on CSV line {line}")
        row = {key: value.strip() for key, value in raw.items()}
        if row["profile"] not in {"1", "2"} or row["choice"] not in {"0", "1"}:
            raise ValueError(f"Invalid alternative or choice on CSV line {line}")
        if not re.fullmatch(r"\$[1-9][0-9]*", row["attr_price"]):
            raise ValueError(f"Invalid USD price on CSV line {line}")
        alternatives = tasks.setdefault((row["id"], row["task"]), {})
        if row["profile"] in alternatives:
            raise ValueError(f"Duplicate alternative on CSV line {line}")
        alternatives[row["profile"]] = row

    pairs = []
    for (respondent, _), alternatives in sorted(tasks.items()):
        if len(alternatives) != 2 or {row["choice"] for row in alternatives.values()} != {"0", "1"}:
            raise ValueError("Every task must contain two alternatives with exactly one chosen")
        pairs.append(ChoicePair(respondent, alternatives["1"], alternatives["2"]))
    if not pairs:
        raise ValueError("The CSV contains no laptop-choice pairs")
    return pairs
