# project overview

app.py              the web server/routes
function_parser.py  safely turns typed text into a formula (never uses eval)
optimization.py     all the math for derivatives, critical points, Monte Carlo, and Lagrange
templates/          the page (index.html)
static/             app.js (behavior) and style.css (looks)
tests/              automated tests


# key design decisions

    1. I chose to utilize function_parser.py to read text instead of using eval() or SymPy's parser. This is because the website takes in text from a web form, so anything that executes it brings a risk, which was tested with SymPy's parser. The tradeoff for this was the extra lines of code that I had to create, along with some strange conventions (like 1/2x is actually read as (1/2)x ).

    2. I chose to implement Newton's method for critical points and Lagrange solutions, rather than utilizing SymPy's sympy.solve function. This is because sympy.solve may struggle processing trig or exponential systems, but the tradeoff is that not every point is guaranteed (this is addressed in the README).

    3. I chose the Lagrange tool to have one box where you enter a full equation for the constraint (x + y = c), rather than just having a box to enter the value for c. This allowed for more interactivity since only being able to enter the value "c" means that there is only one kind of constraint available, but the tradeoff is that several input errors are posible and there isn't the option for inequality constraints.


# a challenge I overcame

    Initially, I tried the function f(x, y) = x^4 + y^4 and the site returned 12 critical points, all labeled "unclear". To start the path towards solving this, I first found that all the points were with 0.00005 of the origin, so it seemed as one point counted several times. To fix this, I developed a duplicate checker to treat the points as "the same" only if they were within 0.00005 of each other. I then reran the function x^4 + y^4 and got a single point, while rerunning a different example function and obtaining all the intended critical points perfectly fine. 

# looking back

    Going into this project, I actually wanted several different tabs with very minimal interactive abilities rather than a few tabs with many options. If I had to start over, I would follow through on this procedure with taking more time to spread the work across all the tabs, and since I would have more time, I would be able to successfully achieve this goal.


# AI disclosure

    The AI used for this project was mostly Claude to help with the syntax of several lines or generate front-end code that was very redundant, along with ChatGPT for some research behind the math.
    
     One major example of my use for AI was the front-end development with the accessibility with tabs and desigining the different text boxes, user-input requests, and how the website responded to these changes. Some parts I had to modify, such as where the AI displayed a description or written text that wasn't clear enough, but the code itself functioned very well and completed the job.

     Another instance was for the implementation of the 3D graphs and the contour plots. I already knew which packages and libraries would be needed to display these graphs, so I uploaded my existent code and requested that it would assist in the syntax for using the packages (like Plotly). After receiving and testing the code, I found that it actually worked perfectly fine with minor scaling issues that I could fix. 

     One substantial part where Claude usage was helpful was near the end of optimization.py, as some of the mathematical calculations from the "analyze function" button became confusing and I wasn't sure how to solve the formatting. 