import { resolveApiBaseUrl } from "@/lib/api/client"

export type StreamFrame = { id: string; event: string; data: string }

/** Authenticated SSE over fetch. The access token stays in the header. */
export async function readEventStream(
  token: string,
  runId: string,
  after: number,
  onFrame: (frame: StreamFrame) => void,
  signal: AbortSignal,
): Promise<void> {
  const response = await fetch(`${resolveApiBaseUrl()}/runs/${runId}/events/stream?after=${after}`, {
    headers: { Authorization: `Bearer ${token}`, Accept: "text/event-stream" },
    signal,
    cache: "no-store",
  })
  if (!response.ok || !response.body) {
    throw new Error("stream_unavailable")
  }
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ""
  const seen = new Set<string>()
  while (!signal.aborted) {
    const chunk = await reader.read()
    if (chunk.done) break
    buffer += decoder.decode(chunk.value, { stream: true })
    const frames = buffer.split("\n\n")
    buffer = frames.pop() ?? ""
    for (const frame of frames) {
      const id = frame.match(/^id: (.+)$/m)?.[1] ?? ""
      const event = frame.match(/^event: (.+)$/m)?.[1] ?? "message"
      const data = frame.match(/^data: (.+)$/m)?.[1] ?? ""
      if (id && seen.has(id)) continue
      if (id) seen.add(id)
      onFrame({ id, event, data })
    }
  }
}
