# ComfyUI Wildcard Bridge · Pool Source

ComfyUI 自定义节点 **Pool Source**：把 `{A | B | C}` 大括号组或「每行一条」的选项**注册进内存池**，
在模板里写 `__name__` 占位符，交给 Dynamic Prompts（`comfyui-dynamicprompts` 的 Random Prompts）随机抽取。

- 不写文件、不落盘、不抽样（抽样交给 DP 自己的 seed/RNG）
- 池只存在于当前 ComfyUI 进程内存里；节点每次执行都会重新注册
- 适合把「一池子随机角色 / 服装 / 动作」塞进模板的 `__xxx__`，又不想到处生成 wildcards txt 的场景

## 安装

**方式 A（ComfyUI Manager）**：Manager → Custom Nodes Manager → 搜索 `Wildcard Bridge`（列进列表后可直接装）
或 → Install via Git URL → 填 `https://github.com/CChusky/ComfyUI-WildcardBridge`

**方式 B（手动）**

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/CChusky/ComfyUI-WildcardBridge
```

**依赖**：`comfyui-dynamicprompts`（提供 `dynamicprompts` Python 包）。

## 节点

| 项 | 值 |
|---|---|
| 显示名 | `Pool Source ({A\|B\|C} or list → __name__)` |
| 类别 | `prompt/pool` |
| 输入 | `name`（池名，默认 `male_pool`）、`pool`（池内容，多行）、`template`（原样透传的模板） |
| 输出 | `text`（= `template` 原样，已注册的 `__name__` 由 DP 抽） |

### 输入格式

两种写法解析结果等价：

1. **大括号组**（单行）：
   ```
   {A | B | C}
   ```
   嵌套也可以：`{avali, {purple fur | blue fur}, 4 ears | renamon, fox}`
2. **每行一条**（`#` 开头的行是注释，空行忽略）：
   ```
   # 池
   A
   B
   C
   ```

### 接线

```
Pool Source.name   = male_pool
Pool Source.pool   = 池文本（{A|B|C} 或每行一条）
Pool Source.template → Dynamic Prompts (Random Prompts) → CLIP Text Encode
```

模板里写 `__male_pool__` 就会被抽。`template` 原样透传——Pool Source 本身不会动 `__male_pool__` 或 `{a|b}`。

### 示例

`Pool Source.pool`：
```
{avali, anthro, furry, {purple fur | dark blue fur}, 4 ears | renamon, fox, yellow fur}
```
`template`：
```
__pool__, 1girl, solo, {smile | blush}
```
抽出来大致是 `avali, anthro, furry, purple fur, 4 ears, 1girl, solo, smile` 或 `renamon, fox, yellow fur, 1girl, solo, blush`。

## 原理

- 启动时给 `dynamicprompts.wildcards.WildcardManager._get_values` 打补丁：先查内存注册表（`_REGISTRY`，名字大小写不敏感、自动去掉前后 `_`），查不到再走原来的文件 wildcards。
- `Pool Source` 的 `run()` 只做：解析 pool → 存进 `_REGISTRY[name]` → 返回 `template` 原样。
- 池为空时会把该 name 从注册表移除（记一条 warning）。

## 注意

- Pool Source 自己**不产生随机**；随机由下游 Dynamic Prompts 的 seed 决定（换 seed 重抽）。
- 重启 ComfyUI 后内存池会清空，重新跑一次 Pool Source 节点即可。
- 若同名 `__xxx__` 同时存在于 DP 的 wildcards 文件里：内存池优先。

## License

MIT
