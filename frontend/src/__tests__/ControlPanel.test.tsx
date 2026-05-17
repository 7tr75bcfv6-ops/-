import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";

import { ControlPanel } from "../components/ControlPanel/ControlPanel";
import { useAppStore } from "../stores/useAppStore";

describe("ControlPanel", () => {
  beforeEach(() => {
    useAppStore.setState({
      currentSlide: 1,
      slideTotal: 5,
      isPlaying: false,
      mode: "presentation",
      volume: 72,
      isMuted: false,
      speechRate: 1,
      avatarPresetId: "business",
      takeoverActive: false,
      currentStatus: "idle"
    });
  });

  it("toggles playback and moves slides with buttons", async () => {
    const user = userEvent.setup();
    render(<ControlPanel />);

    await user.click(screen.getByRole("button", { name: "播放" }));
    expect(useAppStore.getState().isPlaying).toBe(true);
    expect(useAppStore.getState().currentStatus).toBe("presenting");

    await user.click(screen.getByRole("button", { name: "下一页" }));
    expect(useAppStore.getState().currentSlide).toBe(2);

    await user.click(screen.getByRole("button", { name: "上一页" }));
    expect(useAppStore.getState().currentSlide).toBe(1);
  });

  it("requires confirmation before emergency takeover", async () => {
    const user = userEvent.setup();
    render(<ControlPanel />);

    await user.click(screen.getByRole("button", { name: "紧急接管" }));
    expect(screen.getByRole("dialog", { name: "确认紧急接管" })).toBeInTheDocument();
    expect(useAppStore.getState().takeoverActive).toBe(false);

    await user.click(screen.getByRole("button", { name: "确认接管" }));
    expect(useAppStore.getState().takeoverActive).toBe(true);
    expect(useAppStore.getState().currentStatus).toBe("takeover");
  });

  it("opens settings and updates volume and speech rate", async () => {
    const user = userEvent.setup();
    render(<ControlPanel />);

    await user.click(screen.getByRole("button", { name: "打开设置" }));
    expect(screen.getByLabelText("设置面板")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("设置音量"), { target: { value: "35" } });
    fireEvent.change(screen.getByLabelText("设置语速"), { target: { value: "1.4" } });
    await user.click(screen.getByRole("button", { name: "选择科技达人" }));

    expect(useAppStore.getState().volume).toBe(35);
    expect(useAppStore.getState().speechRate).toBe(1.4);
    expect(useAppStore.getState().avatarPresetId).toBe("tech");
  });

  it("supports keyboard shortcuts for play and slide navigation", () => {
    render(<ControlPanel />);

    fireEvent.keyDown(window, { key: " " });
    expect(useAppStore.getState().isPlaying).toBe(true);

    fireEvent.keyDown(window, { key: "ArrowRight" });
    expect(useAppStore.getState().currentSlide).toBe(2);

    fireEvent.keyDown(window, { key: "ArrowLeft" });
    expect(useAppStore.getState().currentSlide).toBe(1);
  });
});
