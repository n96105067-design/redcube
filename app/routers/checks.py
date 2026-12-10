from fastapi import APIRouter
import os

router = APIRouter()

@router.get("")
async def list_checks():
    checks_list = []
    
    if os.path.exists("checks.txt"):
        with open("checks.txt", "r", encoding="utf-8") as f:
            lines = f.readlines()
            for i, line in enumerate(lines):
                link = line.strip()
                if link:
                    checks_list.append({
                        "id": i + 1,
                        "account_id": "-",
                        "amount": 0.1,
                        "link": link,
                        "status": "created"
                    })
                    
    return checks_list[::-1]