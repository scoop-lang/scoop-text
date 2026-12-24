"""Release workload checks. Scripted desktop submissions and CPU-only paints have separate budgets."""

from math import ceil
from statistics import median

# p95 in ms on the documented macOS reference machine. Timing gates are opt-in.
BUDGET = {
    "edit": 16.67,
    "split": 16.67,
    "scroll": 4.0,
    "cold": 3.0,
    "warm": 1.0,
    "wheel": 25.0,
    "type": 33.34,
    "read": 20.0,
}


def summarize(log, desktop=False, reading=False, strict=False):
    expected = (
        ({"read": 44} if reading else {"wheel": 44, "type": 28})
        if desktop
        else dict.fromkeys(("edit", "split", "scroll", "cold", "warm"), 40)
    )
    samples = {key: [] for key in expected}
    cache = None
    for line in log.splitlines():
        fields = line.split()
        if not fields:
            continue
        if fields[0] == "frame" and desktop:
            _, key, _, _, duration = fields
        elif fields[0] == "cache":
            cache = list(map(int, fields[1:]))
            continue
        elif fields[0] in samples and not desktop:
            key, _, _, _, _, duration, work = fields
            if key in {"scroll", "warm", "cold"} and int(work):
                raise ValueError(f"Unexpected pagination during {key}")
        else:
            continue
        samples[key].append(int(duration) / 1_000_000)
    if not desktop and (not cache or cache[0] != expected["warm"] or cache[2] > 12):
        raise ValueError("Unexpected cache counters")
    failures = []
    print("mode      n    p50 ms    p95 ms    max ms    budget ms")
    for key, values in samples.items():
        n = len(values)
        if n != expected[key]:
            raise ValueError(f"{key} produced {n} samples, expected {expected[key]}")
        p95 = sorted(values)[ceil(0.95 * n) - 1]
        budget = BUDGET[key]
        print(
            f"{key:7s} {n:3d} {median(values):9.3f} {p95:9.3f} {max(values):9.3f} {budget:12.2f}"
        )
        if p95 > budget:
            failures.append(key)
    if strict and failures:
        raise SystemExit("Exceeded local p95 budget for " + ", ".join(failures))


def summarize_opening(logs, reading=False, strict=False, *, table=False):
    """Time from native file read to submission. Each log must reach its final frame."""
    mode = "reader" if reading else "editor"
    coverage = None
    samples = []
    for policy, log in zip(("eager", "progressive"), logs, strict=True):
        lines = [line.split() for line in log.splitlines()]
        frames = [f for f in lines if f and f[0] == "opening"]
        result = [f[1:] for f in lines if f and f[0] == "coverage"]
        if not frames or len(result) != 1 or len(result[0]) != 5:
            raise ValueError(f"Missing opening results for {policy}")
        prev = 0
        for index, frame in enumerate(frames, 1):
            last = index == len(frames)
            stage = "complete" if last else "partial"
            if len(frame) != 8 or frame[1:5] != [mode, policy, stage, str(index)]:
                raise ValueError(f"Unexpected frame {frame}")
            if int(frame[5]) <= prev or int(frame[7]) < int(frame[6]):
                raise ValueError(f"Invalid page count or elapsed time {frame}")
            prev = int(frame[5])
        if (policy == "eager") != (len(frames) == 1):
            raise ValueError(f"Unexpected publication count for {policy}")
        if table:
            rows = [f for f in lines if f and f[0] == "rows"]
            previous = 0
            for f, r in zip(frames, rows, strict=True):
                if len(r) != 4 or f[5] != r[1] or int(r[3]) != 2050:
                    raise ValueError(f"Unexpected table progress {r}")
                if not previous <= int(r[2]) <= int(r[3]):
                    raise ValueError(f"Invalid prepared row count {r}")
                previous = int(r[2])
            if (
                previous != 2050
                or prev < 200
                or (policy == "progressive" and int(rows[0][2]) >= 2050)
            ):
                raise ValueError("Single table was not delivered incrementally")
            print(
                f"{mode} {policy} first content with {rows[0][2]} of 2050 rows prepared"
            )
        summary = (prev, result[0])
        if coverage is not None and coverage != summary:
            raise ValueError("Document pagination differs between modes")
        coverage = summary
        first = int(frames[0][7]) / 1e6
        total = int(frames[-1][7]) / 1e6
        samples.append((first, total))
        print(
            f"{mode} {policy} first {first:.2f} ms, complete {total:.2f} ms, {prev} pages"
        )
    if strict and samples[1][0] > samples[0][0] * (0.50 if reading else 0.55):
        raise SystemExit("Visible pages exceeded the local first-frame budget")


def summarize_navigation(logs, fixture, reading=False, strict=False):
    """Require independently drawn real content and reconciliation after release."""
    mode = "reader" if reading else "editor"
    expected_page = 300 if fixture == "table" else 126
    reference = None
    first = {}
    for policy in ("sequential", "priority", "paused"):
        lines = [s.split() for s in logs[policy].splitlines() if s]
        frames = [f for f in lines if f[0] == "seek"]
        verified = [f for f in lines if f[0] == "verified"]
        coverage = [f for f in lines if f[0] == "coverage"]
        if len(verified) != 1 or len(coverage) != 1:
            raise ValueError(f"Missing verified {mode} {fixture} result")
        signature = [fixture, mode, policy]
        held = policy == "paused"
        if (
            len(frames) != (43 if held else 1)
            or verified[0][1:4] != signature
            or int(verified[0][4]) != (19 if held else 1)
            or verified[0][5] != coverage[0][-1]
        ):
            raise ValueError(f"Bad {fixture} {policy} frame count")
        if reference is not None and coverage != reference:
            raise ValueError("Navigation changed the final document")
        reference = coverage
        for i, frame in enumerate(frames):
            warm = i > 18
            step = i - 18 if warm else i
            kind = "warm" if warm else "scroll" if 0 < i <= 16 else "jump"
            if (
                len(frame) != 9
                or frame[1:4] != signature
                or frame[4] != kind
                or int(frame[5]) != step
                or (i == 0 and int(frame[6]) != expected_page)
                or (frame[7] == "true") != (policy != "sequential" and not warm)
                or int(frame[8]) <= 0
            ):
                raise ValueError(f"Invalid destination or preview {frame}")
        first[policy] = int(frames[0][-1]) / 1e6
        if held:
            for action in ("scroll", "warm"):
                values = sorted(int(f[-1]) / 1e6 for f in frames if f[4] == action)
                p95 = values[ceil(0.95 * len(values)) - 1]
                print(
                    f"{fixture} {mode} {action} n={len(values)} median {median(values):.2f} ms p95 {p95:.2f} ms"
                )
                if (
                    strict
                    and action == "warm"
                    and p95 > BUDGET["read" if reading else "wheel"]
                ):
                    raise SystemExit("Exceeded local warm scrolling budget")
    print(
        f"{fixture} {mode} jump sequential {first['sequential']:.2f} ms, priority {first['priority']:.2f} ms, paused {first['paused']:.2f} ms"
    )
    if strict and first["priority"] > first["sequential"] * (0.50 if reading else 0.55):
        raise SystemExit("Exceeded local jump budget")


def continuity_frames(log, reading):
    """Validate target content, reversals and each handoff before timing."""
    mode = "reader" if reading else "editor"
    lines = [s.split() for s in log.splitlines() if s.strip()]
    frames = [s for s in lines if s[0] == "motion"]
    checks = [s for s in lines if s[0] == "handoff"]
    coverage = [s for s in lines if s[0] == "coverage"]
    if (
        len(frames) != 64
        or len(checks) != 1
        or len(coverage) != 1
        or len(checks[0]) != 11
        or len(coverage[0]) != 5
    ):
        raise ValueError("Incomplete continuity run")
    pages, borders, floats, controls = map(int, coverage[0][1:])
    _, name, start, end, offset, y, final, missing, drift, changes, crossed = checks[0]
    if (
        name != mode
        or pages < 250
        or borders < 28 * 32 * 2
        or floats != 28
        or controls != 56
        or int(start) == int(end)
        or not 0 <= int(end) < pages
        or int(missing)
        or not 0 <= float(drift) <= 0.5
        or not abs(float(y) - float(final)) <= 0.5
        or int(changes) < 1
    ):
        raise ValueError(
            f"Incorrect preview handoff or incomplete sample {checks} {coverage}"
        )

    goal = 108
    for step, frame in enumerate(frames):
        if step:
            forward = step <= 24 or 49 <= step <= 55 or step == 63
            goal += (16 if 49 <= step <= 62 else 2) * (1 if forward else -1)
        if (
            len(frame) != 8
            or frame[1] != mode
            or int(frame[2]) != step
            or int(frame[3]) != goal
            or frame[4] not in ("true", "false")
            or int(frame[5]) <= 0
            or int(frame[6]) <= 0
            or int(frame[7]) < 0
        ):
            raise ValueError(f"Unexpected frame {frame}")
    if frames[-1][6] != offset or frames[-1][3] != start:
        raise ValueError("The handoff did not use the last visible line")
    for first, last in ((0, 48), (48, 62)):
        for i in range((last - first) // 2):
            if frames[first + i][6] != frames[last - i][6]:
                raise ValueError(
                    f"Returning to the same page changed the source at {first + i}"
                )
            if int(frames[first + i][6]) >= int(frames[first + i + 1][6]):
                raise ValueError("Forward scroll did not advance through the source")

    print(
        f"{mode} {pages} pages, source byte {offset}, page {int(start) + 1} -> {int(end) + 1}, "
        f"max shift {float(drift):.3f} px over {changes} replacement frames"
    )
    edges = sum(row[4] == "true" for row in frames[1:49])
    if (
        edges != int(crossed)
        or edges < 2
        or sum(row[4] == "true" for row in frames[49:63]) < 12
    ):
        raise ValueError("Trace did not leave enough preview windows")
    return frames


def summarize_continuity(logs, reading=False, strict=False):
    # Pool three independent windows. With just 14 long jumps a nearest-rank
    # p95 would be the single slowest event in the run.
    if len(logs) != 3:
        raise ValueError("Expected three independent continuity runs")
    mode = "reader" if reading else "editor"
    runs = [continuity_frames(log, reading) for log in logs]
    for label, start, end in (("scroll", 1, 49), ("fast", 49, 63)):
        trace = [row for run in runs for row in run[start:end]]
        times = sorted(int(row[5]) / 1e6 for row in trace)
        edges = sum(row[4] == "true" for row in trace)
        delayed = sum(int(row[7]) > 0 for row in trace)
        p95 = times[ceil(0.95 * len(times)) - 1]
        print(
            f"{mode} {label} n={len(times)} outside={edges} delayed={delayed} "
            f"median {median(times):.2f} ms p95 {p95:.2f} ms max {max(times):.2f} ms"
        )
        if strict:
            budget = (
                (29 if reading else 33.34)
                if label == "scroll"
                else (50 if reading else 58)
            )
            if p95 > budget or (
                label == "fast" and (median(times) > 25 or delayed > 6 * len(runs))
            ):
                raise SystemExit(f"Exceeded local {mode} {label} budget")
