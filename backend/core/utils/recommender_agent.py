import json
import os
from pathlib import Path
from typing import Any
from langchain_groq import ChatGroq
from langchain.agents import create_agent
from langchain_core.tools import Tool
from core.prompts.recommender_agent import recommender_prompt
from dotenv import load_dotenv

load_dotenv()
PRODUCTS_FILE = Path(__file__).resolve().parents[2] / "data" / "product_data.json"

def get_product_catalog(__arg1: str = "current") -> list[dict[str, Any]]:
    raw_data = PRODUCTS_FILE.read_text(encoding="utf-8-sig")
    products = json.loads(raw_data)
    if not isinstance(products, list):
        return []
    return [
        {
            "name": product.get("title"),
            "price": product.get("price"),
            "category": product.get("category"),
        }
        for product in products
    ]

get_product_tool=Tool(
    name="get_product_catalog",
    description="Retrieve the current product catalog",
    func=get_product_catalog
)
llm = ChatGroq(
    model_name="llama-3.3-70b-versatile",
   temperature=0.7,
)
agent=create_agent(
    model=llm,
    system_prompt=recommender_prompt,
    tools=[get_product_tool],
 )