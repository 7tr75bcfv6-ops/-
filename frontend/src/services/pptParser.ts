import type { PresentationUploadResponse } from "../types";
import { resolveAssetUrl } from "./api";

export interface PPTSlide {
  id: string;
  index: number;
  imageUrl: string;
  pdfUrl?: string;
  originalUrl?: string;
  notes: string;
  duration: number;
  keywords: string[];
}

export interface PPTPresentation {
  id: string;
  deckId?: string;
  title: string;
  slides: PPTSlide[];
  originalUrl?: string;
  pdfUrl?: string;
  source: "demo" | "uploaded";
  status?: string;
  totalDuration: number;
  createdAt: string;
}

interface ParsedSlide {
  title: string;
  body: string[];
  notes: string;
  image?: string;
}

const SLIDE_WIDTH = 1280;
const SLIDE_HEIGHT = 720;

export function mapUploadedPresentation(response: PresentationUploadResponse): PPTPresentation {
  const slides = response.slides.map((slide) => ({
    id: slide.id,
    index: slide.index,
    imageUrl: resolveAssetUrl(slide.imageUrl || slide.image_url || ""),
    originalUrl: resolveAssetUrl(response.original_url),
    pdfUrl: resolveAssetUrl(response.pdf_url),
    notes: slide.notes,
    duration: slide.duration,
    keywords: slide.keywords
  }));
  return {
    id: response.deck_id,
    deckId: response.deck_id,
    title: response.title,
    originalUrl: resolveAssetUrl(response.original_url),
    pdfUrl: resolveAssetUrl(response.pdf_url),
    source: "uploaded",
    status: response.status,
    slides,
    totalDuration: slides.reduce((sum, slide) => sum + slide.duration, 0),
    createdAt: new Date().toISOString()
  };
}

export function createDemoPresentation(): PPTPresentation {
  const rawSlides: ParsedSlide[] = [
    {
      title: "AI数字人售前宣讲",
      body: ["Live2D数字人统一讲解口径", "PPT进度与讲稿同步", "触摸、键盘、语音多模态控制"],
      notes: "开场介绍智售通的数字人宣讲能力，强调现场拜访效率和标准化表达。"
    },
    {
      title: "知识库增强问答",
      body: ["基于RAG检索企业知识库", "自动评估回答置信度", "价格和未知问题优雅转人工"],
      notes: "讲解问答Agent如何结合知识库、分类策略和置信度评估回答客户问题。"
    },
    {
      title: "协同演示与会议纪要",
      body: ["宣讲、问答、演示、总结流程编排", "销售可随时接管", "会后自动生成纪要与待办"],
      notes: "总结协同Agent的价值，引导客户进入下一步场景演示。"
    }
  ];
  const slides = rawSlides.map((slide, index) => ({
    id: `demo-slide-${index + 1}`,
    index: index + 1,
    imageUrl: renderSlideToSvg({ ...slide, fallbackIndex: index + 1, total: rawSlides.length }),
    notes: slide.notes,
    duration: estimateDuration([slide.title, ...slide.body, slide.notes].join(" ")),
    keywords: extractKeywords([slide.title, ...slide.body, slide.notes].join(" "))
  }));
  return {
    id: "demo-presentation",
    title: "智售通产品宣讲",
    slides,
    source: "demo",
    totalDuration: slides.reduce((sum, slide) => sum + slide.duration, 0),
    createdAt: new Date().toISOString()
  };
}

function renderSlideToSvg(slide: ParsedSlide & { fallbackIndex: number; total: number }) {
  const body = slide.body.length > 0 ? slide.body : ["暂无正文内容"];
  const bullets = body.slice(0, 5);
  const title = escapeSvg(slide.title || `第${slide.fallbackIndex}页`);
  const subtitle = escapeSvg(slide.notes || "智售通 AI数字人售前终端");
  const image = slide.image
    ? `<image href="${slide.image}" x="760" y="120" width="390" height="300" preserveAspectRatio="xMidYMid meet" opacity="0.9"/>`
    : `<rect x="790" y="140" width="330" height="250" rx="24" fill="#10243A" stroke="#00D4AA" stroke-opacity="0.5"/>
       <text x="955" y="250" fill="#00D4AA" font-size="46" text-anchor="middle" font-weight="700">ZST</text>
       <text x="955" y="304" fill="#94A3B8" font-size="22" text-anchor="middle">AI Sales Agent</text>`;

  const bulletNodes = bullets
    .flatMap((item, index) => wrapText(item, 26).map((line, lineIndex) => ({ line, index, lineIndex })))
    .map(({ line, index, lineIndex }) => {
      const y = 306 + index * 74 + lineIndex * 28;
      const dot = lineIndex === 0 ? `<circle cx="118" cy="${y - 8}" r="6" fill="#00D4AA"/>` : "";
      return `${dot}<text x="142" y="${y}" fill="#E2E8F0" font-size="25">${escapeSvg(line)}</text>`;
    })
    .join("");

  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${SLIDE_WIDTH}" height="${SLIDE_HEIGHT}" viewBox="0 0 ${SLIDE_WIDTH} ${SLIDE_HEIGHT}">
    <defs>
      <linearGradient id="bg" x1="0" x2="1" y1="0" y2="1">
        <stop offset="0" stop-color="#0D1B2A"/>
        <stop offset="0.5" stop-color="#10243A"/>
        <stop offset="1" stop-color="#1E3A5F"/>
      </linearGradient>
      <radialGradient id="glow" cx="0.18" cy="0.18" r="0.7">
        <stop offset="0" stop-color="#00D4AA" stop-opacity="0.28"/>
        <stop offset="1" stop-color="#00D4AA" stop-opacity="0"/>
      </radialGradient>
    </defs>
    <rect width="${SLIDE_WIDTH}" height="${SLIDE_HEIGHT}" fill="url(#bg)"/>
    <rect width="${SLIDE_WIDTH}" height="${SLIDE_HEIGHT}" fill="url(#glow)"/>
    <rect x="56" y="48" width="1168" height="624" rx="28" fill="#081523" fill-opacity="0.62" stroke="#FFFFFF" stroke-opacity="0.12"/>
    <text x="96" y="130" fill="#00D4AA" font-size="22" font-weight="700">智售通 · ${slide.fallbackIndex}/${slide.total}</text>
    <text x="96" y="208" fill="#FFFFFF" font-size="48" font-weight="800">${title}</text>
    <text x="96" y="252" fill="#94A3B8" font-size="22">${truncateSvg(subtitle, 48)}</text>
    ${bulletNodes}
    ${image}
    <rect x="96" y="616" width="360" height="8" rx="4" fill="#FFFFFF" fill-opacity="0.12"/>
    <rect x="96" y="616" width="${Math.round((slide.fallbackIndex / slide.total) * 360)}" height="8" rx="4" fill="#00D4AA"/>
  </svg>`;
  return `data:image/svg+xml;charset=UTF-8,${encodeURIComponent(svg)}`;
}

function estimateDuration(text: string) {
  const seconds = Math.ceil(text.replace(/\s/g, "").length / 9);
  return Math.min(90, Math.max(12, seconds));
}

function extractKeywords(text: string) {
  const domain = ["数字人", "知识库", "RAG", "问答", "置信度", "转人工", "PPT", "会议纪要", "客户洞察", "价格", "竞品"];
  const hits = domain.filter((word) => text.includes(word));
  const english = text.match(/[A-Za-z][A-Za-z0-9_-]{2,}/g) ?? [];
  const chinese = Array.from(new Set((text.match(/[\u4e00-\u9fff]{2,6}/g) ?? []).slice(0, 12)));
  return Array.from(new Set([...hits, ...english, ...chinese])).slice(0, 12);
}

function wrapText(text: string, limit: number) {
  const normalized = text.trim();
  if (normalized.length <= limit) return [normalized];
  const lines: string[] = [];
  for (let index = 0; index < normalized.length; index += limit) {
    lines.push(normalized.slice(index, index + limit));
  }
  return lines.slice(0, 2);
}

function truncateSvg(text: string, limit: number) {
  const truncated = text.length > limit ? `${text.slice(0, limit)}...` : text;
  return escapeSvg(truncated);
}

function escapeSvg(text: string) {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
