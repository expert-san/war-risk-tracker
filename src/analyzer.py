from typing import Dict, List, Any, Tuple


def calculate_market_scores(market_records: List[Dict[str, Any]]) -> Tuple[float, float, List[str]]:
    """
    확장된 금융/원자재/환율/글로벌 방산주 데이터를 기반으로
    1) 금융·에너지 시장 점수 (15% 가중치)
    2) 방위산업 및 군수생산 점수 (10% 가중치)
    를 0~100점 척도로 계산하고, 감지된 이상 징후를 반환합니다.
    """
    market_score = 25.0   # 기본 기준점
    defense_score = 25.0  # 기본 기준점
    triggers: List[str] = []

    oil_changes: List[float] = []
    agri_changes: List[float] = []
    defense_us_individual: List[float] = []
    defense_ita_change: float = None
    defense_eu_changes: List[float] = []
    defense_jp_changes: List[float] = []
    defense_kr_changes: List[float] = []
    safe_fx_drops: List[float] = []
    sp500_change = 0.0
    kospi_change = 0.0
    nikkei_change = 0.0

    for m in market_records:
        cat = m.get("category", "")
        symbol = m.get("symbol", "")
        name = m.get("name", "")
        c7 = m.get("change_7d", 0.0) or 0.0
        price = m.get("price", 0.0) or 0.0

        if cat == "oil":
            oil_changes.append(c7)
        elif cat == "energy":  # 천연가스 등
            if c7 >= 10.0:
                market_score += 12.0
                triggers.append(f"천연가스({name}) 7일간 급등 ({c7:+.1f}%)")
            elif c7 >= 5.0:
                market_score += 6.0
        elif cat == "agriculture":  # 전시 식량안보(밀, 옥수수)
            agri_changes.append(c7)
        elif cat == "shipping":  # 글로벌 해운 운임
            if c7 >= 12.0:
                market_score += 8.0
                triggers.append(f"글로벌 해운 운임({name}) 7일간 급등 ({c7:+.1f}%)")
            elif c7 >= 6.0:
                market_score += 4.0
        elif cat == "semiconductor":  # TSMC (대만해협 리스크 선행)
            if c7 <= -7.0:
                market_score += 6.0
                triggers.append(f"TSMC(대만해협 리스크 선행) 7일간 급락 ({c7:+.1f}%)")
        elif cat == "gold":
            if c7 >= 4.0:
                market_score += 10.0
                triggers.append(f"안전자산(금) 7일간 매수세 증가 ({c7:+.1f}%)")
            elif c7 >= 2.0:
                market_score += 5.0
        elif cat == "volatility":  # VIX
            if price >= 25.0:
                market_score += 22.0
                triggers.append(f"공포지수(VIX) 위험 수준 급등 ({price:.1f})")
            elif price >= 20.0:
                market_score += 12.0
                triggers.append(f"공포지수(VIX) 경계선 돌파 ({price:.1f})")
        elif cat == "credit":  # 하이일드 채권 ETF (신용 불안)
            if c7 <= -3.0:
                market_score += 12.0
                triggers.append(f"하이일드 채권(HYG) 급락·신용 불안 확대 ({c7:+.1f}%)")
            elif c7 <= -1.5:
                market_score += 6.0
        elif cat == "fx" and symbol == "DX-Y.NYB":  # 달러 인덱스 (안전자산 달러 쏠림)
            if c7 >= 2.0:
                market_score += 8.0
                triggers.append(f"달러인덱스(DXY) 7일간 급등 ({price:.1f}, {c7:+.1f}%)")
            elif c7 >= 1.0:
                market_score += 4.0
        elif cat == "fx" and symbol == "EURUSD=X":  # 유로화 급락 (유럽 위기 신호)
            if c7 <= -2.5:
                market_score += 6.0
                triggers.append(f"유로/달러 급락(유럽 리스크 확대, {c7:+.1f}%)")
        elif cat == "fx_kr":  # 원/달러 환율
            if c7 >= 2.5:
                market_score += 10.0
                triggers.append(f"원/달러 환율 7일간 급등 ({price:,.1f}원, {c7:+.1f}%)")
            elif c7 >= 1.2:
                market_score += 5.0
        elif cat == "fx_tw":  # 대만 달러 환율 (상승 = 대만해협 자본 이탈)
            if c7 >= 1.8:
                market_score += 10.0
                triggers.append(f"대만 달러(TWD) 약세 급등·자본 이탈 ({price:.2f}, {c7:+.1f}%)")
            elif c7 >= 1.0:
                market_score += 5.0
        elif cat == "fx_safe":  # 엔화·스위스프랑 (USD/JPY, USD/CHF 하락 = 안전자산 강세)
            if c7 <= -1.8:
                safe_fx_drops.append(c7)
        elif cat == "bonds":  # 미 국채 10년물 금리 (전쟁 위기 시 안전자산 선호로 금리 급락)
            if c7 <= -6.0:
                market_score += 8.0
                triggers.append(f"미 국채 10년물 금리 급락(안전자산 채권 쏠림, {c7:+.1f}%)")
        elif cat in ("defense", "defense_us"):
            if symbol == "ITA":
                defense_ita_change = c7
            else:
                defense_us_individual.append(c7)
        elif cat == "defense_eu":
            defense_eu_changes.append(c7)
        elif cat == "defense_jp":
            defense_jp_changes.append(c7)
        elif cat == "defense_kr":
            defense_kr_changes.append(c7)
        elif cat == "benchmark":
            sp500_change = c7
        elif cat == "benchmark_kr":
            kospi_change = c7
        elif cat == "benchmark_jp":
            nikkei_change = c7

    # 안전자산 통화(JPY/CHF) 강세 반영
    if safe_fx_drops:
        market_score += min(10.0, len(safe_fx_drops) * 5.0)
        triggers.append(f"안전자산 통화(엔화/스위스프랑) 급강세 ({len(safe_fx_drops)}종)")

    # 유가(WTI & 브렌트유 평균) 평가
    if oil_changes:
        avg_oil_7d = sum(oil_changes) / len(oil_changes)
        if avg_oil_7d >= 7.0:
            market_score += 18.0
            triggers.append(f"국제유가(WTI/브렌트 평균) 7일간 급등 ({avg_oil_7d:+.1f}%)")
        elif avg_oil_7d >= 3.0:
            market_score += 9.0

    # 곡물(밀·옥수수 평균) 평가
    if agri_changes:
        avg_agri_7d = sum(agri_changes) / len(agri_changes)
        if avg_agri_7d >= 8.0:
            market_score += 10.0
            triggers.append(f"식량·곡물(밀/옥수수) 7일간 급등 ({avg_agri_7d:+.1f}%)")
        elif avg_agri_7d >= 4.0:
            market_score += 4.0

    # 미국·유럽 방산주 상대 강도 (중복 해소: ITA ETF 우선, 없으면 개별 4종 평균)
    west_defense: List[float] = []
    if defense_ita_change is not None:
        west_defense.append(defense_ita_change)
    elif defense_us_individual:
        west_defense.append(sum(defense_us_individual) / len(defense_us_individual))
    if defense_eu_changes:
        west_defense.append(sum(defense_eu_changes) / len(defense_eu_changes))

    if west_defense:
        avg_west_def = sum(west_defense) / len(west_defense)
        rel_global = avg_west_def - sp500_change
        if rel_global >= 5.0:
            defense_score += 24.0
            triggers.append(f"글로벌 방산주(미/유럽) 시장 대비 초과 상승 ({rel_global:+.1f}%p)")
        elif rel_global >= 2.0:
            defense_score += 14.0
            triggers.append(f"글로벌 방산주 섹터 상대 강세 ({rel_global:+.1f}%p)")
        elif rel_global <= -3.0:
            defense_score -= 8.0

    # 일본 방산주 상대 강도 (니케이225 대비)
    if defense_jp_changes:
        rel_jp = (sum(defense_jp_changes) / len(defense_jp_changes)) - nikkei_change
        if rel_jp >= 5.0:
            defense_score += 12.0
            triggers.append(f"일본 방산주(미쓰비시중공업) Nikkei 대비 강세 ({rel_jp:+.1f}%p)")

    # 한국 방산주 상대 강도 (수출/수주 노이즈 감안해 가산 폭 축소)
    if defense_kr_changes:
        avg_kr_def = sum(defense_kr_changes) / len(defense_kr_changes)
        rel_kr = avg_kr_def - kospi_change
        if rel_kr >= 7.0:
            defense_score += 12.0
            triggers.append(f"국내 K-방산주 KOSPI 대비 급등 ({rel_kr:+.1f}%p)")
        elif rel_kr >= 3.5:
            defense_score += 6.0
        elif rel_kr <= -4.0:
            defense_score -= 5.0

    return min(100.0, max(0.0, market_score)), min(100.0, max(0.0, defense_score)), triggers


def evaluate_wwri(
    target_date: str,
    market_records: List[Dict[str, Any]],
    news_records: List[Dict[str, Any]],
    conflict_records: List[Dict[str, Any]],
    military_events: List[Dict[str, Any]] = None,
    geopolitical_records: List[Dict[str, Any]] = None,
    threat_signals: List[Dict[str, Any]] = None,
    prev_7d_score: float = None,
    prev_30d_score: float = None,
    prev_level: str = None
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """
    기획서의 5대 핵심 축을 가중 합산하여 세계 전쟁 위험 종합지수(WWRI)를 계산합니다.
    1. 실제 무력충돌 및 확전 (30%)
    2. 군사적 동원 및 배치 (25%)
    3. 지정학적 위험지수 (20%)
    4. 금융·에너지 시장 (15%)
    5. 방위산업 및 군수생산 (10%)
    """
    # 1) 금융·에너지 및 방산 점수 계산
    market_score, defense_score, market_triggers = calculate_market_scores(market_records)
    triggers = list(market_triggers)

    # 2) 실제 무력충돌 및 확전 점수 (30%) - 6대 핫스팟 기반 (가산 상한 적용)
    conflict_score = 20.0
    severe_regions = []
    high_regions = []
    if conflict_records:
        for c in conflict_records:
            lvl = c.get("conflict_level")
            reg = c.get("region")
            if lvl == "심각":
                conflict_score += 12.0
                severe_regions.append(reg)
            elif lvl == "높음":
                conflict_score += 6.0
                high_regions.append(reg)
            elif lvl == "보통":
                conflict_score += 2.0

    if severe_regions:
        triggers.append(f"무력충돌 심각 지역 감지: {', '.join(severe_regions)}")
    elif len(high_regions) >= 2:
        triggers.append(f"복수 분쟁 지역 긴장 고조: {', '.join(high_regions)}")

    # 3) 군사적 동원 및 배치 점수 (25%) - 추출된 military_events 기반 (유형별 상한 적용)
    military_score = 18.0
    severe_mil_count = 0
    important_mil_bonus = 0.0
    normal_mil_bonus = 0.0
    evac_bonus_applied = False
    emergency_detected = False

    if military_events:
        for ev in military_events:
            sev = ev.get("severity", "보통")
            etype = ev.get("event_type", "")
            reg = ev.get("region", "")
            desc = ev.get("description", "")

            if etype == "evacuation":
                # 동일 사건 다수 보도 시 중복 폭증 방지: 점수 가산은 1회 상한 적용
                if not evac_bonus_applied:
                    military_score += 35.0
                    conflict_score += 20.0
                    evac_bonus_applied = True
                severe_mil_count += 1
                if reg == "한반도":
                    emergency_detected = True
                    triggers.insert(0, f"🚨 [긴급] 한반도 주한미군 가족/비전투원 철수(NEO) 징후 감지: {desc[:80]}")
                else:
                    triggers.insert(0, f"⚠️ [{reg}] 자국민/비전투원 철수 징후 감지: {desc[:80]}")
                continue

            if sev == "심각":
                severe_mil_count += 1
                if severe_mil_count <= 3:
                    military_score += 8.0
            elif sev == "중요":
                if important_mil_bonus < 16.0:
                    military_score += 4.0
                    important_mil_bonus += 4.0
            else:
                if normal_mil_bonus < 6.0:
                    military_score += 1.5
                    normal_mil_bonus += 1.5

            if etype == "mobilization":
                military_score += 8.0

        if severe_mil_count >= 2:
            triggers.append(f"심각 수준의 군사 행동/배치 {severe_mil_count}건 감지")

    # 4) 지정학적 위험지수 점수 (20%) - 동적 GPR 지표 기반 (완만한 스케일링)
    geopolitical_score = 30.0
    if geopolitical_records:
        for g in geopolitical_records:
            if g.get("indicator_name") == "GPR_Daily":
                gpr_val = g.get("value", 100.0)
                # GPR 100(평균) -> 30점, GPR 150 -> 65점, GPR 200 -> 100점
                geopolitical_score = 30.0 + max(-15.0, (gpr_val - 100.0) * 0.7)
                if gpr_val >= 140.0:
                    triggers.append(f"지정학 위험지수(GPR) 급등 ({gpr_val:.1f})")

    # 4-1) 4대 특수 위협 신호 반영 (사이버전·인프라, 핵·화생방, 해상봉쇄, 외교단절/제재)
    if threat_signals:
        type_counts: Dict[str, int] = {}
        severe_types: set = set()
        for s in threat_signals:
            st = s.get("signal_type", "")
            type_counts[st] = type_counts.get(st, 0) + 1
            if s.get("severity") == "심각":
                severe_types.add(st)

        type_labels = {
            "cyber_warfare": "사이버전·인프라",
            "nuclear_cbrn": "핵·화생방",
            "maritime_chokepoint": "해상요충지 봉쇄",
            "diplomatic_sanctions": "외교단절·제재",
            "airspace_closure": "영공 폐쇄·NOTAM",
            "travel_advisory": "공식 여행경보"
        }

        special_geo_bonus = 0.0
        for st, cnt in type_counts.items():
            # 유형별 과도한 중복 가산 방지 (유형당 최대 +6점, 총 최대 +18점)
            pts = min(6.0, cnt * 2.0 + (2.0 if st in severe_types else 0.0))
            special_geo_bonus += pts
            if st in severe_types and cnt >= 1:
                triggers.append(f"특수 위협 [{type_labels.get(st, st)}] 심각 신호 감지 ({cnt}건)")

        geopolitical_score += min(18.0, special_geo_bonus)

    # 5) 뉴스 내 긴급 키워드 감지 (강대국 직접 교전 / 핵 위협 - 부정문 제외)
    neg_kws = ["no ", "not ", "deny", "denies", "denied", "fake", "hoax", "unlikely", "계획 없", "사실무근", "부인", "가짜"]
    for n in news_records:
        t = (n.get("title", "") + " " + n.get("summary", "")).lower()
        if any(nk in t for nk in neg_kws):
            continue
        if any(kw in t for kw in ["world war", "direct confrontation", "nuclear strike", "핵 타격", "강대국 직접 교전"]):
            emergency_detected = True
            triggers.insert(0, "⚠️ 강대국 간 직접 교전 또는 핵 위험 관련 긴급 보도 감지")
            military_score += 30.0
            conflict_score += 25.0
            break

    # 각 세부 영역 0~100점 범위 제한
    conflict_score = min(100.0, max(0.0, conflict_score))
    military_score = min(100.0, max(0.0, military_score))
    geopolitical_score = min(100.0, max(0.0, geopolitical_score))

    # 5대 지표 가중 합산
    wwri = (
        (conflict_score * 0.30) +
        (military_score * 0.25) +
        (geopolitical_score * 0.20) +
        (market_score * 0.15) +
        (defense_score * 0.10)
    )
    wwri = round(min(100.0, max(0.0, wwri)), 1)

    # 위험 수준 구분
    if wwri >= 80.0:
        level = "심각"
    elif wwri >= 60.0:
        level = "경계"
    elif wwri >= 40.0:
        level = "주의"
    elif wwri >= 20.0:
        level = "관심"
    else:
        level = "안정"

    # 변화량 계산
    score_change_7d = round(wwri - prev_7d_score, 1) if prev_7d_score is not None else 0.0
    score_change_30d = round(wwri - prev_30d_score, 1) if prev_30d_score is not None else 0.0

    # 경고(Alert) 수준 판단 (경고 피로도 개선: 상태 상승 · 급등 · 복합 고위험 중심)
    level_rank = {"안정": 0, "관심": 1, "주의": 2, "경계": 3, "심각": 4}
    level_escalated = (
        prev_level is not None and level_rank.get(level, 0) > level_rank.get(prev_level, 0)
    )

    alerts = []
    if emergency_detected:
        alert_level = "긴급"
    elif wwri >= 60.0 or score_change_7d >= 15.0:
        alert_level = "경계"
    elif (
        (level_escalated and level in ("주의", "경계", "심각"))
        or score_change_7d >= 7.0
        or (wwri >= 45.0 and len(triggers) >= 3)
    ):
        alert_level = "주의"
    elif score_change_7d >= 4.0 or level_escalated or wwri >= 45.0:
        alert_level = "관심"
    else:
        alert_level = "일반"

    if alert_level != "일반":
        alerts.append({
            "date": target_date,
            "alert_level": alert_level,
            "title": f"WWRI [{alert_level}] 단계 진입 ({wwri}점)",
            "description": f"7일 전 대비 변화: {score_change_7d:+.1f}점 / 감지된 요인: {len(triggers)}건",
            "triggers": "\n".join(triggers) if triggers else "지표 정례 점검"
        })

    score_result = {
        "date": target_date,
        "wwri_score": wwri,
        "conflict_score": round(conflict_score, 1),
        "military_score": round(military_score, 1),
        "geopolitical_score": round(geopolitical_score, 1),
        "market_score": round(market_score, 1),
        "defense_score": round(defense_score, 1),
        "score_change_7d": score_change_7d,
        "score_change_30d": score_change_30d,
        "risk_level": level,
        "summary": f"종합 지수 {wwri}점 ({level} 단계). 주요 감지: {triggers[0] if triggers else '특이 사항 없음'}"
    }

    return score_result, alerts
