from flask import Flask, jsonify, request, render_template, abort
import threading
import time
import os
import logging
from bot import bot_running, bot_logs, bot_status, run_bot  # Assumes this module exists

# Set up basic logging
logging.basicConfig(level=logging.INFO)

app = Flask(__name__)

# PIN from environment variable (fallback to hardcoded for demo)
PIN = os.getenv('BOT_PIN', '123456')

# Thread lock for shared variables
lock = threading.Lock()

# Track if bot thread is active
bot_thread_active = False

def require_pin(f):
    """Decorator to require PIN in Authorization header."""
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            abort(401, 'Missing or invalid PIN')
        provided_pin = auth_header.split(' ')[1]
        if provided_pin != PIN:
            abort(401, 'Invalid PIN')
        return f(*args, **kwargs)
    wrapper.__name__ = f.__name__
    return wrapper

@app.route('/')
def home():
    return render_template('dashboard.html')  # Ensure dashboard.html exists in templates/

@app.route('/verify_pin', methods=['POST'])
def verify_pin():
    try:
        data = request.get_json()
        if data and data.get('pin') == PIN:
            return jsonify({"access": True})
        return jsonify({"access": False}), 401
    except Exception as e:
        logging.error(f"Error in verify_pin: {e}")
        return jsonify({"error": "Invalid request"}), 400

@app.route('/status')
@require_pin
def bot_status_route():
    with lock:
        return jsonify(bot_status)

@app.route('/logs')
@require_pin
def get_logs():
    with lock:
        return jsonify({"logs": bot_logs[-20:]})

@app.route('/start_bot', methods=['POST'])
@require_pin
def start_bot():
    global bot_running, bot_thread_active
    with lock:
        if bot_running or bot_thread_active:
            return jsonify({"message": "Bot is already running"}), 409
        bot_running = True
        bot_status["bot"] = "Running"
        bot_logs.append(f"{time.strftime('%H:%M:%S')} - Bot started")
        # Limit logs to last 100
        if len(bot_logs) > 100:
            bot_logs[:] = bot_logs[-100:]
        bot_thread_active = True
        threading.Thread(target=run_bot_wrapper, daemon=True).start()
    return jsonify({"message": "Bot started"})

@app.route('/stop_bot', methods=['POST'])
@require_pin
def stop_bot():
    global bot_running, bot_thread_active
    with lock:
        if not bot_running:
            return jsonify({"message": "Bot is not running"}), 409
        bot_running = False
        bot_status["bot"] = "Stopped"
        bot_logs.append(f"{time.strftime('%H:%M:%S')} - Bot stopped")
        # Limit logs
        if len(bot_logs) > 100:
            bot_logs[:] = bot_logs[-100:]
        bot_thread_active = False  # Signal thread to stop
    return jsonify({"message": "Bot stopped"})

def run_bot_wrapper():
    """Wrapper to run the bot and handle errors."""
    try:
        run_bot()
    except Exception as e:
        logging.error(f"Bot error: {e}")
        with lock:
            global bot_running, bot_thread_active
            bot_running = False
            bot_thread_active = False
            bot_status["bot"] = "Error"
            bot_logs.append(f"{time.strftime('%H:%M:%S')} - Bot error: {str(e)}")

if __name__ == '__main__':
    app.run(debug=True)
