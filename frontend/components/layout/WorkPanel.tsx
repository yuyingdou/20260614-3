"use client";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  X,
  FileText,
  Download,
  ChevronRight,
  FolderOpen,
  ExternalLink,
  Search,
  Palette,
  Monitor,
  BookOpen,
  PenLine,
  Brain,
} from "lucide-react";
import { useAppStore } from "@/lib/store";
import { cn } from "@/lib/utils";
import FilePanel from "./FilePanel";

const PLATFORM_LABELS: Record<string, string> = {
  X: "小红书",
  Z: "知乎",
  H: "网页",
  R: "Reddit",
};

export default function WorkPanel() {
  const { activePanelView, panelData, setActivePanel } = useAppStore();

  /* ── Empty state ── */
  if (!activePanelView) {
    return (
      <div className="w-[360px] bg-card border-l border-border-thin flex flex-col h-full shrink-0">
        <div className="flex-1 flex items-center justify-center p-8">
          <div className="text-center text-text-muted">
            <div className="w-12 h-12 rounded-xl bg-cream flex items-center justify-center mx-auto mb-4">
              <FolderOpen className="w-6 h-6 opacity-30" />
            </div>
            <p className="text-sm font-medium mb-1.5 text-text-secondary">工作面板</p>
            <p className="text-xs leading-relaxed max-w-[200px]">
              对话中生成的结构化产出将在此展示，如洞察报告、来源详情、PRD 文件树等
            </p>
          </div>
        </div>
      </div>
    );
  }

  /* ── Active panel ── */
  return (
    <div className="w-[360px] bg-card border-l border-border-thin flex flex-col h-full shrink-0 panel-slide-in">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-border-thin">
        <h3 className="text-sm font-semibold text-text-primary flex items-center gap-2.5">
          {activePanelView === "source" && (
            <>
              <div className="w-6 h-6 rounded-md bg-info-bg flex items-center justify-center">
                <ExternalLink className="w-3.5 h-3.5 text-info" />
              </div>
              来源详情
            </>
          )}
          {activePanelView === "insight" && (
            <>
              <div className="w-6 h-6 rounded-md bg-accent-bg flex items-center justify-center">
                <FileText className="w-3.5 h-3.5 text-accent" />
              </div>
              洞察报告
            </>
          )}
          {activePanelView === "prd-tree" && (
            <>
              <div className="w-6 h-6 rounded-md bg-success-bg flex items-center justify-center">
                <FileText className="w-3.5 h-3.5 text-success" />
              </div>
              PRD 文件树
            </>
          )}
          {activePanelView === "teardown" && (
            <>
              <div className="w-6 h-6 rounded-md bg-info-bg flex items-center justify-center">
                <Search className="w-3.5 h-3.5 text-info" />
              </div>
              产品拆解
            </>
          )}
          {activePanelView === "prototype" && (
            <>
              <div className="w-6 h-6 rounded-md bg-accent-bg flex items-center justify-center">
                <Palette className="w-3.5 h-3.5 text-accent" />
              </div>
              画书设计
            </>
          )}
          {activePanelView === "learning" && (
            <>
              <div className="w-6 h-6 rounded-md bg-success-bg flex items-center justify-center">
                <BookOpen className="w-3.5 h-3.5 text-success" />
              </div>
              48H加速学习
            </>
          )}
          {activePanelView === "cowriter" && (
            <>
              <div className="w-6 h-6 rounded-md bg-accent-bg flex items-center justify-center">
                <PenLine className="w-3.5 h-3.5 text-accent" />
              </div>
              长文共创
            </>
          )}
          {activePanelView === "knowledge" && (
            <>
              <div className="w-6 h-6 rounded-md bg-accent-bg flex items-center justify-center">
                <Brain className="w-3.5 h-3.5 text-accent" />
              </div>
              知识库沉淀
            </>
          )}
          {activePanelView === "files" && (
            <>
              <div className="w-6 h-6 rounded-md bg-accent-bg flex items-center justify-center">
                <FolderOpen className="w-3.5 h-3.5 text-accent" />
              </div>
              文件管理
            </>
          )}
        </h3>
        <button
          onClick={() => setActivePanel(null)}
          className="text-text-muted hover:text-text-primary p-1 rounded-md hover:bg-cream transition-all duration-200"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-4">
        {activePanelView === "source" && panelData && (
          <SourceDetail source={panelData} />
        )}
        {activePanelView === "insight" && panelData && (
          <InsightDetail data={panelData} />
        )}
        {activePanelView === "prd-tree" && panelData && (
          <PrdTreeDetail data={panelData} />
        )}
        {activePanelView === "teardown" && (
          <TeardownDetail />
        )}
        {activePanelView === "prototype" && (
          <PrototypeDetail />
        )}
        {activePanelView === "learning" && (
          <LearningDetail />
        )}
        {activePanelView === "cowriter" && (
          <CowriterDetail />
        )}
        {activePanelView === "knowledge" && (
          <KnowledgeDetail />
        )}
        {activePanelView === "files" && (
          <div className="-m-4 h-[calc(100%+2rem)]">
            <FilePanel />
          </div>
        )}
      </div>
    </div>
  );
}

/* ── Source Detail ── */

function SourceDetail({ source }: { source: Record<string, string> }) {
  return (
    <div className="space-y-5 animate-fade-in">
      <div>
        <span
          className={cn(
            "inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold",
            source.platform === "X"
              ? "bg-danger-bg text-danger"
              : source.platform === "Z"
              ? "bg-info-bg text-info"
              : "bg-accent-bg text-accent-dim"
          )}
        >
          {PLATFORM_LABELS[source.platform] || "来源"} · {source.id}
        </span>
      </div>

      <div>
        <h4 className="text-[10px] text-text-muted mb-1.5 uppercase tracking-[0.06em] font-semibold">标题</h4>
        <p className="text-sm text-text-primary font-medium leading-relaxed">{source.title}</p>
      </div>

      <div>
        <h4 className="text-[10px] text-text-muted mb-1.5 uppercase tracking-[0.06em] font-semibold">原文片段</h4>
        <div className="text-sm text-text-secondary leading-relaxed bg-cream rounded-lg p-3.5 border border-border-thin">
          {source.snippet}
        </div>
      </div>

      {source.url && (
        <a
          href={source.url}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1.5 text-sm text-accent hover:text-accent-dim font-medium transition-colors"
        >
          <ExternalLink className="w-3.5 h-3.5" />
          跳转原文
        </a>
      )}

      {source.collected_at && (
        <div>
          <h4 className="text-[10px] text-text-muted mb-1 uppercase tracking-[0.06em] font-semibold">采集时间</h4>
          <p className="text-xs text-text-secondary">
            {new Date(source.collected_at).toLocaleString("zh-CN")}
          </p>
        </div>
      )}
    </div>
  );
}

/* ── Insight Detail ── */

function InsightDetail({ data }: { data: string | Record<string, unknown> }) {
  return (
    <div className="animate-fade-in">
      <ReactMarkdown remarkPlugins={[remarkGfm]}>
        {typeof data === "string" ? data : JSON.stringify(data, null, 2)}
      </ReactMarkdown>
    </div>
  );
}

/* ── PRD Tree Detail ── */

const PRD_MODULES: Array<{ filename: string; title: string; exists?: boolean }> = [
  { filename: "README.md", title: "文件清单与一致性报告" },
  { filename: "01_背景与目标.md", title: "一、背景与目标" },
  { filename: "02_需求描述.md", title: "二、需求描述" },
  { filename: "03_业务流程图.md", title: "三、业务流程图" },
  { filename: "04_系统流程图.md", title: "四、系统流程图" },
  { filename: "05_模型选型.md", title: "五、模型选型" },
  { filename: "06_Prompt工程设计.md", title: "六、Prompt工程设计" },
  { filename: "07_训练数据集.md", title: "七、训练数据集" },
  { filename: "08_评测体系.md", title: "八、评测体系" },
  { filename: "09_效果保障与稳定性策略.md", title: "九、效果保障与稳定性策略" },
  { filename: "10_AI专项风险清单.md", title: "十、AI专项风险清单" },
  { filename: "11_附录.md", title: "十一、附录" },
];

function PrdTreeDetail({ data }: { data: Record<string, unknown> }) {
  const productName = String(data?.product_name || "产品名称");
  const modules: Array<{ filename: string; title: string; exists?: boolean }> = (
    Array.isArray(data?.modules) ? data.modules as Array<{ filename: string; title: string; exists?: boolean }> : PRD_MODULES
  );

  return (
    <div className="animate-fade-in space-y-1">
      <div className="flex items-center gap-2 text-sm font-semibold text-text-primary mb-3 px-1.5">
        <FolderOpen className="w-4 h-4 text-accent" />
        PRD_{productName}/
      </div>

      {modules.map((mod) => (
        <button
          key={mod.filename}
          className="w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-left text-sm
                     hover:bg-cream text-text-secondary hover:text-text-primary
                     transition-all duration-200 group"
        >
          <ChevronRight className="w-3.5 h-3.5 text-text-muted group-hover:text-accent transition-colors" />
          <FileText className="w-3.5 h-3.5 text-text-muted" />
          <span className="flex-1 text-xs">{mod.title || mod.filename}</span>
          {mod.exists !== undefined && (
            <span
              className={cn(
                "text-[10px] px-1.5 py-0.5 rounded-full font-medium",
                mod.exists
                  ? "bg-success-bg text-success"
                  : "bg-cream text-text-muted"
              )}
            >
              {mod.exists ? "已生成" : "待生成"}
            </span>
          )}
        </button>
      ))}

      <div className="pt-4 mt-4 border-t border-border-thin">
        <button
          className="w-full flex items-center justify-center gap-2 px-4 py-2.5
                     bg-accent text-white text-sm rounded-lg hover:bg-accent-dim
                     transition-all duration-200 font-medium shadow-sm hover:shadow-md
                     active:scale-[0.98]"
        >
          <Download className="w-4 h-4" />
          下载 ZIP 包
        </button>
      </div>
    </div>
  );
}

/* ── Teardown Detail ── */

const TEARDOWN_LAYERS = [
  { key: "init", name: "初始化", desc: "确认产品与拆解意图" },
  { key: "market", name: "市场层", desc: "赛道规模、竞争格局、技术成熟度" },
  { key: "business", name: "商业层", desc: "定位、商业模式、护城河" },
  { key: "user", name: "用户层", desc: "功能体验、评测打分、流程梳理" },
  { key: "tech", name: "技术层", desc: "架构类型、Agent拆解、上下文Schema" },
  { key: "model", name: "模型层", desc: "模型选型、路由逻辑、依赖度分析" },
  { key: "foundation", name: "基础层", desc: "知识库、数据资产、飞轮分析" },
  { key: "summary", name: "汇总", desc: "架构总览、针对性输出" },
];

function TeardownDetail() {
  return (
    <div className="animate-fade-in space-y-4">
      <div className="bg-cream rounded-xl p-4 border border-border-thin">
        <h4 className="text-xs font-semibold text-text-primary mb-2 flex items-center gap-2">
          <Search className="w-3.5 h-3.5 text-accent" />
          六层拆解框架
        </h4>
        <p className="text-xs text-text-secondary leading-relaxed mb-3">
          AI产品逆向工程拆解引擎，按市场→商业→用户→技术→模型→基础六层系统性还原产品架构。
        </p>
      </div>

      <div className="space-y-1">
        {TEARDOWN_LAYERS.map((layer, idx) => (
          <div
            key={layer.key}
            className="flex items-center gap-3 px-3 py-2 rounded-lg hover:bg-cream transition-colors group"
          >
            <span className="w-6 h-6 rounded-md bg-card border border-border-thin flex items-center justify-center text-[10px] font-semibold text-text-muted group-hover:bg-accent-bg group-hover:text-accent group-hover:border-accent/30 transition-all">
              {idx}
            </span>
            <div className="flex-1 min-w-0">
              <span className="text-xs font-medium text-text-primary">{layer.name}</span>
              <span className="text-[10px] text-text-muted ml-2">{layer.desc}</span>
            </div>
            <div className="w-2 h-2 rounded-full bg-cream group-hover:bg-accent/30 transition-colors" />
          </div>
        ))}
      </div>

      <div className="pt-3 border-t border-border-thin">
        <p className="text-[10px] text-text-muted leading-relaxed">
          💡 提示：在聊天中输入&ldquo;帮我拆解[产品名]&rdquo;即可开始。每完成一层会自动保存文档到文件管理面板。
        </p>
      </div>
    </div>
  );
}

/* ── Prototype Detail ── */

const DESIGN_DIRECTIONS_LIST = [
  { key: "minimal", name: "极简克制", desc: "大量留白、单一accent色、衬线display字体", colors: "暖白底+深棕+琥珀" },
  { key: "tech", name: "技术现代", desc: "深色主题、几何无衬线、高对比度", colors: "深灰底+青绿+白字" },
  { key: "warm", name: "温暖人文", desc: "奶油色调、圆润边角、杂志排版感", colors: "奶油底+棕褐+橙" },
  { key: "enterprise", name: "企业专业", desc: "白底深蓝、清晰网格、数据驱动", colors: "白底+深蓝+亮蓝" },
];

function PrototypeDetail() {
  return (
    <div className="animate-fade-in space-y-4">
      <div className="bg-accent-bg/40 rounded-xl p-4 border border-accent/20">
        <h4 className="text-xs font-semibold text-text-primary mb-2 flex items-center gap-2">
          <Palette className="w-3.5 h-3.5 text-accent" />
          画书设计原型引擎
        </h4>
        <p className="text-xs text-text-secondary leading-relaxed mb-3">
          从PRD文档或需求描述出发，生成高保真HTML产品原型。支持4种设计方向、交互Demo和设计变体探索。
        </p>
      </div>

      {/* Design Directions */}
      <div>
        <h4 className="text-[10px] text-text-muted mb-2.5 uppercase tracking-[0.06em] font-semibold px-1">
          设计方向
        </h4>
        <div className="space-y-1.5">
          {DESIGN_DIRECTIONS_LIST.map((dir) => (
            <div
              key={dir.key}
              className="flex items-start gap-3 px-3 py-2.5 rounded-lg hover:bg-cream transition-colors group"
            >
              <div className="w-8 h-8 rounded-lg bg-card border border-border-thin flex items-center justify-center shrink-0 mt-0.5">
                <Monitor className="w-4 h-4 text-text-muted group-hover:text-accent transition-colors" />
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-medium text-text-primary">{dir.name}</span>
                  <span className="text-[9px] text-text-muted bg-cream px-1.5 py-0.5 rounded-full">
                    {dir.colors}
                  </span>
                </div>
                <span className="text-[10px] text-text-muted leading-relaxed">{dir.desc}</span>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Workflow */}
      <div className="bg-cream rounded-xl p-4 border border-border-thin">
        <h4 className="text-xs font-semibold text-text-primary mb-2.5">使用流程</h4>
        <div className="space-y-2">
          <div className="flex items-start gap-2.5">
            <span className="w-5 h-5 rounded-full bg-accent text-white text-[10px] flex items-center justify-center shrink-0 font-semibold">1</span>
            <div>
              <span className="text-[11px] font-medium text-text-primary">上传或粘贴PRD</span>
              <p className="text-[10px] text-text-muted">支持 .md / .txt 格式的需求文档</p>
            </div>
          </div>
          <div className="flex items-start gap-2.5">
            <span className="w-5 h-5 rounded-full bg-accent text-white text-[10px] flex items-center justify-center shrink-0 font-semibold">2</span>
            <div>
              <span className="text-[11px] font-medium text-text-primary">选择设计方向</span>
              <p className="text-[10px] text-text-muted">从4种预设风格中选择，或描述你想要的风格</p>
            </div>
          </div>
          <div className="flex items-start gap-2.5">
            <span className="w-5 h-5 rounded-full bg-accent text-white text-[10px] flex items-center justify-center shrink-0 font-semibold">3</span>
            <div>
              <span className="text-[11px] font-medium text-text-primary">生成HTML原型</span>
              <p className="text-[10px] text-text-muted">LLM生成完整的HTML文件，含Mermaid架构图和交互</p>
            </div>
          </div>
          <div className="flex items-start gap-2.5">
            <span className="w-5 h-5 rounded-full bg-accent text-white text-[10px] flex items-center justify-center shrink-0 font-semibold">4</span>
            <div>
              <span className="text-[11px] font-medium text-text-primary">预览与迭代</span>
              <p className="text-[10px] text-text-muted">在聊天中iframe预览，提修改意见，迭代到满意</p>
            </div>
          </div>
        </div>
      </div>

      <div className="pt-3 border-t border-border-thin">
        <p className="text-[10px] text-text-muted leading-relaxed">
          💡 提示：在聊天中输入&ldquo;帮我把这个PRD生成原型&rdquo;或&ldquo;做个XX产品的原型&rdquo;即可开始。生成的HTML文件可在聊天中预览，也可在文件管理中下载。
        </p>
      </div>
    </div>
  );
}

/* ── Learning Detail ── */

const LEARNING_PHASES = [
  {
    key: "phase1",
    name: "Phase 1 · 领域全景扫描",
    desc: "三个关键问题建立认知骨架：5个核心心智模型 + 3个争议地带 + 10个深度问题 → 输出领域地图",
    steps: ["确认学习目标和背景", "Q1: 五个核心心智模型", "Q2: 三个核心争议地带", "Q3: 十个深度检验问题", "输出领域地图文档"],
  },
  {
    key: "phase2",
    name: "Phase 2 · 深度攻坚",
    desc: "逐一回答10个深度问题，教练评估质量并追问，捕捉用户自己的语言和顿悟时刻",
    steps: ["选择问题开始回答", "教练评估+追问+纠错", "跨概念联系+判断取舍", "捕捉顿悟时刻和好类比"],
  },
  {
    key: "phase3",
    name: "Phase 3 · 知识串联与总结",
    desc: "重新审视争议地带 → 自主总结 → 生成学习笔记（文档主体来自用户自己的话）",
    steps: ["重新审视三个争议地带", "用户自主总结", "生成结构化学习笔记"],
  },
];

function LearningDetail() {
  return (
    <div className="animate-fade-in space-y-4">
      <div className="bg-success-bg/40 rounded-xl p-4 border border-success/20">
        <h4 className="text-xs font-semibold text-text-primary mb-2 flex items-center gap-2">
          <BookOpen className="w-3.5 h-3.5 text-success" />
          48小时领域加速学习引擎
        </h4>
        <p className="text-xs text-text-secondary leading-relaxed mb-3">
          基于MIT研究生的学习方法——通过三个精心设计的关键问题，在最短时间内建立任意领域的认知全景图，达到能与专家对话的水平。
        </p>
        <p className="text-[10px] text-text-muted">
          &ldquo;48小时&rdquo;是隐喻，重点是学明白，不追踪实际时长。
        </p>
      </div>

      <div className="space-y-3">
        {LEARNING_PHASES.map((phase, idx) => (
          <div key={phase.key} className="bg-cream rounded-xl p-3.5 border border-border-thin">
            <div className="flex items-center gap-2 mb-2">
              <span className="w-5 h-5 rounded-full bg-success text-white text-[10px] flex items-center justify-center shrink-0 font-semibold">
                {idx + 1}
              </span>
              <span className="text-[11px] font-semibold text-text-primary">{phase.name}</span>
            </div>
            <p className="text-[10px] text-text-secondary mb-2.5 leading-relaxed">{phase.desc}</p>
            <div className="space-y-1">
              {phase.steps.map((step, si) => (
                <div key={si} className="flex items-center gap-2 text-[10px] text-text-muted pl-7">
                  <span className="w-1 h-1 rounded-full bg-success/40 shrink-0" />
                  {step}
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>

      <div className="pt-3 border-t border-border-thin">
        <p className="text-[10px] text-text-muted leading-relaxed">
          💡 提示：在聊天中输入&ldquo;帮我快速搞懂[领域名]&rdquo;即可开始。例如：&ldquo;帮我快速搞懂强化学习&rdquo;、&ldquo;我想速成认知心理学&rdquo;。支持多session学习，进度自动保存。
        </p>
      </div>
    </div>
  );
}

/* ── Cowriter Detail ── */

const COWRITER_PHASES = [
  { key: "p0", name: "阶段零 · 理解意图", desc: "判断状态：有想法没方向 / 有素材没结构 / 有大纲要填充 / 有草稿要打磨" },
  { key: "p1", name: "阶段一 · 选题与定位", desc: "三个核心问题：核心观点是什么？目标读者是谁？锚定场景是什么？" },
  { key: "p2", name: "阶段二 · 大纲设计", desc: "7部分骨架：开头场景 → 是什么 → 为什么 → 怎么做 → 案例 → 进阶 → 总结" },
  { key: "p3", name: "阶段三 · 逐章节共创", desc: "核心阶段。每章逐一推敲，完成后6项检查：案例、易懂、衔接、引用块、字数、引号" },
  { key: "p4", name: "阶段四 · 全文审查", desc: "8点审查：一致性、节奏、开头、结尾、标题、字数、插图、风格" },
  { key: "p5", name: "阶段五 · 输出文档", desc: "定稿保存为markdown，含YAML frontmatter，存入文件管理" },
];

const WRITING_STYLE_POINTS = [
  { label: "场景锚定", desc: "每篇贯穿全文的锚定场景，让读者第一段就代入" },
  { label: "排除法+类比", desc: "先说不是A不是B，再引出C；用生活化比喻降维解释" },
  { label: "禁止AI味", desc: "不用&ldquo;让我们一起探索&rdquo;等套话，禁止滥用引号和破折号" },
  { label: "万字以内", desc: "全文八千到一万字，段落3-5句，大白话+专业表达结合" },
];

function CowriterDetail() {
  return (
    <div className="animate-fade-in space-y-4">
      <div className="bg-accent-bg/40 rounded-xl p-4 border border-accent/20">
        <h4 className="text-xs font-semibold text-text-primary mb-2 flex items-center gap-2">
          <PenLine className="w-3.5 h-3.5 text-accent" />
          思敏的长文共创助手
        </h4>
        <p className="text-xs text-text-secondary leading-relaxed mb-3">
          共创而非代写——分步推进，陪你一步步推导、梳理、填充、打磨出一篇可发布的AI/产品知识科普长文。决策权始终在你手上。
        </p>
      </div>

      <div>
        <h4 className="text-[10px] text-text-muted mb-2.5 uppercase tracking-[0.06em] font-semibold px-1">写作风格DNA</h4>
        <div className="grid grid-cols-2 gap-1.5">
          {WRITING_STYLE_POINTS.map((p) => (
            <div key={p.label} className="bg-cream rounded-lg p-2.5 border border-border-thin">
              <span className="text-[11px] font-semibold text-text-primary">{p.label}</span>
              <p className="text-[9px] text-text-muted mt-0.5 leading-relaxed">{p.desc}</p>
            </div>
          ))}
        </div>
      </div>

      <div className="space-y-1.5">
        <h4 className="text-[10px] text-text-muted uppercase tracking-[0.06em] font-semibold px-1">五个阶段</h4>
        {COWRITER_PHASES.map((p, idx) => (
          <div key={p.key} className="flex items-start gap-2.5 px-2.5 py-2 hover:bg-cream rounded-lg transition-colors">
            <span className="w-5 h-5 rounded-full bg-accent text-white text-[9px] flex items-center justify-center shrink-0 font-semibold mt-0.5">{idx}</span>
            <div className="flex-1 min-w-0">
              <span className="text-[11px] font-medium text-text-primary">{p.name}</span>
              <p className="text-[9px] text-text-muted leading-relaxed mt-0.5">{p.desc}</p>
            </div>
          </div>
        ))}
      </div>

      <div className="pt-3 border-t border-border-thin">
        <p className="text-[10px] text-text-muted leading-relaxed">
          💡 提示：在聊天中输入&ldquo;我想写一篇关于XX的文章&rdquo;即可开始。例如：&ldquo;我想写一篇关于RAG的文章&rdquo;、&ldquo;帮我把这些素材整理成文章&rdquo;。
        </p>
      </div>
    </div>
  );
}

/* ── Knowledge Detail ── */

const KB_MODES = [
  {
    key: "init",
    name: "初始化",
    desc: "首次使用引导——确认语言、目录命名、文件命名规范、标签策略，创建知识库结构",
    icon: "⚙️",
  },
  {
    key: "save",
    name: "沉淀对话",
    desc: "从对话中提取独立知识点 → 拆分为原子笔记 → 检查重复 → 用户确认后写入知识库",
    icon: "💾",
  },
  {
    key: "ingest",
    name: "消化素材",
    desc: "投喂文章/笔记/文件 → 讨论核心要点 → 提炼原子笔记 → 存档原始素材",
    icon: "📥",
  },
  {
    key: "lint",
    name: "健康检查",
    desc: "扫描知识库 → 检查孤立笔记/断裂链接/近似重复/标签一致性 → 生成修复报告",
    icon: "🔍",
  },
];

const KB_LAYERS = [
  { layer: "信息源", dir: "00_Inbox/", desc: "原始素材存档，只读不改", writer: "用户放入" },
  { layer: "原子笔记", dir: "10_Atlas/", desc: "LLM提炼的单点知识卡片", writer: "LLM写入" },
  { layer: "输出文档", dir: "20_Output/", desc: "成品文档（文章/报告等）", writer: "用户或LLM" },
  { layer: "索引", dir: "_index.md", desc: "自动维护的知识库目录", writer: "LLM维护" },
  { layer: "日志", dir: "_log.md", desc: "所有操作的时间线记录", writer: "LLM追加" },
];

function KnowledgeDetail() {
  return (
    <div className="animate-fade-in space-y-4">
      <div className="bg-accent-bg/40 rounded-xl p-4 border border-accent/20">
        <h4 className="text-xs font-semibold text-text-primary mb-2 flex items-center gap-2">
          <Brain className="w-3.5 h-3.5 text-accent" />
          Obsidian 原子知识库助手
        </h4>
        <p className="text-xs text-text-secondary leading-relaxed mb-3">
          基于 Zettelkasten 原子笔记原则——LLM负责知识提炼/整理/交叉引用/维护（苦力活），你负责策展/提问/思考。每条笔记只表达一个知识点，可独立理解、持续迭代、通过双向链接组网。
        </p>
      </div>

      {/* Five-layer system */}
      <div>
        <h4 className="text-[10px] text-text-muted mb-2.5 uppercase tracking-[0.06em] font-semibold px-1">
          五层知识体系
        </h4>
        <div className="space-y-1">
          {KB_LAYERS.map((layer) => (
            <div
              key={layer.layer}
              className="flex items-center gap-3 px-3 py-2 rounded-lg hover:bg-cream transition-colors group"
            >
              <div className="w-8 h-8 rounded-lg bg-card border border-border-thin flex items-center justify-center shrink-0">
                <span className="text-[9px] font-mono text-text-muted group-hover:text-accent transition-colors">
                  {layer.dir.length > 12 ? layer.dir.slice(0, 12) + ".." : layer.dir}
                </span>
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2">
                  <span className="text-[11px] font-medium text-text-primary">{layer.layer}</span>
                  <span className="text-[9px] text-text-muted bg-cream px-1.5 py-0.5 rounded-full">
                    {layer.writer}
                  </span>
                </div>
                <span className="text-[9px] text-text-muted leading-relaxed">{layer.desc}</span>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Four modes */}
      <div>
        <h4 className="text-[10px] text-text-muted mb-2.5 uppercase tracking-[0.06em] font-semibold px-1">
          四种操作模式
        </h4>
        <div className="space-y-1.5">
          {KB_MODES.map((mode, idx) => (
            <div key={mode.key} className="bg-cream rounded-xl p-3 border border-border-thin">
              <div className="flex items-center gap-2 mb-1.5">
                <span className="text-sm">{mode.icon}</span>
                <span className="text-[11px] font-semibold text-text-primary">{mode.name}</span>
              </div>
              <p className="text-[10px] text-text-secondary leading-relaxed">{mode.desc}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Trigger examples */}
      <div className="bg-cream rounded-xl p-4 border border-border-thin">
        <h4 className="text-xs font-semibold text-text-primary mb-2.5">触发方式</h4>
        <div className="space-y-1.5">
          <div className="text-[10px] text-text-secondary">
            <span className="font-medium text-text-primary">沉淀：</span>
            「帮我沉淀」「存到知识库」「记到笔记里」「这个对话帮我记一下」
          </div>
          <div className="text-[10px] text-text-secondary">
            <span className="font-medium text-text-primary">消化：</span>
            「帮我消化这篇文章」「帮我把这个整理成笔记」「ingest这个」
          </div>
          <div className="text-[10px] text-text-secondary">
            <span className="font-medium text-text-primary">健康检查：</span>
            「lint一下知识库」「知识库健康检查」「看看知识库有什么问题」
          </div>
          <div className="text-[10px] text-text-secondary">
            <span className="font-medium text-text-primary">初始化：</span>
            「初始化知识库」「设置知识库」「开始使用知识库」
          </div>
        </div>
      </div>

      <div className="pt-3 border-t border-border-thin">
        <p className="text-[10px] text-text-muted leading-relaxed">
          💡 提示：知识库笔记保存在服务器端知识库目录中，可在左侧文件管理的「🧠 知识库」分类中查看和管理。核心原则：<strong>用户确认前绝不写入文件</strong>。
        </p>
      </div>
    </div>
  );
}
