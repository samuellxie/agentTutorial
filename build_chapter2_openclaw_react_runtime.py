import json
import textwrap
from pathlib import Path


ROOT = Path(__file__).resolve().parent
NOTEBOOK_PATH = ROOT / "chapter2_openclaw_architecture_react_runtime.ipynb"


def md_cell(source: str) -> dict:
    return {
        "cell_type": "markdown",
        "metadata": {},
        "source": textwrap.dedent(source).strip("\n"),
    }


def code_cell(source: str) -> dict:
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": textwrap.dedent(source).strip("\n"),
    }


cells = [
    md_cell(
        """
        # Chapter 2: OpenClaw 架构解析，到一个最小 ReAct Runtime

        这一章的目标，是把“LLM 变成 Agent”这件事拆得更像工程系统，而不是抽象概念。

        我们会走三步：

        1. 看 **OpenClaw** 这类 agent 框架在系统层面到底由哪些部分组成。
        2. 从大系统里“蒸馏”出一个最小可运行的 **ReAct runtime**。
        3. 用一个**真实大模型调用**把这个 runtime 跑起来。

        如果 Chapter 1 讲的是“为什么会走到 Agent”，那这一章讲的是：

        > 一个现代 Agent 系统，到底是怎么被拼起来的？
        """
    ),
    md_cell(
        """
        ## 资料来源与说明

        这一章主要参考以下资料：

        - OpenClaw 文档中的 `Architecture`、`Core Concepts`、`Agent Loop`
        - ReAct 官方项目页与论文
        - OpenRouter 官方 API 文档

        这里有一个需要课堂上讲清楚的小提醒：

        - 我找到的 OpenClaw 英文/中文文档页位于 `openclaw.cc`，页面上写着“Based on docs.openclaw.ai”
        - 所以本章对 OpenClaw 的描述，**优先使用这些文档页的明确内容**
        - 如果我把几个页面的信息拼成更高层的解释，我会把它当作**归纳总结**，而不是逐字官方定义
        """
    ),
    code_cell(
        """
        import json
        import math
        import os
        import random
        import re
        import html as html_lib
        import textwrap
        import urllib.error
        import urllib.parse
        import urllib.request
        from getpass import getpass
        from collections import Counter
        from pathlib import Path

        SEED = 7
        random.seed(SEED)

        try:
            from IPython.display import HTML, SVG, display
        except ImportError:
            HTML = SVG = display = None


        def show_html(html_text):
            if display and HTML:
                display(HTML(html_text))
            else:
                print(html_text)


        def show_svg(svg_text):
            if display and SVG:
                display(SVG(svg_text))
            else:
                print(svg_text[:500] + ("..." if len(svg_text) > 500 else ""))


        def color_mix(value, low=(255, 245, 235), high=(37, 99, 235)):
            value = max(0.0, min(1.0, value))
            r = int(low[0] * (1 - value) + high[0] * value)
            g = int(low[1] * (1 - value) + high[1] * value)
            b = int(low[2] * (1 - value) + high[2] * value)
            return f"rgb({r},{g},{b})"


        def render_trace(trace):
            cards = []
            palette = {
                "question": "#fde68a",
                "thought": "#dbeafe",
                "action": "#ddd6fe",
                "observation": "#fecaca",
                "final": "#bbf7d0",
            }
            text_colors = {
                "question": "#334155",
                "thought": "#334155",
                "action": "#4338ca",
                "observation": "#7f1d1d",
                "final": "#166534",
            }
            for item in trace:
                kind = item["kind"]
                text = item["text"]
                cards.append(
                    f'''
                    <div style="border:1px solid #e5e7eb; border-radius:14px; padding:12px 14px; background:{palette.get(kind, "#f3f4f6")};">
                      <div style="font-size:12px; font-weight:700; color:#374151; margin-bottom:6px; text-transform:uppercase;">{kind}</div>
                      <div style="font-size:14px; line-height:1.6; white-space:pre-wrap; color:{text_colors.get(kind, "#1f2937")};">{text}</div>
                    </div>
                    '''
                )
            show_html("<div style='display:grid; gap:12px;'>" + "".join(cards) + "</div>")
        """
    ),
    md_cell(
        """
        ## 1. OpenClaw 适合拿来讲什么

        如果你是给初学者讲 Agent，OpenClaw 很适合拿来当案例，因为它不是只告诉你“模型会思考会调用工具”，而是把整件事拆成了比较清晰的系统组件。

        从文档里可以概括出 3 个关键观察：

        1. **它不是单个 prompt，而是一个 gateway-centric 系统**
           中心是 Gateway，而不是孤零零的一次模型调用。
        2. **它把“对话、工具、会话、记忆、模型路由”都显式组件化**
           这正是工程系统和 demo 脚本的分水岭。
        3. **它把 agent loop 视为一次会话内的“完整真实运行”**
           也就是：接收 -> 上下文组装 -> 模型推理 -> 工具执行 -> 流式回复 -> 持久化。

        这和很多初学者脑中的 Agent 形象不同。很多人以为 Agent 只是：

        > “在提示词里写一句：你会思考、会用工具。”

        但 OpenClaw 这类系统提醒我们：

        > 真正落地时，Agent 更像是一个运行时系统，而不是一句 prompt。
        """
    ),
    md_cell(
        """
        ## 2. OpenClaw 的系统架构

        根据 OpenClaw `Architecture` 和 `Core Concepts` 页面，可以先抓住这条主线：

        `User Message -> Channel -> Gateway -> Agent -> Model -> Response`

        但把这条线真的工程化时，中间会多出很多层：

        - Gateway
        - Channel Manager / Handler
        - Agent Manager
        - Tools Manager
        - Session Store
        - Memory Store
        - Model Router
        - Cron Scheduler

        下面这张图不是直接复制文档里的 ASCII 图，而是我根据文档内容整理出来的**讲课版结构图**。
        """
    ),
    code_cell(
        """
        html_path = Path("assets/openclaw_architecture_reference.html")
        if not html_path.exists():
            print(f"missing: {html_path}")
        else:
            srcdoc = html_lib.escape(html_path.read_text(encoding="utf-8"))
            show_html(
                f'''
                <div style="display:grid; gap:12px;">
                  <div style="font-size:14px; line-height:1.7; color:#334155;">
                    下面这张图来自网上的社区整理版本：<b>OpenClaw Architecture Diagram v2 — with Context Engineering</b>。
                    它的视觉表达比我手画的讲课框图更适合投屏，但请注意：
                    <b>这不是 OpenClaw 官方原图</b>，官方解释仍然以文档页为准。
                  </div>
                  <iframe
                    srcdoc="{srcdoc}"
                    style="width:100%; height:1220px; border:1px solid #e5e7eb; border-radius:16px; background:#fff;"
                    loading="lazy">
                  </iframe>
                </div>
                '''
            )
        """
    ),
    md_cell(
        """
        ### 怎么解释这张图

        你可以把它拆成 4 层来讲：

        1. **接入层：Channels**
           用户消息可能来自 WhatsApp、Telegram、Discord 等不同入口。它们先被标准化，再进入统一系统。
        2. **控制层：Gateway**
           这是全系统的中枢，负责路由、会话识别、工具协调、模型分发，以及生命周期管理。
        3. **状态层：Session + Memory**
           - Session 更像“当前会话上下文”
           - Memory 更像“跨会话长期记忆”
        4. **执行层：Agent + Model + Tools**
           真正产生行为的，是 agent loop 中的模型推理、工具调用、观察回写和响应输出。

        课堂上最值得强调的一句是：

        > Agent 的难点不只在“模型会不会想”，也在“系统会不会记、会不会调度、会不会串起来”。

        资料说明：

        - 社区参考图（非官方原图）：https://gist.github.com/K-Anirudha/f99846f22157fda806d3c9826443b522
        - 官方文档页： https://openclaw.cc/en/concepts/architecture
        """
    ),
    md_cell(
        """
        ## 3. OpenClaw 文档里的“真实 agent loop”

        OpenClaw 的 `Agent Loop` 页面很有教学价值，因为它把 Agent 说成了一次会话内**权威、完整、端到端**的运行路径。

        文档里给出的高层次主线，可以归纳成：

        1. 接收请求并解析会话
        2. 序列化该会话的运行
        3. 准备工作区、skills、system prompt
        4. 调用模型并订阅事件流
        5. 处理工具调用、assistant delta、lifecycle 事件
        6. 流式返回结果
        7. 更新会话和持久化状态

        如果你是给学生讲“为什么 production agent 和 demo agent 不一样”，这一页特别好用。
        """
    ),
    code_cell(
        """
        width, height = 1120, 360
        steps = [
            ("1. Ingress", "接收消息\\n解析 session", 40, 130, "#fde68a"),
            ("2. Queue", "按会话串行化\\n避免竞争", 210, 130, "#fed7aa"),
            ("3. Prep", "工作区 / Skills\\nSystem Prompt", 380, 130, "#dbeafe"),
            ("4. Model", "推理 + 工具决策\\n事件流", 550, 130, "#c4b5fd"),
            ("5. Tools", "tool start/update/end\\nObservation 回写", 720, 130, "#fbcfe8"),
            ("6. Stream", "assistant delta\\n流式回复", 890, 130, "#bbf7d0"),
            ("7. Persist", "会话 / 记忆\\n生命周期结束", 970, 250, "#e5e7eb"),
        ]

        parts = [
            f'<svg viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="max-width:100%; height:auto; display:block;" xmlns="http://www.w3.org/2000/svg">',
            '<rect width="100%" height="100%" fill="#ffffff"/>',
            '<defs><marker id="arrow2" markerWidth="10" markerHeight="10" refX="8" refY="5" orient="auto"><path d="M 0 0 L 10 5 L 0 10 z" fill="#334155"/></marker></defs>',
            '<text x="560" y="30" text-anchor="middle" font-size="22" font-weight="700">OpenClaw Agent Loop：从消息到动作再到持久化</text>',
        ]
        for title, note, x, y, color in steps:
            parts.append(f'<rect x="{x}" y="{y}" width="140" height="84" rx="18" fill="{color}" stroke="#475569" stroke-width="1.5"/>')
            parts.append(f'<text x="{x+70}" y="{y+24}" text-anchor="middle" font-size="14" font-weight="700" fill="#111827">{title}</text>')
            for idx, line in enumerate(note.split("\\n")):
                parts.append(f'<text x="{x+70}" y="{y+47+idx*16}" text-anchor="middle" font-size="12" fill="#334155">{line}</text>')

        arrows = [
            (180, 172, 210, 172),
            (350, 172, 380, 172),
            (520, 172, 550, 172),
            (690, 172, 720, 172),
            (860, 172, 890, 172),
            (960, 214, 1040, 250),
        ]
        for x1, y1, x2, y2 in arrows:
            parts.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#334155" stroke-width="2.5" marker-end="url(#arrow2)"/>')

        parts.append('<path d="M 620 248 C 620 300, 460 315, 460 240" fill="none" stroke="#64748b" stroke-width="2.5" stroke-dasharray="8 6" marker-end="url(#arrow2)"/>')
        parts.append('<text x="510" y="328" text-anchor="middle" font-size="13" fill="#475569">工具结果 / 观察 会继续反馈给模型，形成循环</text>')
        parts.append("</svg>")
        show_svg("".join(parts))
        """
    ),
    md_cell(
        """
        ### 这张 loop 图里最值得学生记住的点

        - **按会话串行化**
          这不是“小细节”，而是避免工具竞争、上下文污染和会话乱序的关键。
        - **工作区 / Skills / 系统提示组装**
          真实系统不是把模型直接裸调，而是会在运行前动态准备上下文。
        - **工具和 assistant 都以事件流形式出现**
          这就是为什么很多 Agent UI 能一边显示“正在思考 / 正在调用工具”，一边流式吐字。
        - **工具调用之后不是立刻结束，而是会形成 Observation -> 再推理**
          这正是 ReAct 这类 runtime 的核心机制。

        这也解释了为什么 OpenClaw 文档里会反复提到：

        > session、streaming、hooks、workspace、compaction、timeout、lifecycle

        因为它们都不只是“附加功能”，而是一个真实 Agent runtime 的组成部分。
        """
    ),
    md_cell(
        """
        ## 4. 怎么从 OpenClaw 蒸馏出一个“最小可讲”的 ReAct Runtime

        如果我们不是要复刻 OpenClaw 整套系统，而是为了教学演示，只保留“最核心的 Agent 机制”，那应该保留什么？

        | 保留 | 原因 |
        | --- | --- |
        | `system prompt / tool spec` | 让模型知道自己能做什么 |
        | `thought -> action -> observation` 循环 | 这是 ReAct 的核心 |
        | `tool registry` | 让 runtime 真正能执行动作 |
        | `scratchpad / transcript` | 让模型记得上一步发生了什么 |
        | `max_steps / error handling` | 防止死循环和解析失败 |

        | 先省略 | 为什么能先省略 |
        | --- | --- |
        | 多渠道接入 | 教学 demo 不必先接 WhatsApp / Telegram |
        | 会话并发控制 | 单 notebook demo 可以先单线程 |
        | 长期记忆存储 | 第一版先用短期 scratchpad 即可 |
        | Hook / Plugin 系统 | 这是工程扩展点，不是核心 loop |
        | 多模型路由 / failover | 演示核心机制时可以先只接一个模型 |

        于是，一个“蒸馏版 ReAct runtime”可以缩成下面这个模式：

        `Question -> LLM 决定 Action -> Runtime 执行 Tool -> Observation 回写 -> LLM 再决策 -> ... -> Final Answer`
        """
    ),
    md_cell(
        """
        ### 一个现实世界里的小提醒

        很多论文或博客里的 ReAct，用的是纯文本格式：

        - Thought:
        - Action:
        - Observation:
        - Final Answer:

        这在教学上非常透明，但在工程上不够稳。  
        所以这份 notebook 里，我采用一种**更容易跑通的折中方案**：

        - 概念上仍然是 ReAct
        - 但让模型输出一个小 JSON 对象，里面包含：
          - `thought`
          - `action`
          - `action_input`

        这样做的好处是：

        - 更容易解析
        - 更容易做错误处理
        - 更接近真实工程里“结构化中间状态”的做法
        """
    ),
    code_cell(
        """
        OPENCLAW_NOTES = {
            "architecture": textwrap.dedent(
                '''
                OpenClaw's docs describe a gateway-centric architecture.
                The gateway coordinates channel manager, channel handler, agent manager, tools manager,
                session store, memory store, model router, and cron scheduler.
                Messages arrive from channels, are normalized, routed to agents, and then responses go back out.
                '''
            ).strip(),
            "agent loop": textwrap.dedent(
                '''
                The documented agent loop is: receive -> context assembly -> model reasoning -> tool execution
                -> streaming reply -> persistence. Runs are serialized per session to avoid tool/session races.
                The runtime also prepares workspace, skills, and system prompt before model execution.
                '''
            ).strip(),
            "why it matters": textwrap.dedent(
                '''
                OpenClaw is useful pedagogically because it makes session state, memory, streaming,
                tool calls, and lifecycle events first-class runtime concepts rather than hidden prompt magic.
                '''
            ).strip(),
        }


        def kb_search(query: str) -> str:
            query_l = query.lower()
            scored = []
            for key, value in OPENCLAW_NOTES.items():
                overlap = sum(1 for token in query_l.split() if token in (key + " " + value).lower())
                scored.append((overlap, key, value))
            scored.sort(reverse=True)
            top = [f"[{key}] {value}" for score, key, value in scored[:2] if score > 0]
            if not top:
                top = [f"[architecture] {OPENCLAW_NOTES['architecture']}"]
            return "\\n\\n".join(top)


        def calculator(expr: str) -> str:
            if not re.fullmatch(r"[0-9\\s\\+\\-\\*\\/\\(\\)\\.]+", expr):
                return "calculator only allows digits and basic arithmetic."
            try:
                value = eval(expr, {"__builtins__": {}}, {})
                return str(value)
            except Exception as exc:
                return f"calculator error: {exc}"


        TOOLS = {
            "kb_search": {
                "description": "Search the local OpenClaw notes for architecture / agent-loop facts.",
                "fn": kb_search,
            },
            "calculator": {
                "description": "Evaluate a basic arithmetic expression like 19*23+7.",
                "fn": calculator,
            },
        }


        def tool_spec_text():
            rows = []
            for name, spec in TOOLS.items():
                rows.append(f"- {name}: {spec['description']}")
            return "\\n".join(rows)


        def extract_json_object(text: str):
            text = text.strip()
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                match = re.search(r"\\{.*\\}", text, re.S)
                if not match:
                    raise
                return json.loads(match.group(0))


        def run_react_runtime(question, planner_fn, max_steps=5, verbose=True):
            scratchpad = []
            trace = [{"kind": "question", "text": question}]

            for step in range(1, max_steps + 1):
                decision = planner_fn(question=question, scratchpad=scratchpad, tool_spec=tool_spec_text())
                thought = decision.get("thought", "").strip()
                action = decision.get("action", "").strip()
                action_input = decision.get("action_input", "").strip()

                trace.append({"kind": "thought", "text": f"Step {step}: {thought}"})

                if action == "finish":
                    trace.append({"kind": "final", "text": action_input})
                    return {"status": "ok", "trace": trace, "final_answer": action_input}

                if action not in TOOLS:
                    observation = f"Unknown action: {action}"
                else:
                    trace.append({"kind": "action", "text": f"{action}({action_input})"})
                    observation = TOOLS[action]["fn"](action_input)
                    trace.append({"kind": "observation", "text": observation})

                scratchpad.append(
                    {
                        "step": step,
                        "thought": thought,
                        "action": action,
                        "action_input": action_input,
                        "observation": observation,
                    }
                )

            final_text = "Reached max steps without finish."
            trace.append({"kind": "final", "text": final_text})
            return {"status": "max_steps", "trace": trace, "final_answer": final_text}
        """
    ),
    code_cell(
        """
        def scripted_openclaw_teacher(question, scratchpad, tool_spec):
            if not scratchpad:
                return {
                    "thought": "我应该先查本地知识库，把 OpenClaw 的核心架构要点抓出来。",
                    "action": "kb_search",
                    "action_input": "openclaw architecture gateway session memory model router",
                }
            if len(scratchpad) == 1:
                return {
                    "thought": "我已经拿到架构摘要了，现在可以整理成一句清晰解释。",
                    "action": "finish",
                    "action_input": "OpenClaw 的核心是 Gateway，它把 channel、agent、tools、session、memory 和 model routing 串成一个统一运行时；重点不只是模型回答，而是会话状态、工具执行和生命周期管理。",
                }
            return {
                "thought": "我已经足够回答了。",
                "action": "finish",
                "action_input": "演示结束。",
            }


        demo = run_react_runtime(
            question="请用一句人话解释 OpenClaw 架构的核心。",
            planner_fn=scripted_openclaw_teacher,
        )
        render_trace(demo["trace"])
        print("\\nfinal_answer:", demo["final_answer"])
        """
    ),
    md_cell(
        """
        ### 这个最小 runtime 已经保留了哪些关键机制

        虽然它比 OpenClaw 简化很多，但已经保留了 4 个最核心的 runtime 要素：

        1. **模型不是直接吐最终答案，而是先做决策**
        2. **决策会触发工具执行**
        3. **工具结果会作为 Observation 回写**
        4. **系统会限制最大步数，避免无限循环**

        这已经足够让学生真正理解：

        > Agent 不是“一次回答”，而是“多步决策 + 外部执行 + 反馈闭环”。
        """
    ),
    md_cell(
        """
        ## 5. 把最小 runtime 接上真实大模型

        下面这部分会接一个**真实模型调用**，让前面的 runtime 不再依赖手写 planner。

        你给的是：

        - base URL: `https://openrouter.fans/v1`
        - model: `deepseek-chat`

        但根据 OpenRouter 官方文档，我会把 notebook 的**默认值**改成更稳的官方入口：  

        - base URL: `https://openrouter.ai/api/v1`
        - model: `deepseek/deepseek-chat`

        你仍然可以通过环境变量改回你自己的镜像地址。  
        但有一件事我故意**不做**：

        - 我不会把你给的 API key 直接写进 notebook 或仓库文件

        原因很简单：这会把密钥直接落盘，风险太高。  
        所以 notebook 会改成从环境变量读取：

        - `OPENROUTER_API_KEY`
        - `OPENROUTER_BASE_URL`，默认 `https://openrouter.ai/api/v1`
        - `OPENROUTER_MODEL`，默认 `deepseek/deepseek-chat`

        这依然是“真实模型调用”，只是更安全。
        """
    ),
    md_cell(
        """
        ### 运行前的环境变量设置

        在 VS Code 终端里执行：

        ```bash
        export OPENROUTER_API_KEY="你的 key"
        export OPENROUTER_BASE_URL="https://openrouter.ai/api/v1"
        export OPENROUTER_MODEL="deepseek/deepseek-chat"
        ```

        如果你坚持要试镜像，也可以自己改：

        ```bash
        export OPENROUTER_BASE_URL="https://openrouter.fans/v1"
        export OPENROUTER_MODEL="deepseek-chat"
        ```

        但这里要明确提醒：

        - OpenRouter 官方文档明确给出的端点是 `/api/v1/chat/completions`
        - 你这个镜像地址不是 OpenRouter 官方域名
        - 如果它返回 `HTTP 403: error code: 1010`，那通常是 **Cloudflare access denied**
        - 这说明是镜像侧把脚本请求拦掉了，不是 notebook 本身的逻辑错
        """
    ),
    code_cell(
        """
        def get_openrouter_config():
            return {
                "api_key": os.getenv("OPENROUTER_API_KEY", "").strip(),
                "base_url": os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").strip(),
                "model": os.getenv("OPENROUTER_MODEL", "deepseek/deepseek-chat").strip(),
            }


        def set_openrouter_api_key(value: str):
            value = (value or "").strip()
            if value:
                os.environ["OPENROUTER_API_KEY"] = value
            else:
                os.environ.pop("OPENROUTER_API_KEY", None)
            return value


        cfg = get_openrouter_config()
        print("base_url =", cfg["base_url"])
        print("model    =", cfg["model"])
        print("api_key?  =", "yes" if cfg["api_key"] else "no")
        if cfg["api_key"]:
            masked = cfg["api_key"][:6] + "..." + cfg["api_key"][-4:]
            print("api_key preview =", masked)
        """
    ),
    md_cell(
        """
        ### 如果 kernel 没继承到环境变量

        很多时候你已经在终端里 `export OPENROUTER_API_KEY=...` 了，但 notebook kernel 是更早启动的，所以它根本看不到这个变量。

        这种情况下，不必猜，直接运行下一格：

        - 如果当前 kernel 已经拿到了 key，它会直接提示 `api key already present`
        - 如果没拿到，它会安全地让你输入一次，并只保存在当前 kernel 会话里
        """
    ),
    code_cell(
        """
        cfg = get_openrouter_config()
        if cfg["api_key"]:
            print("api key already present in the current kernel session.")
        else:
            typed = getpass("Paste OPENROUTER_API_KEY for this kernel session only: ").strip()
            if typed:
                set_openrouter_api_key(typed)
                print("api key loaded into current kernel session.")
            else:
                print("no key entered.")
        """
    ),
    code_cell(
        """
        cfg = get_openrouter_config()
        print("current base_url =", cfg["base_url"])
        print("current model    =", cfg["model"])
        print("current api_key? =", "yes" if cfg["api_key"] else "no")
        if cfg["api_key"]:
            print("current key length =", len(cfg["api_key"]))
            print("current key preview =", cfg["api_key"][:6] + "..." + cfg["api_key"][-4:])
        """
    ),
    code_cell(
        """
        def openrouter_chat(messages, model=None, temperature=0.0, max_tokens=500):
            cfg = get_openrouter_config()
            api_key = cfg["api_key"]
            base_url = cfg["base_url"]
            resolved_model = model or cfg["model"]

            if not api_key:
                raise RuntimeError(
                    "OPENROUTER_API_KEY is missing in the current kernel session. "
                    "Use the getpass cell or restart the kernel after exporting the variable."
                )

            url = base_url.rstrip("/") + "/chat/completions"
            payload = {
                "model": resolved_model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
            data = json.dumps(payload).encode("utf-8")
            request = urllib.request.Request(
                url,
                data=data,
                method="POST",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "http://localhost",
                    "X-Title": "agentTutorial-notebook-demo",
                    "User-Agent": "agentTutorial-notebook-demo/1.0",
                },
            )
            try:
                with urllib.request.urlopen(request, timeout=60) as response:
                    raw = response.read().decode("utf-8")
            except urllib.error.HTTPError as exc:
                body = exc.read().decode("utf-8", errors="replace")
                if exc.code == 401 and "Missing Authentication header" in body:
                    raise RuntimeError(
                        "HTTP 401: the server says the Authorization header is missing. "
                        "In practice this usually means the current kernel session still has no usable "
                        "OPENROUTER_API_KEY. Run the getpass cell, then run the health-check cell to confirm "
                        "api_key? = yes before retrying."
                    ) from exc
                if exc.code == 403 and "1010" in body:
                    raise RuntimeError(
                        "HTTP 403 / Cloudflare 1010: the current gateway blocked this scripted request. "
                        "This usually means the mirror domain is denying automated traffic. "
                        "Recommended fix: set OPENROUTER_BASE_URL=https://openrouter.ai/api/v1 "
                        "and retry with the official OpenRouter endpoint."
                    ) from exc
                raise RuntimeError(f"HTTP {exc.code}: {body}") from exc
            except urllib.error.URLError as exc:
                raise RuntimeError(f"Network error: {exc}") from exc

            parsed = json.loads(raw)
            return parsed["choices"][0]["message"]["content"]


        def llm_react_planner(question, scratchpad, tool_spec):
            history_blocks = []
            for item in scratchpad:
                history_blocks.append(
                    textwrap.dedent(
                        f'''
                        Step {item["step"]}
                        Thought: {item["thought"]}
                        Action: {item["action"]}
                        Action Input: {item["action_input"]}
                        Observation: {item["observation"]}
                        '''
                    ).strip()
                )

            scratchpad_text = "\\n\\n".join(history_blocks) if history_blocks else "(none yet)"

            system = textwrap.dedent(
                '''
                You are the planner for a tiny ReAct runtime demo.
                You must reason step by step, but return ONLY JSON with keys:
                thought, action, action_input

                Valid actions:
                - kb_search
                - calculator
                - finish

                Rules:
                - Keep thought short.
                - If you do not yet have enough evidence, call a tool.
                - If you already have enough evidence, use action="finish".
                - action_input must be a plain string.
                - Do not wrap the JSON in markdown fences.
                '''
            ).strip()

            user = textwrap.dedent(
                f'''
                Question:
                {question}

                Available tools:
                {tool_spec}

                Scratchpad so far:
                {scratchpad_text}

                Return JSON only.
                '''
            ).strip()

            content = openrouter_chat(
                [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                temperature=0.0,
                max_tokens=260,
            )
            return extract_json_object(content)
        """
    ),
    code_cell(
        """
        cfg = get_openrouter_config()
        if not cfg["api_key"]:
            print("skip: no OPENROUTER_API_KEY found; set env vars first if you want to run the real model demo.")
        else:
            print("Testing a direct real-model call...")
            reply = openrouter_chat(
                [
                    {"role": "system", "content": "You are a concise assistant."},
                    {"role": "user", "content": "用一句话解释什么是 ReAct agent。"},
                ],
                temperature=0.0,
                max_tokens=120,
            )
            print(reply)
        """
    ),
    code_cell(
        """
        cfg = get_openrouter_config()
        if not cfg["api_key"]:
            print("skip: real ReAct runtime demo needs OPENROUTER_API_KEY.")
        else:
            result = run_react_runtime(
                question="请先查工具，再总结 OpenClaw 架构和 agent loop 的核心，并顺手计算 19*23+7。",
                planner_fn=llm_react_planner,
                max_steps=6,
            )
            render_trace(result["trace"])
            print("\\nfinal_answer:", result["final_answer"])
        """
    ),
    md_cell(
        """
        ### 这一段课堂上怎么讲

        这一组代码最适合讲的，不是“我们已经做出了完整 Agent 平台”，而是：

        1. **从 OpenClaw 这种完整系统里，我们提炼出了最小闭环**
        2. **这个闭环只需要：模型、工具、Observation、短期 scratchpad**
        3. **一旦接入真实模型，它就从“概念演示”变成了“真实运行时原型”**

        你可以把整节课的重点压缩成一句话：

        > 工程里的 Agent，本质上就是一个会反复做“决策 -> 执行 -> 观察 -> 再决策”的运行时。
        """
    ),
    md_cell(
        """
        ## 6. 这章结束时，学生应该理解什么

        到这里，学生最好已经建立下面这几个观念：

        - OpenClaw 这类框架把 Agent 当作**运行时系统**，而不是一句 prompt
        - 真实系统里，Gateway、Session、Memory、Tools、Model Router 都是核心部件
        - ReAct 的本质不是某种神秘模板，而是：
          **Thought -> Action -> Observation -> Loop**
        - 一个最小可用的 Agent runtime，其实可以蒸馏得很小
        - 一旦把它接到真实模型和真实工具上，它就开始具备“原型系统”的味道
        """
    ),
    md_cell(
        """
        ## 7. 从 Prompt Engineering，到 Context Engineering，再到 Harness Engineering

        这一节很适合放在章节结尾，因为它能把“过去两三年的工程重点怎么迁移”讲清楚。
        """
    ),
    code_cell(
        """
        html_path = Path("assets/pe_context_harness_evolution.html")
        if not html_path.exists():
            print(f"missing: {html_path}")
        else:
            show_html(html_path.read_text(encoding="utf-8"))
        """
    ),
    md_cell(
        """
        先用上面这张图抓住主线：

        - Prompt Engineering 主要在优化“怎么说”
        - Context Engineering 主要在优化“给它看什么”
        - Harness Engineering 主要在优化“把它放进什么系统里工作”

        下面再把这三步展开。

        ### 第一阶段：Prompt Engineering

        在最早的 LLM 应用阶段，大家最关心的是：

        - system prompt 怎么写
        - few-shot example 怎么摆
        - 输出格式怎么约束
        - 提示词措辞怎么更稳定

        这一阶段的核心问题是：

        > “我该怎么把一句话说得更清楚，好让模型在单次调用里表现更好？”

        它当然重要，而且今天仍然重要。OpenAI 的官方 prompt engineering 指南也仍然强调：

        - 指令要清晰
        - 输出格式要明确
        - 复杂任务要拆开
        - 最好用评测来验证 prompt 变化是否真的有效

        但问题是：

        - prompt engineering 主要解决的是**单轮生成质量**
        - 它对“长流程、多工具、多状态、多轮修正”的帮助有限

        ### 第二阶段：Context Engineering

        当 agent 开始处理更长、更复杂的任务时，行业注意力逐渐从“写一句更好的 prompt”转到：

        > “在模型每次推理时，到底应该把哪些上下文放进去？”

        Anthropic 在 2025 年把这件事讲得很清楚：  
        **context 是关键但有限的资源**。  
        所谓 context engineering，本质上是在优化：

        - 哪些历史对话要保留
        - 哪些工具结果该放进当前窗口
        - 哪些知识应该检索进来
        - 哪些旧信息应该压缩、总结、丢弃
        - 让模型在当前时刻“看到什么”，最有利于产生想要的行为

        所以 context engineering 的核心问题是：

        > “不是 prompt 写得漂不漂亮，而是当前这个时间点，模型最该看到什么？”

        这一步已经比 prompt engineering 更接近 agent 真正的运行方式了。

        ### 第三阶段：Harness Engineering

        到 2026 年，讨论进一步升级了。OpenAI、Anthropic、LangChain 等越来越多内容都在强调：

        > Agent 的能力，不只是模型能力，也不只是上下文质量，而是整个运行“束具（harness）”的质量。

        OpenAI 在 **2026 年 2 月 11 日** 的文章 *Harness engineering: leveraging Codex in an agent-first world* 里，实际上已经把重点说得非常明确：

        - 问题往往不是模型“不会”
        - 而是环境 **underspecified**
        - agent 缺少可用工具、可检查约束、可验证反馈、可持续文档和可运行工作流

        这意味着工程重心已经从：

        - “怎么写 prompt”
        - 变成“怎么设计 agent 运行环境”

        也就是：

        - 给它什么上下文
        - 允许它用什么工具
        - 怎样强制它遵守架构
        - 怎样让它看到日志、测试、UI、指标
        - 怎样让它失败后自我修正
        - 怎样让它跨多个 context window 持续推进

        ### 现在真正重要的 harness，通常包括什么

        如果你今天要给学生一个“最实用的版本”，我建议把 harness 讲成这 7 层：

        | 层 | 作用 |
        | --- | --- |
        | `1. Context Layer` | 提供系统提示、文档、RAG、记忆、历史状态 |
        | `2. Tool Layer` | 赋予 agent 搜索、代码执行、数据库、浏览器、API 能力 |
        | `3. Orchestration Layer` | 管理 plan、todo、subagent、路由、handoff |
        | `4. Constraint Layer` | 用 schema、lint、tests、CI、权限、沙箱把行为机械约束住 |
        | `5. Feedback Layer` | 把工具结果、日志、trace、错误、评测回灌给 agent |
        | `6. Persistence Layer` | 维持 session、memory、artifact、transcript |
        | `7. Human Governance Layer` | 在高风险环节加入 approval、review、rollback、monitoring |

        如果把它讲成人话，就是：

        > harness = 让 agent “知道什么、能做什么、做完后怎么被纠正、出了问题谁来兜底” 的整套系统

        ### 为什么说一套好的 harness，能让较弱的模型也完成复杂任务

        这是这一节最值得强调的地方。

        很多人会直觉地认为：

        > 复杂任务做得好，主要靠更强的模型。

        但真实工程里，往往更接近下面这个判断：

        > 复杂任务做得稳，常常更依赖更好的 harness。

        原因有 5 个：

        1. **好 harness 会替模型分担认知负担**
           比如 plan 工具、todo 列表、memory、检索文档，本质上都在降低模型一次性思考的负担。
        2. **好 harness 会减少“无效自由度”**
           通过 schema、lint、tests、权限、工具契约，把模型从“什么都可能乱做”收缩到“在一个可验证空间里做事”。
        3. **好 harness 会把复杂任务拆成一串小任务**
           单个模型也许不擅长直接完成一个超长任务，但擅长完成 20 个结构化的小步骤。
        4. **好 harness 会把错误暴露得更早**
           如果 agent 能看到失败测试、日志、trace、UI 差异，它就更容易修正，而不是带着幻觉一路跑偏。
        5. **好 harness 会把外部系统变成“可借力的思维器官”**
           检索、数据库、代码执行、浏览器、规划器、子代理，都在扩展模型的有效能力边界。

        这也是为什么 LangChain 在 2026 年开始更明确地把 Deep Agents 叫做一种 **agent harness**：  
        它强调的不是“模型本身更神”，而是：

        - planning
        - delegation
        - context management
        - long-term memory
        - code execution
        - human-in-the-loop

        这些东西组合起来，才让 agent 真正能做复杂工作。

        ### 最适合课堂上讲的一句总结

        你可以把这一段收束成一句特别有力的话：

        > Prompt engineering 是在优化“怎么说”；  
        > Context engineering 是在优化“给它看什么”；  
        > Harness engineering 是在优化“把它放进什么系统里工作”。

        再进一步，就是这句：

        > 一个能力一般的模型，放进一套优秀的 harness，往往也能完成复杂任务；  
        > 一个很强的模型，如果没有 harness，常常只能做出惊艳 demo，却很难稳定落地。
        """
    ),
    md_cell(
        """
        ## 8. 参考资料

        OpenClaw：

        - Architecture  
          https://openclaw.cc/en/concepts/architecture
        - Core Concepts  
          https://openclaw.cc/en/concepts/
        - Agent  
          https://openclaw.cc/en/concepts/agent
        - Agent Loop（中文页，信息更细）  
          https://openclaw.cc/concepts/agent-loop

        ReAct：

        - 官方项目页  
          https://react-lm.github.io/
        - 论文：*ReAct: Synergizing Reasoning and Acting in Language Models*  
          https://arxiv.org/abs/2210.03629

        OpenRouter：

        - Quickstart  
          https://openrouter.ai/docs/quickstart
        - API Reference Overview  
          https://openrouter.ai/docs/api-reference/overview
        - Create a chat completion  
          https://openrouter.ai/docs/api-reference/chat-completion
        - Authentication  
          https://openrouter.ai/docs/api-reference/authentication

        Prompt / Context / Harness Engineering：

        - OpenAI Prompt Engineering Guide  
          https://platform.openai.com/docs/guides/prompt-engineering
        - OpenAI Help: Best practices for prompt engineering with the OpenAI API  
          https://help.openai.com/en/articles/6654000-comprehensive-step-by-step-guide-to-prompt-engineering-with-chatgpt
        - Anthropic: Effective context engineering for AI agents  
          https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents
        - Anthropic: Effective harnesses for long-running agents  
          https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents
        - OpenAI: Harness engineering: leveraging Codex in an agent-first world  
          https://openai.com/index/harness-engineering/
        - OpenAI: Unlocking the Codex harness: how we built the App Server  
          https://openai.com/index/unlocking-the-codex-harness/
        - LangChain: The Anatomy of an Agent Harness  
          https://blog.langchain.com/the-anatomy-of-an-agent-harness/
        - LangChain Deep Agents  
          https://www.langchain.com/deep-agents

        说明：

        - OpenClaw 相关描述以文档页的明确内容为主，图中结构是归纳整理，不是官方原图照搬
        - OpenRouter 调用部分的默认入口现在按其官方 API 文档设置为 `https://openrouter.ai/api/v1/chat/completions`
        - `openrouter.fans` 这类镜像如果返回 `403 / 1010`，通常表示网关侧拒绝脚本访问
        - 关于 “prompt -> context -> harness” 的这段演进描述，其中：
          - prompt engineering 参考 OpenAI 官方指南
          - context engineering 参考 Anthropic 官方工程文章
          - harness engineering 参考 OpenAI / Anthropic / LangChain 近几个月的官方工程文章与产品页面
        """
    ),
]


notebook = {
    "cells": cells,
    "metadata": {
        "kernelspec": {
            "display_name": "Python 3",
            "language": "python",
            "name": "python3",
        },
        "language_info": {
            "name": "python",
            "version": "3.11",
        },
    },
    "nbformat": 4,
    "nbformat_minor": 5,
}


NOTEBOOK_PATH.write_text(
    json.dumps(notebook, ensure_ascii=False, indent=2) + "\n",
    encoding="utf-8",
)

print(f"Wrote {NOTEBOOK_PATH}")
