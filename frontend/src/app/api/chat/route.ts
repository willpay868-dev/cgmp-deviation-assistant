// Server-side chat route — STUB (local only, no deploy).
//
// Provider path: DIRECT Google provider via @ai-sdk/google.
// It reads GOOGLE_GENERATIVE_AI_API_KEY from the environment.
// This is NOT the Vercel AI Gateway path — Gateway requires a Vercel
// account/billing and is gated on Will's signup (see project TOOLS.md).
//
// Model: taken from the GEMINI_MODEL env var. No model ID is hardcoded:
// the pasted example IDs were not verified on Will's key, and a model
// must only be used once verified against his Gemini key.
//
// No API call happens at build time. Without both env vars set, the
// handler returns a stub response and makes no network call.

import { google } from "@ai-sdk/google";
import { streamText } from "ai";

// Note: no `runtime`/`dynamic` segment config exports — Next 16 with
// cacheComponents rejects them in this project, and the handler only
// runs on demand (POST) anyway.

export async function POST(req: Request) {
  const modelId = process.env.GEMINI_MODEL;
  const apiKey = process.env.GOOGLE_GENERATIVE_AI_API_KEY;

  if (!modelId || !apiKey) {
    return Response.json(
      {
        status: "stub",
        note:
          "Set GEMINI_MODEL (a model verified on your Gemini key) and " +
          "GOOGLE_GENERATIVE_AI_API_KEY in .env.local to enable live calls. " +
          "No API call was made.",
      },
      { status: 503 },
    );
  }

  const { messages } = await req.json();

  const result = streamText({
    model: google(modelId),
    messages,
  });

  return result.toUIMessageStreamResponse();
}
