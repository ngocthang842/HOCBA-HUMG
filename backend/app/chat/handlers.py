from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.chat.intent_classifier import intent_classifier
from app.chat.llm import generate_staff_ai_text
from app.chat.normalizer import extract_entities
from app.chat.retriever import DocEntry, hybrid_retriever
from app.core.rbac import CurrentUserContext
from app.core.vn_text import remove_accents
from app.models.admission import AdmissionProfile, ApplicationWish, VerificationAlert
from app.models.catalog import AdmissionRound, Major, SubjectCombination
from app.models.operations import KnowledgeDoc, SystemSetting


CONFIDENCE_ESCALATE_THRESHOLD = 0.45


async def ensure_retriever_loaded(db: AsyncSession, force: bool = False) -> None:
    if hybrid_retriever.docs and not force:
        return
    res = await db.execute(select(KnowledgeDoc).where(KnowledgeDoc.is_approved == True))  # noqa: E712
    rows = res.scalars().all()
    entries = []
    for r in rows:
        q_text = " ".join(r.questions or [])
        entries.append(
            DocEntry(
                id=r.id,
                intent=r.intent,
                role_scope=r.role_scope,
                title=r.title,
                search_text=f"{r.title} {q_text} {r.answer}",
                answer=r.answer,
                dynamic_source=r.dynamic_source,
            )
        )
    hybrid_retriever.rebuild(entries)


async def handle_chat_query(
    db: AsyncSession,
    *,
    question: str,
    portal: str,  # candidate | staff
    ctx: Optional[CurrentUserContext] = None,
    use_ai_advanced: bool = False,
) -> dict[str, Any]:
    await ensure_retriever_loaded(db)

    majors_res = await db.execute(select(Major).where(Major.is_active == True))  # noqa: E712
    majors = majors_res.scalars().all()
    majors_catalog = [(m.code, m.name) for m in majors]
    major_by_code = {m.code: m for m in majors}

    entities = extract_entities(question, majors_catalog=majors_catalog)
    target_majors = list(dict.fromkeys(entities.major_codes + entities.major_names))

    # Candidate privacy guard: block asking about other people's profiles/CCCDs
    if portal == "candidate":
        other_person_hints = ["ban khac", "nguoi khac", "ho so cua ban", "tra ma ho so"]
        asks_other = (
            bool(entities.cccds)
            or any(h in entities.expanded_unaccent for h in other_person_hints)
        )
        if entities.profile_codes and ctx:
            own_res = await db.execute(
                select(AdmissionProfile.profile_code).where(AdmissionProfile.user_id == ctx.user.id)
            )
            own_codes = {row[0] for row in own_res.all() if row[0]}
            if any(pc not in own_codes for pc in entities.profile_codes):
                asks_other = True
        elif entities.profile_codes and not ctx:
            asks_other = True

        if asks_other:
            return {
                "intent": "privacy_blocked",
                "confidence": 0.99,
                "answer": "Vì quyền riêng tư, bạn chỉ có thể tra cứu hồ sơ của chính mình.",
                "needs_support": False,
                "reference_data": None,
            }

    intent, confidence = intent_classifier.predict(question)

    # Heuristic boosts for clear entity queries
    if target_majors and any(w in entities.expanded_unaccent for w in ["diem chuan", "chuan", "bao nhieu diem", "do khong"]):
        intent = "benchmark_lookup"
        confidence = max(confidence, 0.88)
    elif (target_majors or entities.combo_codes) and any(w in entities.expanded_unaccent for w in ["to hop", "khoi", "mon gi", "xet khoi"]):
        intent = "combo_lookup"
        confidence = max(confidence, 0.88)
    elif portal == "candidate" and any(w in entities.expanded_unaccent for w in ["ho so cua em", "ho so cua toi", "duyet chua", "trang thai ho so"]):
        intent = "my_status"
        confidence = max(confidence, 0.88)

    if portal == "candidate" and intent.startswith("staff_"):
        intent = "out_of_scope"
        confidence = 0.30

    if confidence < CONFIDENCE_ESCALATE_THRESHOLD:
        docs = hybrid_retriever.search(question, role_scope=portal, top_k=1)
        if docs and docs[0][1] >= 0.45:
            doc = docs[0][0]
            return {
                "intent": doc.intent,
                "confidence": round(docs[0][1], 3),
                "answer": doc.answer,
                "needs_support": False,
                "reference_data": None,
            }
        return {
            "intent": intent,
            "confidence": round(confidence, 3),
            "answer": "Mình chưa chắc chắn câu trả lời cho nội dung này. Bạn có muốn gửi câu hỏi tới cán bộ hỗ trợ tuyển sinh không?",
            "needs_support": True,
            "reference_data": None,
        }

    # Dynamic SQL Intents
    ref_data: Optional[dict[str, Any]] = None
    answer: Optional[str] = None

    if intent == "benchmark_lookup":
        if target_majors:
            lines = []
            items = []
            for mc in target_majors[:5]:
                m = major_by_code.get(mc)
                if m:
                    lines.append(f"- {m.name} ({m.code}): điểm chuẩn tham khảo {m.benchmark_ref:.2f}, tổ hợp: {', '.join(m.accepted_combinations)}")
                    items.append({"code": m.code, "name": m.name, "benchmark": m.benchmark_ref, "combos": m.accepted_combinations})
            answer = "Điểm chuẩn học bạ tham khảo năm 2026:\n" + "\n".join(lines)
            ref_data = {"majors": items}
        elif "thap nhat" in entities.expanded_unaccent:
            sorted_m = sorted(majors, key=lambda m: m.benchmark_ref)[:5]
            lines = [f"- {m.name} ({m.code}): {m.benchmark_ref:.2f}" for m in sorted_m]
            answer = "Top 5 ngành có điểm chuẩn tham khảo thấp nhất:\n" + "\n".join(lines)
            ref_data = {"majors": [{"code": m.code, "name": m.name, "benchmark": m.benchmark_ref} for m in sorted_m]}

    elif intent == "combo_lookup":
        combos_res = await db.execute(select(SubjectCombination))
        combos_map = {c.code: c for c in combos_res.scalars().all()}
        if target_majors:
            lines = []
            items = []
            for mc in target_majors[:4]:
                m = major_by_code.get(mc)
                if m:
                    combo_descs = [f"{cc} ({combos_map[cc].description})" if cc in combos_map else cc for cc in m.accepted_combinations]
                    lines.append(f"- Ngành {m.name} ({m.code}) xét tuyển các tổ hợp: {', '.join(combo_descs)}")
                    items.append({"code": m.code, "name": m.name, "combos": m.accepted_combinations})
            answer = "\n".join(lines)
            ref_data = {"majors": items}
        elif entities.combo_codes:
            lines = []
            items = []
            for cc in entities.combo_codes[:4]:
                c = combos_map.get(cc)
                if c:
                    matching = [m.name for m in majors if cc in (m.accepted_combinations or [])]
                    lines.append(f"- Tổ hợp {cc} gồm các môn: {c.description or ', '.join(c.subject_codes)}. Áp dụng cho {len(matching)} ngành (VD: {', '.join(matching[:4])}).")
                    items.append({"combo": cc, "subjects": c.subject_codes, "major_count": len(matching)})
            if lines:
                answer = "\n".join(lines)
                ref_data = {"combos": items}

    elif intent == "deadline":
        rnd_res = await db.execute(select(AdmissionRound).order_by(AdmissionRound.id.desc()))
        rnd = rnd_res.scalars().first()
        if rnd:
            answer = (
                f"Hiện tại đang mở {rnd.name} (trạng thái: {rnd.status}), "
                f"thời gian từ {rnd.start_at.strftime('%d/%m/%Y')} đến {rnd.end_at.strftime('%d/%m/%Y')}. "
                "Bạn lưu ý hoàn thành nộp hồ sơ trước thời hạn và đăng ký nguyện vọng trên Cổng Bộ GD&ĐT với mã trường MDA."
            )
            ref_data = {"round_code": rnd.code, "start_at": str(rnd.start_at), "end_at": str(rnd.end_at), "status": rnd.status}

    elif intent == "my_status" and portal == "candidate":
        if not ctx:
            answer = "Bạn vui lòng đăng nhập tài khoản thí sinh để mình tra cứu chính xác trạng thái hồ sơ của bạn nhé."
        else:
            prof_res = await db.execute(
                select(AdmissionProfile).where(AdmissionProfile.user_id == ctx.user.id).order_by(AdmissionProfile.id.desc())
            )
            prof = prof_res.scalars().first()
            if not prof:
                answer = "Bạn chưa tạo hồ sơ xét tuyển học bạ nào. Hãy vào mục 'Đăng ký xét tuyển' để bắt đầu."
            else:
                w_res = await db.execute(
                    select(ApplicationWish).where(ApplicationWish.profile_id == prof.id).order_by(ApplicationWish.priority_order)
                )
                wishes = w_res.scalars().all()
                wish_summary = ", ".join(
                    f"NV{w.priority_order}: {w.major_code} ({w.combo_code} - {w.total_score:.2f}đ)"
                    for w in wishes[:3]
                )
                note_part = f" Ghi chú cán bộ: {prof.reviewer_note}." if prof.reviewer_note else ""
                answer = (
                    f"Hồ sơ của bạn ({prof.profile_code or 'Bản nháp'}) đang ở trạng thái: {prof.status}.{note_part}"
                    + (f" Nguyện vọng: {wish_summary}." if wish_summary else "")
                )
                ref_data = {"profile_code": prof.profile_code, "status": prof.status}

    elif portal == "staff" and ctx and ctx.is_staff() and intent.startswith("staff_"):
        if intent == "staff_overview":
            total = (await db.execute(select(func.count(AdmissionProfile.id)))).scalar() or 0
            by_status_rows = (
                await db.execute(select(AdmissionProfile.status, func.count(AdmissionProfile.id)).group_by(AdmissionProfile.status))
            ).all()
            status_dict = {s: c for s, c in by_status_rows}
            alerts_red = (
                await db.execute(select(func.count(VerificationAlert.id)).where(VerificationAlert.severity == "RED", VerificationAlert.is_resolved == False))  # noqa: E712
            ).scalar() or 0
            answer = (
                f"Tổng số hồ sơ hiện có: {total}. "
                f"Chờ duyệt (SUBMITTED/REVIEWING): {status_dict.get('SUBMITTED', 0) + status_dict.get('REVIEWING', 0)}, "
                f"Đã duyệt: {status_dict.get('APPROVED', 0)}, Yêu cầu bổ sung: {status_dict.get('NEED_UPDATE', 0)}. "
                f"Số cảnh báo đỏ chưa xử lý: {alerts_red}."
            )
            ref_data = {"total": total, "by_status": status_dict, "red_alerts": alerts_red}

        elif intent == "staff_alerts":
            rows = (
                await db.execute(
                    select(VerificationAlert.code, VerificationAlert.severity, func.count(VerificationAlert.id))
                    .where(VerificationAlert.is_resolved == False)  # noqa: E712
                    .group_by(VerificationAlert.code, VerificationAlert.severity)
                )
            ).all()
            lines = [f"- {code} ({sev}): {cnt} cảnh báo" for code, sev, cnt in rows]
            answer = "Thống kê cảnh báo hiện hành:\n" + ("\n".join(lines) if lines else "Không có cảnh báo tồn đọng.")
            ref_data = {"alerts": [{"code": c, "severity": s, "count": n} for c, s, n in rows]}

        elif intent == "staff_major_stats":
            rows = (
                await db.execute(
                    select(ApplicationWish.major_code, func.count(ApplicationWish.id))
                    .where(ApplicationWish.priority_order == 1)
                    .group_by(ApplicationWish.major_code)
                    .order_by(func.count(ApplicationWish.id).desc())
                    .limit(5)
                )
            ).all()
            lines = [
                f"- {major_by_code[mc].name if mc in major_by_code else mc} ({mc}): {cnt} NV1"
                for mc, cnt in rows
            ]
            answer = "Top ngành theo số lượng NV1:\n" + ("\n".join(lines) if lines else "Chưa có dữ liệu nguyện vọng.")
            ref_data = {"top_nv1": [{"major_code": mc, "count": cnt} for mc, cnt in rows]}

        elif intent == "staff_lookup":
            prof = None
            if entities.profile_codes:
                res = await db.execute(select(AdmissionProfile).where(AdmissionProfile.profile_code == entities.profile_codes[0]))
                prof = res.scalar_one_or_none()
            if prof:
                answer = f"Hồ sơ {prof.profile_code} - Thí sinh: {prof.full_name} - Trạng thái: {prof.status} - Khu vực: {prof.priority_area}."
                ref_data = {"profile_code": prof.profile_code, "full_name": prof.full_name, "status": prof.status}
            else:
                answer = "Vui lòng cung cấp đúng mã hồ sơ (dạng MDA26-000123) để tra cứu nhanh."

        elif intent == "staff_draft_notice":
            answer = (
                "Mẫu thông báo gợi ý:\n"
                "Kính gửi thí sinh {{ho_ten}} (Mã hồ sơ: {{ma_ho_so}}),\n"
                "Ban tuyển sinh Trường Đại học Mỏ - Địa chất đề nghị bạn bổ sung thông tin hồ sơ vì lý do: {{ly_do}}. "
                "Vui lòng đăng nhập Cổng xét tuyển để cập nhật trước hạn quy định."
            )
            ref_data = {"template_variables": ["ho_ten", "ma_ho_so", "ly_do"]}

    # Fallback to hybrid retriever answer for static/guidance intents
    if not answer:
        docs = hybrid_retriever.search(question, role_scope=portal, top_k=1)
        if docs:
            answer = docs[0][0].answer
            ref_data = {"matched_doc": docs[0][0].title, "score": round(docs[0][1], 3)}
        else:
            res_doc = await db.execute(select(KnowledgeDoc).where(KnowledgeDoc.intent == intent).limit(1))
            kdoc = res_doc.scalar_one_or_none()
            answer = kdoc.answer if kdoc else "Xin lỗi, hiện chưa có thông tin hướng dẫn cho câu hỏi này."

    # Optional Staff AI Advanced Mode (no PII/images sent)
    if portal == "staff" and use_ai_advanced and ctx and ctx.is_staff():
        setting_res = await db.execute(select(SystemSetting).where(SystemSetting.key == "ai_advanced_enabled"))
        setting_row = setting_res.scalar_one_or_none()
        enabled = bool(setting_row and setting_row.value.get("enabled", False))
        if enabled:
            ai_text = await generate_staff_ai_text(question, f"{answer}\n{ref_data or ''}")
            if ai_text:
                answer = ai_text

    return {
        "intent": intent,
        "confidence": round(confidence, 3),
        "answer": answer,
        "needs_support": False,
        "reference_data": ref_data,
    }
