import { api } from "@/lib/api";
import { putFile } from "@/lib/fileUpload";

/**
 * Save a call recording with the conversation (only on the student's explicit
 * request). The file goes to local storage through a short-lived link for this
 * one file; the API then checks it and attaches it to the call.
 */
export async function saveRecording(
  sessionId: string,
  localUrl: string,
  onProgress: (fraction: number) => void,
): Promise<void> {
  const file = await (await fetch(localUrl)).blob();
  const { upload_url, headers } = await api.recordingUploadUrl(sessionId, file.size, file.type);
  await putFile(upload_url, headers, file, onProgress);
  await api.completeRecording(sessionId);
}
