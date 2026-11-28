import { api } from "@/lib/api";
import { putToBlob } from "@/lib/blobUpload";

/**
 * Upload a call recording to the person's history (only on their explicit
 * request). The file goes straight to storage through a 15-minute link for
 * this one file; the API then checks it and attaches it to the interview.
 */
export async function saveRecording(
  sessionId: string,
  localUrl: string,
  onProgress: (fraction: number) => void,
): Promise<void> {
  const file = await (await fetch(localUrl)).blob();
  const { upload_url, headers } = await api.recordingUploadUrl(sessionId, file.size, file.type);
  await putToBlob(upload_url, headers, file, onProgress);
  await api.completeRecording(sessionId);
}
