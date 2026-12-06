from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import ItemReport
from app.schemas import ItemOut
from app.api.reports import to_item_out
from app.ml.cnn_encoder import cnn_extractor
from app.ml.text_matcher import parse_lost_description
from app.ml.vector_store import vector_store
from app.ml.scoring import compute_text_similarity, compute_hybrid_score

router = APIRouter(prefix="/api/search", tags=["Search"])

@router.post("/hybrid", response_model=list[ItemOut])
async def hybrid_search(
    query_text: str = Form(""),
    station: str = Form(""),
    mode: str = Form(""),
    category: str = Form(""),
    color: str = Form(""),
    report_type: str = Form(""),
    reference_image: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db)
):
    visual_scores = {}
    image_given = reference_image is not None and bool(reference_image.filename)
    if reference_image is not None and reference_image.filename:
        img_bytes = await reference_image.read()
        try:
            cnn_res = cnn_extractor.analyze_image(img_bytes)
        except Exception:
            raise HTTPException(status_code=400, detail="The reference file is not a valid image.")
        visual_scores = vector_store.search_similar_images(cnn_res["embedding"], n_results=25)

    parsed_query = parse_lost_description(query_text)
    inferred_color = color or parsed_query["color"]

    query = db.query(ItemReport).filter(ItemReport.is_approved == True)
    if report_type:
        query = query.filter(ItemReport.report_type == report_type)

    approved_items = query.all()
    ranked_results = []

    for item in approved_items:
        if category and item.category != category:
            continue
        if color and item.color != color:
            continue

        item_corpus = (
            f"{item.name} {item.category} {item.color} {item.detected_color or ''} "
            f"{item.brand or ''} {item.details or ''} {item.cnn_predicted_label or ''}"
        )
        text_sim = compute_text_similarity(query_text, item_corpus)
        visual_sim = visual_scores.get(item.ref_code, 0.0)

        # When the person typed words or gave a photo, hide items that match neither.
        if (query_text.strip() or image_given) and text_sim <= 0 and visual_sim <= 0:
            continue

        score = compute_hybrid_score(
            visual_sim=visual_sim,
            text_sim=text_sim,
            station_match=bool(station and item.station.lower() == station.lower()),
            mode_match=bool(mode and item.mode.lower() == mode.lower()),
            color_match=bool(inferred_color and (item.color or "").lower() == inferred_color.lower()),
            date_str=item.incident_date
        )

        ranked_results.append(to_item_out(item, match_score=score))

    ranked_results.sort(key=lambda x: x.match, reverse=True)
    return ranked_results
