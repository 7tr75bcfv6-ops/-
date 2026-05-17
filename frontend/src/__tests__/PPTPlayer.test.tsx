import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { PPTPlayer } from "../components/PPTPlayer/PPTPlayer";
import { synthesizeSpeech, uploadPresentation } from "../services/api";

vi.mock("../services/api", async () => {
  const actual = await vi.importActual<typeof import("../services/api")>("../services/api");
  return {
    ...actual,
    synthesizeSpeech: vi.fn(),
    uploadPresentation: vi.fn()
  };
});

const mockedUploadPresentation = vi.mocked(uploadPresentation);
const mockedSynthesizeSpeech = vi.mocked(synthesizeSpeech);

describe("PPTPlayer", () => {
  beforeEach(() => {
    mockedUploadPresentation.mockResolvedValue({
      deck_id: "deck-1",
      title: "客户方案",
      original_url: "/media/presentations/deck-1/source/demo.pptx",
      pdf_url: "/media/presentations/deck-1/deck.pdf",
      status: "converted",
      total_slides: 1,
      slides: [
        {
          id: "slide-1",
          index: 1,
          image_url: "/media/presentations/deck-1/slides/slide-1.png",
          notes: "第一页讲解内容",
          duration: 12,
          keywords: []
        }
      ]
    });
    mockedSynthesizeSpeech.mockResolvedValue({
      mode: "offline_text",
      subtitle: "第一页讲解内容",
      audio_url: ""
    });
  });

  it("uploads a presentation and renders the converted slide image", async () => {
    const user = userEvent.setup();
    render(<PPTPlayer />);

    const file = new File(["fake"], "demo.pptx", {
      type: "application/vnd.openxmlformats-officedocument.presentationml.presentation"
    });
    const input = document.querySelector("input[type='file']") as HTMLInputElement;
    await user.upload(input, file);

    await waitFor(() => {
      expect(mockedUploadPresentation).toHaveBeenCalledWith(file);
    });
    expect(await screen.findByText("客户方案")).toBeInTheDocument();
    expect(screen.getByAltText("第1页幻灯片")).toHaveAttribute(
      "src",
      "/media/presentations/deck-1/slides/slide-1.png"
    );
  });

  it("synthesizes current slide speech when playback starts", async () => {
    const onSpeakingChange = vi.fn();
    render(<PPTPlayer onSpeakingChange={onSpeakingChange} />);

    fireEvent.click(screen.getByRole("button", { name: "自动播放" }));

    await waitFor(() => {
      expect(mockedSynthesizeSpeech).toHaveBeenCalled();
    });
    expect(mockedSynthesizeSpeech.mock.calls[0][0]).toContain("开场介绍智售通");
  });
});
