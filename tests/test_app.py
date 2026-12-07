import json

import pytest

from app import app

# backend for the testing, some syntax required minor use of Claude to work properly

@pytest.fixture
def client():
    return app.test_client()


def post(client, url, body):
    response = client.post(url, json=body)
    return response.status_code, response.get_json()


def test_home_page_loads_with_examples(client):
    page = client.get("/").get_data(as_text=True)
    assert "function-input" in page
    assert "Himmelblau" in page                 # examples come from optimization.py
    assert "x + y = 2" in page                  # constraint examples too


def test_parse_function_and_constraint(client):
    status, data = post(client, "/api/parse", {"function": "x^2 + y^2", "constraint": "x+y=2"})
    assert status == 200
    assert data["function"]["plain"] == "x^2 + y^2"
    assert data["constraint"]["plain"] == "x + y = 2"


def test_parse_reports_friendly_errors(client):
    status, data = post(client, "/api/parse", {"function": "sin x"})
    assert status == 400 and "brackets" in data["error"]


def test_explore(client):
    status, data = post(client, "/api/explore",
                        {"function": "x^2 + y^2", "x": 2, "y": 1, "vx": 1, "vy": 0})
    assert status == 200
    assert data["function_value"] == 5
    assert data["gradient"] == [4, 2]


def test_explore_accepts_numbers_sent_as_text(client):
    # The web page sends what is in the input boxes, which are text.
    status, data = post(client, "/api/explore",
                        {"function": "x^2", "x": "3", "y": "0", "vx": "1", "vy": "0"})
    assert status == 200 and data["function_value"] == 9


@pytest.mark.parametrize("body, message_part", [
    ({"function": "x^2", "x": "abc", "y": 1}, "must be a number"),
    ({"function": "x^2", "x": "", "y": 1}, "Please enter a number"),
    ({"function": "x^2", "x": 1, "y": 1, "vx": 0, "vy": 0}, "cannot be zero"),
    ({"function": "x^2", "x": 1, "y": 1, "range_min": 5, "range_max": -5}, "smaller"),
    ({"function": "", "x": 1, "y": 1}, "type a function"),
    ({"x": 1, "y": 1}, "type a function"),
])
def test_explore_errors_are_friendly(client, body, message_part):
    status, data = post(client, "/api/explore", body)
    assert status == 400
    assert message_part in data["error"]


def test_responses_are_valid_json_even_with_undefined_points(client):
    response = client.post("/api/explore", json={"function": "1/x + y", "x": 1, "y": 1,
                                                  "range_min": -5, "range_max": 5})
    # json.loads rejects the bare word NaN, so this fails if NaN slips through.
    json.loads(response.get_data(as_text=True), parse_constant=lambda name: pytest.fail(name))


def test_monte_carlo(client):
    status, data = post(client, "/api/monte-carlo",
                        {"function": "x^2 + y^2", "samples": 2000, "lower": -5, "upper": 5, "seed": 3})
    assert status == 200
    assert data["samples"] == 2000 and data["best_value"] < 0.5


def test_monte_carlo_limits(client):
    status, data = post(client, "/api/monte-carlo", {"function": "x^2", "samples": 0})
    assert status == 400 and "Samples" in data["error"]


def test_lagrange(client):
    status, data = post(client, "/api/lagrange", {"function": "x*y", "constraint": "x^2+y^2=1"})
    assert status == 200
    assert data["minimum"]["value"] == pytest.approx(-0.5)


def test_not_json(client):
    response = client.post("/api/explore", data="hello")
    assert response.status_code == 400
    assert "valid JSON" in response.get_json()["error"]


def test_hostile_input_is_rejected_not_executed(client):
    status, data = post(client, "/api/explore",
                        {"function": "__import__('os').system('echo hacked')", "x": 1, "y": 1})
    assert status == 400 and "character" in data["error"]
