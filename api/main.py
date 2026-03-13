import json
import os
from fastapi import FastAPI, HTTPException, Body
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel
import mysql.connector

from .database import get_connection
from .recommendations import get_qwen_recommendations

app = FastAPI(title="GameVault Corp API")

# Mount static files for the dashboard
static_path = os.path.join(os.path.dirname(__file__), "..", "static")
if not os.path.exists(static_path):
    os.makedirs(static_path)
app.mount("/static", StaticFiles(directory=static_path), name="static")

@app.get("/")
def read_root():
    return FileResponse(os.path.join(static_path, "index.html"))

class PurchaseItem(BaseModel):
    game_id: int
    quantity: int
    unit_price: float

class PurchaseRequest(BaseModel):
    customer_id: int
    items: List[PurchaseItem]

@app.get("/api/{store_id}/health")
def health_check(store_id: str):
    try:
        conn = get_connection(store_id)
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        cursor.fetchone()
        cursor.close()
        conn.close()
        return {"status": "healthy", "store": store_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/{store_id}/customers")
def get_customers(store_id: str):
    conn = get_connection(store_id)
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT customer_id, name, email FROM customers LIMIT 20")
        return cursor.fetchall()
    finally:
        cursor.close()
        conn.close()

@app.get("/api/{store_id}/stats/sales-by-genre")
def get_sales_by_genre(store_id: str):
    conn = get_connection(store_id)
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT genre, units_sold, CAST(revenue AS CHAR) as revenue FROM sales_by_genre")
        return cursor.fetchall()
    except Exception as e:
        print(f"Stats error: {e}")
        return []
    finally:
        cursor.close()
        conn.close()

@app.get("/api/{store_id}/stats/daily-revenue")
def get_daily_revenue(store_id: str):
    conn = get_connection(store_id)
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT CAST(sale_date AS CHAR) as sale_date, CAST(revenue AS CHAR) as revenue FROM daily_revenue")
        return cursor.fetchall()
    except Exception as e:
        print(f"Stats error: {e}")
        return []
    finally:
        cursor.close()
        conn.close()

@app.get("/api/{store_id}/stats/top-titles")
def get_top_titles(store_id: str):
    conn = get_connection(store_id)
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT title, genre, purchases FROM top_titles_this_week")
        return cursor.fetchall()
    except Exception as e:
        print(f"Stats error: {e}")
        return []
    finally:
        cursor.close()
        conn.close()

@app.post("/api/{store_id}/purchase")
def create_purchase(store_id: str, request: PurchaseRequest):
    conn = get_connection(store_id)
    cursor = conn.cursor()
    try:
        conn.start_transaction()
        total_amount = sum(item.quantity * item.unit_price for item in request.items)
        cursor.execute(
            "INSERT INTO orders (customer_id, total_amount, status, ordered_at) VALUES (%s, %s, 'completed', %s)",
            (request.customer_id, total_amount, datetime.now())
        )
        order_id = cursor.lastrowid
        for item in request.items:
            cursor.execute(
                "INSERT INTO order_items (order_id, game_id, quantity, unit_price) VALUES (%s, %s, %s, %s)",
                (order_id, item.game_id, item.quantity, item.unit_price)
            )
        conn.commit()
        return {"order_id": order_id, "status": "success"}
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()
        conn.close()

@app.get("/api/{store_id}/recommend/{customer_id}")
def recommend(store_id: str, customer_id: int):
    conn = get_connection(store_id)
    cursor = conn.cursor(dictionary=True)
    try:
        query = """
            SELECT g.title, g.genre, oi.unit_price, o.ordered_at
            FROM orders o
            JOIN order_items oi ON o.order_id = oi.order_id
            JOIN games g ON oi.game_id = g.game_id
            WHERE o.customer_id = %s 
            ORDER BY o.ordered_at DESC 
            LIMIT 20
        """
        cursor.execute(query, (customer_id,))
        purchases = cursor.fetchall()
        
        if not purchases:
            return {"recommendations": [], "summary": "No purchase history found."}

        history_context = {
            "customer_id": customer_id,
            "purchases": [
                {
                    "title": p['title'],
                    "genre": p['genre'],
                    "unit_price": float(p['unit_price']),
                    "ordered_at": p['ordered_at'].isoformat() if p['ordered_at'] else None
                } for p in purchases
            ]
        }
        
        rec_data, raw_reasoning = get_qwen_recommendations(history_context)
        game_titles = [r['title'] for r in rec_data.get('recommendations', [])]
        
        cursor.execute(
            "INSERT INTO recommendations (customer_id, game_ids, qwen_reasoning) VALUES (%s, %s, %s)",
            (customer_id, json.dumps(game_titles), raw_reasoning)
        )
        conn.commit()
        return rec_data
    except Exception as e:
        if conn: conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()
        conn.close()
