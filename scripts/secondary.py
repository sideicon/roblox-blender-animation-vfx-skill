"""Corner-preserving overlaps for keyed action and continuous secondary motion for loops."""

from math import cos, exp, pi, sin

MODES = ("off", "idle", "guard", "move", "attack", "auto")


def state(actor, f, fps, tier):
    config = actor.get("secondary", "auto" if tier else "off")
    if isinstance(config, str):
        config = {"mode": config}
    if not isinstance(config, dict):
        raise TypeError("secondary must be a preset or a settings object")
    mode = config.get("mode", "auto")
    strength = float(config.get("amount", 1))
    period = float(config.get("period", 3.25))
    if mode not in MODES or not 0 <= strength <= 2 or period <= 0:
        raise ValueError("Check secondary mode, amount (0..2) and positive period in seconds")
    if mode == "off" or strength == 0:
        return None
    intensity = (0, 0.0, 0.42, 0.78, 1.13)[tier or 3]
    if mode == "attack":
        strength *= 1.22
    if not intensity:
        return None
    styles = {
        "idle": (1, 0, 0),
        "guard": (0.76, 1, 0),
        "move": (0.2, 0, 1),
        "attack": (0, 0, 0),
        "auto": (0, 0, 0),
    }
    base = styles[mode]
    prev = -1
    for k in config.get("changes", []):
        start, span = k["f"], k.get("blend", 8)
        if k["mode"] not in styles or start <= prev or span < 0:
            raise ValueError("Use ordered secondary changes with a non-negative blend.")
        if f < start:
            break
        u = min(1, (f - start) / span) if span else 1
        base = tuple(a + (b - a) * u * u * (3 - 2 * u) for a, b in zip(base, styles[k["mode"]]))
        prev = start
    breath, guard, step = base
    phase = 2 * pi * (f / fps / period + config.get("phase", 0))
    lock = 1.0
    for frame in config.get("pins", []):
        x = min(1, abs(f - frame) / max(1, 0.14 * fps))
        lock = min(lock, x * x * (3 - 2 * x))
    for first, last in config.get("locks", []):
        x = min(1, max(0, first - f, f - last) / max(1, 0.14 * fps))
        lock = min(lock, x * x * (3 - 2 * x))
    return (
        tier or 3,
        strength * intensity * lock,
        phase,
        breath,
        guard,
        step,
        config.get("exclude", []),
    )


def offset(state, name, start, end, a, b, u, f, fps, gripped):
    """Return eased progress and a local rotation in degrees. Applied before stance IK."""
    neutral = (u, (0, 0, 0))
    if not state or name in state[-1] or a.get("ease") == "hold" or b.get("cut"):
        return neutral
    tier, power, t, breath, guard, step, _ = state
    head = name == "Head"
    chest = name in ("Torso", "UpperTorso")
    arm = "Arm" in name or "Hand" in name
    if not (head or chest or arm) or (gripped and not head):
        return neutral
    sign = 1 if name.startswith("Right") else -1
    lower = "Lower" in name
    wrist = "Hand" in name
    lag = 0.24 if wrist else 0.19 if lower else 0.11 if arm else -0.12 if head else -0.07
    travel = start.to_quaternion().rotation_difference(end.to_quaternion()).angle
    travel = min(1, abs(travel) * 1.85)
    # Zero correction at every authored key, on step holds and through cuts.
    arc = 4 * u * (1 - u)
    k = u - lag * power * arc * (0.7 if tier == 2 else 1)
    k = max(0, min(1, k))
    x = y = z = 0
    if tier >= 3:
        if arm:
            z = sign * (6 if lower else 10) * arc * travel
            y = -sign * 4 * travel * arc
        elif chest:
            x = -3.8 * arc * travel
        elif head:
            x = 2.2 * arc * travel
    if tier == 4 and a != b:
        # A damped change of direction and wrist recoil on long recoveries.
        sec = (f - a["f"]) / fps
        rebound = sin(sec * 30) * exp(-5.2 * sec) * arc * travel
        x += rebound * (25 if arm else -9)
        z += sign * rebound * (11 if arm else 3)
    if head:
        x += -1.65 * breath * sin(t - 0.45) + 0.75 * step * cos(2 * t - 0.35)
        y += breath * (4.3 - guard) * sin(t - 0.72) + 2.8 * step * cos(t)
        z += -0.83 * breath * cos(t - 0.14)
    elif chest:
        x += 2.24 * breath * sin(t) + 1.7 * step * sin(2 * t)
        y += 1.85 * breath * cos(t) + 2.85 * guard * sin(2 * t - 0.31) + 4.25 * step * cos(t)
        z += 1.35 * breath * sin(t - 0.9) + 1.9 * step * sin(t)
    elif arm:
        delay = 0.88 if wrist else 0.58 if lower else 0.27
        x += breath * (2.55 * sin(t - delay + sign * 0.36) + guard * 2.6 * cos(2 * t + sign * 0.4))
        z += sign * breath * 1.9 * sin(t - delay)
        if lower or wrist:
            x += sign * step * 5.0 * sin(t - delay)
        if tier == 4 and wrist:
            y += breath * 2.25 * sin(2 * t - delay)
    return k, (x * power, y * power, z * power)
