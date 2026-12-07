

import math

from flask import Flask, jsonify, render_template, request

from function_parser import FunctionError, parse_constraint, parse_function, to_text
import sympy as sp

from optimization import (
    CONSTRAINT_EXAMPLES,
    EXAMPLES,
    explore_function,
    lagrange_optimization,
    monte_carlo,
)

app = Flask(__name__)


# helpers for reading what the page sent us

def read_json():
    """get the JSON the page sent, or explain what went wrong"""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise FunctionError("The request was empty or not valid JSON.")
    return data


def read_number(data, key, label, default=None):
    """read one number from the request, with an error if it is missing or wrong"""
    value = data.get(key, default)
    if value is None or value == "":
        raise FunctionError(f"Please enter a number for {label}.")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise FunctionError(f"{label} must be a number.")
    if not math.isfinite(number):
        raise FunctionError(f"{label} must be a normal number.")
    return number


# any FunctionError (bad formula, bad number, ...) becomes a clean message that the page shows to the person, and HTTP code 400 means "bad request"
@app.errorhandler(FunctionError)
def show_friendly_error(error):
    return jsonify({"error": str(error)}), 400


# the page

@app.route("/")
def index():
    return render_template(
        "index.html",
        examples=EXAMPLES,
        constraint_examples=CONSTRAINT_EXAMPLES,
    )


# check what the person typed (used for the live preview), completed using the help of Claude

@app.route("/api/parse", methods=["POST"])
def parse():
    data = read_json()
    reply = {}

    if "function" in data:
        expression = parse_function(data["function"])
        reply["function"] = {"latex": sp.latex(expression), "plain": to_text(expression)}

    if "constraint" in data:
        _, left, right = parse_constraint(data["constraint"])
        reply["constraint"] = {
            "latex": f"{sp.latex(left)} = {sp.latex(right)}",
            "plain": f"{to_text(left)} = {to_text(right)}",
        }

    return jsonify(reply)


# function explorer

@app.route("/api/explore", methods=["POST"])
def explore():
    data = read_json()

    result = explore_function(
        data.get("function"),
        read_number(data, "x", "X coordinate"),
        read_number(data, "y", "Y coordinate"),
        read_number(data, "vx", "Direction X", 1),
        read_number(data, "vy", "Direction Y", 0),
        read_number(data, "range_min", "the plot range minimum", -5),
        read_number(data, "range_max", "the plot range maximum", 5),
    )
    return jsonify(result)


# monte carlo

@app.route("/api/monte-carlo", methods=["POST"])
def monte_carlo_api():
    data = read_json()

    result = monte_carlo(
        function_text=data.get("function"),
        samples=int(read_number(data, "samples", "Number of samples", 10000)),
        lower=read_number(data, "lower", "Lower bound", -5),
        upper=read_number(data, "upper", "Upper bound", 5),
        seed=int(read_number(data, "seed", "Random seed", 42)),
    )
    return jsonify(result)


# lagrange multipliers

@app.route("/api/lagrange", methods=["POST"])
def lagrange():
    data = read_json()

    result = lagrange_optimization(data.get("function"), data.get("constraint"))
    return jsonify(result)


if __name__ == "__main__":
    # debug=True reloads the server when you edit files
    app.run(debug=True, port=5001)
