
from pathlib import Path
from dataclasses import dataclass
from typing import List, Tuple, Dict
import re
import yaml
from datetime import datetime
import argparse

@dataclass
class CheckResult:
    file_path: str
    content_type: str
    passed: bool
    score: float
    issues: List[str]
    warnings: List[str]
    suggestions: List[str]

class DCIWikiValidator:
    def __init__(self, config: Dict = None):
        self.config = config or {
            "thresholds": {"min_pass": 8.0, "warn": 6.5, "critical_allowed": 0},
            "word_counts": {"technical_doc": 300, "business_overview": 250, "general": 150},
            "required_fields": ["title", "owner", "last_updated", "classification"],
            "classification_values": ["Internal - Confidential", "Client Confidential", "Public"]
        }

    def validate_changed_files(self, scope: str = "auto") -> bool:
        md_files = self._discover_markdown_files()
        total_score = 0.0
        failures = 0
        results: List[CheckResult] = []

        print(f"Validating {len(md_files)} markdown files...")

        for f in md_files:
            ctype = self._detect_type(f, scope)
            res = self._validate_file(f, ctype)
            results.append(res)
            status = "PASS" if res.passed else "FAIL"
            print(f"[{status}] {f} — {res.score:.1f}/10 ({res.content_type})")
            if res.issues:
                for i in res.issues:
                    print(f"  • {i}")
            if res.warnings:
                for w in res.warnings:
                    print(f"  ! {w}")
            if res.suggestions:
                for s in res.suggestions:
                    print(f"  ? {s}")
            total_score += res.score
            if not res.passed:
                failures += 1

        avg = total_score / len(md_files) if md_files else 0.0
        overall = (avg >= self.config["thresholds"]["min_pass"] and failures <= self.config["thresholds"]["critical_allowed"])

        print("\nSummary")
        print("-------")
        print(f"Avg Score: {avg:.1f}/10")
        print(f"Passed: {len(md_files)-failures}/{len(md_files)}")
        print(f"Status: {'PASSED' if overall else 'FAILED'}")

        with open("dci_quality_report.txt", "w", encoding="utf-8") as f:
            stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            f.write(f"DCI Wiki Validation Report — {stamp}\n\n")
            for r in results:
                f.write(f"{'PASS' if r.passed else 'FAIL'} {r.file_path} [{r.content_type}] — {r.score:.1f}/10\n")
                if r.issues:
                    f.write("  Issues:\n")
                    for i in r.issues:
                        f.write(f"    - {i}\n")
                if r.warnings:
                    f.write("  Warnings:\n")
                    for w in r.warnings:
                        f.write(f"    - {w}\n")
                if r.suggestions:
                    f.write("  Suggestions:\n")
                    for s in r.suggestions:
                        f.write(f"    - {s}\n")
                f.write("\n")

        return overall

    def _validate_file(self, path: str, content_type: str) -> CheckResult:
        try:
            text = Path(path).read_text(encoding="utf-8")
        except Exception as e:
            return CheckResult(path, content_type, False, 0.0, [f"CRITICAL: cannot read file ({e})"], [], [])

        score = 10.0
        issues: List[str] = []
        warnings: List[str] = []
        suggestions: List[str] = []

        # 1) Baseline gates (3 pts)
        base_score, base_issues, base_warnings, base_suggestions = self._baseline_gates(text, content_type)
        score -= (3.0 - base_score)
        issues += base_issues; warnings += base_warnings; suggestions += base_suggestions

        # 2) Type-specific checks (5 pts)
        if content_type == "technical_doc":
            type_score, type_issues, type_warnings, type_suggestions = self._technical_checks(text)
        elif content_type == "business_overview":
            type_score, type_issues, type_warnings, type_suggestions = self._business_overview_checks(text)
        else:
            type_score, type_issues, type_warnings, type_suggestions = self._general_checks(text)
        score -= (5.0 - type_score)
        issues += type_issues; warnings += type_warnings; suggestions += type_suggestions

        # 3) Language & clarity gates (2 pts)
        lang_score, lang_issues, lang_warnings = self._language_quality(text)
        score -= (2.0 - lang_score)
        issues += lang_issues; warnings += lang_warnings

        passed = (score >= self.config["thresholds"]["min_pass"] and not any(i.startswith("CRITICAL") for i in issues))
        return CheckResult(path, content_type, passed, max(score, 0.0), issues, warnings, suggestions)

    def _baseline_gates(self, content: str, content_type: str) -> Tuple[float, List[str], List[str], List[str]]:
        score = 3.0; issues = []; warnings = []; suggestions = []

        fm = re.match(r"^---\n([\s\S]*?)\n---", content)
        if not fm:
            score -= 1.0; issues.append("CRITICAL: missing YAML frontmatter at top of file")
        else:
            try:
                front = yaml.safe_load(fm.group(1)) or {}
                for field in self.config["required_fields"]:
                    if field not in front:
                        score -= 0.3; issues.append(f"Missing required frontmatter field: {field}")
                if "classification" in front and front["classification"] not in self.config["classification_values"]:
                    score -= 0.3; warnings.append(f"Non-standard classification value: {front['classification']}")
                if "last_updated" in front:
                    if not re.match(r"^\d{4}-\d{2}-\d{2}$", str(front["last_updated"])):
                        score -= 0.2; warnings.append("last_updated should be YYYY-MM-DD")
            except Exception as e:
                score -= 0.8; issues.append(f"CRITICAL: invalid YAML frontmatter ({e})")

        wc = len(re.findall(r"\w+", content))
        min_wc = self.config["word_counts"].get(content_type, self.config["word_counts"]["general"])
        if wc < min_wc:
            score -= 0.7; issues.append(f"Content length below minimum: {wc} words (min {min_wc})")

        if not re.search(r"^#\s", content, re.MULTILINE):
            score -= 0.3; issues.append("Missing top-level page title (# Heading)")
        if len(re.findall(r"^##\s", content, re.MULTILINE)) < 1:
            warnings.append("Consider adding at least one second-level section (##) for clarity")

        return score, issues, warnings, suggestions

    def _technical_checks(self, content: str) -> Tuple[float, List[str], List[str], List[str]]:
        score = 5.0; issues = []; warnings = []; suggestions = []

        req = ["Purpose", "Context", "Implementation", "Dependencies", "Testing", "Maintenance"]
        missing = [s for s in req if not re.search(fr"^##\s*{re.escape(s)}\b", content, re.MULTILINE | re.IGNORECASE)]
        for m in missing:
            score -= 0.3; issues.append(f"Missing section: {m}")

        if "```" not in content:
            score -= 0.6; issues.append("No code or configuration blocks found")

        if re.search(r"\bclass\b|\bpublic\b|\.cs\b|\.py\b|\.yml\b|\.json\b", content, re.IGNORECASE):
            if "code_reference:" not in content:
                score -= 0.3; warnings.append("Consider adding code_reference metadata linking this page to source files")

        if not re.search(r"\b(latency|throughput|req/s|uptime|scalability|SLA|SLO|error rate)\b", content, re.IGNORECASE):
            suggestions.append("Add performance/scale details (latency, throughput, SLO/SLA, error rates)")

        if not re.search(r"!\[.*\]\(.*\.(png|jpg|svg)\)", content, re.IGNORECASE):
            suggestions.append("Reference at least one architecture/flow diagram image")

        return score, issues, warnings, suggestions

    def _business_overview_checks(self, content: str) -> Tuple[float, List[str], List[str], List[str]]:
        score = 5.0; issues = []; warnings = []; suggestions = []

        soft_sections = ["Client Background", "Business Context", "Objectives", "KPIs", "Stakeholders", "Risks"]
        found = 0
        for s in soft_sections:
            if re.search(fr"^##\s*{re.escape(s)}\b", content, re.MULTILINE | re.IGNORECASE):
                found += 1
        if found < 2:
            warnings.append("Add more business overview sections (e.g., Objectives, KPIs, Stakeholders) for completeness")

        if "Client Confidential" in content:
            warnings.append("Ensure client confidential pages are access-controlled")

        if not re.search(r"\d+%|\$\d+|\b\d+\s*(hours?|days?)\b", content):
            suggestions.append("Consider adding quantitative context (e.g., % change, hours saved, $ impact)")

        if re.search(r"AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z\-_]{35}|sk-[A-Za-z0-9]{20,}", content):
            score -= 1.0; issues.append("CRITICAL: potential secret detected (redact before commit)")

        return score, issues, warnings, suggestions

    def _general_checks(self, content: str) -> Tuple[float, List[str], List[str], List[str]]:
        score = 5.0; issues = []; warnings = []; suggestions = []
        if len(re.findall(r"^##\s", content, re.MULTILINE)) < 1:
            warnings.append("Consider using at least one second-level section (##) for clarity")
        return score, issues, warnings, suggestions

    def _language_quality(self, content: str) -> Tuple[float, List[str], List[str]]:
        score = 2.0; issues = []; warnings = []

        informal = ["okay", "ok", "stuff", "things", "guys", "folks", "pretty good", "awesome", "cool", "super"]
        for word in informal:
            if re.search(rf"\b{re.escape(word)}\b", content, re.IGNORECASE):
                score -= 0.2; warnings.append(f"Informal language detected: '{word}'")

        vague = [r"\bmade.*progress\b", r"\bimproved.*performance\b", r"\bbetter.*results\b", r"\bgoing.*well\b"]
        for pat in vague:
            if re.search(pat, content, re.IGNORECASE):
                score -= 0.3; issues.append("Vague phrasing detected — prefer specific details and metrics"); break

        passive = sum(len(re.findall(p, content, re.IGNORECASE)) for p in [r"\bwas\s+\w+ed\b", r"\bwere\s+\w+ed\b"])
        words = max(1, len(re.findall(r"\w+", content)))
        if passive / words > 0.08:
            warnings.append("High passive voice usage — consider more direct wording")

        return score, issues, warnings

    def _discover_markdown_files(self) -> List[str]:
        candidates = []
        for p in Path(".").rglob("*.md"):
            s = str(p)
            if any(skip in s for skip in ["/.git/", "/node_modules/", "/.azure-pipelines/", "/__pycache__/"]):
                continue
            candidates.append(s)
        return sorted(candidates)

    def _detect_type(self, path: str, scope: str) -> str:
        pl = path.lower()
        if scope in ("technical", "business"):
            return "technical_doc" if scope == "technical" else "business_overview"
        tech_keys = ["technical", "architecture", "integration", "deployment", "api", "onboarding", "solution"]
        biz_keys = ["overview", "background", "business", "client", "roadmap", "stakeholders", "objectives"]
        if any(k in pl for k in tech_keys):
            return "technical_doc"
        if any(k in pl for k in biz_keys):
            return "business_overview"
        return "general"

def main():
    parser = argparse.ArgumentParser(description="DCI Wiki Validator (technical docs + business overview)")
    parser.add_argument("--scope", choices=["auto", "technical", "business"], default="auto",
                        help="Limit validation to technical or business pages, or auto-detect by path keywords")
    args = parser.parse_args()

    print("Starting DCI Wiki Validation...")
    print(f"  Scope: {args.scope}")

    validator = DCIWikiValidator()
    ok = validator.validate_changed_files(scope=args.scope)
    exit(0 if ok else 1)

if __name__ == "__main__":
    main()
