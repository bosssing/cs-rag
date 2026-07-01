"""
基于正则+词典的实体抽取器，避免每次调用 LLM。

常见实体类型（email / phone / order_id / date / amount / url）走正则提取，
可扩展自定义实体词典用于领域专有名词识别。
"""
import re
from typing import Dict, List


class LocalNER:
    """基于正则+词典的实体抽取器。"""

    # ---- 内置正则模式 ----
    DEFAULT_PATTERNS: Dict[str, str] = {
        "email": r'[\w.\-+]+@[\w.\-]+\.\w+',
        "phone": r'(?<!\d)(1[3-9]\d{9})(?!\d)',
        "order_id": r'[A-Z]{2}\d{10,}',
        "date": r'\d{4}[-/]\d{1,2}[-/]\d{1,2}',
        "amount": r'(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?)\s*(?:元|¥|\$|€|USD|CNY)?',
        "url": r'https?://[^\s<>"\'（）()]+',
    }

    def __init__(self, custom_patterns: Dict[str, str] | None = None):
        """
        Parameters
        ----------
        custom_patterns : dict | None
            额外自定义正则模式，会与 DEFAULT_PATTERNS 合并。
        """
        self.patterns = dict(self.DEFAULT_PATTERNS)
        if custom_patterns:
            self.patterns.update(custom_patterns)

        # 预编译正则
        self._compiled: Dict[str, re.Pattern] = {
            name: re.compile(pat) for name, pat in self.patterns.items()
        }

        # 自定义词典（key=实体类型, value=词汇列表）
        self._dictionary: Dict[str, List[str]] = {}

    # ------------------------------------------------------------------
    # 词典管理
    # ------------------------------------------------------------------

    def add_dictionary(self, entity_type: str, words: List[str]) -> None:
        """添加自定义实体词典。"""
        if entity_type not in self._dictionary:
            self._dictionary[entity_type] = []
        self._dictionary[entity_type].extend(words)

    def set_dictionary(self, entity_type: str, words: List[str]) -> None:
        """设置/替换自定义实体词典。"""
        self._dictionary[entity_type] = list(words)

    # ------------------------------------------------------------------
    # 抽取
    # ------------------------------------------------------------------

    def extract(self, text: str) -> Dict[str, List[str]]:
        """按类型分组抽取实体。

        Returns
        -------
        dict
            {"email": ["a@b.com"], "phone": ["13800138000"], ...}
        """
        if not text:
            return {}

        result: Dict[str, List[str]] = {}

        # 正则匹配
        for entity_type, pattern in self._compiled.items():
            matches = pattern.findall(text)
            if matches:
                # 去重并保留原始顺序
                seen: set = set()
                deduped = []
                for m in matches:
                    if m not in seen:
                        seen.add(m)
                        deduped.append(m)
                result[entity_type] = deduped

        # 词典匹配（长词优先，避免 '北京' 误命中 '北京大学'）
        for entity_type, words in self._dictionary.items():
            sorted_words = sorted(words, key=len, reverse=True)
            matched: List[str] = []
            remaining = text
            for word in sorted_words:
                if word in remaining:
                    matched.append(word)
                    # 标记已匹配，避免重复
                    remaining = remaining.replace(word, "\x00" * len(word), 1)
            if matched:
                if entity_type in result:
                    result[entity_type].extend(matched)
                else:
                    result[entity_type] = matched

        return result

    @staticmethod
    def extract_all(text: str) -> List[Dict]:
        """按位置抽取所有实体（跨类型混合列表）。

        Returns
        -------
        list
            [{"type": "phone", "value": "13800138000", "start": 0, "end": 11}, ...]
        """
        if not text:
            return []

        ner = LocalNER()
        all_matches: List[Dict] = []

        for entity_type, pattern in ner._compiled.items():
            for match in pattern.finditer(text):
                all_matches.append({
                    "type": entity_type,
                    "value": match.group(),
                    "start": match.start(),
                    "end": match.end(),
                })

        # 词典匹配也按位置
        for entity_type, words in ner._dictionary.items():
            sorted_words = sorted(words, key=len, reverse=True)
            for word in sorted_words:
                idx = text.find(word)
                while idx != -1:
                    all_matches.append({
                        "type": entity_type,
                        "value": word,
                        "start": idx,
                        "end": idx + len(word),
                    })
                    idx = text.find(word, idx + 1)

        # 按起始位置排序
        all_matches.sort(key=lambda x: (x["start"], -x["end"]))
        return all_matches
