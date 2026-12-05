from app.analyzers.dependency_analyzer import DependencyAnalyzer
from app.analyzers.framework_analyzer import FrameworkAnalyzer
from app.analyzers.quality.code_quality_analyzer import CodeQualityAnalyzer
from app.analyzers.security.orchestrator import SecurityAnalysisOrchestrator
from app.schemas.finding import FindingCategory as Category
from app.schemas.intelligence import AnalysisStatus
from app.services.executive_summary import summarize
from app.services.recommendation_engine import RecommendationEngine, SUPPORTED
from app.services.static_analysis_service import RepositoryStaticService


class EvidenceUnavailable(Exception):
    pass


class SnapshotChanged(Exception):
    pass


class RepositoryAdvice:
    def __init__(self, github, request):
        self.session = RepositoryStaticService(github).session(request)
        self.context = self.session.build.context
        if self.context.snapshot.commit.sha != request.commit_sha:
            raise SnapshotChanged()
        self.edges = []

    def _scan(self, category):
        if category == Category.ARCHITECTURE:
            report = self.session.architecture(True)
            self.edges = report.edges
            return report.findings, report.status
        if category == Category.PERFORMANCE:
            report = self.session.performance()
            return report.analysis.findings if report.analysis else [], report.status
        if category == Category.CODE_QUALITY:
            if self.session.ast_report is None:
                return [], AnalysisStatus.FAILED
            report = CodeQualityAnalyzer().analyze_parsed(self.session.ast_report, self.session.files)
        elif category == Category.SECURITY:
            report = SecurityAnalysisOrchestrator().analyze(
                self.context, retrieval_incomplete=bool(self.session.base_reasons))
        else:
            raise ValueError("Unsupported category")
        status = report.status
        if status == AnalysisStatus.SUCCESS and self.session.base_reasons:
            status = AnalysisStatus.PARTIAL
        return report.findings, status

    def finding(self, request, provider, *, explain):
        rows, status = self._scan(request.category)
        if status == AnalysisStatus.FAILED:
            raise EvidenceUnavailable()
        finding = next((f for f in rows if f.fingerprint == request.finding_fingerprint), None)
        if finding is None:
            raise KeyError(request.finding_fingerprint)
        source = self.context.file_contents.get(finding.location.file_path)
        dependencies = DependencyAnalyzer().analyze(self.context)
        frameworks = FrameworkAnalyzer().analyze(self.context, dependency_result=dependencies)
        options = {"frameworks": [f.name for f in frameworks.frameworks],
                   "dependencies": [d.name for d in dependencies.dependencies],
                   "source": source.content if source else None}
        engine = RecommendationEngine(provider)
        return (engine.explain if explain else engine.recommend)(finding, **options)

    def summary(self, provider):
        findings, coverage = [], {}
        for category in sorted(SUPPORTED, key=lambda c: c.value):
            try:
                rows, coverage[category] = self._scan(category)
                findings.extend(rows)
            except Exception:
                coverage[category] = AnalysisStatus.FAILED
        return summarize(findings, coverage, provider, edges=self.edges)
