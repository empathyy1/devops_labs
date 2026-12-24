"""Публикация разрешена только после успешной проверки Trivy без CRITICAL."""

import json
import os
import sys
from collections import Counter
from pathlib import Path


def main():
    report = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    results = report.get("Results")
    if not results or not any(r.get("Class") == "os-pkgs" for r in results):
        sys.exit("Trivy: нет результатов проверки пакетов ОС")

    findings = [v for r in results for v in (r.get("Vulnerabilities") or [])]
    counts = Counter(v["Severity"] for v in findings)
    summary = f"Trivy: HIGH = {counts['HIGH']}, CRITICAL = {counts['CRITICAL']}"
    print(summary, flush=True)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as file:
            print(summary, file=file)
    for v in findings:
        if v["Severity"] == "CRITICAL":
            print(v["VulnerabilityID"], v["PkgName"], v["InstalledVersion"],
                  "fix:", v.get("FixedVersion") or "unavailable")
    if counts["CRITICAL"]:
        sys.exit("CRITICAL: публикация и деплой заблокированы")


if __name__ == "__main__":
    main()
