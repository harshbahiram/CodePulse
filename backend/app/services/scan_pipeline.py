from dataclasses import dataclass, field
from collections import defaultdict
from time import perf_counter

from app.analyzers.intelligence_orchestrator import IntelligenceOrchestrator
from app.analyzers.quality.code_quality_analyzer import CodeQualityAnalyzer
from app.analyzers.security.orchestrator import SecurityAnalysisOrchestrator
from app.integrations.gemini import ProviderError
from app.metrics.finding_priority import prioritize
from app.schemas.finding import Finding
from app.schemas.intelligence import AnalysisStatus
from app.schemas.repository import RepositorySnapshot
from app.schemas.scan import ScanRequest
from app.services.executive_summary import summarize
from app.services.recommendation_engine import RecommendationEngine
from app.services.recommendation_context import permitted_path, snippets
from app.schemas.finding import FindingType
from app.services.repository_context_service import RepositoryContextService
from app.services.repository_quality_service import RepositoryQualityService
from app.services.static_analysis_service import StaticAnalysisSession


@dataclass
class Section:
    status: AnalysisStatus
    details: dict
    findings: list[Finding] = field(default_factory=list)
    assessment: dict | None = None
    duration_ms: float = 0


@dataclass
class ScanResult:
    snapshot: RepositorySnapshot
    retrieval: dict
    sections: dict[str, Section]
    findings: list[Finding]
    recommendations: list[dict]
    status: str
    source_tokens: dict = field(default_factory=dict)


class ScanPipeline:
    def __init__(self, github, provider):
        self.contexts = RepositoryContextService(github)
        self.provider = provider

    def _section(self, name, session, options):
        context = session.build.context
        parsed = (session.ast_report, session.files) if session.ast_report else None
        if name == "intelligence":
            report = IntelligenceOrchestrator().analyze(context, parsed=parsed)
            status = AnalysisStatus.SUCCESS
            if session.base_reasons or any(getattr(report, k).status != AnalysisStatus.SUCCESS
                                           for k in type(report).model_fields):
                status = AnalysisStatus.PARTIAL
            return Section(status, report.model_dump(mode="json"))
        if name == "architecture":
            report = session.architecture(options.layer_policy_enabled)
            details = report.model_dump(mode="json", include={"layers", "violations", "cycles", "modules", "edges"})
            for section in ("violations", "cycles", "modules"):
                if details[section]:
                    details[section].pop("findings", None)
            return Section(report.status, details, report.findings, report.assessment.model_dump(mode="json"))
        if name == "performance":
            report = session.performance()
            details = report.analysis.model_dump(mode="json", exclude={"findings"}) if report.analysis else {}
            return Section(report.status, details, report.analysis.findings if report.analysis else [],
                           report.assessment.model_dump(mode="json"))
        if name == "security":
            report = SecurityAnalysisOrchestrator().analyze(context, parsed=parsed,
                                                           retrieval_incomplete=bool(session.base_reasons))
            return Section(report.status, report.model_dump(mode="json", include={
                "warnings", "dependency_vulnerabilities", "findings_truncated"}), report.findings,
                report.assessment.model_dump(mode="json"))
        if parsed is None:
            return Section(AnalysisStatus.FAILED, {"error_code": "AST_UNAVAILABLE"})
        report = CodeQualityAnalyzer().analyze_parsed(*parsed)
        RepositoryQualityService._apply_retrieval_limitations(
            report, tree_truncated=context.tree.truncated, retrieval_incomplete=bool(session.base_reasons))
        status = report.status
        if session.base_reasons and status == AnalysisStatus.SUCCESS:
            status = AnalysisStatus.PARTIAL
        return Section(status, report.model_dump(mode="json", include={"metrics", "statistics", "warnings"}),
                       report.findings, report.quality_assessment.model_dump(mode="json")
                       if report.quality_assessment else None)

    def run(self, request: ScanRequest, progress=lambda stage, percent: None) -> ScanResult:
        progress("retrieval", 2)
        options = request.options
        started = perf_counter()
        build = self.contexts.build_context(str(request.repository_url), request.branch,
                                            max_files=options.max_files, max_bytes=options.max_bytes)
        retrieval_ms = round((perf_counter() - started) * 1000, 2)
        session = StaticAnalysisSession(build)
        sections = {}
        for index, name in enumerate(options.categories):
            progress(name, 10 + (75 * index // len(options.categories)))
            start = perf_counter()
            try:
                section = self._section(name, session, options)
            except Exception:
                section = Section(AnalysisStatus.FAILED, {"error_code": "ANALYZER_FAILED"})
            section.duration_ms = round((perf_counter() - start) * 1000, 2)
            sections[name] = section

        findings = prioritize([f for section in sections.values() for f in section.findings])
        coverage = {name: s.status for name, s in sections.items()}
        recommendations = []
        optional_failed = False
        if options.include_ai:
            progress("recommendations", 88)
            summary = summarize(findings, coverage, self.provider)
            recommendations.append({"kind": "summary", "details": summary.model_dump(mode="json")})
            optional_failed = bool(summary.provider_status)
            for finding in findings[:3] if not optional_failed else []:
                try:
                    content = build.context.file_contents.get(finding.location.file_path)
                    fix = RecommendationEngine(self.provider).recommend(finding, source=content.content if content else None)
                    recommendations.append({"kind": "fix", "fingerprint": finding.fingerprint,
                                            "details": fix.model_dump(mode="json")})
                except (ProviderError, ValueError):
                    optional_failed = True
                    break
        status = "completed"
        if all(s == AnalysisStatus.FAILED for s in coverage.values()):
            status = "failed"
        elif optional_failed or any(s != AnalysisStatus.SUCCESS for s in coverage.values()):
            status = "partial"
        progress("persisting", 95)
        retrieval = build.statistics.model_dump(mode="json")
        retrieval["duration_ms"] = retrieval_ms
        retrieval["tree_truncated"] = build.context.tree.truncated
        retrieval["tree"] = [e.path for e in build.context.tree.entries]
        retrieval["parsed_paths"] = sorted(session.files)
        by_path = defaultdict(list)
        for finding in findings[:25]:
            path = finding.location.file_path
            if (finding.finding_type != FindingType.HARDCODED_SECRET and finding.location.start_line <= 1500
                    and path.endswith((".py", ".pyi")) and permitted_path(path)):
                by_path[path].append(finding)
        excerpts = {}
        for path, group in by_path.items():
            content = build.context.file_contents.get(path)
            if content:
                tokens = snippets(content.content, [f.location.start_line for f in group])
                excerpts.update({f.fingerprint: tokens[f.location.start_line] for f in group
                                 if tokens.get(f.location.start_line)})
        return ScanResult(build.context.snapshot, retrieval, sections, findings, recommendations, status, excerpts)
