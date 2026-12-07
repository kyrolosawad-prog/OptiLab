
from functools import lru_cache

import numpy as np
import sympy as sp

from function_parser import FunctionError, parse_constraint, parse_function, to_text, x, y


# exmaples  (shown in the "Try an example" menus), very simple but repetitive code 

EXAMPLES = [
    {"name": "Quadratic bowl", "formula": "x^2 + y^2",
     "tip": "A smooth bowl with one lowest point."},
    {"name": "Shifted quadratic", "formula": "(x-2)^2 + 2*(y+1)^2",
     "tip": "A bowl whose lowest point has moved away from the middle."},
    {"name": "Saddle", "formula": "x^2 - y^2",
     "tip": "Curves up in one direction and down in the other, like a horse saddle."},
    {"name": "Egg carton", "formula": "sin(x) + cos(y)",
     "tip": "Lots of hills and valleys in a repeating pattern."},
    {"name": "Single hill", "formula": "e^(-(x^2 + y^2))",
     "tip": "A smooth hill with one highest point."},
    {"name": "Hills and valleys", "formula": "x^3 - 3*x + y^2",
     "tip": "One valley, one mountain pass (saddle)."},
    {"name": "Four valleys (Himmelblau)", "formula": "(x^2 + y - 11)^2 + (x + y^2 - 7)^2",
     "tip": "A famous test function with four separate lowest points."},
]

CONSTRAINT_EXAMPLES = [
    {"name": "Straight line", "constraint": "x + y = 2"},
    {"name": "Circle", "constraint": "x^2 + y^2 = 1"},
    {"name": "Parabola", "constraint": "y = x^2"},
    {"name": "Hyperbola", "constraint": "x*y = 1"},
]


# small helpers

def fmt(value):
    """Format a number for a sentence: 8.0 -> '8', 0.1234567 -> '0.123457'."""
    if value is None or not np.isfinite(value):
        return "undefined"
    if abs(value) < 1e-12:
        return "0"
    return f"{value:.6g}"


def tidy(value):
    """round away floating-point dust: 1.0000000001 -> 1.0 and -0.0 -> 0.0."""
    return round(float(value), 9) + 0.0

# this clean_grid function was written using the help of Claude
def clean_grid(values):
    """
    turn a NumPy grid into plain lists for JSON
    JSON cannot store NaN or infinity, so undefined points become None (null)
    """
    return [
        [float(v) if np.isfinite(v) else None for v in row]
        for row in values
    ]


def check_window(low, high):
    """make sure a plotting/sampling range makes sense."""
    if not low < high:
        raise FunctionError("The minimum of the range must be smaller than the maximum.")
    if max(abs(low), abs(high)) > 1e6:
        raise FunctionError("Please keep the range between -1,000,000 and 1,000,000.")


# 2. math function - everything we know about one function f(x, y)



EXTRA_FUNCTIONS = {"DiracDelta": lambda v: np.zeros_like(np.asarray(v, dtype=float))}

# errors that can happen while turning a formula into numbers
NUMERIC_ERRORS = (NameError, TypeError, ValueError, ZeroDivisionError, OverflowError)

# the follow two functions were written using help from Claude
def to_numeric(expression):
    """
    Turn a SymPy expression into a fast NumPy function f(px, py).
    It works on single numbers AND on whole grids of numbers at once.
    Places where the formula is undefined (like 1/0) come out as NaN.
    """
    function = sp.lambdify((x, y), expression, modules=[EXTRA_FUNCTIONS, "numpy"])

    def evaluate(px, py):
        px = np.asarray(px, dtype=float)
        py = np.asarray(py, dtype=float)
        shape = np.broadcast(px, py).shape
        try:
            with np.errstate(all="ignore"):
                result = np.asarray(function(px, py), dtype=float)
        except NUMERIC_ERRORS:
            return np.full(shape, np.nan)
        return np.broadcast_to(result, shape)      # constants like "5" become a full grid

    return evaluate


def to_numeric_matrix(matrix, symbols):
    """
    Like to_numeric, but for a small SymPy matrix (a gradient, a Hessian, ...).
    Takes a list of numbers (one per symbol) and returns a NumPy array.
    """
    function = sp.lambdify(symbols, matrix, modules=[EXTRA_FUNCTIONS, "numpy"])

    def evaluate(point):
        try:
            with np.errstate(all="ignore"):
                result = function(*[np.float64(v) for v in point])
            return np.array(result, dtype=float).reshape(matrix.shape)
        except NUMERIC_ERRORS:
            return np.full(matrix.shape, np.nan)

    return evaluate


class MathFunction:
    """
    a function f(x, y) typed by the person, plus everything derived from it
        .expr        the formula (a SymPy expression)
        .fx, .fy     partial derivatives (formulas)
        .value()     f at a point (or at a whole grid of points)
        .gradient()  the gradient vector at a point
        .hessian_at() the matrix of second derivatives at a point
    """

    def __init__(self, text):
        self.expr = parse_function(text)          # raises FunctionError if the text is bad
        self.text = str(text).strip()

        self.fx = sp.diff(self.expr, x)
        self.fy = sp.diff(self.expr, y)
        self.hessian_matrix = sp.hessian(self.expr, (x, y))

        self._value = to_numeric(self.expr)
        self._gradient = to_numeric_matrix(sp.Matrix([self.fx, self.fy]), (x, y))
        self._hessian = to_numeric_matrix(self.hessian_matrix, (x, y))

        self.is_constant = (self.fx == 0 and self.fy == 0)
        self.has_corners = self.expr.has(sp.Abs)   # abs() makes sharp corners

    def value(self, px, py):
        return self._value(px, py)

    def gradient(self, px, py):
        return self._gradient((px, py)).ravel()

    def hessian_at(self, px, py):
        return self._hessian((px, py))

# the following lines were generated by the help of Claude
@lru_cache(maxsize=128)
def get_function(text):
    """parse a function once and remember it (the same text is often used again)."""
    return MathFunction(text)


# the following code is applying newton's method, which I gathered from research and help from Claude, and it is basically a general-purpose equation solver
# newton's method solves "residual(p) = 0" by repeatedly asking:
#     "if the equations were straight lines, where would they hit zero?"
# and jumping there
# it usually homes in on a solution very quickly

def solve_linear(matrix, vector):
    """solve matrix * step = vector (falls back to a best guess if there is no exact answer)"""
    try:
        return np.linalg.solve(matrix, vector)
    except np.linalg.LinAlgError:
        return np.linalg.lstsq(matrix, vector, rcond=None)[0]

# the following function required help from Claude code, as some of the mathematical applications needed were beyond my knowledge from Math 21A
def newton_solve(residual, jacobian, start, max_steps=100, tolerance=1e-12, max_step_size=10.0):
    """
    try to find a point where residual(point) = 0.

    residual(point)  -> NumPy vector (the equations; we want them all to be 0)
    jacobian(point)  -> NumPy matrix (how each equation changes with each unknown)
    start            -> where to begin searching

    Returns the solution as a NumPy array, or None if this start didn't work.
    """
    point = np.array(start, dtype=float)

    for _ in range(max_steps):
        r = residual(point)
        if not np.all(np.isfinite(r)):
            return None

        slopes = jacobian(point)
        if not np.all(np.isfinite(slopes)):
            return None

        step = solve_linear(slopes, r)

        if np.max(np.abs(r)) < tolerance:
            # "Almost zero" is not enough: on a very flat plateau (like the far
            # tail of a hill) the equations are almost zero everywhere. A true
            # solution is one where Newton's next jump is also tiny.
            if np.linalg.norm(step) < 1e-3 * (1 + np.linalg.norm(point)):
                return point
            return None

        size = np.linalg.norm(step)
        if size > max_step_size:                 # don't take wild leaps
            step = step * (max_step_size / size)

        point = point - step
        if not np.all(np.isfinite(point)) or np.max(np.abs(point)) > 1e6:
            return None

    # ran out of steps: accept only if we are very close anyway
    r = residual(point)
    if np.all(np.isfinite(r)) and np.max(np.abs(r)) < 1e-7:
        return point
    return None


def far_enough_apart(candidate, others, tolerance=1e-4):
    """True if the candidate point is not (almost) the same as one we already have."""
    for other in others:
        close = all(
            abs(candidate[k] - other[k]) < tolerance * (1 + abs(other[k]))
            for k in ("x", "y")
        )
        if close:
            return False
    return True


# critical points and function explorer

def classify_critical_point(hessian):
    """
    The "second derivative test" for a flat spot of f(x, y).
    Look at the eigenvalues of the Hessian (how the surface curves):
        all positive   -> curves up every way      -> minimum (valley bottom)
        all negative   -> curves down every way    -> maximum (hill top)
        mixed signs    -> up one way, down another -> saddle
        otherwise      -> the test can't decide
    """
    if not np.all(np.isfinite(hessian)):
        return "unclear"

    symmetric = (hessian + hessian.T) / 2
    eigenvalues = np.linalg.eigvalsh(symmetric)
    limit = 1e-7 * max(1.0, float(np.max(np.abs(eigenvalues))))

    if np.all(eigenvalues > limit):
        return "minimum"
    if np.all(eigenvalues < -limit):
        return "maximum"
    if eigenvalues[0] < -limit and eigenvalues[-1] > limit:
        return "saddle"
    return "unclear"


def slide(function, start, uphill, size):
    """
    Walk from `start` along the gradient (uphill) or against it (downhill),
    taking smaller steps whenever a step doesn't help. This carries a starting
    point close to a nearby hill top or valley bottom, where Newton's method
    can then finish the job precisely.
    """
    point = np.array(start, dtype=float)
    value = float(function.value(point[0], point[1]))
    step = size

    for _ in range(40):
        gradient = function.gradient(point[0], point[1])
        length = np.linalg.norm(gradient)
        if not np.isfinite(length) or length < 1e-14 or not np.isfinite(value):
            break

        direction = gradient / length if uphill else -gradient / length
        trial = point + step * direction
        trial_value = float(function.value(trial[0], trial[1]))

        improved = trial_value > value if uphill else trial_value < value
        if np.isfinite(trial_value) and improved:
            point, value = trial, trial_value
        else:
            step /= 2
            if step < 1e-9:
                break

    return point


def find_critical_points(function, low=-5.0, high=5.0, grid=9, max_points=12):
    """
    Find points inside [low, high] x [low, high] where the gradient is zero.

    Returns (points, truncated). Each point is a dictionary with x, y, value
    and kind ("minimum", "maximum", "saddle" or "unclear").
    """
    if function.is_constant:
        return [], False

    def residual(point):
        return function.gradient(point[0], point[1])

    def jacobian(point):
        return function.hessian_at(point[0], point[1])

    found = []
    grid_points = np.linspace(low, high, grid)
    slack = 1e-9 * (high - low)

    for start_x in grid_points:
        for start_y in grid_points:
            grid_start = (start_x, start_y)

            # begin Newton's method from the grid point itself, and also from
            # where we end up after sliding downhill and uphill from it
            beginnings = [
                grid_start,
                slide(function, grid_start, uphill=False, size=(high - low) / 10),
                slide(function, grid_start, uphill=True, size=(high - low) / 10),
            ]

            for beginning in beginnings:
                solution = newton_solve(residual, jacobian, beginning, max_steps=60)
                if solution is None:
                    continue

                px, py = float(solution[0]), float(solution[1])
                inside = (low - slack <= px <= high + slack) and (low - slack <= py <= high + slack)
                value = float(function.value(px, py))
                if not inside or not np.isfinite(value):
                    continue

                point = {"x": px, "y": py}
                if far_enough_apart(point, found, tolerance=1e-3):
                    found.append({
                        "x": px, "y": py, "value": value,
                        "kind": classify_critical_point(function.hessian_at(px, py)),
                    })

    found.sort(key=lambda p: p["value"])
    truncated = len(found) > max_points

    return [
        {"x": tidy(p["x"]), "y": tidy(p["y"]), "value": tidy(p["value"]), "kind": p["kind"]}
        for p in found[:max_points]
    ], truncated


def describe_critical_points(function, points, truncated, low, high):
    """a plain-English sentence about the critical points we found"""
    if function.is_constant:
        return "This function is constant, so the surface is flat everywhere and every point is a critical point."

    where = f"between {fmt(low)} and {fmt(high)}"
    if not points:
        note = (f"No critical points were found {where}. That means the surface keeps "
                "sloping the whole way there, with no flat spot. Try a wider range.")
    else:
        note = f"Found {len(points)} critical point(s) {where}."
        if truncated:
            note += " There are more than this; only the lowest ones are shown."
        if any(p["kind"] == "unclear" for p in points):
            note += (" 'Unclear' means the curvature test can't decide "
                     "(for example the surface is flat in one direction, like a long trough).")

    if function.has_corners:
        note += (" Note: abs() creates sharp corners, and derivative-based methods "
                 "can't find a minimum that sits exactly on a corner.")
    return note


def explore_function(function_text, px, py, vx=1.0, vy=0.0, low=-5.0, high=5.0, grid_size=60):
    """
    analyze f at the point (px, py): value, partial derivatives, gradient,
    directional derivative, critical points, and a grid for the 3D/contour plots
    """
    function = get_function(function_text)
    check_window(low, high)

    # --- the function and its slopes at the chosen point ---
    value = float(function.value(px, py))
    if not np.isfinite(value):
        raise FunctionError(
            f"The function isn't defined at ({fmt(px)}, {fmt(py)}) "
            "(for example it divides by zero or takes the square root of a negative number). "
            "Try a different point."
        )

    gradient = function.gradient(px, py)
    if not np.all(np.isfinite(gradient)):
        raise FunctionError(
            f"The function has a value at ({fmt(px)}, {fmt(py)}) but no well-defined slope there "
            "(it may have a sharp corner). Try a nearby point."
        )
    partial_x, partial_y = float(gradient[0]), float(gradient[1])

    # --- directional derivative: slope in the direction (vx, vy) ---
    magnitude = float(np.hypot(vx, vy))
    if magnitude == 0:
        raise FunctionError("Direction vector cannot be zero.")

    unit_x, unit_y = vx / magnitude, vy / magnitude
    directional = partial_x * unit_x + partial_y * unit_y
    steepness = float(np.hypot(partial_x, partial_y))

    # --- critical points ---
    points, truncated = find_critical_points(function, low, high)

    # --- grid of values for the plots ---
    coordinates = np.linspace(low, high, grid_size)
    grid_x, grid_y = np.meshgrid(coordinates, coordinates)
    heights = function.value(grid_x, grid_y)

    return {
        "function_text": function.text,
        "function_latex": sp.latex(function.expr),
        "function_plain": to_text(function.expr),
        "partial_x_latex": sp.latex(function.fx),
        "partial_y_latex": sp.latex(function.fy),
        "partial_x_plain": to_text(function.fx),
        "partial_y_plain": to_text(function.fy),

        "point": [px, py],
        "function_value": value,
        "partial_x": partial_x,
        "partial_y": partial_y,
        "gradient": [partial_x, partial_y],
        "gradient_length": steepness,
        "directional_derivative": float(directional),
        "direction": [unit_x, unit_y],

        "critical_points": points,
        "critical_note": describe_critical_points(function, points, truncated, low, high),

        "surface": {
            "x": coordinates.tolist(),
            "y": coordinates.tolist(),
            "z": clean_grid(heights),
        },
        "explanation": explain_point(px, py, value, partial_x, partial_y, steepness, vx, vy, directional),
    }


def explain_point(px, py, value, partial_x, partial_y, steepness, vx, vy, directional):
    """Describe the results in plain English."""
    sentences = [f"At the point ({fmt(px)}, {fmt(py)}) the function equals {fmt(value)}."]

    if steepness < 1e-9:
        sentences.append(
            "The gradient is zero here, so the surface is perfectly flat at this point. "
            "That makes it a critical point: the bottom of a valley, the top of a hill, or a saddle."
        )
    else:
        sentences.append(
            f"The gradient is ({fmt(partial_x)}, {fmt(partial_y)}). It points the way the surface "
            f"climbs fastest, at {fmt(steepness)} per unit of distance. Walking the opposite way "
            "is the quickest way downhill."
        )

    if abs(directional) < 1e-9:
        trend = "staying level"
    elif directional > 0:
        trend = "rising"
    else:
        trend = "falling"
    sentences.append(
        f"If you walk in the direction ({fmt(vx)}, {fmt(vy)}), the function is {trend}"
        + ("" if trend == "staying level" else f" at {fmt(abs(directional))} per unit step")
        + "."
    )
    return " ".join(sentences)


# monte carlo optimization 


MAX_SAMPLES = 100000
MAX_PLOTTED_POINTS = 5000


def monte_carlo(function_text="x^2 + y^2", samples=10000, lower=-5, upper=5, seed=42):
    """
    Estimate the minimum of f by trying `samples` random points.
    It is like throwing darts at the function and keeping the lowest score.
    """
    if samples < 1 or samples > MAX_SAMPLES:
        raise FunctionError(f"Samples must be between 1 and {MAX_SAMPLES:,}.")
    check_window(lower, upper)

    function = get_function(function_text)
    random = np.random.default_rng(seed)

    # Random coordinates, spread evenly over the square [lower, upper] x [lower, upper]
    x_values = random.uniform(lower, upper, samples)
    y_values = random.uniform(lower, upper, samples)
    values = function.value(x_values, y_values)

    # Points where f isn't defined (like 1/0) can never be "the best".
    defined = np.isfinite(values)
    invalid_count = int(samples - np.count_nonzero(defined))
    if invalid_count == samples:
        raise FunctionError(
            "The function wasn't defined at any of the random points. Try a different range."
        )
    scores = np.where(defined, values, np.inf)

    best_index = int(np.argmin(scores))
    best_x, best_y, best_value = float(x_values[best_index]), float(y_values[best_index]), float(scores[best_index])

    # Track the best value so far. We only keep the moments when a new record
    # was set, which keeps the data small however many samples we use.
    best_so_far = np.minimum.accumulate(scores)
    with np.errstate(invalid="ignore"):
        record_moves = np.flatnonzero(np.diff(best_so_far, prepend=np.inf) < 0)
    convergence_samples = (record_moves + 1).tolist()
    convergence_best = best_so_far[record_moves].tolist()
    if convergence_samples[-1] != samples:        # extend the line to the last sample
        convergence_samples.append(samples)
        convergence_best.append(convergence_best[-1])

    # Compare with calculus: the lowest valley-bottom inside the same range.
    points, _ = find_critical_points(function, lower, upper)
    valleys = [p for p in points if p["kind"] == "minimum"]
    reference = valleys[0] if valleys else None       # points are sorted lowest first
    gap = (best_value - reference["value"]) if reference else None

    shown = min(samples, MAX_PLOTTED_POINTS)
    shown_values = np.where(np.isfinite(values[:shown]), values[:shown], np.nan)

    return {
        "function_latex": sp.latex(function.expr),
        "function_plain": to_text(function.expr),
        "samples": samples,
        "best_x": best_x,
        "best_y": best_y,
        "best_value": best_value,
        "reference": reference,
        "absolute_error": gap,
        "mean_value": float(np.mean(values[defined])),
        "standard_deviation": float(np.std(values[defined])),
        "invalid_samples": invalid_count,
        "plot": {
            "x": x_values[:shown].tolist(),
            "y": y_values[:shown].tolist(),
            "values": [float(v) if np.isfinite(v) else None for v in shown_values],
            "shown": shown,
        },
        "convergence": {"samples": convergence_samples, "best": convergence_best},
        "explanation": explain_monte_carlo(
            samples, lower, upper, best_x, best_y, best_value, reference, gap, invalid_count),
    }


def explain_monte_carlo(samples, lower, upper, best_x, best_y, best_value, reference, gap, invalid_count):
    text = (
        f"I tried {samples:,} random points with x and y between {fmt(lower)} and {fmt(upper)}. "
        f"The lowest value I found was {fmt(best_value)}, at about ({fmt(best_x)}, {fmt(best_y)})."
    )

    if reference is None:
        text += (" I couldn't find a flat lowest point with calculus inside this range to compare "
                 "against, so the true minimum may sit on the edge of the range (or not exist).")
    elif gap < -1e-9:
        text += (f" Calculus finds a valley bottom at ({fmt(reference['x'])}, {fmt(reference['y'])}) "
                 f"where f = {fmt(reference['value'])}, but the random search found something even lower. "
                 "That means the true lowest point in this range is on its edge.")
    else:
        text += (f" Calculus finds the exact valley bottom at ({fmt(reference['x'])}, {fmt(reference['y'])}) "
                 f"where f = {fmt(reference['value'])}, so the random search was off by {fmt(gap)}. "
                 "More samples usually shrink that gap.")

    if invalid_count:
        text += f" {invalid_count:,} random points were skipped because f isn't defined there."
    return text


# lagrange multipliers (constrained optimization)

def classify_constrained_point(function, g_gradient, g_hessian, px, py, multiplier):
    """
    Decide if a Lagrange candidate is a minimum or maximum *along the curve*.
    We check how the "Lagrangian" f - lambda*g curves in the direction that
    runs along the constraint curve (the tangent direction).
    """
    grad_g = g_gradient((px, py)).ravel()
    if not np.all(np.isfinite(grad_g)) or np.linalg.norm(grad_g) < 1e-9:
        return "unclear"

    tangent = np.array([-grad_g[1], grad_g[0]])
    curvature_matrix = function.hessian_at(px, py) - multiplier * g_hessian((px, py))
    if not np.all(np.isfinite(curvature_matrix)):
        return "unclear"

    curvature = float(tangent @ curvature_matrix @ tangent) / float(tangent @ tangent)
    limit = 1e-7 * max(1.0, float(np.max(np.abs(curvature_matrix))))

    if curvature > limit:
        return "minimum"
    if curvature < -limit:
        return "maximum"
    return "unclear"


def lagrange_optimization(function_text="x^2 + y^2", constraint_text="x + y = 2"):
    """
    Find the best points of f(x, y) on the curve given by an equation such as "x + y = 2".
    """
    function = get_function(function_text)
    g, left, right = parse_constraint(constraint_text)
    multiplier = sp.Symbol("lam", real=True)

    g_x, g_y = sp.diff(g, x), sp.diff(g, y)

    # the three Lagrange equations. We want all of them to equal zero.
    equations = sp.Matrix([
        function.fx - multiplier * g_x,
        function.fy - multiplier * g_y,
        g,
    ])
    unknowns = (x, y, multiplier)
    equations_numeric = to_numeric_matrix(equations, unknowns)
    jacobian_numeric = to_numeric_matrix(equations.jacobian(list(unknowns)), unknowns)
    g_gradient = to_numeric_matrix(sp.Matrix([g_x, g_y]), (x, y))
    g_hessian = to_numeric_matrix(sp.hessian(g, (x, y)), (x, y))
    g_value = to_numeric(g)

    def residual(point):
        return equations_numeric(point).ravel()

    #  search from many starting points 
    near = np.linspace(-5, 5, 9)
    far = np.linspace(-50, 50, 5)
    starts = [(a, b) for a in near for b in near] + [(a, b) for a in far for b in far]

    candidates = []
    for start_x, start_y in starts:
        # A good first guess for lambda: the best match of grad f to lambda * grad g.
        grad_f = function.gradient(start_x, start_y)
        grad_g = g_gradient((start_x, start_y)).ravel()
        weight = float(grad_g @ grad_g)
        guess = float(grad_f @ grad_g) / weight if np.isfinite(weight) and weight > 1e-12 else 0.0
        if not np.isfinite(guess):
            guess = 0.0

        solution = newton_solve(residual, jacobian_numeric, (start_x, start_y, guess))
        if solution is None:
            continue

        px, py, lam_value = (float(v) for v in solution)
        value = float(function.value(px, py))
        if not np.isfinite(value):
            continue

        point = {"x": px, "y": py}
        if far_enough_apart(point, candidates):
            candidates.append({
                "x": px, "y": py, "lambda": lam_value, "value": value,
                "kind": classify_constrained_point(function, g_gradient, g_hessian, px, py, lam_value),
            })

    candidates.sort(key=lambda c: c["value"])
    candidates = [
        {"x": tidy(c["x"]), "y": tidy(c["y"]), "lambda": tidy(c["lambda"]),
         "value": tidy(c["value"]), "kind": c["kind"]}
        for c in candidates[:12]
    ]

    minima = [c for c in candidates if c["kind"] == "minimum"]
    maxima = [c for c in candidates if c["kind"] == "maximum"]
    best_min = minima[0] if minima else None
    best_max = maxima[-1] if maxima else None

    # --- data for the picture: f as colors, and the curve g = 0 on top ---
    reach = max([5.0] + [1.4 * max(abs(c["x"]), abs(c["y"])) for c in candidates])
    reach = min(reach, 1e6)
    coordinates = np.linspace(-reach, reach, 70)
    grid_x, grid_y = np.meshgrid(coordinates, coordinates)

    equation_latex = f"{sp.latex(left)} = {sp.latex(right)}"
    steps = [
        f"{sp.latex(function.fx)} = \\lambda \\left({sp.latex(g_x)}\\right)",
        f"{sp.latex(function.fy)} = \\lambda \\left({sp.latex(g_y)}\\right)",
        equation_latex,
    ]

    return {
        "function_latex": sp.latex(function.expr),
        "function_plain": to_text(function.expr),
        "constraint_latex": equation_latex,
        "constraint_plain": f"{to_text(left)} = {to_text(right)}",
        "steps_latex": steps,

        "candidates": candidates,
        "minimum": best_min,
        "maximum": best_max,
        # The original app's result names, for the lowest point:
        "x": best_min["x"] if best_min else None,
        "y": best_min["y"] if best_min else None,
        "minimum_value": best_min["value"] if best_min else None,
        "lambda": best_min["lambda"] if best_min else None,

        "plot": {
            "x": coordinates.tolist(),
            "y": coordinates.tolist(),
            "f": clean_grid(function.value(grid_x, grid_y)),
            "g": clean_grid(g_value(grid_x, grid_y)),
        },
        "explanation": explain_lagrange(candidates, best_min, best_max, right),
    }


def explain_lagrange(candidates, best_min, best_max, right_side):
    if not candidates:
        return (
            "I couldn't find any point that satisfies the Lagrange conditions. This can happen "
            "when no real point meets the constraint, or when f has no lowest/highest value along "
            "the curve (for example it keeps decreasing forever)."
        )

    values = [c["value"] for c in candidates]
    if len(candidates) >= 3 and max(values) - min(values) < 1e-9 * (1 + abs(values[0])):
        return (
            f"f has the same value ({fmt(values[0])}) at every point I tested on the constraint, "
            "so there is no single best point. The constraint runs along a level line of f."
        )

    sentences = []
    if best_min:
        sentences.append(
            f"The lowest value of f on the constraint is {fmt(best_min['value'])}, "
            f"at ({fmt(best_min['x'])}, {fmt(best_min['y'])}), "
            f"where the Lagrange multiplier is \u03bb = {fmt(best_min['lambda'])}."
        )
        if not right_side.free_symbols:
            sentences.append(
                f"The multiplier has a meaning: if the number on the right side of the equation "
                f"goes up by 1, the lowest value changes by roughly {fmt(best_min['lambda'])}."
            )
    if best_max:
        sentences.append(
            f"The highest value of f on the constraint is {fmt(best_max['value'])}, "
            f"at ({fmt(best_max['x'])}, {fmt(best_max['y'])})."
        )
    if not best_min and not best_max:
        sentences.append(
            "I found candidate points but the curvature test couldn't tell whether they are "
            "minimums or maximums. Compare the f values in the table below."
        )
    elif not best_min:
        sentences.append("There is no lowest value on this constraint: f can keep decreasing along the curve.")
    elif not best_max and len(candidates) == 1:
        sentences.append("There is no highest value on this constraint: f can keep increasing along the curve.")

    return " ".join(sentences)
