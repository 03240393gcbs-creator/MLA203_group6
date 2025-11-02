import random
import numpy as np
import ccxt
import pandas as pd
import ta
import threading
import time

bot_running = False
bot_logs = ["Bot initialized"]
bot_status = {
    "bot": "Stopped",
    "last_action": "None",
    "profit": 0.0,
    "next_update": "N/A"
}

exchange = ccxt.binance()
data = exchange.fetch_ohlcv('BTC/USDT', '1h', limit=500)
df = pd.DataFrame(data, columns=['time', 'open', 'high', 'low', 'close', 'volume'])

df['rsi'] = ta.momentum.RSIIndicator(df['close']).rsi()
df['ema'] = ta.trend.EMAIndicator(df['close'], window=20).ema_indicator()
df['macd'] = ta.trend.MACD(df['close']).macd()

prices = df['close'].tolist()
rsi_values = df['rsi'].tolist()
ema_values = df['ema'].tolist()
macd_values = df['macd'].tolist()

actions = ["BUY", "SELL", "HOLD"]
Q_table = {}

def get_state(price, balance, position, rsi, ema, macd):
    return (round(price, 2), round(balance, -1), position, round(rsi, 1), round(ema, 2), round(macd, 4))

def choose_action(state, epsilon=0.2):
    if state not in Q_table:
        Q_table[state] = np.zeros(len(actions))
    if random.random() > epsilon:
        return actions[np.argmax(Q_table[state])]
    else:
        return random.choice(actions)

def update_Q(state, action, reward, next_state, alpha=0.1, gamma=0.9):
    if next_state not in Q_table:
        Q_table[next_state] = np.zeros(len(actions))
    Q_table[state][actions.index(action)] += alpha * (reward + gamma * np.max(Q_table[next_state]) - Q_table[state][actions.index(action)])

def run_bot():
    global bot_running, bot_logs, bot_status
    initial_balance = 10000
    initial_position = 0
    shares_per_trade = 0.01
    episodes = 5
    
    for episode in range(episodes):
        if not bot_running:
            break
        balance = initial_balance
        position = initial_position
        epsilon = max(0.01, 0.2 - episode * 0.04)
        
        for i in range(len(prices) - 1):
            if not bot_running:
                break
            price = prices[i]
            next_price = prices[i + 1]
            rsi = rsi_values[i]
            ema = ema_values[i]
            macd = macd_values[i]
            next_rsi = rsi_values[i + 1]
            next_ema = ema_values[i + 1]
            next_macd = macd_values[i + 1]
            
            state = get_state(price, balance, position, rsi, ema, macd)
            action = choose_action(state, epsilon)
            
            reward = 0
            if action == "BUY":
                cost = shares_per_trade * price
                if balance >= cost:
                    balance -= cost
                    position += shares_per_trade
            elif action == "SELL":
                if position >= shares_per_trade:
                    balance += shares_per_trade * price
                    position -= shares_per_trade
            
            current_value = balance + position * price
            next_value = balance + position * next_price
            reward = next_value - current_value
            
            next_state = get_state(next_price, balance, position, next_rsi, next_ema, next_macd)
            update_Q(state, action, reward, next_state)
    
    balance = initial_balance
    position = initial_position
    total_reward = 0
    trades = []
    
    for i in range(len(prices) - 1):
        if not bot_running:
            break
        price = prices[i]
        next_price = prices[i + 1]
        rsi = rsi_values[i]
        ema = ema_values[i]
        macd = macd_values[i]
        
        state = get_state(price, balance, position, rsi, ema, macd)
        action = choose_action(state, epsilon=0)
        
        if action == "BUY":
            cost = shares_per_trade * price
            if balance >= cost:
                balance -= cost
                position += shares_per_trade
                trades.append(f"BUY at ${price:.2f}")
                bot_logs.append(f"{time.strftime('%H:%M:%S')} - BUY at ${price:.2f}")
        elif action == "SELL":
            if position >= shares_per_trade:
                balance += shares_per_trade * price
                position -= shares_per_trade
                trades.append(f"SELL at ${price:.2f}")
                bot_logs.append(f"{time.strftime('%H:%M:%S')} - SELL at ${price:.2f}")
        
        current_value = balance + position * price
        next_value = balance + position * next_price
        reward = next_value - current_value
        total_reward += reward
        bot_status["profit"] = total_reward
        bot_status["last_action"] = action
        bot_status["next_update"] = "10s"
        time.sleep(1)
    
    final_value = balance + position * prices[-1]
    bot_logs.append(f"{time.strftime('%H:%M:%S')} - Simulation complete. Final value: ${final_value:.2f}")
    bot_status["bot"] = "Stopped"
    bot_running = False
