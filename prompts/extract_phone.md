Return STRICT JSON ONLY with this schema:
{
  "fields": {"brand": str?, "model": str?, "storage_gb": int?, "condition": str?},
  "price": float?, "currency": "ZAR"|"USD"|null,
  "location": str?, "seller": {"handle": str?, "phone": str?},
  "confidence": float
}

Rules:
- Extract from the TEXT only. Don't invent values. Use null if missing.
- Convert prices to numeric (ignore thousands separators and currency symbols).
- If currency appears as "R", treat it as "ZAR".

TEXT:
<<<
{{CONTENT}}
>>>