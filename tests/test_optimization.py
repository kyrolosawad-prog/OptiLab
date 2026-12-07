import math

import pytest

from function_parser import FunctionError
from optimization import (
    explore_function,
    lagrange_optimization,
    monte_carlo,
)

# this file includes all the applications for the math used in calculating the user-inputted functions, where many of the formulas and syntax were derived from online research and Claude code

# functions used as examples for a new user to test out and understand the functions 
BOWL = "x^2 + y^2"
SHIFTED = "(x-2)^2 + 2*(y+1)^2"
HIMMELBLAU = "(x^2 + y - 11)^2 + (x + y^2 - 7)^2"


#  function explorer, utilized Claude for syntax purposes but descriptions and examples were manually picked

def test_function_value():
    assert explore_function(BOWL, 2, 1)["function_value"] == 5


def test_partial_derivatives_and_gradient():
    result = explore_function(BOWL, 2, 1)
    assert result["partial_x"] == 4
    assert result["partial_y"] == 2
    assert result["gradient"] == [4, 2]


def test_directional_derivative_is_normalized():
    # direction (3, 4) has length 5, so the slope is (4*3 + 2*4) / 5 = 4
    assert explore_function(BOWL, 2, 1, 3, 4)["directional_derivative"] == pytest.approx(4)
    assert explore_function(BOWL, 2, 1, 1, 0)["directional_derivative"] == pytest.approx(4)


def test_any_function_works():
    result = explore_function("sin(x)*cos(y) + x^2/10", 2, 1)
    assert result["function_value"] == pytest.approx(math.sin(2) * math.cos(1) + 0.4)
    assert result["partial_x"] == pytest.approx(math.cos(2) * math.cos(1) + 0.4)
    assert result["partial_y"] == pytest.approx(-math.sin(2) * math.sin(1))


def test_formulas_are_returned():
    result = explore_function(SHIFTED, 0, 0)
    assert result["partial_x_plain"] == "2*x - 4"
    assert "x" in result["function_latex"]


def test_bowl_critical_point():
    points = explore_function(BOWL, 1, 1)["critical_points"]
    assert len(points) == 1
    assert points[0]["x"] == pytest.approx(0) and points[0]["y"] == pytest.approx(0)
    assert points[0]["kind"] == "minimum"


def test_shifted_critical_point():
    point = explore_function(SHIFTED, 0, 0)["critical_points"][0]
    assert (point["x"], point["y"], point["kind"]) == (2.0, -1.0, "minimum")


def test_saddle_is_classified():
    points = explore_function("x^2 - y^2", 1, 1)["critical_points"]
    assert [p["kind"] for p in points] == ["saddle"]


def test_hill_top_is_a_maximum():
    points = explore_function("e^(-(x^2+y^2))", 1, 1)["critical_points"]
    assert [p["kind"] for p in points] == ["maximum"]


def test_himmelblau_has_four_minima_four_saddles_one_maximum():
    kinds = [p["kind"] for p in explore_function(HIMMELBLAU, 0, 0)["critical_points"]]
    assert kinds.count("minimum") == 4
    assert kinds.count("saddle") == 4
    assert kinds.count("maximum") == 1


def test_no_critical_points_when_always_sloping():
    result = explore_function("x + y^2", 0, 0)
    assert result["critical_points"] == []
    assert "No critical points" in result["critical_note"]


def test_constant_function():
    result = explore_function("5", 0, 0)
    assert "constant" in result["critical_note"]
    assert result["gradient"] == [0, 0]


def test_undefined_points_become_none_in_the_surface():
    # 1/x is undefined at x = 0, which is on the grid when the range is -5..5 with an odd grid
    result = explore_function("1/x + y", 1, 1, low=-5, high=5, grid_size=61)
    flat = [v for row in result["surface"]["z"] for v in row]
    assert None in flat                                     # JSON-safe (no NaN)
    assert all(v is None or math.isfinite(v) for v in flat)


def test_zero_direction_is_rejected():
    with pytest.raises(ValueError):
        explore_function(BOWL, 1, 1, 0, 0)


def test_point_where_function_is_undefined():
    with pytest.raises(FunctionError):
        explore_function("1/x", 0, 1)


def test_bad_range():
    with pytest.raises(FunctionError):
        explore_function(BOWL, 1, 1, low=5, high=-5)


def test_invalid_function_text():
    with pytest.raises(ValueError):
        explore_function("invalid", 1, 1)


#  monte carlo 

def test_monte_carlo_bowl():
    result = monte_carlo(BOWL, samples=10000, lower=-5, upper=5, seed=42)
    assert result["samples"] == 10000
    assert 0 <= result["best_value"] < 0.05
    assert result["reference"]["kind"] == "minimum"
    assert result["absolute_error"] == pytest.approx(result["best_value"])


def test_monte_carlo_finds_shifted_minimum():
    result = monte_carlo(SHIFTED, samples=50000, seed=1)
    assert result["best_x"] == pytest.approx(2, abs=0.2)
    assert result["best_y"] == pytest.approx(-1, abs=0.2)


def test_monte_carlo_is_repeatable_with_the_same_seed():
    first = monte_carlo(BOWL, samples=500, seed=7)
    second = monte_carlo(BOWL, samples=500, seed=7)
    assert first["best_x"] == second["best_x"]


def test_monte_carlo_convergence_only_goes_down():
    best = monte_carlo(BOWL, samples=5000)["convergence"]["best"]
    assert all(later <= earlier for earlier, later in zip(best, best[1:]))


def test_monte_carlo_limits_plot_size():
    result = monte_carlo(BOWL, samples=20000)
    assert len(result["plot"]["x"]) == 5000


def test_monte_carlo_skips_undefined_points():
    result = monte_carlo("ln(x) + y^2", samples=2000, lower=-1, upper=3)
    assert result["invalid_samples"] > 0
    assert math.isfinite(result["best_value"])


def test_monte_carlo_without_a_valley_has_no_comparison():
    result = monte_carlo("x + y", samples=2000)
    assert result["reference"] is None and result["absolute_error"] is None


def test_invalid_monte_carlo():
    with pytest.raises(ValueError):
        monte_carlo(BOWL, samples=0)
    with pytest.raises(ValueError):
        monte_carlo(BOWL, samples=100001)
    with pytest.raises(ValueError):
        monte_carlo(BOWL, lower=5, upper=-5)


# lagrange multipliers, utilized same tools as the two other tabs

def test_lagrange_original_problem():
    # minimise x^2 + y^2 on the line x + y = 2
    best = lagrange_optimization(BOWL, "x + y = 2")["minimum"]
    assert best["x"] == pytest.approx(1)
    assert best["y"] == pytest.approx(1)
    assert best["value"] == pytest.approx(2)
    assert best["lambda"] == pytest.approx(2)


def test_lagrange_unequal_weights():
    result = lagrange_optimization("x^2 + 4*y^2", "x + y = 4")
    assert result["x"] == pytest.approx(3.2)
    assert result["y"] == pytest.approx(0.8)
    assert result["minimum_value"] == pytest.approx(12.8)


def test_lagrange_finds_min_and_max_on_a_circle():
    result = lagrange_optimization("x*y", "x^2 + y^2 = 1")
    assert result["minimum"]["value"] == pytest.approx(-0.5)
    assert result["maximum"]["value"] == pytest.approx(0.5)
    assert len(result["candidates"]) == 4


def test_lagrange_circle_with_linear_function():
    result = lagrange_optimization("x + y", "x^2 + y^2 = 2")
    assert (result["minimum"]["x"], result["minimum"]["y"]) == (-1.0, -1.0)
    assert (result["maximum"]["x"], result["maximum"]["y"]) == (1.0, 1.0)


def test_lagrange_curved_constraint():
    best = lagrange_optimization(BOWL, "y = x^2")["minimum"]
    assert best["x"] == pytest.approx(0) and best["value"] == pytest.approx(0)


def test_lagrange_no_minimum_exists():
    result = lagrange_optimization("x + y", "x - y = 0")      # f grows forever along y = x
    assert result["minimum"] is None


def test_lagrange_no_solution():
    result = lagrange_optimization(BOWL, "1 = 2")
    assert result["candidates"] == []
    assert "couldn't find" in result["explanation"]


def test_lagrange_constant_along_constraint():
    result = lagrange_optimization("x + y", "x + y = 1")
    assert "same value" in result["explanation"]


def test_lagrange_returns_the_steps_to_show():
    steps = lagrange_optimization(BOWL, "x + y = 2")["steps_latex"]
    assert len(steps) == 3 and "lambda" in steps[0]


def test_lagrange_rejects_bad_constraint():
    with pytest.raises(FunctionError):
        lagrange_optimization(BOWL, "x + y")
