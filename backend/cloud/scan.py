"""Runs the cloud collectors and builds C12 records.

    python -m cloud.scan --mode fixtures            # prints the table
    python -m cloud.scan --mode fixtures --json     # prints the records
"""
import argparse
import json
from pathlib import Path

from cloud import aws, azure, gcp
from cloud.analyze import analyze
from cloud.model import AgentRecord, RawAgent
from cloud.risk import score

FIXTURES = Path(__file__).resolve().parents[2] / "data" / "cloud_fixtures"
MODULES = {"aws": aws, "azure": azure, "gcp": gcp}


def to_record(raw: RawAgent) -> AgentRecord:
    perms, data, findings = analyze(raw)
    risk, reasons = score(f.code for f in findings)
    return AgentRecord(id=raw.id, cloud=raw.cloud, account=raw.account, region=raw.region,
                       name=raw.name, kind=raw.kind, identity=raw.identity, model=raw.model,
                       permissions=perms, data_access=data, findings=findings, owner=raw.owner,
                       last_seen=raw.last_seen, risk=risk, risk_reasons=reasons)


def run_with_notes(mode: str = "fixtures", clouds=("aws", "azure", "gcp"),
                   fixtures: Path = FIXTURES) -> tuple[list[AgentRecord], list[str]]:
    """Live mode is READ-ONLY. A service we may not read is skipped with a note,
    so one missing permission does not stop the whole scan."""
    out, notes = [], []
    for cloud in clouds:
        module = MODULES[cloud]
        if mode == "fixtures":
            with open(fixtures / f"{cloud}.json", encoding="utf-8") as f:
                raws = module.from_fixture(json.load(f))
        else:
            raws = module.live(notes=notes)
        out += [to_record(r) for r in raws]
    return sorted(out, key=lambda r: (-r.risk, r.name)), notes


def run(mode: str = "fixtures", clouds=("aws", "azure", "gcp"), fixtures: Path = FIXTURES) -> list[AgentRecord]:
    return run_with_notes(mode, clouds, fixtures)[0]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", default="fixtures", choices=["fixtures", "live"])
    p.add_argument("--clouds", default="aws,azure,gcp")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    records, notes = run_with_notes(a.mode, a.clouds.split(","))
    for n in notes:
        print(f"note: {n}")
    if a.json:
        print(json.dumps([r.model_dump() for r in records], indent=2))
        return
    print(f"{len(records)} AI agent(s) found ({a.mode} mode)\n")
    print(f"{'risk':<5}{'cloud':<7}{'name':<22}{'kind':<20}findings")
    for r in records:
        print(f"{r.risk:<5}{r.cloud:<7}{r.name:<22}{r.kind:<20}{', '.join(f.code for f in r.findings)}")


if __name__ == "__main__":
    main()
