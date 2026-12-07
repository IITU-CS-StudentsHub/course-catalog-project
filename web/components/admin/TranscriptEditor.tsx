"use client";

import { useEffect, useState, useTransition } from "react";
import { loadTranscript, writeTranscript } from "@/app/admin/actions";

export default function TranscriptEditor({ lessonId }: { lessonId: number }) {
  const [text, setText] = useState("");
  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const [pending, startTransition] = useTransition();

  useEffect(() => {
    let active = true;
    void loadTranscript(lessonId).then((result) => {
      if (!active) return;
      if (result.ok) setText(result.data.transcriptText ?? "");
      else setMessage({ ok: false, text: result.message });
      setLoading(false);
    });
    return () => { active = false; };
  }, [lessonId]);

  function save(value: string | null) {
    setMessage(null);
    startTransition(async () => {
      const result = await writeTranscript(lessonId, value);
      if (result.ok && value === null) setText("");
      setMessage(result.ok
        ? { ok: true, text: value === null ? "Transcript deleted." : "Transcript saved and indexed." }
        : { ok: false, text: result.message });
    });
  }

  return (
    <form className="mt-5 flex flex-col gap-3 border-t border-line pt-4" onSubmit={(event) => { event.preventDefault(); save(text); }}>
      <label htmlFor="lesson-transcript" className="font-semibold">Lesson transcript</label>
      <textarea id="lesson-transcript" value={text} disabled={loading || pending} rows={5} className="input"
        onChange={(event) => setText(event.target.value)} placeholder="[00:00] Opening remarks" />
      <label className="text-sm text-ink-soft">
        Import WebVTT
        <input type="file" accept=".vtt,text/vtt" className="mt-1 block w-full" disabled={loading || pending}
          onChange={async (event) => {
            const file = event.currentTarget.files?.[0];
            if (file && file.size <= 200 * 1024) setText(await file.text());
            else if (file) setMessage({ ok: false, text: "Choose a WebVTT file up to 200 KB." });
          }} />
      </label>
      <div className="flex flex-wrap gap-2">
        <button type="submit" className="btn-outline" disabled={loading || pending || !text.trim()}>Save transcript</button>
        <button type="button" className="btn-ghost" disabled={loading || pending || !text}
          onClick={() => { if (window.confirm("Delete this transcript?")) save(null); }}>Delete transcript</button>
      </div>
      {message && <p role={message.ok ? "status" : "alert"} className="text-sm text-ink-soft">{message.text}</p>}
    </form>
  );
}
