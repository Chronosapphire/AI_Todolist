
import os
import json
import openai
from datetime import datetime, timedelta
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

openai.api_key = os.getenv("OPENAI_API_KEY")

tasks = []
next_id = 1

def interpret_date(text):
    today = datetime.today().date()
    if "tomorrow" in text.lower():
        return str(today + timedelta(days=1))
    elif "yesterday" in text.lower():
        return str(today - timedelta(days=1))
    elif "today" in text.lower():
        return str(today)
    return None

@app.route("/tasks", methods=["GET"])
def get_tasks():
    return jsonify(tasks)

@app.route("/tasks", methods=["POST"])
def add_task():
    global next_id
    data = request.json
    if not data or not data.get("description"):
        return jsonify({"error": "Description required"}), 400
    task = {"id": next_id, "description": data["description"], "completed": False}
    if data.get("date"):
        task["date"] = data["date"]
    tasks.append(task)
    next_id += 1
    return jsonify(task)

@app.route("/tasks/<int:task_id>/complete", methods=["PATCH"])
def complete_task(task_id):
    for t in tasks:
        if t["id"] == task_id:
            t["completed"] = True
            return jsonify(t)
    return jsonify({"error": "Task not found"}), 404

@app.route("/tasks/<int:task_id>", methods=["DELETE"])
def delete_task(task_id):
    for t in tasks:
        if t["id"] == task_id:
            tasks.remove(t)
            return jsonify({"result": "Task deleted"})
    return jsonify({"error": "Task not found"}), 404

@app.route("/")
def serve_index():
    return send_from_directory(os.path.dirname(__file__), "index.html")

@app.route("/chatbot", methods=["POST"])
def chatbot():
    user_input = request.json.get("message", "")

    system_prompt = """You are an AI assistant for a To-Do List application.
Translate the user's natural language into one of the following JSON function calls:
addTask(description: string, date?: string)
viewTasks()
completeTask(task_id: int)
deleteTask(task_id: int)
Respond ONLY with valid JSON like:
{"function": "addTask", "parameters": {"description": "buy milk", "date": "2025-09-03"}}
If a user mentions relative dates like 'tomorrow', 'yesterday', or 'today', include a 'date' field with the interpreted date."""

    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_input},
        ],
    )

    message = response["choices"][0]["message"]["content"]
    try:
        action = json.loads(message)
    except:
        return jsonify({"error": "Invalid response from AI", "raw": message}), 500

    global next_id
    if action["function"] == "addTask":
        desc = action["parameters"]["description"]
        date_text = action["parameters"].get("date")
        if not date_text:
            date_text = interpret_date(user_input)
        new_task = {"id": next_id, "description": desc, "completed": False}
        if date_text:
            new_task["date"] = date_text
        tasks.append(new_task)
        next_id += 1
        return jsonify({"result": "Task added", "task": new_task})

    elif action["function"] == "viewTasks":
        return jsonify({"result": "Here are your tasks", "tasks": tasks})

    elif action["function"] == "completeTask":
        tid = action["parameters"]["task_id"]
        for t in tasks:
            if t["id"] == tid:
                t["completed"] = True
                return jsonify({"result": f"Task {tid} completed", "task": t})
        return jsonify({"error": "Task not found"}), 404

    elif action["function"] == "deleteTask":
        tid = action["parameters"]["task_id"]
        for t in tasks:
            if t["id"] == tid:
                tasks.remove(t)
                return jsonify({"result": f"Task {tid} deleted"})
        return jsonify({"error": "Task not found"}), 404

    return jsonify({"error": "Unknown action"}), 400

if __name__ == "__main__":
    app.run(debug=True)
