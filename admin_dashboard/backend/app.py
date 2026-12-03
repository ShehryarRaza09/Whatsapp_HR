"""Admin dashboard API. Uses the same sheet and settings (.env) as the bot.

    pip install flask flask-cors
    python admin_dashboard/backend/app.py
"""
import sys
from datetime import date
from pathlib import Path

from flask import Flask, jsonify, request
from flask_cors import CORS

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from hrbot.config import settings  # noqa: E402
from hrbot.fields import norm  # noqa: E402
from hrbot.store import make_store  # noqa: E402
from hrbot.textparse import parse_any_date  # noqa: E402

app = Flask(__name__)
CORS(app)
store = make_store(settings)


def error(e, code=500):
    return jsonify({"error": str(e)}), code


@app.route("/candidates", methods=["GET"])
def get_candidates():
    try:
        return jsonify(store.records())
    except Exception as e:
        return error(e)


@app.route("/stats", methods=["GET"])
def get_stats():
    try:
        rows = store.records()
        today = date.today()
        dates = [parse_any_date(r.get("Registration Date")) for r in rows]
        return jsonify({
            "total": len(rows),
            "today": sum(1 for d in dates if d == today),
            "this_month": sum(1 for d in dates if d and d.year == today.year and d.month == today.month),
        })
    except Exception as e:
        return error(e)


@app.route("/filter", methods=["GET"])
def filter_candidates():
    try:
        rows = store.records()
        supervisor, field, day = request.args.get("supervisor"), request.args.get("field"), request.args.get("date")
        if supervisor:
            rows = [r for r in rows if norm(supervisor) in norm(r.get("Supervisor"))]
        if field:
            rows = [r for r in rows if norm(field) in norm(r.get("Field"))]
        if day:
            rows = [r for r in rows if str(parse_any_date(r.get("Registration Date"))) == day]
        return jsonify(rows)
    except Exception as e:
        return error(e)


@app.route("/update/<int:row_id>", methods=["PUT"])
def update_candidate(row_id):
    try:
        if row_id < 0 or row_id >= len(store.records()):
            return error("Row not found", 404)
        store.update_record(row_id, request.json or {})
        return jsonify({"message": "Updated successfully"})
    except Exception as e:
        return error(e)


@app.route("/delete/<int:row_id>", methods=["DELETE"])
def delete_candidate(row_id):
    try:
        if row_id < 0 or row_id >= len(store.records()):
            return error("Row not found", 404)
        store.delete_record(row_id)
        return jsonify({"message": "Deleted successfully"})
    except Exception as e:
        return error(e)


if __name__ == "__main__":
    app.run(debug=True, port=5000)
