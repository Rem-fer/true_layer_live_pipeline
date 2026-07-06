import os
import json
from litellm import completion
from dotenv import load_dotenv
import os
from db import get_connection

load_dotenv()
# client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
MODEL = "claude-sonnet-4-5"

def log_api_cost(response, project="finance"):
    """Log LLM API call costs to database."""
    conn = get_connection()
    cursor = conn.cursor()

    provider = response.model.split("/")[0] if "/" in response.model else "anthropic"

    cursor.execute("""
        INSERT INTO finance.api_costs 
        (provider, project, model, input_tokens, output_tokens, total_tokens, cost)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    """, (
        provider,
        project,
        response.model,
        response.usage.prompt_tokens,
        response.usage.completion_tokens,
        response.usage.total_tokens,
        response._hidden_params["response_cost"]
    ))

    conn.commit()
    conn.close()

def categorise_transaction(description):
    """Categorize transaction using Claude API via LiteLLM."""

    prompt = f"""Categorize this bank transaction into ONE of these categories:
- Groceries
- Transport
- Utilities
- Insurance
- Shopping
- Subscriptions
- Entertainment
- Banking
- Income
- Fees
- Transfers
- Housing
- Cash Withdrawal
- Savings
- Uncategorized

Transaction: "{description}"

Return ONLY the category name, nothing else."""

    response = completion(
        model=MODEL,
        messages=[
            {"role": "user", "content": prompt}
        ],
        max_tokens=50,
        api_key=os.getenv("ANTHROPIC_API_KEY")
    )
    log_api_cost(response)
    return response.choices[0].message.content.strip()



def extract_merchants_from_descriptions(description):
    """Extract merchant name and category from a single transaction description using LLM.

    Args:
        description (str): A single transaction description string.

    Returns:
        dict: Dict with merchant_name and category.
              Format: {'merchant_name': 'NIKE', 'category': 'Shopping'}
              merchant_name may be None for transfers or unidentifiable transactions.
    """

    # desc_list = "\n".join([f"{i + 1}. {desc}" for i, desc in enumerate(descriptions)]) # Used if batch processing description

    prompt = f"""You are a merchant extractor. For each bank transaction description, extract the merchant name and category.

    Categories:
    - Eating Out
    - Coffee
    - Groceries
    - Transport
    - Travel
    - Shopping
    - Subscriptions
    - Entertainment
    - Adult Content
    - Health & Fitness
    - Income
    - Other

    Examples of tricky merchants:
    - "Pillar Hall" → Eating Out (it's a restaurant)
    - "Green Valley" → Groceries (it's a grocery store)
    - "Ministry Of Sound" → Entertainment (it's a nightclub)
    - "Freshgo" → Groceries
    - "Laderach" → Shopping (it's a chocolate gift shop)
    - "Nicolas" → Shopping (it's a wine/drinks shop)
    - "Dani's" → Other (it's a barber)
    - "Coffee Van Man" → Coffee
    - "Tradewind" → Income

    Transaction:
    {description}

    Return ONLY a JSON object with merchant_name and category.
    Example: {{"merchant_name": "Caffe Nero", "category": "Coffee"}}
    
    Rules:
    - Extract the clean merchant name, not the full description
    - Return null for merchant_name if it's a transfer or payment
    - Return only the JSON object, nothing else."""

    response = completion(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=100,
        api_key=os.getenv("ANTHROPIC_API_KEY")
    )

    response_text = response.choices[0].message.content.strip()
    response_text = response_text.replace("```json", "").replace("```", "").strip()
    merchant = json.loads(response_text)

    log_api_cost(response)
    return merchant



