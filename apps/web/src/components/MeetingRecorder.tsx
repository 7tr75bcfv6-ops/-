import { FileText, Mic, Square } from "lucide-react";
import { useState } from "react";

import { apiClient, MeetingSummary } from "../services/apiClient";

export function MeetingRecorder() {
  const [meetingId, setMeetingId] = useState<string | null>(null);
  const [summary, setSummary] = useState<MeetingSummary | null>(null);

  const start = async () => {
    const meeting = await apiClient.startMeeting("售前沟通会议", "demo-customer");
    setMeetingId(meeting.meeting_id);
    setSummary(null);
  };

  const stop = async () => {
    if (!meetingId) return;
    await apiClient.stopMeeting(meetingId);
    const nextSummary = await apiClient.summarizeMeeting(meetingId);
    setSummary(nextSummary);
  };

  return (
    <section className="meeting-panel">
      <div className="control-row">
        <button type="button" onClick={start} aria-label="开始会议">
          <Mic size={22} />
        </button>
        <button type="button" onClick={stop} aria-label="结束并生成纪要" disabled={!meetingId}>
          <Square size={20} />
        </button>
        <span>{meetingId ? "会议进行中" : "等待开始"}</span>
      </div>

      <div className="summary-block">
        <FileText size={24} aria-hidden="true" />
        <p>{summary?.summary ?? "会议结束后将自动生成摘要、待办、风险点和客户关注点。"}</p>
      </div>

      {summary && (
        <ul className="action-list">
          {summary.action_items.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      )}
    </section>
  );
}

