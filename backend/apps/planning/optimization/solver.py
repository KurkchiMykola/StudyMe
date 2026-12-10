"""CBC execution and explicit PuLP status translation."""

from dataclasses import dataclass
from pathlib import Path
from shutil import which

import pulp

from apps.planning.optimization.model import ModelArtifacts
from apps.planning.optimization.types import SolverStatus


@dataclass(frozen=True)
class SolverRun:
    status: SolverStatus
    assignments: frozenset[tuple[int, int]]
    full_flags: dict[int, bool]
    objective_value: float | None
    raw_problem_status: int
    raw_solution_status: int | None
    message: str


def translate_solver_status(problem_status: int, solution_status: int | None) -> SolverStatus:
    """Map PuLP's problem and solution statuses without overstating optimality."""
    if problem_status == pulp.LpStatusInfeasible or solution_status == pulp.LpSolutionInfeasible:
        return SolverStatus.INFEASIBLE
    if solution_status == getattr(pulp, "LpSolutionIntegerFeasible", object()):
        return SolverStatus.FEASIBLE
    if problem_status == pulp.LpStatusOptimal and solution_status in (None, pulp.LpSolutionOptimal):
        return SolverStatus.OPTIMAL
    return SolverStatus.NOT_SOLVED


def solve_model(artifacts: ModelArtifacts) -> SolverRun:
    problem = artifacts.problem
    raw_status = pulp.LpStatusNotSolved
    raw_solution_status = None
    try:
        solver_path = _cbc_solver_path()
        if not solver_path:
            return _not_solved("CBC solver is not available in this environment", raw_status)
        solver = pulp.COIN_CMD(path=solver_path, msg=False, timeLimit=artifacts.request.time_limit_seconds)
        if not solver.available():
            return _not_solved("CBC solver is not available in this environment", raw_status)
        raw_status = problem.solve(solver)
        raw_solution_status = getattr(problem, "sol_status", None)
        result_status = translate_solver_status(raw_status, raw_solution_status)
        if result_status not in {SolverStatus.OPTIMAL, SolverStatus.FEASIBLE}:
            return SolverRun(
                status=result_status,
                assignments=frozenset(),
                full_flags={},
                objective_value=None,
                raw_problem_status=raw_status,
                raw_solution_status=raw_solution_status,
                message=f"PuLP status: {pulp.LpStatus.get(raw_status, 'Unknown')}",
            )

        assignments = frozenset(
            key for key, variable in artifacts.x_variables.items() if _binary_value(variable.value())
        )
        full_flags = {
            task_index: _binary_value(variable.value())
            for task_index, variable in artifacts.z_variables.items()
        }
        objective = pulp.value(problem.objective)
        objective_value = float(objective) if objective is not None else None
        message = (
            "PuLP confirmed an optimal solution"
            if result_status == SolverStatus.OPTIMAL
            else "PuLP found a feasible integer solution; optimality was not proven"
        )
        return SolverRun(
            status=result_status,
            assignments=assignments,
            full_flags=full_flags,
            objective_value=objective_value,
            raw_problem_status=raw_status,
            raw_solution_status=raw_solution_status,
            message=message,
        )
    except Exception as exc:  # Solver execution failures must be reported, not replaced with a heuristic.
        return _not_solved(f"Solver execution failed: {type(exc).__name__}", raw_status, raw_solution_status)


def _binary_value(value) -> bool:
    return value is not None and value >= 0.5


def _cbc_solver_path() -> str | None:
    default_path = getattr(pulp.LpSolverDefault, "path", None)
    if default_path and Path(default_path).is_file():
        return str(default_path)
    return which("cbc")


def _not_solved(message: str, raw_status: int, raw_solution_status: int | None = None) -> SolverRun:
    return SolverRun(
        status=SolverStatus.NOT_SOLVED,
        assignments=frozenset(),
        full_flags={},
        objective_value=None,
        raw_problem_status=raw_status,
        raw_solution_status=raw_solution_status,
        message=message,
    )
