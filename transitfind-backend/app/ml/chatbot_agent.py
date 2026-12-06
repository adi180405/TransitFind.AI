import re
from sqlalchemy.orm import Session
from app.config import settings
from app.models import ItemReport

def run_transit_assistant(user_message: str, session_id: str, db: Session) -> dict:
    msg_lower = user_message.lower()

    ref_match = re.search(r"tf-\d+", msg_lower)
    if ref_match:
        code = ref_match.group(0).upper()
        item = db.query(ItemReport).filter(ItemReport.ref_code == code, ItemReport.is_approved == True).first()
        if item:
            return {
                "reply": (
                    f"Verified Report <b>#{item.ref_code}</b> ({item.name}) at <b>{item.station}</b> "
                    f"on {item.incident_date}. Status: <b>{item.status}</b>."
                ),
                "matched_items": [{"id": item.ref_code, "name": item.name, "station": item.station}]
            }
        return {"reply": f"Report <b>#{code}</b> is either awaiting Admin Approval or not found.", "matched_items": []}

    found_items = db.query(ItemReport).filter(
        ItemReport.report_type == "Found",
        ItemReport.is_approved == True
    ).all()
    keywords = [w for w in re.findall(r"\w+", msg_lower) if len(w) > 2]

    matched = []
    for item in found_items:
        haystack = f"{item.name} {item.category} {item.color} {item.station} {item.details or ''}".lower()
        hits = sum(1 for kw in keywords if kw in haystack)
        if hits > 0:
            matched.append((hits, item))

    matched.sort(key=lambda x: x[0], reverse=True)
    top_items = [
        {"id": m[1].ref_code, "name": m[1].name, "station": m[1].station, "date": m[1].incident_date}
        for m in matched[:3]
    ]

    if settings.GROQ_API_KEY and settings.GROQ_API_KEY != "your_groq_api_key_here":
        try:
            from groq import Groq  # imported lazily so a missing package never breaks the app
            client = Groq(api_key=settings.GROQ_API_KEY)
            inventory_context = f"Admin-approved found items: {top_items}" if top_items else "No approved matches yet."
            completion = client.chat.completions.create(
                model=settings.GROQ_MODEL,
                messages=[
                    {"role": "system", "content": "You are TransitFind Assistant. Only reference admin-approved items. Keep replies to 2-3 sentences."},
                    {"role": "user", "content": f"Context: {inventory_context}\nPassenger message: {user_message}"}
                ],
                temperature=0.3,
                max_tokens=180
            )
            return {"reply": completion.choices[0].message.content, "matched_items": top_items}
        except Exception:
            pass

    if top_items:
        top = top_items[0]
        reply = (
            f"I found {len(top_items)} admin-verified match(es), starting with "
            f"<b>{top['name']}</b> (#{top['id']}) at <b>{top['station']}</b> ({top['date']})."
        )
    else:
        reply = "No admin-approved match yet. Submit your Lost Report—once verified by an Admin, it appears on the public board."

    return {"reply": reply, "matched_items": top_items}
