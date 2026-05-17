import { UploadCloud } from "lucide-react";
import { ChangeEvent, useState } from "react";

import { apiClient } from "../services/apiClient";

export function KnowledgePage() {
  const [status, setStatus] = useState("等待上传 PPT、PDF、Word 或文本资料");

  const upload = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setStatus("正在写入本地知识库...");
    const result = await apiClient.uploadDocument(file);
    setStatus(`${result.title} 已入库，切分 ${result.chunks} 段，状态：${result.sync_status}`);
  };

  return (
    <section className="single-panel knowledge-panel">
      <label className="upload-zone">
        <UploadCloud size={44} aria-hidden="true" />
        <span>上传知识资料</span>
        <input type="file" onChange={upload} />
      </label>
      <p>{status}</p>
    </section>
  );
}

