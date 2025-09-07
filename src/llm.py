from __future__ import annotations

import os
from typing import List, Optional

from pydantic import BaseModel, Field
from src.db import Database
from dotenv import load_dotenv

load_dotenv()


class CompetitorInsight(BaseModel):
    asin: str
    title: Optional[str]
    price: Optional[float]
    rating: Optional[float]
    key_points: List[str] = Field(default_factory=list)


class AnalysisOutput(BaseModel):
    summary: str
    positioning: str
    top_competitors: List[CompetitorInsight]
    recommendations: List[str]


def _format_competitors(db: Database, parent_asin: str) -> List[dict]:
    comps = db.search_products({"parent_asin": parent_asin})
    return [
        {
            "asin": c["asin"],
            "title": c["title"],
            "price": c["price"],
            "rating": c["rating"],
        }
        for c in comps
    ]


def analyze_competition(parent_asin: str) -> str:
    from langchain_openai import ChatOpenAI
    from langchain.prompts import PromptTemplate
    from langchain_core.output_parsers import PydanticOutputParser

    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return "Set OPENAI_API_KEY to run LLM analysis."

    db = Database()
    product = db.get_product(parent_asin)
    competitors = _format_competitors(db, parent_asin)

    parser = PydanticOutputParser(pydantic_object=AnalysisOutput)

    template = (
        "You are a market analyst. Given a product and its competitor list, "
        "write a concise analysis.\n\n"
        "Product Title: {product_title}\n"
        "Brand: {brand}\n"
        "Price: {price}\n"
        "Rating: {rating}\n"
        "Categories: {categories}\n\n"
        "Competitors (JSON): {competitors}\n\n"
        "{format_instructions}"
    )

    prompt = PromptTemplate(
        template=template,
        input_variables=["product_title", "brand", "price", "rating", "categories", "competitors"],
        partial_variables={"format_instructions": parser.get_format_instructions()},
    )

    llm = ChatOpenAI(model="gpt-4", temperature=0)

    chain = prompt | llm | parser

    result: AnalysisOutput = chain.invoke(
        {
            "product_title": product["title"] if product else parent_asin,
            "brand": product.get("brand") if product else None,
            "price": product.get("price") if product else None,
            "rating": product.get("rating") if product else None,
            "categories": product.get("categories") if product else None,
            "competitors": competitors,
        }
    )

    # Present as plain text for Streamlit
    lines = [
        "Summary:\n" + result.summary,
        "\nPositioning:\n" + result.positioning,
        "\nTop Competitors:",
    ]
    for c in result.top_competitors[:5]:
        pts = "; ".join(c.key_points) if c.key_points else ""
        lines.append(f"- {c.asin} | {c.title} | ${c.price} | ⭐ {c.rating} {pts}")
    if result.recommendations:
        lines.append("\nRecommendations:")
        for r in result.recommendations:
            lines.append(f"- {r}")

    return "\n".join(lines)


