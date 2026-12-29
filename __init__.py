"""Pool Source —— 占位符 -> 内存池；不抽样、不写文件。

池支持两种写法，解析结果等价：
  1) 大括号组：{A | B | C}
  2) 每行一条：A / B / C

职责边界：
  - 只把池内容放进进程内存
  - template 原样透传（保留 __male_pool__）
  - 不产生随机、不落盘、不碰 {a|b}
  - 抽样由下游 Dynamic Prompts（Random Prompts）用它自己的 seed/RNG 完成

为什么用内存而不是写 wildcards 文件：
  用户明确不接受落外部 txt；内存注册后由 DP 直接读取，ComfyUI 重启后节点会重新注册。
"""

import logging
import re

logger = logging.getLogger(__name__)

_REGISTRY = {}
_PATCHED = False
_VALUES_CLS = None


def _strip_outer(s):
    return (s or "").strip()


def _is_single_group(text):
    t = text.strip()
    if not (t.startswith("{") and t.endswith("}")):
        return False
    depth = 0
    for i, ch in enumerate(t):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0 and i != len(t) - 1:
                return False
    return depth == 0


def _split_group(text):
    body = text.strip()[1:-1]
    out, depth, cur = [], 0, ""
    for ch in body:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        if ch == "|" and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    out.append(cur.strip())
    return [x for x in out if x]


def parse_pool(text):
    """池文本 -> 选项列表（支持 {A|B|C} 与多行两种写法）。"""
    raw = _strip_outer(text)
    if not raw:
        return []
    if _is_single_group(raw):
        return _split_group(raw)
    items = []
    for line in raw.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        items.append(s)
    return items


def _norm(name):
    return re.sub(r"^_+|_+$", "", (name or "").strip()).lower()


def _install_patch():
    global _PATCHED, _VALUES_CLS
    if _PATCHED:
        return
    from dynamicprompts.wildcards import WildcardManager
    from dynamicprompts.wildcards import values as _values_mod

    _VALUES_CLS = _values_mod.WildcardValues
    original = WildcardManager._get_values

    def patched(self, wildcard):
        items = _REGISTRY.get(_norm(wildcard))
        if items:
            return _VALUES_CLS.from_items(list(items))
        return original(self, wildcard)

    WildcardManager._get_values = patched
    _PATCHED = True
    logger.info("PoolSource: in-memory wildcard registry installed")


class PoolSource:
    NAME = "Pool Source"
    CATEGORY = "prompt/pool"

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "name": ("STRING", {"default": "male_pool", "multiline": False}),
                "pool": ("STRING", {"multiline": True, "default": ""}),
                "template": ("STRING", {"multiline": True, "default": ""}),
            },
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("text",)
    FUNCTION = "run"
    OUTPUT_NODE = False

    @classmethod
    def IS_CHANGED(cls, name, pool, template):
        return float("nan")

    def run(self, name, pool, template):
        key = _norm(name)
        items = parse_pool(pool)
        if key:
            if items:
                _REGISTRY[key] = items
                logger.info("PoolSource: __%s__ = %d 个选项", key, len(items))
            else:
                _REGISTRY.pop(key, None)
                logger.warning("PoolSource: 池为空，已移除 __%s__", key)
        else:
            logger.warning("PoolSource: name 为空，未注册")
        return (template,)


_install_patch()

NODE_CLASS_MAPPINGS = {"PoolSource": PoolSource}
NODE_DISPLAY_NAME_MAPPINGS = {"PoolSource": "Pool Source ({A|B|C} or list → __name__)"}
