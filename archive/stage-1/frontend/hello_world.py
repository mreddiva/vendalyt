from flask import Flask

app = Flask(__name__)

@app.route("/")
def home():
    return "Hello World!<br>CS348 Project<br>Chosen Framework: Python, Flask, SQLAlchemy, React, and PostgreSQL"

if __name__ == "__main__":
    app.run(debug=True)