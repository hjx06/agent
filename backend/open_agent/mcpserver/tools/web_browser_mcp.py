"""
网页浏览器插件（基于 jina_reader 抓取网页并转为 Markdown）
"""
import requests
from typing import Dict

JINA_READER_API = "http://jina-reader-api-url/parse"  # TODO: 替换为实际地址

def fetch_webpage_markdown(url: str) -> str:
    """调用 jina_reader API 获取网页内容并转为 markdown"""
    resp = requests.post(JINA_READER_API, json={"url": url})
    resp.raise_for_status()
    data = resp.json()
    # 假设 jina_reader 返回 {'markdown': '...'}
    return data.get('markdown', '')


def run(params: Dict) -> Dict:
    """插件主入口"""
    url = params.get('url')
    if not url:
        return {"success": False, "error": "缺少 url 参数"}
    try:
        markdown = fetch_webpage_markdown(url)
        return {"success": True, "markdown": markdown}
    except Exception as e:
        return {"success": False, "error": str(e)}
