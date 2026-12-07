import pytest
import sympy as sp

from function_parser import FunctionError, parse_constraint, parse_function, x, y


def same(text, expected):
    """true if the typed text means the same thing as the SymPy expression `expected`."""
    return sp.simplify(parse_function(text) - expected) == 0


#  address all potential answers

@pytest.mark.parametrize("text, expected", [
    ("x^2 + y^2", x**2 + y**2),
    ("x**2 + y**2", x**2 + y**2),
    ("3xy", 3 * x * y),
    ("3*x*y", 3 * x * y),
    ("2x^2 y", 2 * x**2 * y),
    ("(x-2)^2 + 2(y+1)^2", (x - 2)**2 + 2 * (y + 1)**2),
    ("sin(x)cos(y)", sp.sin(x) * sp.cos(y)),
    ("e^(-x^2-y^2)", sp.exp(-x**2 - y**2)),
    ("sqrt(x^2 + y^2)", sp.sqrt(x**2 + y**2)),
    ("1/2 x^2", x**2 / 2),
    ("0.5*x^2", x**2 / 2),
    ("-x^2", -x**2),            # minus applies after the power
    ("2^3^2", 512),             # powers go right to left
    ("x²+y²", x**2 + y**2),     # copy and pasted from a textbook to represent x^2 properly
    ("π x", sp.pi * x),
    ("ln(x) + log10(y)", sp.log(x) + sp.log(y) / sp.log(10)),
    ("pi x", sp.pi * x),
])
def test_valid_functions(text, expected):
    assert same(text, expected)


def test_constant_function_is_allowed():
    assert parse_function("5") == 5


# address mistakes with responses, the following responses and boundary conditions in these functions were generated with the help of Claude

@pytest.mark.parametrize("text, message_part", [
    ("", "type a function"),
    ("   ", "type a function"),
    ("x +", "unfinished"),
    ("(x+1", "never closed"),
    ("x+1)", "no matching"),
    ("sin x", "brackets"),
    ("sin^2(x)", "sin(x)^2"),
    ("z + x", "x and y"),
    ("x2", "x^2"),
    ("cosine(x)", "recognize"),
    ("sqrt(-4)", "complex"),
    ("1/0", "divide by zero"),
    ("log(x, 2)", "one input"),
    ("x $ y", "character"),
])
def test_friendly_errors(text, message_part):
    with pytest.raises(FunctionError) as problem:
        parse_function(text)
    assert message_part in str(problem.value)



@pytest.mark.parametrize("text", [
    "__import__('os').system('echo hacked')",
    "().__class__.__bases__",
    "x.real",
    "open('secret.txt')",
    "lambda: 1",
    "x; y",
    "'text'",
])
def test_code_is_rejected(text):
    with pytest.raises(FunctionError):
        parse_function(text)


@pytest.mark.parametrize("text", [
    "9^9^9",                 # would take forever to compute
    "((9^99)^99)^99",
    "x^1000",
    "x" * 500,               # too long
])
def test_huge_inputs_are_refused_quickly(text):
    with pytest.raises(FunctionError):
        parse_function(text)


# constraints to ensure the user did not enter something that doesn't align with the code (used research and generative AI to assist with syntax)

def test_constraint_is_left_minus_right():
    g, left, right = parse_constraint("x + y = 2")
    assert sp.simplify(g - (x + y - 2)) == 0
    assert right == 2


@pytest.mark.parametrize("text", ["x + y", "x = y = 2", "x =", "x == x"])
def test_bad_constraints(text):
    with pytest.raises(FunctionError):
        parse_constraint(text)
