"""Public optimizer entry point; all work is delegated to focused modules."""

from apps.planning.optimization.model import build_optimization_model
from apps.planning.optimization.results import build_result
from apps.planning.optimization.slots import prepare_candidate_slots
from apps.planning.optimization.solver import solve_model
from apps.planning.optimization.types import OptimizationInput, OptimizationResult


def optimize(request: OptimizationInput) -> OptimizationResult:
    """Return a schedule proposal without reading or mutating application data."""
    candidates = prepare_candidate_slots(request)
    artifacts = build_optimization_model(request, candidates)
    solver_run = solve_model(artifacts)
    return build_result(artifacts, solver_run)
