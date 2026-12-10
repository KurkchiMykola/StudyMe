"""PuLP model construction for the task-to-slot integer program."""

from dataclasses import dataclass
from datetime import date, timedelta

import pulp

from apps.planning.optimization.availability import fixed_seconds_by_local_day, slot_overlaps_fixed_session
from apps.planning.optimization.priority import calculate_completion_bonus, calculate_task_weight
from apps.planning.optimization.slots import CandidateSlots, SLOT_SECONDS
from apps.planning.optimization.types import OptimizationInput, TaskStatus


@dataclass
class ModelArtifacts:
    request: OptimizationInput
    candidates: CandidateSlots
    problem: pulp.LpProblem
    x_variables: dict[tuple[int, int], pulp.LpVariable]
    z_variables: dict[int, pulp.LpVariable]
    weights: dict[int, float]
    bonuses: dict[int, float]
    fixed_slot_indices: set[int]
    fixed_seconds_by_day: dict[date, float]


def build_optimization_model(request: OptimizationInput, candidates: CandidateSlots) -> ModelArtifacts:
    problem = pulp.LpProblem("study_schedule", pulp.LpMaximize)
    x_variables: dict[tuple[int, int], pulp.LpVariable] = {}
    z_variables: dict[int, pulp.LpVariable] = {}
    weights: dict[int, float] = {}
    bonuses: dict[int, float] = {}
    variable_by_slot: dict[int, list[pulp.LpVariable]] = {}
    variable_by_day: dict[date, list[pulp.LpVariable]] = {}

    for task_index, task in enumerate(request.tasks):
        weight = calculate_task_weight(task.priority, task.deadline, candidates.now, request.alpha, request.beta)
        required_slots = task.remaining_minutes // 30
        weights[task_index] = weight
        bonuses[task_index] = calculate_completion_bonus(weight, required_slots)

        if task.status not in {TaskStatus.NEW.value, TaskStatus.IN_PROGRESS.value}:
            continue

        z_variables[task_index] = problem.add_variable(
            name=f"complete_{task_index}", lowBound=0, upBound=1, cat=pulp.LpBinary
        )
        task_vars: list[pulp.LpVariable] = []
        for slot_index in candidates.eligible_by_task[task_index]:
            variable = problem.add_variable(
                name=f"x_{task_index}_{slot_index}", lowBound=0, upBound=1, cat=pulp.LpBinary
            )
            x_variables[(task_index, slot_index)] = variable
            task_vars.append(variable)
            variable_by_slot.setdefault(slot_index, []).append(variable)
            slot_day = candidates.calendar_slots[slot_index].local_date
            variable_by_day.setdefault(slot_day, []).append(variable)

        problem += pulp.lpSum(task_vars) <= required_slots, f"task_capacity_{task_index}"
        problem += pulp.lpSum(task_vars) >= required_slots * z_variables[task_index], f"full_plan_lower_{task_index}"
        # If all required slots are allocated, this upper link forces z_i=1.
        problem += pulp.lpSum(task_vars) <= required_slots - 1 + z_variables[task_index], f"full_plan_upper_{task_index}"

    for slot_index, variables in variable_by_slot.items():
        problem += pulp.lpSum(variables) <= 1, f"one_task_per_slot_{slot_index}"

    days = tuple(
        request.start_date + timedelta(days=offset)
        for offset in range((request.end_date - request.start_date).days + 1)
    )
    fixed_seconds = fixed_seconds_by_local_day(candidates.fixed_sessions, days, candidates.local_timezone)
    for day in days:
        remaining_capacity_seconds = max(0.0, request.max_daily_minutes * 60 - fixed_seconds[day])
        problem += (
            SLOT_SECONDS * pulp.lpSum(variable_by_day.get(day, [])) <= remaining_capacity_seconds,
            f"daily_load_{day.isoformat()}",
        )

    fixed_slot_indices = {
        slot.index
        for slot in candidates.calendar_slots
        if slot_overlaps_fixed_session(slot, candidates.fixed_sessions)
    }
    max_consecutive_slots = request.max_session_minutes // 30
    window_length = max_consecutive_slots + 1
    for window_start in range(max(0, len(candidates.calendar_slots) - window_length + 1)):
        window_indices = range(window_start, window_start + window_length)
        fixed_count = sum(slot_index in fixed_slot_indices for slot_index in window_indices)
        new_study_capacity = max(0, max_consecutive_slots - fixed_count)
        variables = [
            variable
            for slot_index in window_indices
            for variable in variable_by_slot.get(slot_index, ())
        ]
        problem += pulp.lpSum(variables) <= new_study_capacity, f"consecutive_limit_{window_start}"

    objective_terms = [
        weights[task_index] * variable
        for (task_index, _slot_index), variable in x_variables.items()
    ]
    objective_terms.extend(bonuses[task_index] * variable for task_index, variable in z_variables.items())
    problem += pulp.lpSum(objective_terms)

    return ModelArtifacts(
        request=request,
        candidates=candidates,
        problem=problem,
        x_variables=x_variables,
        z_variables=z_variables,
        weights=weights,
        bonuses=bonuses,
        fixed_slot_indices=fixed_slot_indices,
        fixed_seconds_by_day=fixed_seconds,
    )
