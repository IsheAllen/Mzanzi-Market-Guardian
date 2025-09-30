You are a classifier. Read the TEXT and return STRICT JSON only:
{"category": "phone" | "car" | "general"}

Rules:
- If it clearly describes a phone (brand/model like iPhone, Samsung, Huawei; storage; condition), return "phone".
- If it clearly describes a car (make/model/year/mileage/gearbox/fuel), return "car".
- Otherwise return "general".

TEXT:
<<<
{{CONTENT}}
>>>