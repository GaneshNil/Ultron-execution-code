"""Check only the public package names and versions in the source dependency locks against OSV."""
import json
import re
import urllib.request
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    locks = (root / "requirements-win.lock", root / "tests" / "requirements-ci.lock")
    packages = sorted({package for lock in locks
                       for package in re.findall(r"^([\w.-]+)==([^\s;]+)", lock.read_text(), re.M)})
    queries = [{"package": {"ecosystem": "PyPI", "name": name}, "version": version}
               for name, version in packages]
    request = urllib.request.Request("https://api.osv.dev/v1/querybatch",
        data=json.dumps({"queries": queries}).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=25) as response:
        results = json.load(response)["results"]
    if not packages or len(results) != len(packages):
        raise RuntimeError("Incomplete advisory response")
    findings = [(package, [v["id"] for v in item["vulns"]])
                for package, item in zip(packages, results) if item.get("vulns")]
    print(f"{len(results)} versions checked, {len(findings)} with reported advisories")
    for package, ids in findings:
        print(*package, *ids)
    return bool(findings)


if __name__ == "__main__":
    raise SystemExit(main())
