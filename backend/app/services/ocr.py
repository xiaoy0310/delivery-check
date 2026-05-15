"""GLM视觉模型OCR识别"""

import json
import re
import time
from collections import Counter
from datetime import date, datetime

import requests

GLM_API_URL = "https://open.bigmodel.cn/api/paas/v4/chat/completions"

RECOGNITION_PROMPT_FULL = """请仔细识别这张发货单/回单图片，提取以下信息并严格按照 JSON 格式返回：
{
  "承运单位": "承运单位名称",
  "单据号": "单据编号",
  "明细项": [
    {"品号": "品号编码", "品名": "品名", "数量": 数量},
    ...
  ]
}
注意事项：
1. 数量为纯数字（整数）
2. 品名必须与图片中完全一致
3. 只返回 JSON 数据，不要添加任何其他文字说明
4. 如果有多个明细项，请全部列出
5. 单据号请填写发货单号（通常以XFH开头的编号），不是ASN号或调度单号
6. 品号中的数字0和字母O要严格区分：如果品号以数字开头则第一个字符应为0而非O；字母Y和V也要严格区分，不要混淆
7. 品号请完整抄录，不要截断或省略任何字符
8. 【重要】品号字段的取值规则：表格中可能用"品号"、"物料代码"、"物料号"、"图号"、"编号"等不同列名，请优先按以下顺序查找对应列：
   - 如果存在"物料代码"或"物料号"列，取该列的值
   - 如果不存在，则取"图号"列的值
   - 如果都不存在，取"品号"或"编号"列的值
   请仔细观察表头，准确识别对应的列
9. 【极重要】必须逐行仔细读取每一行的品号！不同行的品号通常是不同的，严禁将某一行的品号复制到其他行。请对每一行独立地、仔细地重新读取品号列的值，确保每行品号与图片中该行实际显示的内容完全一致。
10. 【重要】如果表格中存在"附件"分区或"附件"类别的行（通常在主品之后，标注为"附件"或归类为附件区），请跳过这些行，不要提取。附件类包括但不限于螺丝、螺栓、螺母、垫圈、油箱盖等辅助配件。只提取主品（正式发货的零部件）。"""

RECOGNITION_PROMPT_CONT = """这是发货单/回单的续页，请提取本页的明细项信息并严格按照 JSON 格式返回：
{
  "明细项": [
    {"品号": "品号编码", "品名": "品名", "数量": 数量},
    ...
  ]
}
注意事项：
1. 数量为纯数字（整数）
2. 品号和品名必须与图片中完全一致
3. 只返回 JSON 数据，不要添加任何其他文字说明
4. 跳过"附件"分区或类别的行（螺丝、螺栓、螺母、垫圈、油箱盖等辅助配件），只提取主品"""


def parse_json_response(text: str) -> dict:
    """解析模型返回的JSON（处理markdown代码块、尾逗号等）"""
    text = re.sub(r"```json\s*", "", text)
    text = re.sub(r"```\s*", "", text)
    text = text.strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{[\s\S]*\}", text)
    if not match:
        raise ValueError(f"无法解析模型返回的JSON: {text[:200]}")

    json_str = match.group()
    json_str = re.sub(r',\s*([}\]])', r'\1', json_str)

    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        pass

    # 正则逐项提取
    try:
        result = {"明细项": []}
        carrier_m = re.search(r'"承运单位"\s*:\s*"([^"]*)"', json_str)
        if carrier_m:
            result["承运单位"] = carrier_m.group(1)
        docno_m = re.search(r'"单据号"\s*:\s*"([^"]*)"', json_str)
        if docno_m:
            result["单据号"] = docno_m.group(1)
        for m in re.finditer(
            r'\{"品号"\s*:\s*"([^"]*)"\s*,\s*"品名"\s*:\s*"([^"]*)"\s*,\s*"数量"\s*:\s*(\d+)\s*\}',
            json_str,
        ):
            result["明细项"].append({"品号": m.group(1), "品名": m.group(2), "数量": int(m.group(3))})
        if result.get("承运单位") or result["明细项"]:
            return result
    except Exception:
        pass

    raise ValueError(f"无法解析模型返回的JSON: {text[:200]}")


def _has_repetition(items: list[dict]) -> bool:
    """检测品号复制效应"""
    if len(items) < 4:
        return False
    pn_list = [it.get("品号", "").strip() for it in items if it.get("品号")]
    if not pn_list:
        return False
    most_common_count = Counter(pn_list).most_common(1)[0][1]
    return most_common_count > len(pn_list) * 0.5


def check_api_key_expired():
    """检查API Key是否已过期，过期则抛出异常"""
    from app.database import SessionLocal, Setting
    db = SessionLocal()
    try:
        setting = db.query(Setting).filter(Setting.key == "api_key_expires_at").first()
        if not setting or not setting.value.strip():
            return  # 未设置过期时间，不过期
        expires_at = datetime.strptime(setting.value.strip(), "%Y-%m-%d").date()
        if date.today() > expires_at:
            raise ValueError(f"API Key已于{expires_at}过期，请联系管理员更新密钥")
    finally:
        db.close()


def call_glm_api(api_key: str, image_base64: str, prompt: str, max_retries: int = 3) -> dict:
    """调用GLM视觉模型识别单张图片"""
    content = [
        {"type": "image_url", "image_url": {"url": image_base64}},
        {"type": "text", "text": prompt},
    ]
    payload = {
        "model": "GLM-4.6V-FlashX",
        "messages": [{"role": "user", "content": content}],
        "max_tokens": 8192,
        "temperature": 0.1,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    for attempt in range(1, max_retries + 1):
        response = requests.post(GLM_API_URL, headers=headers, json=payload, timeout=120)
        if response.status_code != 200:
            raise ValueError(f"API返回错误 {response.status_code}: {response.text[:300]}")
        result = response.json()
        text = result["choices"][0]["message"]["content"].strip()
        if text:
            return parse_json_response(text)
        if attempt < max_retries:
            time.sleep(2)
    raise ValueError(f"模型连续{max_retries}次返回空内容")


def recognize_with_glm(api_key: str, image_base64_list: list[str]) -> dict:
    """识别PDF/图片各页，合并结果返回"""
    check_api_key_expired()
    max_retries = 3

    def _recognize_page(image_b64, prompt, label=""):
        last_result = None
        last_error = None
        for attempt in range(1, max_retries + 1):
            try:
                result = call_glm_api(api_key, image_b64, prompt)
                items = result.get("明细项", [])
                if not items:
                    last_result = result
                    continue
                if _has_repetition(items):
                    last_result = result
                    continue
                return result
            except Exception as e:
                last_error = e
                time.sleep(2)
        if last_result:
            return last_result
        if last_error:
            raise last_error
        return {"明细项": []}

    if len(image_base64_list) == 1:
        return _recognize_page(image_base64_list[0], RECOGNITION_PROMPT_FULL, "第1页")

    first_result = _recognize_page(image_base64_list[0], RECOGNITION_PROMPT_FULL, "第1页")
    all_items = first_result.get("明细项", [])

    for i, b64 in enumerate(image_base64_list[1:], 2):
        page_result = _recognize_page(b64, RECOGNITION_PROMPT_CONT, f"第{i}页")
        all_items.extend(page_result.get("明细项", []))

    first_result["明细项"] = all_items
    return first_result
