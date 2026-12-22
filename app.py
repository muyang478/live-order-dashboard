import os
import secrets
from decimal import Decimal, InvalidOperation
from pathlib import Path
from threading import Lock

from flask import Flask, jsonify, render_template, request
from flask_socketio import SocketIO, emit

app = Flask(__name__)
app.config.update(SECRET_KEY=secrets.token_hex(32), MAX_CONTENT_LENGTH=8192,
                  ADMIN_PASSWORD=os.getenv("ADMIN_PASSWORD"))
socketio = SocketIO(app, async_mode="threading")
lock = Lock()
total = Decimal(0)


def dealers():
    path = Path(__file__).with_name("dealers.txt")
    if not path.exists():
        path = path.with_name("dealers.example.txt")
    return [s.strip() for s in path.read_text(encoding="utf-8-sig").splitlines() if s.strip()]


@app.get("/")
def index():
    return "后台服务正在运行..."


@app.get("/input")
def mobile_input():
    return render_template("mobile.html", dealers=dealers())


@app.get("/screen")
def screen_display():
    return render_template("screen.html", initial_total=float(total))


@socketio.on("connect")
def sync_total():
    with lock:
        emit("snapshot", {"total": float(total)})


def payload():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


@app.post("/submit_sales")
def submit_sales():
    global total
    data = payload()
    name = data.get("name")
    if name not in dealers():
        return jsonify(status="error", msg="请选择名单中的名称"), 400
    try:
        amount = Decimal(str(data.get("amount")))
        if not amount.is_finite() or not 0 < amount <= 999 or amount != amount.quantize(Decimal(".01")):
            raise ValueError
    except (InvalidOperation, ValueError):
        return jsonify(status="error", msg="请输入 0.01 到 999 之间的数，最多两位小数"), 400
    with lock:
        if total + amount > 999:
            return jsonify(status="error", msg="累计量超出大屏上限 999"), 400
        total += amount
        socketio.emit("update_data", {"total": float(total), "latest": float(amount), "dealer": name})
    return jsonify(status="success", msg="提交成功")


@app.get("/admin_control")
def admin_control():
    return render_template("admin.html")


@app.post("/api_reset")
def api_reset():
    global total
    expected = app.config["ADMIN_PASSWORD"]
    if not expected or not expected.strip():
        return jsonify(status="error", msg="未启用重置功能"), 403
    password = payload().get("password")
    if not isinstance(password, str) or not secrets.compare_digest(password.encode(), expected.encode()):
        return jsonify(status="error", msg="密码错误"), 403
    with lock:
        total = Decimal(0)
        socketio.emit("reset_screen")
    return jsonify(status="success", msg="大屏已复位")


if __name__ == "__main__":
    socketio.run(app, host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "5000")),
                 allow_unsafe_werkzeug=True)
