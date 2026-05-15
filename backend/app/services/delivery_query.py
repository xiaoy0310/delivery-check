"""发货单查询接口：提取单号、签名、查询、解析"""

import hashlib
import os
import re
import tempfile
import time

import requests

DELIVERY_API_URL = "http://ht.hbjmyd.cn/openapi/delivery/query"


def extract_delivery_no_from_filename(filename: str) -> str:
    """从文件名中提取发货单号（XFH/DM/XFI格式）"""
    m = re.search(r'(XFH\d+|DM\d+|XFI_?\d+)', filename, re.IGNORECASE)
    if m:
        no = m.group(1).upper().replace("_", "")
        if no.startswith("XFI"):
            no = "XFH" + no[3:]
        return no
    return ""


def generate_sign(account: str, secret: str, timestamp: str) -> str:
    """生成MD5签名"""
    sign_str = account + secret + timestamp
    return hashlib.md5(sign_str.encode("utf-8")).hexdigest()


def query_delivery(account: str, secret: str, delivery_no: str) -> dict:
    """查询发货单明细，返回接口数据"""
    timestamp = str(int(time.time()))
    sign = generate_sign(account, secret, timestamp)
    payload = {
        "account": account,
        "timestamp": timestamp,
        "sign": sign,
        "delivery_no": delivery_no,
    }
    headers = {"Content-Type": "application/json"}
    try:
        resp = requests.post(DELIVERY_API_URL, headers=headers, json=payload, timeout=15)
        resp.raise_for_status()
        result = resp.json()
        if result.get("code") == 200:
            return result.get("data", {})
        else:
            return {"error": result.get("msg", "查询失败")}
    except Exception as e:
        return {"error": str(e)}


def extract_api_items(data: dict) -> list[dict]:
    """从接口返回的data中提取明细项列表"""
    if "error" in data:
        return []

    records = data.get("data", [])
    if isinstance(records, dict):
        records = records.get("data", [])
    if not isinstance(records, list):
        return []

    result = []
    for record in records:
        detail_list = record.get("_widget_1571385942668", [])
        if not isinstance(detail_list, list):
            continue
        for item in detail_list:
            qty = item.get("_widget_1571385943711", 0)
            if qty is None:
                qty = 0
            try:
                qty = int(float(str(qty)))
            except (ValueError, TypeError):
                qty = 0
            result.append({
                "品号": str(item.get("_widget_1571385942680", "")).strip(),
                "品名": str(item.get("_widget_1571628911153", "")).strip(),
                "数量": int(qty),
                "顾客图号": str(item.get("_widget_1571628911216", "")).strip(),
                "图号": str(item.get("_widget_1571385943873", "")).strip(),
            })
    return result


def extract_pdf_url(data: dict) -> str:
    """从接口返回的data中提取PDF下载地址
    遍历record的所有字段，查找包含URL的值（优先匹配含'pdf'的链接）
    支持字段值为：字符串URL、附件对象数组 [{"name":"xx.pdf","url":"https://..."}]
    """
    if "error" in data:
        return ""

    records = data.get("data", [])
    if isinstance(records, dict):
        records = records.get("data", [])
    if not isinstance(records, list):
        return ""

    for record in records:
        # 调试：打印所有字段的键名和值类型
        print(f"  [调试] record 字段列表:", flush=True)
        for key, value in record.items():
            vtype = type(value).__name__
            if isinstance(value, str) and len(value) > 100:
                vpreview = f"str(len={len(value)}) = {value[:80]}..."
            elif isinstance(value, list):
                vpreview = f"list(len={len(value)})"
                if value and isinstance(value[0], dict):
                    vpreview += f" first_keys={list(value[0].keys())[:5]}"
            elif isinstance(value, dict):
                vpreview = f"dict(keys={list(value.keys())[:5]})"
            else:
                vpreview = repr(value)
            print(f"    {key}: {vtype} = {vpreview}", flush=True)

        # 第一轮：优先匹配明确的PDF链接（字符串值）
        for key, value in record.items():
            if isinstance(value, str):
                value_lower = value.lower().strip()
                if value_lower.startswith("http") and ".pdf" in value_lower:
                    print(f"  [调试] 找到PDF URL(字符串): {key} = {value[:80]}", flush=True)
                    return value
            # 附件对象数组: [{"name":"xx.pdf","url":"https://..."}]
            elif isinstance(value, list):
                for item in value:
                    if isinstance(item, dict):
                        url = item.get("url", "")
                        name = item.get("name", "")
                        mime = item.get("mime", "")
                        if url and (".pdf" in url.lower() or ".pdf" in name.lower() or "pdf" in mime.lower()):
                            print(f"  [调试] 找到PDF URL(附件): {key} url={url[:80]}", flush=True)
                            return url

        # 第二轮：附件类字段名，返回任意HTTP URL（不限.pdf）
        for key, value in record.items():
            if isinstance(value, str):
                value_lower = value.lower().strip()
                if value_lower.startswith("http") and any(
                    kw in key.lower() for kw in ("url", "file", "attachment", "附件", "pdf")
                ):
                    print(f"  [调试] 找到附件URL(字段名匹配): {key} = {value[:80]}", flush=True)
                    return value
            elif isinstance(value, list):
                for item in value:
                    if isinstance(item, dict):
                        url = item.get("url", "")
                        if url and url.lower().startswith("http"):
                            print(f"  [调试] 找到附件URL(列表): {key} url={url[:80]}", flush=True)
                            return url

        # 第三轮：宽松匹配 - 任何看起来像文件URL的字符串
        for key, value in record.items():
            if isinstance(value, str):
                value_lower = value.lower().strip()
                if value_lower.startswith("http") and any(
                    ext in value_lower for ext in (".pdf", ".jpg", ".jpeg", ".png", ".doc", ".xls")
                ):
                    print(f"  [调试] 找到文件URL(宽松): {key} = {value[:80]}", flush=True)
                    return value
    return ""


def download_pdf(url: str) -> str:
    """下载PDF到临时文件，返回文件路径"""
    resp = requests.get(url, timeout=60)
    resp.raise_for_status()
    fd, path = tempfile.mkstemp(suffix=".pdf")
    with os.fdopen(fd, "wb") as f:
        f.write(resp.content)
    return path
