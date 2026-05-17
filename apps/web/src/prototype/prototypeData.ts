export type PrototypeView = "terminal" | "landing" | "mobile" | "insight" | "support";

export type TerminalMode = "idle" | "presentation" | "qa" | "annotation" | "fullscreen" | "takeover";

export interface SlidePreview {
  id: number;
  title: string;
  subtitle: string;
  body: string;
  tags: string[];
}

export interface ChatEntry {
  role: "customer" | "assistant";
  text: string;
  time: string;
}

export interface Expert {
  name: string;
  role: string;
  tags: string[];
  online: boolean;
  image: string;
}

export const prototypeViews: Array<{ id: PrototypeView; label: string }> = [
  { id: "terminal", label: "售前终端" },
  { id: "landing", label: "产品官网" },
  { id: "mobile", label: "移动主页" },
  { id: "insight", label: "客户洞察" },
  { id: "support", label: "远程支援" }
];

export const slides: SlidePreview[] = [
  {
    id: 1,
    title: "封面",
    subtitle: "智售通 AI数字人售前终端",
    body: "让每一次客户拜访都是金牌售前",
    tags: ["客户拜访", "AI宣讲"]
  },
  {
    id: 2,
    title: "方案概述",
    subtitle: "从产品讲解到客户洞察",
    body: "把知识库、PPT、问答和会议纪要整合进一台便携终端。",
    tags: ["方案", "能力"]
  },
  {
    id: 3,
    title: "系统架构",
    subtitle: "AI数字人引擎",
    body: "基于大模型与知识工程能力，构建高效、智能、可扩展的产品架构体系。",
    tags: ["架构", "知识库"]
  },
  {
    id: 4,
    title: "核心功能",
    subtitle: "宣讲、问答、洞察、纪要",
    body: "统一口径讲解，实时回应客户问题，并沉淀跟进建议。",
    tags: ["AI宣讲", "实时问答"]
  },
  {
    id: 5,
    title: "应用场景",
    subtitle: "拜访、展厅、路演、培训",
    body: "支持销售现场和远程演示，提高售前资源覆盖效率。",
    tags: ["现场", "远程"]
  }
];

export const quickQuestions = ["价格问题", "技术架构", "实施周期", "售后服务"];

export const chatEntries: ChatEntry[] = [
  { role: "customer", text: "请介绍一下你们的产品核心优势。", time: "14:26" },
  {
    role: "assistant",
    text: "智售通通过AI数字人7x24小时在线，为企业提供专业的售前咨询、方案讲解和客户洞察，显著提升售前效率和客户转化率。",
    time: "14:27"
  },
  { role: "customer", text: "知识库支持哪些类型的文件？", time: "14:28" },
  {
    role: "assistant",
    text: "支持 Word、PDF、PPT、Excel、TXT 等多种格式，并支持结构化数据导入与自动解析。",
    time: "14:29"
  }
];

export const featureItems = [
  {
    title: "AI宣讲",
    desc: "智能生成个性化方案，生动讲解产品价值与优势",
    icon: "presentation"
  },
  {
    title: "实时问答",
    desc: "7x24小时专业解答，知识库赋能快速响应客户问题",
    icon: "chat"
  },
  {
    title: "客户洞察",
    desc: "实时分析客户行为与情绪，识别需求与成交信号",
    icon: "eye"
  },
  {
    title: "会议纪要",
    desc: "自动生成会议纪要与跟进计划，推动高效执行与落地",
    icon: "file"
  }
];

export const cases = [
  {
    company: "华东制造集团",
    scene: "工业软件售前",
    result: "方案讲解效率提升 56%",
    desc: "销售团队使用智售通统一产品讲解口径，专家资源覆盖更多区域客户。"
  },
  {
    company: "城市能源云",
    scene: "展厅接待",
    result: "线索转化率提升 38%",
    desc: "数字人承担标准问答和方案介绍，销售专注高价值客户跟进。"
  },
  {
    company: "数智园区平台",
    scene: "远程演示",
    result: "售前响应缩短 45%",
    desc: "通过知识库增强问答和远程专家接管，复杂问题当天闭环。"
  }
];

export const pricingPlans = [
  {
    name: "标准版",
    price: "¥39,800",
    desc: "适合单团队快速启用",
    features: ["AI宣讲终端", "基础知识库", "PPT自动讲解", "标准售后支持"]
  },
  {
    name: "专业版",
    price: "¥89,800",
    desc: "适合多业务线售前团队",
    features: ["多知识库管理", "客户洞察", "远程专家支援", "私有化部署支持"],
    highlighted: true
  },
  {
    name: "企业版",
    price: "定制",
    desc: "适合集团级规模化部署",
    features: ["多终端协同", "专属模型优化", "系统集成接口", "企业级安全审计"]
  }
];

export const mobileInsightBars = [
  { label: "部署方式", value: 92 },
  { label: "价格方案", value: 78 },
  { label: "售后服务", value: 64 }
];

export const experts: Expert[] = [
  {
    name: "陈工",
    role: "解决方案架构师",
    tags: ["技术架构", "私有化部署"],
    online: true,
    image: "/prototype/一张卡通数字人讲话状态的设计图.png"
  },
  {
    name: "李经理",
    role: "商务策略顾问",
    tags: ["商务谈判", "报价策略"],
    online: true,
    image: "/prototype/一张卡通数字人形象设计图.png"
  },
  {
    name: "王顾问",
    role: "交付项目经理",
    tags: ["实施交付", "项目管理"],
    online: true,
    image: "/prototype/一张卡通数字人问候状态的设计图.png"
  },
  {
    name: "赵专家",
    role: "售后服务专家",
    tags: ["售后服务"],
    online: false,
    image: "/prototype/一张卡通数字人思考状态的设计图.png"
  }
];

export const avatarByMode: Record<TerminalMode, string> = {
  idle: "/prototype/一张卡通数字人问候状态的设计图.png",
  presentation: "/prototype/一张卡通数字人讲话状态的设计图.png",
  qa: "/prototype/一张卡通数字人倾听状态的设计图.png",
  annotation: "/prototype/一张卡通数字人讲话状态的设计图.png",
  fullscreen: "/prototype/一张卡通数字人讲话状态的设计图.png",
  takeover: "/prototype/一张卡通数字人思考状态的设计图.png"
};
