

import math
import re

import sympy as sp

# the two variables OptiLab understands
# real=True tells SymPy they are ordinary real numbers, which keeps formulas (and derivatives) simple
x, y = sp.symbols("x y", real=True)

MAX_LENGTH = 200       # longest text accepted
MAX_EXPONENT = 100     # biggest power accepted, e.g. x^100
MAX_DIGITS = 100       # numbers like 9^9^9 are rejected (they would freeze the computer)


class FunctionError(ValueError):
    """something is wrong with the text the person typed"""


# what the parser is allowed to understand, generated help from Claude due to repetitiveness

FUNCTIONS = {
    "sin": sp.sin, "cos": sp.cos, "tan": sp.tan,
    "asin": sp.asin, "acos": sp.acos, "atan": sp.atan,
    "sinh": sp.sinh, "cosh": sp.cosh, "tanh": sp.tanh,
    "exp": sp.exp,
    "ln": sp.log, "log": sp.log,                 
    "log10": lambda value: sp.log(value, 10),
    "sqrt": sp.sqrt,
    "abs": sp.Abs,
}

CONSTANTS = {"pi": sp.pi, "e": sp.E}
VARIABLES = {"x": x, "y": y}

FUNCTION_LIST = "sin, cos, tan, asin, acos, atan, sinh, cosh, tanh, exp, ln, log, log10, sqrt, abs"

# Longest names first, so that "exp" is read as exp (not e*x*p) and "sinh" as sinh.
KNOWN_NAMES = sorted(
    list(FUNCTIONS) + list(CONSTANTS) + list(VARIABLES),
    key=len,
    reverse=True,
)

# symbols pasted from textbooks and websites in case a user copies and pastes from some other site
REPLACEMENTS = {
    "−": "-", "–": "-", "×": "*", "·": "*", "÷": "/",
    "π": "pi", "√": "sqrt", "²": "^2", "³": "^3",
    "[": "(", "]": ")",
}


# tidy the text then cut it into tokens

def normalize(text):
    """tidy up the text before reading it"""
    for old, new in REPLACEMENTS.items():
        text = text.replace(old, new)
    return text.strip()


# a token is a number (3, 2.5, .5), a name (x, sin, log10, x2) or a symbol, as included from online research
TOKEN_PATTERN = re.compile(
    r"\s*(?:(?P<number>\d+\.?\d*|\.\d+)"
    r"|(?P<name>[A-Za-z]+\d*)"
    r"|(?P<op>\*\*|[-+*/^(),]))"
)


def tokenize(text):
    """Chop text into a list of (kind, text) pieces, e.g. [("name", "x"), ("op", "^"), ("number", "2")]."""
    tokens = []
    position = 0

    while position < len(text):
        match = TOKEN_PATTERN.match(text, position)

        if match is None:
            bad_character = text[position:].lstrip()[0]
            raise FunctionError(
                f"I don't understand the character '{bad_character}'. "
                "Use numbers, x, y, + - * / ^, brackets and functions like sin(x)."
            )

        position = match.end()
        kind = match.lastgroup
        value = match.group(kind)

        if value == "**":          # people may type ** for "to the power of"
            value = "^"

        tokens.append((kind, value))

    return tokens


# this following function utilized generated help from Claude
def split_name(name):
    """
    break a typed name into known pieces
        "xy"   -> ["x", "y"]        (x times y)
        "pix"  -> ["pi", "x"]
        "sin"  -> ["sin"]
    """
    if name in FUNCTIONS or name in CONSTANTS or name in VARIABLES:
        return [name]

    # for things like "x2" or "e3": the person probably forgot a * or a ^
    if re.search(r"\d", name):
        raise FunctionError(
            f"I'm not sure what '{name}' means. "
            "Put a * or ^ between letters and numbers, like x^2 or 2*x."
        )

    pieces = []
    rest = name
    while rest:
        for known in KNOWN_NAMES:
            if rest.startswith(known):
                pieces.append(known)
                rest = rest[len(known):]
                break
        else:
            if len(name) == 1:
                raise FunctionError(
                    f"I don't recognise '{name}'. This lab has only two variables: x and y."
                )
            raise FunctionError(
                f"I don't recognise '{name}'. "
                f"Variables are x and y, and the functions I know are: {FUNCTION_LIST}."
            )
    return pieces


# read the tokens following the rules of math

class _Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.position = 0

    # small helpers

    def peek(self):
        """look at the next token without using it up"""
        if self.position < len(self.tokens):
            return self.tokens[self.position]
        return None

    def take(self):
        """use up and return the next token"""
        token = self.peek()
        if token is None:
            raise FunctionError(
                "The formula seems unfinished. Did you leave off a number or a bracket?"
            )
        self.position += 1
        return token

    def expect_closing_bracket(self):
        if self.peek() != ("op", ")"):
            raise FunctionError("A bracket was opened but never closed. Add a ')'.")
        self.position += 1

    # the grammar, created with the help of Claude due to redundnacy purposes

    def parse(self):
        value = self.expression()
        leftover = self.peek()
        if leftover is not None:
            if leftover == ("op", ")"):
                raise FunctionError("There is a ')' with no matching '('.")
            raise FunctionError(f"I didn't expect '{leftover[1]}' here.")
        return value

    def expression(self):
        """a + b - c"""
        value = self.term()
        while self.peek() in (("op", "+"), ("op", "-")):
            operator = self.take()[1]
            right = self.term()
            value = value + right if operator == "+" else value - right
        return value

    def term(self):
        """a * b / c, and implicit multiplication such as 2x or x(y+1)"""
        value = self.unary()
        while True:
            token = self.peek()
            if token is None:
                break
            if token == ("op", "*"):
                self.take()
                value = value * self.unary()
            elif token == ("op", "/"):
                self.take()
                divisor = self.unary()
                if divisor == 0:
                    raise FunctionError("You can't divide by zero.")
                value = value / divisor
            elif token[0] in ("number", "name") or token == ("op", "("):
                value = value * self.unary()          # 2x means 2*x
            else:
                break
        return value

    def unary(self):
        """-a   or   +a"""
        token = self.peek()
        if token == ("op", "-"):
            self.take()
            return -self.unary()
        if token == ("op", "+"):
            self.take()
            return self.unary()
        return self.power()

    def power(self):
        """a ^ b   (right to left, so 2^3^2 means 2^(3^2))"""
        base = self.atom()
        if self.peek() == ("op", "^"):
            self.take()
            exponent = self.unary()
            return _safe_power(base, exponent)
        return base

    def atom(self):
        """A number, a variable, a constant, a function call, or something in brackets."""
        kind, text = self.take()

        if kind == "number":
            return sp.Rational(text)          # exact: 0.5 becomes 1/2

        if kind == "name":
            return self.name_value(text)

        if text == "(":
            value = self.expression()
            self.expect_closing_bracket()
            return value

        raise FunctionError(f"I didn't expect '{text}' here.")

    def name_value(self, name):
        """Handle x, y, pi, e, sin(...), and glued-together names like xy."""
        pieces = split_name(name)
        value = sp.Integer(1)

        for index, piece in enumerate(pieces):
            if piece in FUNCTIONS:
                is_last_piece = index == len(pieces) - 1
                if is_last_piece and self.peek() == ("op", "^"):
                    raise FunctionError(
                        f"To square a function, write {piece}(x)^2 instead of {piece}^2(x)."
                    )
                if not is_last_piece or self.peek() != ("op", "("):
                    raise FunctionError(
                        f"Write {piece} with brackets around its input, like {piece}(x)."
                    )
                self.take()                               # the "("
                argument = self.expression()
                if self.peek() == ("op", ","):
                    raise FunctionError(
                        f"{piece}() takes just one input. "
                        "For another base use log10(x), or ln(x)/ln(2) for base 2."
                    )
                self.expect_closing_bracket()
                value = value * FUNCTIONS[piece](argument)
            elif piece in VARIABLES:
                value = value * VARIABLES[piece]
            else:
                value = value * CONSTANTS[piece]

        return value


def _safe_power(base, exponent):
    """Compute base ** exponent, refusing powers that could freeze the computer."""
    if exponent.is_number:
        size = abs(float(exponent))
        if size > MAX_EXPONENT:
            raise FunctionError(
                f"Powers bigger than {MAX_EXPONENT} aren't supported (try a smaller exponent)."
            )

        if base.is_number:
            # negative number to a fractional power gives a complex number
            if base.is_negative and not exponent.is_integer:
                raise FunctionError(
                    "You can't raise a negative number to a fractional power "
                    "(the answer isn't a real number)."
                )
            # estimate how many digits the answer has, before computing it
            size_of_base = abs(float(base))
            if size_of_base not in (0.0, 1.0):
                if float(exponent) * math.log10(size_of_base) > MAX_DIGITS:
                    raise FunctionError("That number is too large to work with.")

    return base ** exponent


# public functions, which are essentially what the rest of the program calls

def parse_function(text, what="function"):
    """
    turn text like "x^2 + y^2" into a SymPy expression in x and y
    raises FunctionError if the text can't be understood
    """
    if text is None or not str(text).strip():
        raise FunctionError(f"Please type a {what} first, for example x^2 + y^2.")

    text = str(text)
    if len(text) > MAX_LENGTH:
        raise FunctionError(f"That is too long. Please keep it under {MAX_LENGTH} characters.")

    expression = _Parser(tokenize(normalize(text))).parse()

    # Things like sqrt(-4) or 1/0 would leave complex or undefined numbers behind.
    if expression.has(sp.I, sp.zoo, sp.nan, sp.oo, -sp.oo):
        raise FunctionError(
            "That formula works out to an undefined or complex number "
            "(for example a square root of a negative number, or dividing by zero)."
        )

    return expression


def parse_constraint(text):
    """
    turn an equation like "x + y = 2" into (g, left, right) where g = left - right
    the constraint means "g(x, y) = 0"
    """
    if text is None or not str(text).strip():
        raise FunctionError("Please type a constraint first, for example x + y = 2.")

    cleaned = str(text).replace("==", "=")
    if cleaned.count("=") != 1:
        raise FunctionError("A constraint needs exactly one equals sign, like x + y = 2.")

    left_text, right_text = cleaned.split("=")
    if not left_text.strip() or not right_text.strip():
        raise FunctionError("Type something on both sides of the equals sign, like x + y = 2.")

    left = parse_function(left_text, what="constraint")
    right = parse_function(right_text, what="constraint")
    g = left - right

    if sp.expand(g) == 0:
        raise FunctionError(
            "That equation is always true, so it doesn't limit the points at all."
        )

    return g, left, right


def to_text(expression):
    """a plain-text version of an expression, like x**2 becomes x^2."""
    return sp.sstr(expression).replace("**", "^")
