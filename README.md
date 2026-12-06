# reasoning-trajectory-memory（多宿主 + 基准测试 monorepo）

《因果提取驱动的智能体能力模块激活》的实现仓库。把「行为层因果图构建与轨迹复用」做成一个**宿主无关的核心**，用薄适配器接到四个宿主，并配套一个能体现「因果推理轨迹复用」的基准测试套件。

## 目录结构（5 个代码目录 + 仓库级文档）

```
dsh/       DeepSeek Harness 参考 bundle（唯一可用运行、可安装的宿主实现）
           ├── src/              Cordis 插件（TS，宿主胶水）
           ├── python/           宿主无关的因果核心（Python stdlib，确定性）
           ├── locale/ icon.svg docs/DETAIL*   bundle 展示元数据
           └── package.json cordis.patch.yml tsconfig.json  → 本目录是可安装的 DSH bundle
trae/      Trae 适配器（脚手架，复用 dsh/python 核心；真实 SDK 待核验，见 trae/HOST_NOTES.md）
codex/     Codex 适配器（同上）
hermes/    Hermes 适配器（同上）
test/      共享测试 + 基准
           ├── *.test.mjs / test_*.py   单元与对抗测试（Python 259 + Node 50，全部通过）
           ├── eval/                     离线评测 harness（自 scripts/eval 迁入）
           └── benchmark/                benchmark 格式、种子化合成 SCM 真值生成器、数据集目录
docs/      研究文档（研究报告、设计、文献调研、实验设计——跨宿主共享，非宿主代码）
.github/    CI/CD（working-directory: dsh）
```

根级 `reasoning-trajectory-memory-design.md` 为原始设计文档；`README.md` 已随 bundle 迁入 `dsh/`。

## 构建与测试

DSH bundle 是自包含的 npm 包，所有构建/测试以 `dsh/` 为工作目录：

```sh
cd dsh
npm ci                      # 或 pnpm install
npm run prepare             # tsc 编译 → dist/
npm run verify:structure    # 架构不变量（组合根/分层/文件上限）
npm run verify:bundle       # 发货包内容校验
npm run test:python         # Python 核心测试（unittest，发现 ../test）
npm run test:node           # Node 测试（../test/*.test.mjs）
```

> 本机 DSH 沙箱注意：`node --test` 默认按文件 spawn 子进程会被沙箱拒绝，需
> `node --test --test-isolation=none ../test/*.test.mjs` 进程内运行（CI 上的 Linux runner 无需此旗标）。

## 宿主适配

- **dsh/** 是参考实现，真实可运行、可安装（`Plugins > Add plugin` 选择 `dsh/` 目录）。
- **trae/codex/hermes/** 各自是**可导入的 Python 包**（`pyproject.toml` + `src/<host>_reasoning_memory/`），复用 `dsh/python/reasoning_memory_core/` 的**同一份核心**——不复制、不 fork 核心逻辑；`import trae_reasoning_memory` 等三条均可导入并跑通完整因果管线（`test/test_host_packages.py` 验证，跨宿主输出逐字节一致）。
- 安装到 Python 环境（正常环境）：
  ```sh
  pip install -e dsh/python       # 共享核心 reasoning-memory-core
  pip install -e trae codex hermes
  ```
  > 本机 DSH 沙箱无法运行 pip 的 build-tracker（锁文件 Permission denied），故沙箱内用 `PYTHONPATH` 指向各包 `src/` 验证导入；打包配置本身在正常环境可 `pip install -e`。
- 三个适配器的**真实宿主 SDK 尚未接入**：目前是「共享核心 + HostAdapter SPI + mock 回退骨架」，**不是**「已接入真实 Trae/Codex/Hermes」的实现。每个目录的 `HOST_NOTES.md` 精确列出接入真实 SDK 前必须逐项核验的点（事件捕获、工具注册、注入、存储、LLM）。真实集成面调研见 `docs/research-notes/13-host-adapter-survey.md`。**核验完成前，不声称任何非 DSH 宿主已可用。**

## benchmark：因果推理轨迹复用

`test/benchmark/` 提供：
- 数据集目录 `BENCHMARK_CATALOG.md`（真实数据集、许可与获取方式，逐条核实）；
- 可运行的**种子化合成 SCM 真值生成器**（带 ground-truth 因果结构与干预协议，作为「合成真值线」）；
- episode + SCM 真值 + 臂分配的 JSONL 格式与校验（在既有 `test/eval` episode schema 上扩展，见 `docs/research-notes/04-eval-schema.md`）。

详见 `test/benchmark/README.md`。
