import json
import textwrap
from pathlib import Path


ROOT = Path(__file__).resolve().parent
NOTEBOOK_PATH = ROOT / "chapter1_agent_history_perceptron_to_llm.ipynb"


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
        # Chapter 1: 从 Perceptron 到 LLM，再到 Agent

        这份 notebook 面向“对 AI 和 Agent 还不熟”的学习者，目标不是一上来堆公式，而是先建立一条清晰的历史主线：

        **Perceptron -> 多层神经网络 -> LSTM -> Transformer -> GPT -> 当代 LLM / Agent**

        你可以把它当成一堂课的讲义草稿，也可以直接拿去课堂里边讲边跑。

        ## 这章希望大家带走什么

        1. 为什么 AI 模型会从“手工特征 + 浅层模型”一路演化到大模型。
        2. 每一代范式到底解决了上一代的什么痛点。
        3. 每一代方法为什么又会遇到新的瓶颈。
        4. 为什么今天谈 Agent 时，底座通常是 LLM，而不是传统分类器或早期 RNN。

        ## 使用建议

        - 先按顺序完整跑一遍。
        - 每个代码单元都留了几个参数，适合现场改一改再重跑。
        - 这份 notebook 的代码故意保持“教学味”，追求可读性，不追求工程最优。
        """
    ),
    md_cell(
        """
        ## 资料来源与说明

        这份内容结合了经典论文与 2026 年 4 月仍可访问的官方资料页。历史部分尽量用原始论文或官方出版页面；“当前 LLM 生态”部分则参考各家官方文档。

        你在讲课时可以明确告诉学生：

        > 历史主线相对稳定，但“当前有哪些领先模型”变化很快，所以这一部分一定要看最新官方文档。
        """
    ),
    code_cell(
        """
        import math
        import random
        from collections import Counter, defaultdict

        SEED = 7
        random.seed(SEED)

        try:
            from IPython.display import HTML, SVG, Markdown, display
        except ImportError:
            HTML = SVG = Markdown = display = None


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


        def softmax(values):
            m = max(values)
            exps = [math.exp(v - m) for v in values]
            total = sum(exps)
            return [v / total for v in exps]


        def sigmoid(x):
            x = max(min(x, 60), -60)
            return 1 / (1 + math.exp(-x))


        def color_mix(value, low=(239, 68, 68), high=(59, 130, 246)):
            value = max(0.0, min(1.0, value))
            r = int(low[0] * (1 - value) + high[0] * value)
            g = int(low[1] * (1 - value) + high[1] * value)
            b = int(low[2] * (1 - value) + high[2] * value)
            return f"rgb({r},{g},{b})"


        def line_chart_svg(series_map, width=620, height=280, title=""):
            left, right, top, bottom = 60, 20, 35, 40
            inner_w = width - left - right
            inner_h = height - top - bottom
            all_points = [p for series in series_map.values() for p in series]
            xs = [p[0] for p in all_points]
            ys = [p[1] for p in all_points]
            min_x, max_x = min(xs), max(xs)
            min_y, max_y = min(ys), max(ys)
            if max_x == min_x:
                max_x += 1
            if max_y == min_y:
                max_y += 1

            def sx(x):
                return left + (x - min_x) / (max_x - min_x) * inner_w

            def sy(y):
                return top + inner_h - (y - min_y) / (max_y - min_y) * inner_h

            palette = ["#2563eb", "#dc2626", "#16a34a", "#9333ea", "#ea580c"]
            parts = [
                f'<svg viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="max-width:100%; height:auto; display:block;" xmlns="http://www.w3.org/2000/svg">',
                '<rect width="100%" height="100%" fill="#ffffff"/>',
                f'<text x="{width/2}" y="22" text-anchor="middle" font-size="16" font-weight="700">{title}</text>',
                f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top+inner_h}" stroke="#111827" stroke-width="1.5"/>',
                f'<line x1="{left}" y1="{top+inner_h}" x2="{left+inner_w}" y2="{top+inner_h}" stroke="#111827" stroke-width="1.5"/>',
            ]

            for i in range(5):
                y_value = min_y + (max_y - min_y) * i / 4
                y = sy(y_value)
                parts.append(f'<line x1="{left}" y1="{y}" x2="{left+inner_w}" y2="{y}" stroke="#e5e7eb" stroke-width="1"/>')
                parts.append(f'<text x="{left-8}" y="{y+4}" text-anchor="end" font-size="10" fill="#374151">{y_value:.2f}</text>')

            for idx, (name, series) in enumerate(series_map.items()):
                color = palette[idx % len(palette)]
                poly = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in series)
                parts.append(f'<polyline fill="none" stroke="{color}" stroke-width="3" points="{poly}"/>')
                lx = width - 180
                ly = 24 + idx * 18
                parts.append(f'<line x1="{lx}" y1="{ly}" x2="{lx+24}" y2="{ly}" stroke="{color}" stroke-width="3"/>')
                parts.append(f'<text x="{lx+30}" y="{ly+4}" font-size="11" fill="#111827">{name}</text>')

            parts.append("</svg>")
            return "".join(parts)


        def heatmap_svg(tokens, matrix, title="Attention heatmap", cell=52):
            n = len(tokens)
            left = 110
            top = 90
            width = left + n * cell + 40
            height = top + n * cell + 50
            parts = [
                f'<svg viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="max-width:100%; height:auto; display:block;" xmlns="http://www.w3.org/2000/svg">',
                '<rect width="100%" height="100%" fill="#ffffff"/>',
                f'<text x="{width/2}" y="28" text-anchor="middle" font-size="18" font-weight="700">{title}</text>',
            ]

            for j, token in enumerate(tokens):
                x = left + j * cell + cell / 2
                parts.append(f'<text x="{x}" y="{top-18}" text-anchor="middle" font-size="12" fill="#111827">{token}</text>')

            for i, token in enumerate(tokens):
                y = top + i * cell + cell / 2 + 4
                parts.append(f'<text x="{left-12}" y="{y}" text-anchor="end" font-size="12" fill="#111827">{token}</text>')
                for j in range(n):
                    value = matrix[i][j]
                    color = color_mix(value, low=(255, 245, 235), high=(37, 99, 235))
                    x = left + j * cell
                    y_box = top + i * cell
                    parts.append(f'<rect x="{x}" y="{y_box}" width="{cell}" height="{cell}" fill="{color}" stroke="#ffffff"/>')
                    text_color = "#ffffff" if value > 0.55 else "#111827"
                    parts.append(f'<text x="{x + cell/2}" y="{y_box + cell/2 + 4}" text-anchor="middle" font-size="11" fill="{text_color}">{value:.2f}</text>')

            parts.append("</svg>")
            return "".join(parts)
        """
    ),
    md_cell(
        """
        ## 1. 时间线总览

        先别急着看细节，先看大图景：

        - **1958: Perceptron**
          让机器学会“线性地分一分”。
        - **1980s: 多层神经网络 + Backprop**
          让模型能学非线性、能堆更深的表示。
        - **1997: LSTM**
          让网络处理序列时不那么容易“忘得太快”。
        - **2017: Transformer**
          用 attention 解决长距离依赖和并行训练问题。
        - **2018-2023: GPT 系列与大规模预训练**
          把“下一词预测”做到了一个新规模。
        - **2024-2026: 多模态、工具调用、长上下文、推理模型、Agent**
          模型不只是“会说话”，而是开始“会调用工具、会规划、会执行”。
        """
    ),
    code_cell(
        """
        events = [
            ("1958", "Perceptron", "线性分类的起点", "#f97316"),
            ("1969", "XOR / 局限暴露", "单层感知机不能表达非线性边界", "#ef4444"),
            ("1986", "Backprop", "多层网络可训练", "#16a34a"),
            ("1997", "LSTM", "缓解长期依赖问题", "#0ea5e9"),
            ("2017", "Transformer", "Attention 成为主角", "#2563eb"),
            ("2020", "GPT-3", "大规模预训练爆发", "#7c3aed"),
            ("2022+", "ChatGPT / Agent", "对话、工具、工作流", "#9333ea"),
        ]

        width = 1180
        height = 300
        start_x = 70
        end_x = width - 70
        y = 160
        step = (end_x - start_x) / (len(events) - 1)

        parts = [
            f'<svg viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="max-width:100%; height:auto; display:block;" xmlns="http://www.w3.org/2000/svg">',
            '<rect width="100%" height="100%" fill="#fffdf7"/>',
            '<line x1="70" y1="160" x2="1110" y2="160" stroke="#111827" stroke-width="4"/>',
            '<text x="590" y="28" text-anchor="middle" font-size="22" font-weight="700">Neural AI 的主线演进</text>',
            '<text x="590" y="52" text-anchor="middle" font-size="13" fill="#4b5563">每一代方法都在回答上一代留下的问题</text>',
        ]

        for idx, (year, title, note, color) in enumerate(events):
            x = start_x + idx * step
            up = (idx % 2 == 0)
            box_y = 72 if up else 202
            parts.append(f'<circle cx="{x}" cy="{y}" r="8" fill="{color}" stroke="#ffffff" stroke-width="2"/>')
            parts.append(f'<line x1="{x}" y1="{y}" x2="{x}" y2="{box_y + (58 if up else 0)}" stroke="{color}" stroke-width="2"/>')
            parts.append(f'<rect x="{x-70}" y="{box_y}" width="140" height="58" rx="12" fill="{color}" opacity="0.12" stroke="{color}" stroke-width="2"/>')
            parts.append(f'<text x="{x}" y="{box_y+18}" text-anchor="middle" font-size="13" font-weight="700" fill="#111827">{year}</text>')
            parts.append(f'<text x="{x}" y="{box_y+34}" text-anchor="middle" font-size="12" fill="#111827">{title}</text>')
            parts.append(f'<text x="{x}" y="{box_y+49}" text-anchor="middle" font-size="10" fill="#374151">{note}</text>')

        parts.append("</svg>")
        show_svg("".join(parts))
        """
    ),
    md_cell(
        """
        ## 2. Perceptron: 机器第一次“学会分界线”

        Frank Rosenblatt 在 1958 年提出感知机。直觉上，它做的事非常像：

        - 给每个输入一个权重。
        - 把加权和算出来。
        - 超过阈值就判成 1，否则判成 0。

        数学形式非常朴素：

        $$
        y = \\mathrm{step}(w \\cdot x + b)
        $$

        这件事为什么重要？

        - 它不是人工把规则全写死，而是**从数据中调整参数**。
        - 它让“学习系统”第一次变成了清晰的工程对象。

        但它很快遇到一个经典问题：

        - **只能学线性可分的问题**
        - 像 XOR 这种需要“弯一下分界线”的任务，单层感知机无能为力

        下面先看它成功处理 OR，再看它在 XOR 上失败。
        """
    ),
    md_cell(
        """
        ### 先把 OR 和 XOR 讲直观

        对刚接触 AI 的同学来说，这里最容易混的是：**OR 和 XOR 到底分别要求模型输出什么？**

        **OR（逻辑或）** 的意思是：

        > 只要两个输入里**至少有一个是 1**，输出就是 1；只有两个都为 0 时，输出才是 0。

        | x1 | x2 | OR 输出 |
        | --- | --- | --- |
        | 0 | 0 | 0 |
        | 0 | 1 | 1 |
        | 1 | 0 | 1 |
        | 1 | 1 | 1 |

        **XOR（异或）** 的意思是：

        > 只有两个输入里**恰好一个是 1** 时，输出才是 1；如果两个一样，就输出 0。

        | x1 | x2 | XOR 输出 |
        | --- | --- | --- |
        | 0 | 0 | 0 |
        | 0 | 1 | 1 |
        | 1 | 0 | 1 |
        | 1 | 1 | 0 |

        如果把 4 个输入点画在平面上：

        - `(0,0)` 是左下角
        - `(0,1)` 是左上角
        - `(1,0)` 是右下角
        - `(1,1)` 是右上角

        那么：

        - **OR** 的正类是 `[(0,1), (1,0), (1,1)]`，负类只有 `[(0,0)]`
        - **XOR** 的正类是 `[(0,1), (1,0)]`，负类是 `[(0,0), (1,1)]`

        这就是关键区别：

        - 对 **OR** 来说，你可以画一条直线，把 `(0,0)` 单独隔开，所以单层 perceptron 做得到。
        - 对 **XOR** 来说，两个正类点在对角线上，两个负类点在另一条对角线上，**一条直线没法把它们分开**，所以单层 perceptron 做不到。

        换句话说：

        > Perceptron 不是“不会训练”，而是“它的表达能力就只够画一条直线”。
        """
    ),
    code_cell(
        """
        def train_perceptron(samples, labels, epochs=20, lr=0.2):
            weights = [0.0, 0.0]
            bias = 0.0
            history = []
            for epoch in range(epochs):
                mistakes = 0
                for (x1, x2), y in zip(samples, labels):
                    activation = weights[0] * x1 + weights[1] * x2 + bias
                    pred = 1 if activation >= 0 else 0
                    error = y - pred
                    if error != 0:
                        mistakes += 1
                    weights[0] += lr * error * x1
                    weights[1] += lr * error * x2
                    bias += lr * error
                history.append((epoch + 1, mistakes))
            return weights, bias, history


        def render_perceptron_panel(samples, labels, weights, bias, title):
            width, height = 360, 320
            margin = 40
            grid = 18
            parts = [
                f'<svg viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="max-width:100%; height:auto; display:block;" xmlns="http://www.w3.org/2000/svg">',
                '<rect width="100%" height="100%" fill="#ffffff"/>',
                f'<text x="{width/2}" y="24" text-anchor="middle" font-size="18" font-weight="700">{title}</text>',
            ]

            def to_svg(x, y):
                px = margin + (x + 0.2) / 1.4 * (width - 2 * margin)
                py = height - margin - (y + 0.2) / 1.4 * (height - 2 * margin)
                return px, py

            for gx in range(grid):
                for gy in range(grid):
                    x = -0.2 + gx / (grid - 1) * 1.4
                    y = -0.2 + gy / (grid - 1) * 1.4
                    pred = 1 if weights[0] * x + weights[1] * y + bias >= 0 else 0
                    color = "#dbeafe" if pred == 1 else "#fee2e2"
                    px, py = to_svg(x, y)
                    rect_w = (width - 2 * margin) / grid + 1
                    rect_h = (height - 2 * margin) / grid + 1
                    parts.append(
                        f'<rect x="{px - rect_w/2}" y="{py - rect_h/2}" width="{rect_w}" height="{rect_h}" fill="{color}" opacity="0.75"/>'
                    )

            parts.append(f'<line x1="{margin}" y1="{height-margin}" x2="{width-margin}" y2="{height-margin}" stroke="#111827"/>')
            parts.append(f'<line x1="{margin}" y1="{margin}" x2="{margin}" y2="{height-margin}" stroke="#111827"/>')

            for (x, y), label in zip(samples, labels):
                px, py = to_svg(x, y)
                fill = "#2563eb" if label == 1 else "#dc2626"
                pred = 1 if weights[0] * x + weights[1] * y + bias >= 0 else 0
                stroke = "#111827" if pred == label else "#f59e0b"
                parts.append(f'<circle cx="{px}" cy="{py}" r="11" fill="{fill}" stroke="{stroke}" stroke-width="3"/>')
                parts.append(f'<text x="{px}" y="{py+4}" text-anchor="middle" font-size="11" fill="#ffffff">{label}</text>')

            parts.append("</svg>")
            return "".join(parts)


        datasets = {
            "OR": ([(0, 0), (0, 1), (1, 0), (1, 1)], [0, 1, 1, 1]),
            "XOR": ([(0, 0), (0, 1), (1, 0), (1, 1)], [0, 1, 1, 0]),
        }

        result_html = []
        for name, (samples, labels) in datasets.items():
            weights, bias, history = train_perceptron(samples, labels, epochs=20, lr=0.2)
            preds = [1 if weights[0] * x + weights[1] * y + bias >= 0 else 0 for x, y in samples]
            accuracy = sum(int(p == y) for p, y in zip(preds, labels)) / len(labels)
            svg = render_perceptron_panel(samples, labels, weights, bias, f"{name} 数据集")
            table = "<br>".join(
                f"输入={sample}, 标签={label}, 预测={pred}"
                for sample, label, pred in zip(samples, labels, preds)
            )
            result_html.append(
                f'''
                <div style="flex:1; min-width:380px; padding:8px 10px; border:1px solid #e5e7eb; border-radius:16px; background:#fafafa;">
                  {svg}
                  <div style="padding:6px 10px 12px 10px; font-size:14px; line-height:1.6;">
                    <b>最终权重</b>: {weights}, bias={bias:.2f}<br>
                    <b>训练准确率</b>: {accuracy:.0%}<br>
                    <b>样本预测</b><br>{table}
                  </div>
                </div>
                '''
            )

        show_html(
            "<div style='display:flex; gap:16px; flex-wrap:wrap; align-items:flex-start;'>"
            + "".join(result_html)
            + "</div>"
        )

        print("你可以试着把 epochs 或 lr 改掉再重跑。观察：OR 很快收敛，而 XOR 的单条直线永远不够。")
        """
    ),
    md_cell(
        """
        ### Perceptron 的启发与局限

        这一步可以给初学者一个非常重要的感觉：

        - **启发**: 学习 = 调参数，不必把规则一条条写死。
        - **局限**: 如果表达能力太弱，训练再久也学不会。

        这正是下一代方法出现的原因：

        > 既然一条直线不够，那我们能不能堆多层，让模型自己学出弯曲的决策边界？
        """
    ),
    md_cell(
        """
        ## 3. 多层神经网络: 不是“更多节点”，而是“更多表示层次”

        1980 年代，多层神经网络重新受到重视，关键原因是 **backpropagation（反向传播）** 的训练方法开始流行。

        直觉上，多层网络做了两件事：

        - 第一层先把输入变形成更有用的表示。
        - 后面的层在这些表示上继续组合、提炼。

        这样模型就不再局限于“一刀切”的直线，而能学到更复杂的边界。

        下面我们用一个只有 2 个输入的小网络，直接学习 XOR。
        """
    ),
    code_cell(
        """
        def init_matrix(rows, cols, scale=1.0):
            return [[random.uniform(-scale, scale) for _ in range(cols)] for _ in range(rows)]


        def xor_network_demo(hidden_size=4, epochs=4000, lr=0.8):
            samples = [(0.0, 0.0), (0.0, 1.0), (1.0, 0.0), (1.0, 1.0)]
            labels = [0.0, 1.0, 1.0, 0.0]

            w1 = init_matrix(2, hidden_size, scale=1.0)
            b1 = [0.0 for _ in range(hidden_size)]
            w2 = [random.uniform(-1.0, 1.0) for _ in range(hidden_size)]
            b2 = 0.0
            loss_history = []

            for epoch in range(epochs):
                total_loss = 0.0
                for (x1, x2), y in zip(samples, labels):
                    x = [x1, x2]
                    hidden_raw = [
                        x[0] * w1[0][j] + x[1] * w1[1][j] + b1[j]
                        for j in range(hidden_size)
                    ]
                    hidden = [sigmoid(v) for v in hidden_raw]
                    out_raw = sum(hidden[j] * w2[j] for j in range(hidden_size)) + b2
                    out = sigmoid(out_raw)
                    loss = (out - y) ** 2
                    total_loss += loss

                    delta_out = 2 * (out - y) * out * (1 - out)
                    delta_hidden = [
                        delta_out * w2[j] * hidden[j] * (1 - hidden[j])
                        for j in range(hidden_size)
                    ]

                    for j in range(hidden_size):
                        w2[j] -= lr * delta_out * hidden[j]
                    b2 -= lr * delta_out

                    for j in range(hidden_size):
                        w1[0][j] -= lr * delta_hidden[j] * x[0]
                        w1[1][j] -= lr * delta_hidden[j] * x[1]
                        b1[j] -= lr * delta_hidden[j]

                if epoch % 100 == 0 or epoch == epochs - 1:
                    loss_history.append((epoch, total_loss / len(samples)))

            def predict(x1, x2):
                hidden = [
                    sigmoid(x1 * w1[0][j] + x2 * w1[1][j] + b1[j])
                    for j in range(hidden_size)
                ]
                out = sigmoid(sum(hidden[j] * w2[j] for j in range(hidden_size)) + b2)
                return out

            preds = [predict(x1, x2) for x1, x2 in samples]
            return preds, loss_history, predict


        def render_nn_boundary(predict_fn, title):
            width, height = 360, 320
            margin = 40
            grid = 26
            parts = [
                f'<svg viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="max-width:100%; height:auto; display:block;" xmlns="http://www.w3.org/2000/svg">',
                '<rect width="100%" height="100%" fill="#ffffff"/>',
                f'<text x="{width/2}" y="24" text-anchor="middle" font-size="18" font-weight="700">{title}</text>',
            ]

            def to_svg(x, y):
                px = margin + (x + 0.2) / 1.4 * (width - 2 * margin)
                py = height - margin - (y + 0.2) / 1.4 * (height - 2 * margin)
                return px, py

            for gx in range(grid):
                for gy in range(grid):
                    x = -0.2 + gx / (grid - 1) * 1.4
                    y = -0.2 + gy / (grid - 1) * 1.4
                    prob = predict_fn(x, y)
                    color = color_mix(prob)
                    px, py = to_svg(x, y)
                    rect_w = (width - 2 * margin) / grid + 1
                    rect_h = (height - 2 * margin) / grid + 1
                    parts.append(
                        f'<rect x="{px - rect_w/2}" y="{py - rect_h/2}" width="{rect_w}" height="{rect_h}" fill="{color}" opacity="0.82"/>'
                    )

            samples = [(0, 0), (0, 1), (1, 0), (1, 1)]
            labels = [0, 1, 1, 0]
            for (x, y), label in zip(samples, labels):
                px, py = to_svg(x, y)
                fill = "#111827" if label == 0 else "#ffffff"
                stroke = "#111827"
                parts.append(f'<circle cx="{px}" cy="{py}" r="11" fill="{fill}" stroke="{stroke}" stroke-width="2.5"/>')
                parts.append(f'<text x="{px}" y="{py+4}" text-anchor="middle" font-size="11" fill="{"#ffffff" if label == 0 else "#111827"}">{label}</text>')

            parts.append("</svg>")
            return "".join(parts)


        preds, loss_history, predict = xor_network_demo(hidden_size=4, epochs=4000, lr=0.8)
        boundary_svg = render_nn_boundary(predict, "两层网络学 XOR")
        loss_svg = line_chart_svg({"MSE loss": loss_history}, width=620, height=260, title="训练损失下降")

        rows = []
        for sample, prob in zip([(0, 0), (0, 1), (1, 0), (1, 1)], preds):
            rows.append(f"<tr><td>{sample}</td><td>{prob:.4f}</td><td>{int(prob >= 0.5)}</td></tr>")

        show_html(
            f'''
            <div style="display:grid; gap:16px; align-items:flex-start;">
              <div style="padding:8px 10px; border:1px solid #e5e7eb; border-radius:16px; background:#fafafa; overflow:hidden;">{boundary_svg}</div>
              <div style="padding:8px 10px; border:1px solid #e5e7eb; border-radius:16px; background:#fafafa; overflow:hidden;">{loss_svg}</div>
            </div>
            <table style="margin-top:14px; border-collapse:collapse; font-size:14px;">
              <tr><th style="border:1px solid #d1d5db; padding:6px 10px;">输入</th><th style="border:1px solid #d1d5db; padding:6px 10px;">输出概率</th><th style="border:1px solid #d1d5db; padding:6px 10px;">阈值后类别</th></tr>
              {"".join(rows)}
            </table>
            '''
        )

        print("观察：隐藏层让模型能先把输入重新表示，再在新表示空间里完成分类。")
        """
    ),
    md_cell(
        """
        ### 多层网络为什么重要

        这一代真正带来的不是“参数更多”本身，而是：

        - **非线性表达能力**
        - **分层表示学习**
        - **更强的通用逼近能力**

        但到了文本、语音、时间序列这些任务时，新的问题又出现了：

        - 输入不再是固定长度向量，而是**有顺序的序列**
        - 句子前面出现的信息，后面还需要记住

        于是，研究重点从“怎么表达复杂函数”，转向了“怎么处理序列和记忆”。
        """
    ),
    md_cell(
        """
        ## 4. LSTM: 让模型不要忘得太快

        普通 RNN 的一个核心问题是：信息在很多时间步里反复传递时，容易逐渐衰减，训练时梯度也容易消失或爆炸。

        LSTM（Long Short-Term Memory）在 1997 年提出，核心思想非常朴素：

        - 不是把所有信息都塞进一个黑盒状态里反复搅拌
        - 而是显式加上“门”
        - 让模型学会：
          - **忘掉什么**
          - **写入什么**
          - **读出什么**

        下面这个小实验不是严格训练一个 LSTM，而是用简化版本直观演示：

        > 普通 RNN 的记忆通常会更快衰减；带门控的记忆通路可以保留更久。
        """
    ),
    code_cell(
        """
        def toy_rnn_impulse(alpha=0.65, steps=30):
            h = 0.0
            values = []
            for t in range(steps):
                x = 1.0 if t == 0 else 0.0
                h = math.tanh(alpha * h + x)
                values.append((t, h))
            return values


        def toy_lstm_impulse(forget=0.97, output_gate=0.9, steps=30):
            c = 0.0
            values = []
            for t in range(steps):
                x = 1.0 if t == 0 else 0.0
                input_gate = 1.0 if t == 0 else 0.0
                c = forget * c + input_gate * x
                h = output_gate * math.tanh(c)
                values.append((t, h))
            return values


        rnn_series = toy_rnn_impulse(alpha=0.65, steps=30)
        lstm_series = toy_lstm_impulse(forget=0.97, output_gate=0.9, steps=30)

        show_svg(
            line_chart_svg(
                {
                    "普通 RNN 隐状态": rnn_series,
                    "带门控的 LSTM 风格状态": lstm_series,
                },
                title="同样记住第 0 步输入，谁能撑得更久？",
            )
        )

        print("提示：把 alpha 调小，RNN 会更快遗忘；把 forget 调到更接近 1，LSTM 风格记忆会保留更久。")
        """
    ),
    md_cell(
        """
        ### 为什么 LSTM 在历史上是关键一步

        在 Transformer 出现之前，LSTM/GRU 一度是处理序列任务的主力：

        - 语音识别
        - 机器翻译
        - 文本生成
        - 时间序列建模

        但它也有明显限制：

        - 序列通常要一步一步处理，**并行性差**
        - 序列很长时，信息传递路径仍然长
        - 训练效率和长上下文建模都不理想

        于是问题进一步升级为：

        > 有没有一种机制，能让任意两个位置之间“更直接地看见彼此”？
        """
    ),
    md_cell(
        """
        ## 5. Transformer: Attention 改变了游戏规则

        Transformer 在 2017 年提出时，最重要的思想可以浓缩成一句话：

        > 序列中的每个 token，不必只依赖前一个隐藏状态；它可以直接对全序列做“有选择的关注”。

        这就是 **self-attention**：

        $$
        \\mathrm{Attention}(Q, K, V) = \\mathrm{softmax}(QK^T / \\sqrt{d_k})V
        $$

        如果你第一次看到这个公式，可以先忽略符号，抓住直觉：

        - **Q（Query）**: 我现在在找什么
        - **K（Key）**: 我身上有什么可被匹配的信息
        - **V（Value）**: 一旦匹配上，我真正把什么信息拿走

        下面的热力图是一个“手工构造的玩具例子”，不是训练得到的真实大模型权重。目的只有一个：

        > 让大家看懂 attention 的“按相关性分配注意力”这件事。
        """
    ),
    md_cell(
        """
        ### 先看整体架构，再看热力图

        只看热力图，很多初学者会知道“模型在看哪里”，但还是不知道这件事在 Transformer 整体里处于哪一层。所以下面先放两张结构图：

        1. **经典 Transformer 总图**
           这张图对应 2017 年最经典的 encoder-decoder Transformer 结构。你可以先让学生抓住几个大块：
           - 输入先变成 embedding，并叠加位置编码
           - 中间反复堆叠 attention、残差、归一化、前馈网络
           - 输出端再经过线性层和 softmax 变成概率分布
        2. **Multi-Head Attention 模块图**
           这张图更适合解释 “Q / K / V 是怎么进 attention 的”。

        讲课时可以顺手提醒一句：

        > GPT 不是把这整张图原封不动拿去用，而是主要采用其中的 **decoder-only** 路线。

        <div style="display:grid; gap:18px; margin-top:12px;">
          <div>
            <img src="assets/transformer_full_architecture.png" alt="Transformer full architecture" style="max-width:100%; width:920px; border:1px solid #e5e7eb; border-radius:16px; background:#fff;" />
          </div>
          <div>
            <img src="assets/transformer_multiheaded_attention_module.png" alt="Transformer multiheaded attention module" style="max-width:100%; width:920px; border:1px solid #e5e7eb; border-radius:16px; background:#fff;" />
          </div>
        </div>

        图片来源（Wikimedia Commons）：

        - https://commons.wikimedia.org/wiki/File:Transformer,_full_architecture.png
        - https://commons.wikimedia.org/wiki/File:Transformer_architecture_-_Multiheaded_Attention_module.png
        """
    ),
    md_cell(
        """
        ### 这张 attention 热力图到底该怎么看

        下面这张图虽然是玩具例子，但读法和真实模型的单头 attention 热力图是一样的。

        你可以按这个顺序带学生读图：

        1. **先看横轴**
           横轴的每一列，是“被关注的 token”，也就是可以被当前词参考的信息来源。
        2. **再看纵轴**
           纵轴的每一行，是“当前正在发出 query 的 token”。
        3. **再看单元格数值和颜色**
           第 `i` 行、第 `j` 列的数字，表示第 `i` 个 token 分给第 `j` 个 token 的注意力权重。
           颜色越深，表示权重越高。
        4. **再看每一行加总**
           每一行都经过 softmax，所以一整行加起来大约是 1。
           这意味着：当前 token 会把自己的“注意力预算”分配给不同位置。
        5. **最后再解释语言现象**
           比如代词“他”如果高度关注“小明”，就说明模型在当前这一个 attention head 里，把“小明”当成了重要的先行词线索。

        这张图最适合讲明白的，不是“模型已经理解语言的一切”，而是：

        > attention 让模型可以显式地、按权重地，从序列中不同位置拿信息。

        还要提醒学生两点：

        - 真实大模型里通常不止一个 head，也不止一层，所以不会只靠这一张图解释全部行为。
        - 注意力高不等于“唯一原因”，它只是模型内部信息流的一部分观察窗口。
        """
    ),
    code_cell(
        """
        tokens = ["小明", "把", "球", "递给", "小红", "因为", "他", "要", "离开"]

        query_embeddings = {
            "小明": [1.5, 2.0, 0.0, 1.5, 0.0, 0.0],
            "把":   [0.1, 0.0, 0.0, 0.0, 0.0, 0.0],
            "球":   [0.0, 0.0, 0.0, 0.0, 2.0, 0.0],
            "递给": [0.3, 0.0, 0.0, 0.0, 0.5, 0.0],
            "小红": [1.5, 0.0, 2.0, 0.0, 1.0, 0.0],
            "因为": [0.1, 0.0, 0.0, 0.0, 0.0, 0.0],
            "他":   [2.0, 5.0, 0.0, 1.5, 0.0, 0.0],  # 代词在“找一个男性主体”
            "要":   [0.1, 0.0, 0.0, 0.0, 0.0, 0.0],
            "离开": [0.5, 1.0, 0.0, 2.0, 0.0, 0.0],
        }

        key_embeddings = {
            "小明": [2.0, 5.0, 0.0, 2.0, 0.0, 0.0],
            "把":   [0.1, 0.0, 0.0, 0.0, 0.0, 0.0],
            "球":   [0.0, 0.0, 0.0, 0.0, 3.0, 0.0],
            "递给": [0.4, 0.0, 0.0, 0.0, 0.8, 0.0],
            "小红": [2.0, 0.0, 5.0, 0.0, 1.0, 0.0],
            "因为": [0.1, 0.0, 0.0, 0.0, 0.0, 0.0],
            "他":   [0.5, 1.0, 0.0, 0.0, 0.0, 0.5],  # 作为 key 时，不希望它压过真正先行词
            "要":   [0.1, 0.0, 0.0, 0.0, 0.0, 0.0],
            "离开": [0.5, 1.0, 0.0, 2.0, 0.0, 0.0],
        }


        def dot(a, b):
            return sum(x * y for x, y in zip(a, b))


        scores = []
        for q_token in tokens:
            q = query_embeddings[q_token]
            row_scores = []
            for k_token in tokens:
                k = key_embeddings[k_token]
                row_scores.append(dot(q, k) / math.sqrt(len(q)))
            scores.append(softmax(row_scores))

        show_svg(heatmap_svg(tokens, scores, title="玩具 Self-Attention 热力图"))

        for query_token in ["小明", "他", "离开"]:
            row = scores[tokens.index(query_token)]
            ranked = sorted(zip(tokens, row), key=lambda x: x[1], reverse=True)
            print(f"当 query 是“{query_token}”时，最关注的 token 排序：")
            for token, weight in ranked[:4]:
                print(f"  {token}: {weight:.3f}")
            print(f"  本行权重总和: {sum(row):.3f}")
            print()
        """
    ),
    md_cell(
        """
        ### 把这张热力图讲成一段自然语言

        如果你在课堂上直接口述，可以这么讲：

        - “看横轴，它表示我可以去参考谁；看纵轴，它表示现在轮到谁在发问。”
        - “如果我们盯住‘他’这一行，就相当于在问：当模型处理到‘他’时，它会回头看前文里的谁？”
        - “在这个玩具例子里，‘他’对‘小明’的权重最高，所以我们说，这个 attention head 把‘小明’当作当前最值得参考的信息来源。”
        - “这就是 Transformer 和 RNN 很不一样的地方：它不是只能顺着时间一步一步传递，而是可以直接跨位置建立联系。”

        如果你想再往前讲一步，可以顺势引出 multi-head attention：

        - 一个 head 也许在看代词指代
        - 另一个 head 也许在看主谓关系
        - 还有一个 head 也许在看位置或句法模式

        这也是为什么 Transformer 往往不是“只会盯住一个地方”，而是可以并行学习多种关系。
        """
    ),
    md_cell(
        """
        ### Transformer 为什么碾压了前代序列模型

        它的优势主要有 4 个：

        1. **更容易并行**
           训练时不必严格一步一步递推。
        2. **长距离依赖路径更短**
           两个远距离 token 可以直接注意到彼此。
        3. **可扩展性极强**
           更适合吃更多数据、更多算力、更多参数。
        4. **统一性强**
           文本、图像、音频、多模态都能往 token 化 / attention 化的方向统一。

        当然它也有自己的代价：

        - 注意力计算在长上下文下成本高
        - 训练和推理都需要巨量算力与数据工程

        但历史证明，它非常适合“规模化”。
        """
    ),
    md_cell(
        """
        ## 6. GPT: 把“下一词预测”做大，能力就开始涌现

        GPT 路线可以粗略理解为：

        - 用 **Transformer 的 decoder-only 结构**
        - 做 **自回归 next-token prediction**
        - 在超大规模文本上预训练

        训练目标看起来很简单：

        $$
        \\max \\sum_t \\log p(x_t \\mid x_{<t})
        $$

        也就是：

        > 给定前文，尽量猜准下一个 token。

        这件事一旦做大，会发生什么？

        - 语言建模能力显著增强
        - 常识、格式模仿、代码、问答、推理等能力开始一起长出来
        - 再叠加指令微调、偏好优化、工具使用，就逐渐变成今天大家熟悉的对话式大模型
        """
    ),
    code_cell(
        """
        gpt_tokens = ["我", "想", "学习", "Agent", "原理"]
        n = len(gpt_tokens)
        mask = []
        for i in range(n):
            row = []
            for j in range(n):
                row.append(1.0 if j <= i else 0.0)
            mask.append(row)

        show_svg(heatmap_svg(gpt_tokens, mask, title="GPT 的因果掩码（只能看见当前位置及之前）", cell=70))
        print("这张图体现了 GPT 的核心约束：第 i 个 token 不能偷看未来。")
        """
    ),
    code_cell(
        """
        corpus = [
            "agent learns from feedback",
            "agent uses tools to act",
            "language models predict next tokens",
            "large language models can use tools",
            "agent planning needs memory and tools",
            "good prompts help language models act",
        ]


        def build_bigram_model(texts):
            counts = defaultdict(Counter)
            for text in texts:
                words = ["<BOS>"] + text.split() + ["<EOS>"]
                for a, b in zip(words, words[1:]):
                    counts[a][b] += 1
            probs = {}
            for word, counter in counts.items():
                total = sum(counter.values())
                probs[word] = {next_word: c / total for next_word, c in counter.items()}
            return probs


        def sample_from_distribution(dist):
            r = random.random()
            cumulative = 0.0
            last_key = None
            for key, prob in dist.items():
                cumulative += prob
                last_key = key
                if r <= cumulative:
                    return key
            return last_key


        def generate_text(model, start="<BOS>", max_steps=12):
            current = start
            out = []
            for _ in range(max_steps):
                dist = model.get(current)
                if not dist:
                    break
                nxt = sample_from_distribution(dist)
                if nxt == "<EOS>":
                    break
                out.append(nxt)
                current = nxt
            return " ".join(out)


        bigram = build_bigram_model(corpus)

        focus_word = "models"
        print(f"词 '{focus_word}' 后面最常见的下一个词分布：")
        for word, prob in sorted(bigram.get(focus_word, {}).items(), key=lambda x: x[1], reverse=True):
            print(f"  {word}: {prob:.2f}")

        print("\\n采样几次看看：")
        for _ in range(5):
            print(" ", generate_text(bigram))

        print("\\n这当然离真正的 GPT 很远，但它足够让初学者明白：语言模型本质上就是在建模“条件概率分布”。")
        """
    ),
    md_cell(
        """
        ### 从 GPT 到今天的 LLM，真正发生了什么

        很多人会误以为“今天的 LLM = 一个更大的 Transformer”。这只对了一半。

        更完整地说，今天的大模型通常是这几个层次叠在一起：

        | 层次 | 作用 |
        | --- | --- |
        | 大规模预训练 | 学语言、知识、模式 |
        | 指令微调（SFT） | 学会按人类任务格式回答 |
        | 偏好对齐（RLHF / DPO / RLAIF 等） | 更像人想要的回答风格 |
        | 工具调用 / Structured Outputs | 不只“说”，还能“做” |
        | 检索增强（RAG） | 把外部知识接进来 |
        | 长上下文 / 记忆 | 处理更长的工作流 |
        | 多模态 | 文本、图像、音频、视频一起处理 |
        | 推理 / Agentic 训练 | 更擅长规划、分解任务、执行多步流程 |

        所以今天谈 Agent 时，重点往往不在“再发明一个全新神经元”，而在：

        - 如何让模型可靠地调用工具
        - 如何管理上下文、状态和记忆
        - 如何把模型嵌入工作流
        - 如何评估、监控、回滚与部署
        """
    ),
    md_cell(
        """
        ## 7. 2026 年视角下的 LLM 生态：为什么说“百花齐放”

        截至 **2026 年 4 月 5 日**，主流官方资料显示，今天的 LLM 生态已经明显呈现“多路线并存”的状态：

        - **闭源 API 平台**
          OpenAI、Anthropic、Google 等持续推出更强的通用模型、推理模型、多模态模型和 agentic 能力。
        - **开源 / 开权重路线**
          Llama、Qwen、Mistral、DeepSeek、OpenAI 的开权重模型等，让“本地部署、私有化、蒸馏、微调”变得更现实。
        - **Dense 与 MoE 并存**
          不再只有一种参数组织方式。
        - **普通聊天模型与 reasoning 模型并存**
          一类追求低延迟，一类追求更强多步推理和 agent 工作流。
        - **纯文本与多模态并存**
          图像、音频、视频、网页、代码执行都在成为“默认能力”。

        这也意味着，给业务落地 Agent 时，问题不再只是“哪个模型最聪明”，而是：

        - 成本如何？
        - 延迟如何？
        - 是否支持工具调用 / structured output？
        - 是否支持私有部署？
        - 上下文长度够不够？
        - 是否方便审计与监控？
        """
    ),
    md_cell(
        """
        ### 一个更经典的 Agent 参考图：ReAct

        如果前面那种“模块框图”太抽象，一个更适合教学的参考图，其实是 **ReAct**（Reason + Act）这种经典 agent 工作流。

        这张图的好处是：

        - 它不是只列模块，而是直接展示了 **推理（Reasoning）** 和 **行动（Acting）** 的交替
        - 很容易讲明白 Agent 和普通聊天模型的差别
        - 也很自然地过渡到下一章：工具调用、观察反馈、循环执行、状态更新

        你可以把它口语化成一句话：

        > Agent 不只是“回答”，而是“想一步、做一步、看结果、再想下一步”。

        <div style="margin-top:12px;">
          <img src="assets/react_official_diagram.png" alt="Official ReAct diagram" style="max-width:100%; width:960px; border:1px solid #e5e7eb; border-radius:16px; background:#fff;" />
        </div>

        这张图讲课时可以重点指出：

        - **Thought**: 模型先产出中间推理
        - **Action**: 决定下一步去查什么、做什么
        - **Observation**: 环境或工具把结果返回给模型
        - **循环**: 模型根据新观察继续调整后续推理和动作

        所以把它和前面的 LLM 对比时，可以这么说：

        - 纯 LLM 更像“给定上下文，生成下一段文本”
        - ReAct 风格 Agent 更像“在外部世界里一边思考、一边行动、一边修正”

        这张图来自 ReAct 官方项目页：

        - https://react-lm.github.io/
        - 论文：https://arxiv.org/abs/2210.03629

        讲课提醒：

        - ReAct 是一个非常有代表性的 agent pattern，但不是唯一模式
        - 今天很多 Agent 系统还会额外叠加 RAG、长期记忆、工具路由、评估和安全策略
        """
    ),
    md_cell(
        """
        ## 8. 这一章可以怎么讲

        如果你要给完全不懂的人上课，我建议这样组织口头讲解：

        1. **先讲问题，不先讲公式**
           “上一代哪里不够用？”永远比“下一代公式长什么样”更容易听懂。
        2. **Perceptron 讲‘能学’但‘学不够’**
           OR vs XOR 的对比会非常直观。
        3. **多层网络讲‘表示层次’**
           强调隐藏层不是装饰，而是在“变换特征空间”。
        4. **LSTM 讲‘记忆和门控’**
           用“不要忘得太快”这个表述比直接背公式更有效。
        5. **Transformer 讲‘直接关注相关位置’**
           attention 热力图比公式更适合第一堂课。
        6. **GPT 讲‘next-token prediction 做大以后会涌现很多通用能力’**
           不要一开始就神秘化。
        7. **最后把 Agent 拉进来**
           告诉大家：Agent 不是神奇新物种，而是“把 LLM 放进一个可执行系统里”。
        """
    ),
    md_cell(
        """
        ## 9. 小结

        到这里，学生应该已经能抓住这条主线：

        - **Perceptron** 让机器开始从数据学参数。
        - **多层神经网络** 让模型学会非线性表示。
        - **LSTM** 让序列建模不那么容易遗忘。
        - **Transformer** 让长距离关联和大规模训练成为主流。
        - **GPT / LLM** 把“自回归预训练 + 规模化”推到一个新阶段。
        - **Agent** 则是在 LLM 之外，再加上工具、记忆、状态和执行回路。

        如果你准备继续做下一章，一个很自然的衔接题目是：

        > Chapter 2: 一个现代 Agent 系统到底由哪些部件组成？推理、工具调用、RAG、记忆、评估、部署各自扮演什么角色？
        """
    ),
    md_cell(
        """
        ## 10. 参考资料与延伸阅读

        历史主线：

        - Frank Rosenblatt, *The Perceptron: A Probabilistic Model for Information Storage and Organization in the Brain* (1958)  
          https://doi.org/10.1037/h0042519
        - Marvin Minsky & Seymour Papert, *Perceptrons* (MIT Press, 1969 / Expanded Edition)  
          https://mitpress.mit.edu/9780262631112/perceptrons/
        - Rumelhart, Hinton, Williams, *Learning representations by back-propagating errors* (Nature, 1986)  
          https://doi.org/10.1038/323533a0
        - Hochreiter & Schmidhuber, *Long Short-Term Memory* (Neural Computation, 1997)  
          https://doi.org/10.1162/neco.1997.9.8.1735
        - Vaswani et al., *Attention Is All You Need* (NeurIPS 2017)  
          https://proceedings.neurips.cc/paper/2017/hash/3f5ee243547dee91fbd053c1c4a845aa-Abstract.html
        - Brown et al., *Language Models are Few-Shot Learners* (GPT-3, 2020)  
          https://arxiv.org/abs/2005.14165
        - OpenAI, *GPT-4* (March 14, 2023)  
          https://openai.com/research/gpt-4

        截至 2026-04-05 的官方模型 / 平台资料：

        - OpenAI Models  
          https://platform.openai.com/docs/models
        - OpenAI Reasoning Models Guide  
          https://platform.openai.com/docs/guides/reasoning
        - Anthropic Models Overview  
          https://docs.anthropic.com/en/docs/models-overview
        - Google Gemini Models  
          https://ai.google.dev/gemini-api/docs/models/gemini
        - Qwen Documentation  
          https://qwen.readthedocs.io/
        - DeepSeek API Docs  
          https://api-docs.deepseek.com/

        讲课提醒：

        - 历史节点通常比较稳定。
        - “当前主流模型有哪些”更新非常快，上课前最好再检查一次官方页面。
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
