/** Browser-side video upload through the same-origin Route Handler (VID-06). */

export type UploadResult = { ok: true } | { ok: false; status: number; message: string };

export const VIDEO_ACCEPT = "video/mp4,video/webm,.mp4,.webm";

/** A quick check before sending; the server re-checks size and the file signature (SEC-14). */
export function precheckVideo(file: File, maxMb: number): string | null {
  const name = file.name.toLowerCase();
  if (!/\.(mp4|webm)$/.test(name) && !["video/mp4", "video/webm"].includes(file.type)) {
    return "Choose an MP4 or WebM video";
  }
  if (file.size > maxMb * 1024 * 1024) return `The file is larger than ${maxMb} MB`;
  if (file.size === 0) return "The file is empty";
  return null;
}

export function uploadVideo(lessonId: number, file: File, onProgress: (percent: number) => void): Promise<UploadResult> {
  return new Promise((resolve) => {
    const xhr = new XMLHttpRequest();
    xhr.open("PUT", `/api/lessons/${lessonId}/video`);
    xhr.setRequestHeader("Content-Type", file.type || "application/octet-stream");
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress(Math.round((e.loaded / e.total) * 100));
    };
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) return resolve({ ok: true });
      let message = "Upload failed";
      try {
        const body = JSON.parse(xhr.responseText) as { detail?: string; title?: string };
        message = body.detail ?? body.title ?? message;
      } catch {
        // keep the generic message
      }
      if (xhr.status === 413) message = "The file is too large";
      if (xhr.status === 415) message = "This file is not an MP4 or WebM video";
      resolve({ ok: false, status: xhr.status, message });
    };
    xhr.onerror = () => resolve({ ok: false, status: 0, message: "Network error: the upload was interrupted" });
    xhr.send(file);
  });
}
