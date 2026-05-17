import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ChatPanel } from "../components/ChatPanel/ChatPanel";
import { askQuestion } from "../services/api";

vi.mock("../services/api", () => ({
  askQuestion: vi.fn()
}));

const mockedAskQuestion = vi.mocked(askQuestion);

describe("ChatPanel", () => {
  beforeEach(() => {
    mockedAskQuestion.mockResolvedValue({
      answer: "我们的系统支持最多10000个并发用户。",
      references: ["用户规模说明"],
      session_id: "test-session",
      mode: "hybrid",
      question_type: "product",
      confidence: 0.86,
      confidence_threshold: 0.7,
      strategy: "直接回答+功能演示",
      redirect: null,
      suggested_actions: ["展示功能页面"]
    });
  });

  it("renders greeting and quick question entries", () => {
    render(<ChatPanel />);

    expect(screen.getByText("实时问答")).toBeInTheDocument();
    expect(screen.getByText("您好，我是智售通数字人助手。您可以直接提问，也可以点击下方常见问题快速开始。")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "价格问题" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "技术架构" })).toBeInTheDocument();
  });

  it("sends text question and displays typewriter answer", async () => {
    const user = userEvent.setup();
    render(<ChatPanel sessionId="test-session" />);

    await user.type(screen.getByPlaceholderText("输入客户问题，或点击麦克风语音识别"), "系统支持多少用户？");
    await user.click(screen.getByRole("button", { name: "发送" }));

    expect(mockedAskQuestion).toHaveBeenCalledWith("系统支持多少用户？", "test-session");

    await waitFor(() => {
      expect(screen.getByText("我们的系统支持最多10000个并发用户。")).toBeInTheDocument();
    });
    expect(screen.getByText(/用户规模说明/)).toBeInTheDocument();
  });

  it("uses fallback answer when api request fails", async () => {
    mockedAskQuestion.mockRejectedValueOnce(new Error("network down"));
    const user = userEvent.setup();
    render(<ChatPanel sessionId="test-session" />);

    await user.type(screen.getByPlaceholderText("输入客户问题，或点击麦克风语音识别"), "后端还好吗？");
    await user.click(screen.getByRole("button", { name: "发送" }));

    await waitFor(() => {
      expect(screen.getByText("当前后端暂不可用，我先记录这个问题，稍后可由销售或产品同事继续跟进。")).toBeInTheDocument();
    });
  });
});
