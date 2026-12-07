// OptiLab front end, which contains of seven main sections:
//   1. Small helpers
//   2. Navigation between the three tools
//   3. The function bar (shared by all tools)
//   4. Function Explorer
//   5. Monte Carlo
//   6. Lagrange multipliers
//   7. Start-up
// A fair amount of the complex front-end code was generated with the help of Claude



// 1. SMALL HELPERS


// shortcut for syntax found through research: $("name") finds the page element with id="name".
const $ = (id) => document.getElementById(id);

// Colors shared by all the graphs.
const DARK_THEME = {
    paper_bgcolor: "#1a2230",
    plot_bgcolor: "#1a2230",
    font: { color: "#e8edf5" }
};

const KIND_COLORS = {
    minimum: "#4ade80",   // green  = maximum
    maximum: "#f87171",   // red    = minimum
    saddle: "#facc15",    // yellow = saddle point
    unclear: "#94a3b8"    // gray   = can't tell
};


// send data to the server and return its answer
// if the server reports a problem, an Error message will appear with a message
async function sendRequest(url, data) {
    
    // these upcoming lines utilized the help of Claude 
    const response = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data)
    });

    let result;

    try {
        result = await response.json();
    } catch (error) {
        throw new Error("The server had a problem. Check the terminal where you started it.");
    }

    if (!response.ok) {
        throw new Error(result.error || "Request failed.");
    }

    return result;
}


// format a number for the screen: 8 -> "8", 0.1234567 -> "0.123457".
function formatNumber(value) {

    if (value === null || value === undefined || !Number.isFinite(Number(value))) {
        return "undefined";
    }

    const number = Number(value);

    if (Math.abs(number) < 1e-12) {
        return "0";
    }

    // this line was generated with the help of Claude for finding syntax
    return String(parseFloat(number.toPrecision(6)));
}


function setText(id, value) {
    $(id).textContent = value;
}


// show maths nicely with the package KaTeX. If KaTeX didn't load, it shows plain text instead
function renderMath(id, latex, fallbackText) {

    const element = $(id);

    if (window.katex) {
        try {
            window.katex.render(latex, element, { throwOnError: false });
            return;
        } catch (error) {
            // fall through to plain text
        }
    }

    element.textContent = fallbackText;
}


function showError(id, message) {
    const box = $(id);
    box.textContent = message;
    box.hidden = false;
}


function hideError(id) {
    $(id).hidden = true;
}


// disable a button and change its text while we wait for the server, utilized help from Claude
function setLoading(button, loading) {

    button.disabled = loading;

    button.dataset.originalText = button.dataset.originalText || button.textContent;

    button.textContent = loading ? "Calculating..." : button.dataset.originalText;
}


// run one of the tools: show "Calculating...", clear old errors and show an error message if anything goes wrong
async function runTool(buttonId, errorId, task) {

    const button = $(buttonId);

    setLoading(button, true);
    hideError(errorId);

    // needed help of Claude for syntax
    try {
        await task();
    } catch (error) {
        showError(errorId, error.message);
    } finally {
        setLoading(button, false);
    }
}


// creates a standard graph layout so every plot looks consistent
function makeLayout(title, xTitle, yTitle, extra) {

    return Object.assign({
        title: title,
        xaxis: { title: xTitle },
        yaxis: { title: yTitle },
        margin: { t: 50 }
    }, DARK_THEME, extra || {});    // had to research into HTML syntax for this code
}


// make a colored dot trace for critical points / candidate points
function pointTraces(points, is3D) {

    const kinds = ["minimum", "maximum", "saddle", "unclear"];
    const traces = [];

    kinds.forEach(kind => {

        const group = points.filter(point => point.kind === kind);

        if (group.length === 0) {
            return;
        }

        // the following code was generated throguh help from Claude
        const trace = {
            type: is3D ? "scatter3d" : "scatter",
            mode: "markers",
            x: group.map(point => point.x),
            y: group.map(point => point.y),
            name: kind,
            marker: { size: is3D ? 5 : 11, color: KIND_COLORS[kind], line: { color: "#0b1018", width: 1 } },
            hovertemplate: kind + "<br>(%{x}, %{y})<extra></extra>"
        };

        if (is3D) {
            trace.z = group.map(point => point.value);
        }

        traces.push(trace);
    });

    return traces;
}


// fill a table body from a list of rows (each row is a list of cell texts)
function fillTable(tableId, rows) {

    const body = $(tableId).querySelector("tbody");
    body.innerHTML = "";

    rows.forEach(cells => {
        const row = document.createElement("tr");

        cells.forEach((text, index) => {
            const cell = document.createElement("td");
            cell.textContent = text;
            if (index === 0) { // this if-statement needed generated help from Claude
                cell.className = "kind kind-" + text;
            }
            row.appendChild(cell);
        });

        body.appendChild(row);
    });
}


// 2. NAVIGATION

const navButtons = document.querySelectorAll(".nav-button");
const sections = document.querySelectorAll(".lab-section");

navButtons.forEach(button => {

    button.addEventListener("click", () => {

        navButtons.forEach(item => item.classList.remove("active"));
        sections.forEach(section => section.classList.remove("active"));

        button.classList.add("active");
        $(button.dataset.target).classList.add("active");

        // plots drawn while hidden have no size, so ask them to re-fit which enables interactivity, needed help from Claude to manage the Plotly package
        document.querySelectorAll("#" + button.dataset.target + " .plot").forEach(plot => {
            if (window.Plotly && plot.data) {
                Plotly.Plots.resize(plot);
            }
        });
    });

});


// click the "run" button of whichever tool is showing and allow the button to work
function runActiveTool() {
    const active = document.querySelector(".lab-section.active");
    $(active.dataset.run).click();
}


// pressing Enter inside any box runs the current tool
document.addEventListener("keydown", (event) => {

    if (event.key === "Enter" && event.target.tagName === "INPUT") {
        event.preventDefault();
        runActiveTool();
    }

});


// 3. THE FUNCTION BAR

const functionInput = $("function-input");
const constraintInput = $("constraint-input");


// the function the person typed (the server checks it properly)
function currentFunction() {
    return functionInput.value;
}


// show the green "Kyrolos Awad's Project" / red CHECK pill at the top of the page.
// it is red if either box (function or constraint) has a problem
const inputIsFine = { function: true, constraint: true };

function setStatus(kind, ok) {
    inputIsFine[kind] = ok;

    const everythingFine = inputIsFine.function && inputIsFine.constraint;
    const pill = $("status-pill");

    pill.textContent = everythingFine ? "Kyrolos Awad's Project!" : "CHECK YOUR INPUT";
    pill.classList.toggle("error", !everythingFine);
    // basically the website is working properly if you can see my name in the button at the top right
}


// ask the server to read what was typed and show the result (or the problem)
// "kind" is "function" or "constraint"; "previewId" is where to show it
// each box counts its own requests, so a slow old answer never overwrites a newer one
const requestCounters = { function: 0, constraint: 0 };

// the following function was generated using the help of Claude 

async function updatePreview(kind, input, previewId) {

    const preview = $(previewId);
    const thisRequest = ++requestCounters[kind];

    try {
        const result = await sendRequest("/api/parse", { [kind]: input.value });

        if (thisRequest !== requestCounters[kind]) {
            return;
        }

        const label = kind === "function" ? "f(x, y) = " : "";
        const info = result[kind];

        preview.className = "preview ok";
        renderMath(previewId, label + info.latex, label + info.plain);
        setStatus(kind, true);

    } catch (error) {

        if (thisRequest !== requestCounters[kind]) {
            return;
        }

        preview.className = "preview bad";
        preview.textContent = error.message;
        setStatus(kind, false);
    }
}


// wait until the person pauses typing before checking, used online research for this function
function watchInput(kind, input, previewId) {

    let timer = null;

    input.addEventListener("input", () => {
        clearTimeout(timer);
        timer = setTimeout(() => updatePreview(kind, input, previewId), 300);
    });
}


watchInput("function", functionInput, "function-preview");
watchInput("constraint", constraintInput, "constraint-preview");


// choosing an example fills the box and runs the tool that is showing
$("example-select").addEventListener("change", (event) => {

    if (event.target.value === "") {
        return;
    }

    functionInput.value = event.target.value;
    event.target.value = "";
    updatePreview("function", functionInput, "function-preview");
    runActiveTool();
});

// needed help of Claude for this function
$("constraint-select").addEventListener("change", (event) => {

    if (event.target.value === "") {
        return;
    }

    constraintInput.value = event.target.value;
    event.target.value = "";
    updatePreview("constraint", constraintInput, "constraint-preview");
    $("lagrange-button").click();
});


// 4. FUNCTION EXPLORER tab

// for each of the function explorer, monte carlo, and lagrange tabs, since this was mostly design that tied into css and html I mostly utilized the help of Claude to generate visual effects

function drawSurface(result) {

    const surface = result.surface;

    const traces = [{
        type: "surface",
        x: surface.x,
        y: surface.y,
        z: surface.z,
        colorscale: "Viridis",
        showscale: false,
        name: "f(x, y)"
    }, {
        type: "scatter3d",
        mode: "markers",
        x: [result.point[0]],
        y: [result.point[1]],
        z: [result.function_value],
        name: "Your point",
        marker: { size: 6, color: "#f97316" }
    }].concat(pointTraces(result.critical_points, true));

    Plotly.newPlot("surface-plot", traces, makeLayout("3D Function Surface", "", "", {
        scene: {
            xaxis: { title: "X" },
            yaxis: { title: "Y" },
            zaxis: { title: "f(x,y)" }
        },
        margin: { t: 50, l: 0, r: 0, b: 0 }
    }), { responsive: true });
}


// an arrow starting at (x, y) pointing along (dx, dy).
function arrow(x, y, dx, dy, color) {

    return {
        x: x + dx, y: y + dy,
        ax: x, ay: y,
        xref: "x", yref: "y", axref: "x", ayref: "y",
        showarrow: true,
        arrowhead: 3,
        arrowwidth: 3,
        arrowcolor: color,
        text: ""
    };
}


function drawContour(result, low, high) {

    const surface = result.surface;
    const [px, py] = result.point;

    // make arrows about 15% of the picture wide so they are easy to see.
    const length = (high - low) * 0.15;
    const annotations = [];

    const gradientSize = Math.hypot(result.gradient[0], result.gradient[1]);

    if (gradientSize > 1e-12) {
        annotations.push(arrow(
            px, py,
            result.gradient[0] / gradientSize * length,
            result.gradient[1] / gradientSize * length,
            "#f97316"
        ));
    }

    annotations.push(arrow(
        px, py,
        result.direction[0] * length,
        result.direction[1] * length,
        "#ffffff"
    ));

    const traces = [{
        type: "contour",
        x: surface.x,
        y: surface.y,
        z: surface.z,
        colorscale: "Viridis",
        contours: { coloring: "heatmap", showlabels: true },
        showscale: false,
        name: "f(x, y)"
    }, {
        type: "scatter",
        mode: "markers",
        x: [px],
        y: [py],
        name: "Your point",
        marker: { size: 10, color: "#f97316", line: { color: "#ffffff", width: 2 } }
    }].concat(pointTraces(result.critical_points, false));

    Plotly.newPlot("contour-plot", traces, makeLayout("Function Contour Map", "X", "Y", {
        annotations: annotations,
        xaxis: { title: "X", range: [low, high] },
        yaxis: { title: "Y", range: [low, high] }
    }), { responsive: true });
}


function showExplorerResult(result, low, high) {

    setText("explorer-for", "Showing results for f(x, y) = " + result.function_plain);

    setText("function-value", formatNumber(result.function_value));
    setText("partial-x", formatNumber(result.partial_x));
    setText("partial-y", formatNumber(result.partial_y));
    setText("directional", formatNumber(result.directional_derivative));

    setText("gradient-output",
        "∇f = (" + formatNumber(result.gradient[0]) + ", " + formatNumber(result.gradient[1]) + ")");
    setText("explore-explanation", result.explanation);

    renderMath("formula-f", "f(x,y) = " + result.function_latex, "f(x,y) = " + result.function_plain);
    renderMath("formula-fx",
        "\\dfrac{\\partial f}{\\partial x} = " + result.partial_x_latex,
        "∂f/∂x = " + result.partial_x_plain);
    renderMath("formula-fy",
        "\\dfrac{\\partial f}{\\partial y} = " + result.partial_y_latex,
        "∂f/∂y = " + result.partial_y_plain);

    // Critical points
    setText("critical-note", result.critical_note);

    const table = $("critical-table");
    table.hidden = result.critical_points.length === 0;
    fillTable("critical-table", result.critical_points.map(point => [
        point.kind,
        formatNumber(point.x),
        formatNumber(point.y),
        formatNumber(point.value)
    ]));

    drawSurface(result);
    drawContour(result, low, high);
}


async function runExplorer() {

    await runTool("explore-button", "explorer-error", async () => {

        const low = Number($("range-min").value);
        const high = Number($("range-max").value);

        const result = await sendRequest("/api/explore", {
            function: currentFunction(),
            x: $("explore-x").value,
            y: $("explore-y").value,
            vx: $("direction-x").value,
            vy: $("direction-y").value,
            range_min: low,
            range_max: high
        });

        showExplorerResult(result, low, high);
    });
}


$("explore-button").addEventListener("click", runExplorer);


// 5. MONTE CARLO
//  similar procedure to what was done for function explorer

function showMonteCarloResult(result) {

    setText("monte-carlo-for", "Showing results for f(x, y) = " + result.function_plain);

    setText("mc-minimum", formatNumber(result.best_value));
    setText("mc-x", formatNumber(result.best_x));
    setText("mc-y", formatNumber(result.best_y));

    // the gap only exists when calculus found a valley bottom to compare with
    setText("mc-error", result.absolute_error === null ? "n/a" : formatNumber(result.absolute_error));
    setText("mc-explanation", result.explanation);

    // scatter plot of sampled points, colored by the value of f
    const points = {
        type: "scattergl",
        mode: "markers",
        x: result.plot.x,
        y: result.plot.y,
        marker: {
            size: 4,
            opacity: 0.7,
            color: result.plot.values,
            colorscale: "Viridis",
            showscale: true,
            colorbar: { title: "f" }
        },
        name: "Random Samples"
    };

    const bestPoint = {
        type: "scatter",
        mode: "markers",
        x: [result.best_x],
        y: [result.best_y],
        marker: { size: 16, color: "#f97316", symbol: "star", line: { color: "#ffffff", width: 1 } },
        name: "Best Sample"
    };

    const plottedNote = result.plot.shown < result.samples
        ? "Random Sampling (showing " + result.plot.shown.toLocaleString() + " of " + result.samples.toLocaleString() + " points)"
        : "Monte Carlo Random Sampling";

    Plotly.newPlot("mc-plot", [points, bestPoint],
        makeLayout(plottedNote, "X", "Y"), { responsive: true });

    // convergence, like a staircase that steps down each time a new record low is found
    Plotly.newPlot("mc-convergence", [{
        type: "scatter",
        mode: "lines",
        line: { color: "#60a5fa", width: 3, shape: "hv" },
        x: result.convergence.samples,
        y: result.convergence.best,
        name: "Best Sampled Value"
    }], makeLayout("Convergence of Best Sampled Value", "Number of Samples", "Best Sampled Value", {
        xaxis: { title: "Number of Samples", type: "log" }
    }), { responsive: true });
}


async function runMonteCarlo() {

    await runTool("monte-carlo-button", "monte-carlo-error", async () => {

        const result = await sendRequest("/api/monte-carlo", {
            function: currentFunction(),
            samples: $("samples").value,
            lower: $("lower-bound").value,
            upper: $("upper-bound").value,
            seed: $("seed").value
        });

        showMonteCarloResult(result);
    });
}


$("monte-carlo-button").addEventListener("click", runMonteCarlo);


// 6. LAGRANGE MULTIPLIERS
// The following functions utilized generated code from Claude to include the functions for Lagrange multipliers

function showLagrangeResult(result) {

    setText("lagrange-for", "Showing results for f(x, y) = " + result.function_plain +
        " on the path " + result.constraint_plain);

    const best = result.minimum;

    setText("lagrange-x", best ? formatNumber(best.x) : "--");
    setText("lagrange-y", best ? formatNumber(best.y) : "--");
    setText("lagrange-value", best ? formatNumber(best.value) : "--");
    setText("lagrange-lambda", best ? formatNumber(best.lambda) : "--");
    setText("lagrange-explanation", result.explanation);

    //the three equations for this particular problem
    const stepsBox = $("lagrange-steps");
    stepsBox.innerHTML = "";

    result.steps_latex.forEach((latex, index) => {
        const line = document.createElement("div");
        line.id = "lagrange-step-" + index;
        stepsBox.appendChild(line);
        renderMath(line.id, latex, latex);
    });

    // table of every candidate point
    const hasCandidates = result.candidates.length > 0;
    $("lagrange-table").hidden = !hasCandidates;
    $("lagrange-table-empty").hidden = hasCandidates;
    $("lagrange-table-empty").textContent = "No candidate points were found.";

    fillTable("lagrange-table", result.candidates.map(point => [
        point.kind,
        formatNumber(point.x),
        formatNumber(point.y),
        formatNumber(point.value),
        formatNumber(point.lambda)
    ]));

    // picture: f as colors, the constraint as a white line, candidates on top
    const plot = result.plot;

    const traces = [{
        type: "contour",
        x: plot.x,
        y: plot.y,
        z: plot.f,
        colorscale: "Viridis",
        contours: { coloring: "heatmap" },
        showscale: false,
        name: "f(x, y)"
    }, {
        type: "contour",
        x: plot.x,
        y: plot.y,
        z: plot.g,
        showscale: false,
        contours: { coloring: "lines", start: 0, end: 0, size: 1 },
        line: { color: "#ffffff", width: 3 },
        name: "Constraint",
        showlegend: true,
        hoverinfo: "skip"
    }].concat(pointTraces(result.candidates, false));

    const reach = plot.x[plot.x.length - 1];

    Plotly.newPlot("lagrange-plot", traces, makeLayout("Equality Constraint and Candidate Points", "X", "Y", {
        xaxis: { title: "X", range: [-reach, reach] },
        yaxis: { title: "Y", range: [-reach, reach] }
    }), { responsive: true });
}


async function runLagrange() {

    await runTool("lagrange-button", "lagrange-error", async () => {

        const result = await sendRequest("/api/lagrange", {
            function: currentFunction(),
            constraint: constraintInput.value
        });

        showLagrangeResult(result);
    });
}


$("lagrange-button").addEventListener("click", runLagrange);


// 7. START-UP, the final step to start everything all together

// show the preview for the starting function and constraint and run the explorer once so the graphs are not empty
updatePreview("function", functionInput, "function-preview");
updatePreview("constraint", constraintInput, "constraint-preview");
runExplorer();
