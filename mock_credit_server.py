#!/usr/bin/env python3
"""Mock credit server for testing the slot machine application.

This server implements the credit API that the slot machine expects,
with in-memory storage of user balances. It supports:
- GET /credit/{uid} - Get user's credit balance
- POST /debit - Debit amount from user's account  
- POST /credit - Credit amount to user's account

Run with: python mock_credit_server.py
"""

import logging
import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Mock Credit Server", version="1.0.0")

# In-memory storage for user balances
balances: Dict[str, int] = {}

class DebitRequest(BaseModel):
    uid: str
    amount: int
    tx_id: str

class CreditRequest(BaseModel):
    uid: str
    amount: int
    tx_id: str

@app.get("/")
async def root():
    return {"message": "Mock Credit Server", "status": "running"}

@app.get("/credit/{uid}")
async def get_credit(uid: str):
    """Get the current credit balance for a user."""
    balance = balances.get(uid, 1000)  # Default 1000 credits for new users
    logger.info(f"GET /credit/{uid} -> {balance}")
    return {"uid": uid, "credit": balance}

@app.post("/debit")
async def debit_credit(request: DebitRequest):
    """Debit an amount from a user's account."""
    current_balance = balances.get(request.uid, 1000)
    
    if current_balance < request.amount:
        logger.warning(f"Debit failed for {request.uid}: insufficient funds ({current_balance} < {request.amount})")
        raise HTTPException(status_code=400, detail="Insufficient funds")
    
    new_balance = current_balance - request.amount
    balances[request.uid] = new_balance
    
    logger.info(f"POST /debit: {request.uid} debited {request.amount} (tx: {request.tx_id}), new balance: {new_balance}")
    return {"uid": request.uid, "amount": request.amount, "new_balance": new_balance, "tx_id": request.tx_id}

@app.post("/credit")
async def credit_account(request: CreditRequest):
    """Credit an amount to a user's account."""
    current_balance = balances.get(request.uid, 1000)
    new_balance = current_balance + request.amount
    balances[request.uid] = new_balance
    
    logger.info(f"POST /credit: {request.uid} credited {request.amount} (tx: {request.tx_id}), new balance: {new_balance}")
    return {"uid": request.uid, "amount": request.amount, "new_balance": new_balance, "tx_id": request.tx_id}

@app.get("/balances")
async def get_all_balances():
    """Debug endpoint to see all user balances."""
    return {"balances": balances}

if __name__ == "__main__":
    # Run on the IP and port that the slot machine expects
    uvicorn.run(app, host="192.168.1.30", port=5000, log_level="info")
