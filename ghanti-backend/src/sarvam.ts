// Sarvam Bulbul text-to-speech client.
// Docs: https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/rest-api
export async function speak(text: string, languageCode = "en-IN"): Promise<string> {
  const apiKey = process.env.SARVAM_API_KEY;
  if (!apiKey) throw new Error("SARVAM_API_KEY is not set");

  const res = await fetch("https://api.sarvam.ai/text-to-speech", {
    method: "POST",
    headers: {
      "api-subscription-key": apiKey,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      text,
      language_code: languageCode,
      model: "bulbul:v3",
      speaker: "shubh",
    }),
  });

  if (!res.ok) throw new Error(`Sarvam TTS failed: ${res.status}`);
  const data = (await res.json()) as { audios: string[] };
  return data.audios[0]; // base64-encoded audio
}
