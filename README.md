# OptiLab, made by Kyrolos Awad

  My project is a website that is meant to be used as a tool for understanding multivariable calculus (Math 21A) on a deeper level along with a Monte Carlo random distribution simulator! This includes visualization of different surface graphs, calculating the intended values of user-inputted functions, or simply understanding terms such as the gradient, partial derivatives, etc. OptiLab is designed to assist anyone who, like myself, had a difficult time actually understanding the concepts I learned in math and could use this tool to help them. Not only that, it could be used by teachers who cannot find a better way to present their multivariable calculus lessons.


# video link: 
  https://youtu.be/Vg4dLLSFf_M 

# required packages:
  Python 3.12, NumPy 2.0.2, SymPy 1.14.0, PyTest

# setup:
  cd path/to/optilab
  python3 -m venv venv
  source venv/bin/activate (or for Windows: venv\Scripts\activate)
  pip install -r requirements.txt
  python app.py

  Then open http://127.0.0.1:5001 in your browser.

# configuration:
  No API keys or environment variables needed. If the port is already in use, change 5001 to another number in app.py.

# running:
  After completing the setup, you should be able to paste the outputted link and view the dark-themed OptiLab website. You should be able to click and view the different tabs on the left side of the screen, and be able to enter any function you'd like along with the ability to see respective calculations.


## using the main functions:

  **Function Explorer** - find the value, partial derivatives, gradient, and directional derivative at any point; find the critical points (maxima, minima,saddles); 3D surfaces and contour map

  **Monte Carlo Lab** - throws random points at your function to estimate its minimum, and you can compare the answer with calculus

  **Lagrange Multipliers** - find the lowest and highest values of your function while staying on a curve you enter, such as `x + y = 2` or `x^2 + y^2 = 1`


