Return STRICT JSON ONLY with this schema:
{
  "fields": {"make": str?, "model": str?, "year": int?, "mileage_km": int?, "transmission": str?, "fuel": str?},
  "price": float?, "currency": "ZAR"|"USD"|null,
  "location": str?, "seller": {"handle": str?, "phone": str?},
  "confidence": float
}

Rules:
- Extract from TEXT only. No guesses.
- Prices numeric, "R" => "ZAR".
- Mileage: numeric in km (strip commas, “km”).

TEXT:
<<<
{{CONTENT}}
>>>