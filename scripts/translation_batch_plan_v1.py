"""Plan ordered context-closed translation batches under measured byte budgets."""

import translation_run_v1 as run


def plan(source, groups, measure, *, max_input, max_output, max_groups=None):
    """Group whole owned units without counting repeated context as owned work.

    Each group is (owned IDs, additional reviewed context IDs). The caller's
    measure(scope) returns worst estimated (input, output) bytes across stages;
    estimates never replace actual runner admission and exposure checks.
    """
    run.need(type(max_input) is int and max_input > 0 and type(max_output) is int and max_output > 0,
             "positive byte budgets required")
    run.need(max_groups is None or (type(max_groups) is int and max_groups > 0), "invalid group limit")
    units = source["units"]
    by_id = {unit["id"]: unit for unit in units}
    order = {unit["id"]: index for index, unit in enumerate(units)}
    run.need(len(units) == len(by_id), "source unit IDs must be unique")
    owned = [uid for ids, _ in groups for uid in ids]
    run.need(bool(groups) and all(ids for ids, _ in groups) and len(owned) == len(set(owned))
             and all(uid in by_id for uid in owned) and owned == sorted(owned, key=order.__getitem__),
             "owned groups must be nonempty, distinct, and in source order")

    def batch(selected):
        owned_ids = [uid for ids, _ in selected for uid in ids]
        scope = set(owned_ids)
        pending = owned_ids + [uid for _, extra in selected for uid in extra]
        visited = set()
        while pending:
            uid = pending.pop()
            if uid in visited:
                continue
            run.need(uid in by_id, "unknown governing context unit")
            visited.add(uid)
            pending.extend(by_id[uid]["contextIds"])
        unit_ids = sorted(visited, key=order.__getitem__)
        size_in, size_out = measure(run.workflow.select_scope(source, unit_ids))
        run.need(all(type(value) is int and value > 0 for value in (size_in, size_out)),
                 "measured input and output byte estimates required")
        return dict(ownedUnitIds=owned_ids, contextUnitIds=[uid for uid in unit_ids if uid not in scope],
                    unitIds=unit_ids, inputBytes=size_in, outputBytes=size_out)

    def fits(candidate):
        return candidate["inputBytes"] <= max_input and candidate["outputBytes"] <= max_output

    current = None
    start = 0
    result = []
    for end in range(1, len(groups) + 1):
        candidate = batch(groups[start:end]) if max_groups is None or end - start <= max_groups else None
        if candidate is None or not fits(candidate):
            run.need(current is not None, f"complete context-closed group {start + 1} exceeds byte budget")
            result.append(current)
            start = end - 1
            candidate = batch(groups[start:end])
            run.need(fits(candidate), f"complete context-closed group {end} exceeds byte budget")
        current = candidate
    result.append(current)
    return result
