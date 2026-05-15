"""多策略匹配对比：合并同品号、精确/模糊/全字段匹配、附件过滤"""

EXCLUDE_KEYWORDS = ["附件", "螺栓", "螺丝", "螺母", "垫圈"]


def is_attachment_name(name: str) -> bool:
    """判断品名是否属于附件类"""
    return any(kw in name for kw in EXCLUDE_KEYWORDS)


def merge_items(items: list[dict]) -> list[dict]:
    """合并相同明细项，数量求和。合并key由品号+图号+顾客图号组成"""
    merged = {}
    order = []
    for item in items:
        pn = item.get("品号", "").strip()
        if not pn:
            continue
        draw = item.get("图号", "").strip() if "图号" in item else ""
        cust_draw = item.get("顾客图号", "").strip() if "顾客图号" in item else ""
        merge_key = f"{pn}|{draw}|{cust_draw}"
        if merge_key in merged:
            merged[merge_key]["数量"] += item.get("数量", 0)
        else:
            merged[merge_key] = {
                "品号": pn,
                "品名": item.get("品名", ""),
                "数量": item.get("数量", 0),
            }
            if draw:
                merged[merge_key]["图号"] = draw
            if cust_draw:
                merged[merge_key]["顾客图号"] = cust_draw
            order.append(merge_key)
    return [merged[k] for k in order]


def normalize_part_no(s: str) -> str:
    """标准化品号：大写、去空格、首字符O→0"""
    s = s.upper().replace(" ", "").strip()
    if s and s[0] == "O":
        s = "0" + s[1:]
    return s


def _yv_variants(s: str) -> set[str]:
    """生成V/Y互换变体"""
    s = s.upper().replace(" ", "")
    variants = {s}
    if "V" in s:
        variants.add(s.replace("V", "Y"))
    if "Y" in s:
        variants.add(s.replace("Y", "V"))
    return variants


def compare_items(ai_items: list[dict], api_items: list[dict]) -> list[dict]:
    """对比AI识别与接口返回的明细项"""
    MATCH_FIELDS = ["品号", "图号", "顾客图号"]

    # AI items
    ai_map = {}
    for item in ai_items:
        pn = item.get("品号", "").strip()
        if pn:
            ai_map[pn] = {"品名": item.get("品名", ""), "数量": item.get("数量", 0)}

    # API items
    api_data = {}
    for i, item in enumerate(api_items):
        key = f"api_{i}"
        api_data[key] = {
            "品号": item.get("品号", "").strip(),
            "品名": item.get("品名", ""),
            "数量": item.get("数量", 0),
            "图号": item.get("图号", "").strip() if "图号" in item else "",
            "顾客图号": item.get("顾客图号", "").strip() if "顾客图号" in item else "",
        }

    ai_matched = set()
    api_matched = set()
    results = []

    def _add_result(ai_pn, ai_info, api_key):
        api_info = api_data[api_key]
        diff = api_info["数量"] - ai_info["数量"]
        display_pn = api_info.get("图号", "").strip() or api_info.get("品号", "").strip()
        status = "一致" if diff == 0 else f"已匹配但数量不一致(OCR:{ai_info['数量']}, 接口:{api_info['数量']})"
        results.append({
            "品号": display_pn, "AI识别品名": ai_info["品名"], "接口品名": api_info["品名"],
            "AI数量": ai_info["数量"], "接口数量": api_info["数量"],
            "差异": diff, "匹配状态": status,
        })

    PRIORITY_FIELDS = ["顾客图号", "图号", "品号"]

    for ai_pn, ai_info in ai_map.items():
        ai_norm = normalize_part_no(ai_pn)
        ai_yv = _yv_variants(ai_pn)
        matched_key = None

        # 精确匹配
        for field in PRIORITY_FIELDS:
            for api_key, api_info in api_data.items():
                if api_key in api_matched:
                    continue
                val = api_info.get(field, "").strip()
                if not val:
                    continue
                if ai_norm == normalize_part_no(val):
                    matched_key = api_key
                    break
            if matched_key:
                break

        # 模糊匹配
        if not matched_key:
            for field in PRIORITY_FIELDS:
                for api_key, api_info in api_data.items():
                    if api_key in api_matched:
                        continue
                    val = api_info.get(field, "").strip()
                    if not val:
                        continue
                    val_norm = normalize_part_no(val)
                    val_yv = _yv_variants(val)
                    if ai_yv & val_yv:
                        matched_key = api_key
                        break
                    if len(ai_norm) >= 5 and (ai_norm in val_norm or val_norm in ai_norm):
                        matched_key = api_key
                        break
                if matched_key:
                    break

        # 全字段兜底
        if not matched_key:
            for api_key, api_info in api_data.items():
                if api_key in api_matched:
                    continue
                for field, val in api_info.items():
                    if field == "数量" or not val or not isinstance(val, str):
                        continue
                    val = val.strip()
                    if not val:
                        continue
                    val_norm = normalize_part_no(val)
                    if ai_norm == val_norm:
                        matched_key = api_key
                        break
                    val_yv = _yv_variants(val)
                    if ai_yv & val_yv:
                        matched_key = api_key
                        break
                    if len(ai_norm) >= 5 and (ai_norm in val_norm or val_norm in ai_norm):
                        matched_key = api_key
                        break
                if matched_key:
                    break

        if matched_key:
            ai_matched.add(ai_pn)
            api_matched.add(matched_key)
            _add_result(ai_pn, ai_info, matched_key)

    # 未匹配的AI项
    for ai_pn, ai_info in ai_map.items():
        if ai_pn not in ai_matched:
            results.append({
                "品号": ai_pn, "AI识别品名": ai_info["品名"], "接口品名": None,
                "AI数量": ai_info["数量"], "接口数量": 0,
                "差异": -ai_info["数量"], "匹配状态": "请核对图片识别是否有偏差",
            })

    # 未匹配的API项
    for api_key, api_info in api_data.items():
        if api_key not in api_matched:
            results.append({
                "品号": api_info["品号"], "AI识别品名": None, "接口品名": api_info["品名"],
                "AI数量": 0, "接口数量": api_info["数量"],
                "差异": api_info["数量"], "匹配状态": "简道云数据，待核对",
            })

    return results


def filter_attachment_rows(results: list[dict]) -> list[dict]:
    """过滤未匹配的附件类行（已匹配的保留）"""
    filtered = []
    for row in results:
        status = row.get("匹配状态", "")
        name = row.get("接口品名") or row.get("AI识别品名") or ""
        # 仅过滤未匹配且品名含附件关键词的行
        if "请核对" in status and is_attachment_name(name):
            continue
        filtered.append(row)
    return filtered
