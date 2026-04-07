# agentTutorial

面向非 AI / Agent 专业受众的中文教学课件仓库。

当前内容包括：

- `chapter1_agent_history_perceptron_to_llm.ipynb`
  从 Perceptron、NN、LSTM、Transformer、GPT 到现代 LLM / Agent 的历史与原理讲解
- `chapter2_openclaw_architecture_react_runtime.ipynb`
  OpenClaw 架构解析、最小 ReAct runtime，以及真实大模型调用示例
- `build_chapter1_notebook.py`
  第 1 章 notebook 生成脚本
- `build_chapter2_openclaw_react_runtime.py`
  第 2 章 notebook 生成脚本

## 使用方式

建议先创建虚拟环境并安装 Jupyter / ipykernel，然后直接打开 notebook 使用。

如果你修改了生成脚本，可以重新生成对应课件：

```bash
python3 build_chapter1_notebook.py
python3 build_chapter2_openclaw_react_runtime.py
```

## 安全说明

- 不要把 API Key 直接写进 notebook 或脚本文件。
- 第 2 章的真实模型调用示例应通过环境变量或运行时输入注入密钥。
